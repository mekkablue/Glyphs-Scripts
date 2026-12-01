"""
Library for fixing the STAT table of variable fonts, with fontTools. Not a script: the command line
interface is exportFixes.py, and Fix OTVAR Export imports the fixes.
Each fix takes an open fontTools TTFont, changes it in memory, and returns True if it changed anything.
The caller saves the file.
"""

from fontTools.ttLib.tables import otTables

# axis value that is the regular one of the axis, and the value it links to (style linking):
REGULAR_VALUES = {"wght": 400, "ital": 0, "slnt": 0}
LINKED_VALUES = {"wght": 700, "ital": 1}  # slnt: the most negative value of the axis, see linkedValueFor()


def nameIDOf(nameTable, string):
	"""Returns the ID of the name table entry with that string (Windows English first), or None."""
	candidates = [entry for entry in nameTable.names if entry.toUnicode() == string]
	candidates.sort(key=lambda entry: (entry.platformID != 3, entry.nameID))
	return candidates[0].nameID if candidates else None


def linkedValueFor(axisTag, fvarAxes):
	"""Returns the value the regular value links to, or None if there is none."""
	if axisTag in LINKED_VALUES:
		return LINKED_VALUES[axisTag]
	if axisTag == "slnt":
		fvarAxis = fvarAxes.get("slnt")
		if fvarAxis is not None and fvarAxis.minValue < 0:
			return fvarAxis.minValue
	return None


def fixStyleLinking(font, setElidable=True):
	"""
	Turns the STAT Format 1 (or 3) axis value of wght=400 and ital=0 (or, if there is no ital axis, slnt=0)
	into a Format 3 (style linking) entry that is elidable (Flags=2) and links to wght=700, ital=1 or slnt=min.
	Keeps AxisIndex, ValueNameID and Value. Also makes the axis value of wdth=100 elidable, and adds an elidable ital=0 → 1 entry if STAT has an ital axis but no axis value for it.
	With setElidable=False, no flags are touched: wdth=100 is left alone, and the added ital entry gets Flags=0.
	Returns True if the font was changed.
	"""
	if "STAT" not in font:
		print("\t\t⚠️ No STAT table. Skipping.")
		return False

	statTable = font["STAT"].table
	axes = [axis.AxisTag for axis in statTable.DesignAxisRecord.Axis] if statTable.DesignAxisRecord else []
	axisValueArray = getattr(statTable, "AxisValueArray", None)
	if axisValueArray is None:
		axisValueArray = statTable.AxisValueArray = otTables.AxisValueArray()
		axisValueArray.AxisValue = []
	if not axisValueArray.AxisValue and "ital" not in axes:
		print("\t\t⚠️ STAT table has no axis values. Skipping.")
		return False
	fvarAxes = {axis.axisTag: axis for axis in font["fvar"].axes} if "fvar" in font else {}

	if "wght" in axes:
		targetTags = ["wght"]
	else:
		targetTags = []
	if "ital" in axes:
		targetTags.append("ital")
	elif "slnt" in axes:
		targetTags.append("slnt")
	if not targetTags and "wdth" not in axes:
		print("\t\t⚠️ No wght, wdth, ital or slnt axis in STAT. Skipping.")
		return False

	changesMade = False

	# ital axis without any axis value: add a single elidable style linking entry ital=0 → 1
	if "ital" in axes:
		italIndex = axes.index("ital")
		hasItalValue = False
		for statEntry in axisValueArray.AxisValue:
			if statEntry.Format == 4:
				hasItalValue = hasItalValue or any(record.AxisIndex == italIndex for record in statEntry.AxisValueRecord)
			elif statEntry.AxisIndex == italIndex:
				hasItalValue = True
		if not hasItalValue:
			nameTable = font["name"]
			nameID = nameIDOf(nameTable, "Roman")
			if nameID is None:
				nameID = nameIDOf(nameTable, "Regular")
			if nameID is None:
				nameID = statTable.ElidedFallbackNameID
			romanValue = otTables.AxisValue()
			romanValue.Format = 3
			romanValue.AxisIndex = italIndex
			romanValue.Flags = 2 if setElidable else 0
			romanValue.ValueNameID = nameID
			romanValue.Value = 0.0
			romanValue.LinkedValue = 1.0
			axisValueArray.AxisValue.append(romanValue)
			print(f"\t\t🏛️ No STAT axis value for ital. Adding Format 3 entry ital=0 → 1, name ID {nameID}, elidable.")
			changesMade = True

	# wdth=100 is made elidable, whatever its format (other flag bits are kept):
	for statIndex, statEntry in enumerate(axisValueArray.AxisValue if setElidable else ()):
		if statEntry.Format == 4 or statEntry.AxisIndex >= len(axes) or axes[statEntry.AxisIndex] != "wdth":
			continue
		axisValue = statEntry.NominalValue if statEntry.Format == 2 else statEntry.Value
		if axisValue == 100 and not statEntry.Flags & 2:
			print(f"\t\t🏛️ STAT axis value {statIndex}, wdth=100: flags {statEntry.Flags} → {statEntry.Flags | 2} (elidable)")
			statEntry.Flags |= 2
			changesMade = True

	handledTags = set()
	newAxisValues = []
	for statIndex, statEntry in enumerate(axisValueArray.AxisValue):
		if statEntry.Format == 4:  # multi-axis entries are left alone
			newAxisValues.append(statEntry)
			continue
		axisTag = axes[statEntry.AxisIndex] if statEntry.AxisIndex < len(axes) else None
		isTarget = axisTag in targetTags and statEntry.Format in (1, 3) and statEntry.Value == REGULAR_VALUES[axisTag]
		if not isTarget:
			if axisTag in targetTags and statEntry.Format == 2 and statEntry.NominalValue == REGULAR_VALUES[axisTag]:
				print(f"\t\t⚠️ STAT axis value {statIndex}, {axisTag}={statEntry.NominalValue}: Format 2 (range) cannot be turned into style linking. Left as is.")
			newAxisValues.append(statEntry)
			continue

		if axisTag in handledTags:
			print(f"\t\t⛔️ Deleting STAT axis value {statIndex}, {axisTag}={statEntry.Value}: duplicate of the style linking entry.")
			changesMade = True
			continue

		linkedValue = linkedValueFor(axisTag, fvarAxes)
		if linkedValue is None:
			print(f"\t\t⚠️ STAT axis value {statIndex}, {axisTag}={statEntry.Value}: no negative value on the fvar axis to link to. Left as is.")
			newAxisValues.append(statEntry)
			continue

		handledTags.add(axisTag)
		oldFormat = statEntry.Format
		oldFlags = statEntry.Flags
		oldLinkedValue = getattr(statEntry, "LinkedValue", None)
		newFlags = 2 if setElidable else oldFlags
		if oldFormat == 3 and oldFlags == newFlags and oldLinkedValue == linkedValue:
			print(f"\t\t🏛️ STAT axis value {statIndex}, {axisTag}={statEntry.Value}: already correct.")
		else:
			print(
				f"  🏛️ STAT axis value {statIndex}, {axisTag}={statEntry.Value}: "
				f"Format {oldFormat} → 3, flags {oldFlags} → {newFlags}{' (elidable)' if newFlags & 2 else ''}, linked value {oldLinkedValue} → {linkedValue}"
			)
			statEntry.Format = 3
			statEntry.Flags = newFlags
			statEntry.LinkedValue = linkedValue
			changesMade = True
		newAxisValues.append(statEntry)

	for axisTag in targetTags:
		if axisTag not in handledTags:
			print(f"\t\t🤷🏻‍♀️ No Format 1 or 3 STAT axis value for {axisTag}={REGULAR_VALUES[axisTag]}.")

	if changesMade:
		axisValueArray.AxisValue = newAxisValues
		statTable.AxisValueCount = len(newAxisValues)
		# Format 3 requires STAT version 1.1 or later:
		if statTable.Version < 0x00010001:
			statTable.Version = 0x00010001
	return changesMade


def statAxisTags(statTable):
	"""Returns the axis tags of the STAT table, or None if there are no design axes or axis values."""
	if not statTable.DesignAxisRecord or getattr(statTable, "AxisValueArray", None) is None:
		return None
	return [axis.AxisTag for axis in statTable.DesignAxisRecord.Axis]


def setAxisValues(statTable, axisValues):
	statTable.AxisValueArray.AxisValue = axisValues
	statTable.AxisValueCount = len(axisValues)


def nameOfID(nameTable, nameID):
	nameRecord = nameTable.getName(nameID, 3, 1, 1033)
	return nameRecord.toUnicode() if nameRecord else None


def isNormalValue(axisTag, axisValue):
	"""Normal axis value: wght=400, wdth=100, and 0 on all other axes."""
	if axisTag == "wght":
		return axisValue == 400
	if axisTag == "wdth":
		return axisValue == 100
	return axisValue == 0


def axisValueOf(statEntry):
	return statEntry.NominalValue if statEntry.Format == 2 else statEntry.Value


def normalNameFor(axisTag, mode):
	"""Name for the normal value of an axis; mode is the index of the popup in the window."""
	if mode == 2 and axisTag == "wdth":
		return "Normal"
	if mode >= 1 and axisTag == "ital":
		return "Roman"
	return "Regular"


def nameIDForString(nameTable, string):
	"""Returns the ID of the name table entry with that string, adds it if there is none."""
	nameID = nameIDOf(nameTable, string)
	if nameID is None:
		nameID = nameTable.addName(string, platforms=((3, 1, 1033), ), minNameID=max([entry.nameID for entry in nameTable.names] + [255]))
		print(f"\t\t📛 Adding name ID {nameID} ‘{string}’.")
	return nameID


def setNormalNames(font, mode):
	"""Sets the names of the normal axis values, see normalNameFor(). Returns True if changed."""
	statTable = font["STAT"].table
	axes = statAxisTags(statTable)
	if axes is None:
		print("\t\t⚠️ STAT table has no design axes or axis values. Skipping.")
		return False

	nameTable = font["name"]
	changesMade = False
	for statIndex, statEntry in enumerate(statTable.AxisValueArray.AxisValue):
		if statEntry.Format == 4:
			continue
		axisTag = axes[statEntry.AxisIndex]
		axisValue = axisValueOf(statEntry)
		if not isNormalValue(axisTag, axisValue):
			continue
		newName = normalNameFor(axisTag, mode)
		newNameID = nameIDForString(nameTable, newName)
		oldNameID = statEntry.ValueNameID
		if oldNameID == newNameID:
			print(f"\t\t🏛️ STAT axis value {statIndex}, {axisTag}={axisValue}: already ‘{newName}’.")
		else:
			print(f"\t\t🏛️ STAT axis value {statIndex}, {axisTag}={axisValue}: name ID {oldNameID} ‘{nameOfID(nameTable, oldNameID)}’ → {newNameID} ‘{newName}’")
			statEntry.ValueNameID = newNameID
			changesMade = True
	return changesMade


def makeNormalValuesElidable(font):
	"""Makes the normal axis values elidable (Flags bit 2). Returns True if changed."""
	statTable = font["STAT"].table
	axes = statAxisTags(statTable)
	if axes is None:
		print("\t\t⚠️ STAT table has no design axes or axis values. Skipping.")
		return False

	changesMade = False
	for statIndex, statEntry in enumerate(statTable.AxisValueArray.AxisValue):
		if statEntry.Format == 4:
			continue
		axisTag = axes[statEntry.AxisIndex]
		axisValue = axisValueOf(statEntry)
		if isNormalValue(axisTag, axisValue) and not statEntry.Flags & 2:
			print(f"\t\t🏛️ STAT axis value {statIndex}, {axisTag}={axisValue}: flags {statEntry.Flags} → {statEntry.Flags | 2} (elidable)")
			statEntry.Flags |= 2
			changesMade = True
	return changesMade


def removeFormat1Duplicates(font):
	"""Deletes Format 1 axis values if an equivalent Format 3 exists. Returns True if changed."""
	statTable = font["STAT"].table
	axes = statAxisTags(statTable)
	if axes is None:
		print("\t\t⚠️ STAT table has no design axes or axis values. Skipping.")
		return False

	axisValues = statTable.AxisValueArray.AxisValue
	format3entries = {(axes[statEntry.AxisIndex], statEntry.Value) for statEntry in axisValues if statEntry.Format == 3}
	if not format3entries:
		print("\t\t🤷🏻‍♀️ No Format 3 axis values, so no duplicates possible.")
		return False

	# the table is rebuilt without the Format 1 duplicates:
	keptAxisValues = []
	for statEntry in axisValues:
		if statEntry.Format == 1 and (axes[statEntry.AxisIndex], statEntry.Value) in format3entries:
			print(f"\t\t⛔️ Deleting Format 1 axis value {axes[statEntry.AxisIndex]}={statEntry.Value}, because an equivalent Format 3 exists.")
		else:
			keptAxisValues.append(statEntry)
	if len(keptAxisValues) == len(axisValues):
		return False
	setAxisValues(statTable, keptAxisValues)
	return True


def upgradeToRanges(font):
	"""Turns Format 1 (discrete) axis values into Format 2 (range) for axes with more than one value. Returns True if changed."""
	statTable = font["STAT"].table
	axes = statAxisTags(statTable)
	if axes is None:
		print("\t\t⚠️ STAT table has no design axes or axis values. Skipping.")
		return False
	fvarAxes = {axis.axisTag: axis for axis in font["fvar"].axes} if "fvar" in font else {}

	axisValues = statTable.AxisValueArray.AxisValue
	entriesByTag = {axisTag: [] for axisTag in axes}
	usedEntries = set()
	for index, axisValue in enumerate(axisValues):
		if axisValue.Format not in (1, 3):
			continue
		entryKey = (axisValue.AxisIndex, axisValue.Value)
		if entryKey in usedEntries:
			continue  # same value twice in STAT
		usedEntries.add(entryKey)
		axisTag = axes[axisValue.AxisIndex]
		entriesByTag[axisTag].append((index, axisValue))

	overwriteCount = 0
	replacements = {}  # index → (Format 2 entry, Format 3 entry to keep right behind it, or None)
	for axisTag, axisEntries in entriesByTag.items():
		if len(axisEntries) < 2:
			continue
		axisEntries.sort(key=lambda indexAndValue: indexAndValue[1].Value)
		fvarAxis = fvarAxes.get(axisTag)
		lastIndex = len(axisEntries) - 1
		for position, (index, oldAxisValue) in enumerate(axisEntries):
			currValue = oldAxisValue.Value
			prevValue = axisEntries[max(0, position - 1)][1].Value
			nextValue = axisEntries[min(lastIndex, position + 1)][1].Value
			rangeMin = (prevValue + currValue) / 2
			rangeMax = (nextValue + currValue) / 2

			# the extreme axis values reach out to the ends of the axis:
			if fvarAxis is not None and position == 0:
				rangeMin = min(fvarAxis.minValue, currValue)
			if fvarAxis is not None and position == lastIndex:
				rangeMax = max(fvarAxis.maxValue, currValue)

			newAxisValue = otTables.AxisValue()
			newAxisValue.Format = 2
			newAxisValue.ValueNameID = oldAxisValue.ValueNameID
			newAxisValue.Flags = oldAxisValue.Flags
			newAxisValue.AxisIndex = oldAxisValue.AxisIndex
			newAxisValue.RangeMinValue = rangeMin
			newAxisValue.NominalValue = currValue
			newAxisValue.RangeMaxValue = rangeMax
			replacements[index] = (newAxisValue, oldAxisValue if oldAxisValue.Format == 3 else None)
			overwriteCount += 1
			print(f"\t\t🏛️ {axisTag}: Format {oldAxisValue.Format} → 2 (range): {rangeMin} → {currValue} → {rangeMax}, flags {newAxisValue.Flags}")

	if overwriteCount == 0:
		print("\t\t🤷🏻‍♀️ No axis with more than one discrete axis value.")
		return False
	# a Format 3 entry (style linking) is kept side-by-side with its corresponding Format 2 entry:
	newAxisValues = []
	for index, axisValue in enumerate(axisValues):
		if index in replacements:
			rangeEntry, styleLinkEntry = replacements[index]
			newAxisValues.append(rangeEntry)
			if styleLinkEntry is not None:
				newAxisValues.append(styleLinkEntry)
				print(f"\t\t🏛️ Keeping Format 3 (style linking) entry {styleLinkEntry.Value} → {styleLinkEntry.LinkedValue} right behind its Format 2 entry.")
		else:
			newAxisValues.append(axisValue)
	setAxisValues(statTable, newAxisValues)
	return True
