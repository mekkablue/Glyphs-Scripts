"""
Writes the STAT design axes and axis values of variable fonts from a text parameter, with fontTools.

python3 writeSTATaxisValues.py -h     ... help
python3 writeSTATaxisValues.py -a "wdth;100.0=Regular*|ital;0.0>1.0=Regular*" *.ttf  ... apply to all TTFs in current dir
"""

from argparse import ArgumentParser
from fontTools import ttLib
from fontTools.ttLib.tables import otTables
from statFixes import nameIDForString

AXIS_NAMES = {
	"wght": "Weight",
	"wdth": "Width",
	"slnt": "Slant",
	"ital": "Italic",
	"opsz": "Optical Size",
}


def parseAxisValue(entryCode, axisIndex, nameTable):
	"""Turns ‘100.0=Regular*’ (Format 1), ‘0.0>1.0=Regular*’ (Format 3) or ‘50:75:100=Condensed’ (Format 2) into an AxisValue."""
	entryValues, entryName = entryCode.split("=")
	entryName = entryName.strip()
	axisValue = otTables.AxisValue()
	axisValue.AxisIndex = axisIndex
	axisValue.Flags = 0
	if entryName.endswith("*"):
		axisValue.Flags = 2
		entryName = entryName[:-1]
	axisValue.ValueNameID = nameIDForString(nameTable, entryName)

	if ">" in entryValues:  # Format 3, style linking
		axisValue.Format = 3
		axisValue.Value, axisValue.LinkedValue = [float(value.strip()) for value in entryValues.split(">")]
	elif ":" in entryValues:  # Format 2, range
		axisValue.Format = 2
		axisValue.RangeMinValue, axisValue.NominalValue, axisValue.RangeMaxValue = [float(value.strip()) for value in entryValues.split(":")]
	else:  # Format 1, discrete value
		axisValue.Format = 1
		axisValue.Value = float(entryValues.strip())
	print(f"\t- AxisValue ‘{entryName}’: Format {axisValue.Format}, ValueNameID {axisValue.ValueNameID}, Flags {axisValue.Flags}")
	return axisValue


def parameterToSTAT(axisValueArgument, font):
	"""Overwrites STAT.DesignAxisRecord and STAT.AxisValueArray. Returns the number of entries written."""
	nameTable = font["name"]
	statTable = font["STAT"].table

	designAxes = []  # (tag, name)
	newAxisValues = []
	for axisIndex, statCode in enumerate(axisValueArgument.split("|")):
		print(f"\t👨🏼‍🏫 Parsing: {statCode.strip()}")
		axisTag, axisValueCode = statCode.strip().split(";")
		axisName = ""
		if "=" in axisTag:
			axisTag, axisName = [part.strip() for part in axisTag.split("=")]
		axisTag = axisTag.strip()
		if len(axisTag) > 4:
			print(f"\t⚠️ Axis tag ‘{axisTag}’ is too long, shortening to first 4 characters.")
			axisTag = axisTag[:4]
		designAxes.append((axisTag, axisName or AXIS_NAMES.get(axisTag, axisTag)))
		for entryCode in axisValueCode.split(","):
			newAxisValues.append(parseAxisValue(entryCode, axisIndex, nameTable))

	statTable.AxisValueArray.AxisValue = newAxisValues
	statTable.AxisValueCount = len(newAxisValues)
	statTable.DesignAxisRecord = otTables.AxisRecordArray()
	statTable.DesignAxisRecord.Axis = []
	for axisIndex, (axisTag, axisName) in enumerate(designAxes):
		axis = otTables.AxisRecord()
		axis.AxisTag = axisTag
		axis.AxisOrdering = axisIndex
		axis.AxisNameID = nameIDForString(nameTable, axisName)
		statTable.DesignAxisRecord.Axis.append(axis)
		print(f"\t- DesignAxisRecord {axisIndex}: {axisTag}={axisName} (name ID {axis.AxisNameID})")
	statTable.DesignAxisCount = len(designAxes)
	return len(newAxisValues) + len(designAxes)


def main():
	parser = ArgumentParser(description="Overwrites the STAT design axes and axis values with the ones described in the axis value parameter.")
	parser.add_argument("fonts", nargs="+", metavar="font", help="Any number of OTF or TTF files.")
	parser.add_argument(
		"-a",
		"--axisvalue",
		dest="axisValueString",
		required=True,
		help="Separate multiple axes with |. Start each axis with tag followed by semicolon. Add comma-separated axis values. Format1: value=name. Format2: minValue:nominalValue:maxValue=name. Format3: value>linkedValue=name. Add * after elidableName. E.g. wdth;75.0=Condensed,100.0=Regular*|ital;0.0>1.0=Regular*",
	)
	args = parser.parse_args()

	changedCount = 0
	for index, fontPath in enumerate(args.fonts):
		print(f"\n📄 {index + 1}. {fontPath}")
		font = ttLib.TTFont(fontPath)
		if "STAT" not in font:
			print("\t⚠️ No STAT table. Skipping.")
			continue
		if parameterToSTAT(args.axisValueString, font):
			font.save(fontPath, reorderTables=False)
			changedCount += 1
			print("\t💾 Saved.")
		else:
			print("\t🤷🏻‍♀️ No changes made. File left unchanged.")
	print(f"\n✅ Done. Changed {changedCount} of {len(args.fonts)} files.\n")


if __name__ == "__main__":
	main()
