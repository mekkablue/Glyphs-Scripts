# MenuTitle: Fix OTVAR Export
__doc__ = """
Run this right after a variable font export. Fixes the most recent variable font export(s) of the frontmost font. Choose the fixes you need: STAT (Regular names and elidable flags, Format 1/3 duplicates, style linking, upgrading discrete axis values to ranges), double Italic in PostScript names, the overlap bits (.ttf only), an empty DSIG table (.ttf only, a hack for older versions of Windows, and for passing the MyFonts tests), and the GDEF class definition of legacy marks. Needs the FontTools module.
"""

from os import path
import vanilla
from AppKit import NSLayoutConstraintOrientationHorizontal, NSLayoutConstraintOrientationVertical, NSLayoutPriorityDefaultHigh, NSLayoutPriorityDefaultLow, NSLayoutPriorityRequired, NSLayoutPriorityWindowSizeStayPut
from fontTools import ttLib
from otvarLib import currentOTVarExportPath, otVarFileName
from statFixes import fixStyleLinking, setNormalNames, makeNormalValuesElidable, removeFormat1Duplicates, upgradeToRanges
from setOverlap import setOverlapBits
from exportFixes import addEmptyDSIG, fixGDEFLegacyMarks, fixItalicPSNames, isTrueTypeFile
from mekkablue import mekkaObject, makeWindowResizable, fontFileName
from GlyphsApp import Glyphs, INSTANCETYPEVARIABLE, Message


def exportFolderOfInstance(thisFont, instance):
	# instance parameter first, then font-wide
	for owner in (instance, thisFont):
		parameter = owner.customParameterActiveForKey_("Export Folder")
		if parameter:
			return parameter.value
	return None


def setOverlap(font):
	"""Sets OVERLAP_SIMPLE and OVERLAP_COMPOUND, or reports that the font is not a TrueType variable font. Returns True if changed."""
	try:
		simpleCount, compoundCount = setOverlapBits(font)
	except ValueError as error:
		print(f"\t\t⚠️ {error} Skipping.")
		return False
	print(f"\t\t🧩 Set OVERLAP_SIMPLE in {simpleCount} simple and OVERLAP_COMPOUND in {compoundCount} composite glyphs." if simpleCount or compoundCount else "\t\t🤷🏻‍♀️ Overlap bits already set.")
	return simpleCount + compoundCount > 0


class FixOTVARExport(mekkaObject):
	prefDict = {
		"normalNames": True,
		"normalNamesMode": 2,
		"makeElidable": True,
		"styleLinking": True,
		"removeDuplicates": True,
		"upgradeToRanges": False,
		"italicNames": True,
		"setOverlap": True,
		"addDSIG": False,
		"fixGDEF": False,
	}

	# the popup has no checkbox of its own:
	checkBoxNames = ("normalNames", "makeElidable", "styleLinking", "removeDuplicates", "upgradeToRanges", "italicNames", "setOverlap", "addDSIG", "fixGDEF")
	normalNamesOptions = (
		"Regular",
		"Roman (ital=0), Regular (all others)",
		"Normal (wdth=100), Roman (ital=0), Regular (all others)",
	)

	# in the order they are applied (style linking first, so that the elidable step also covers an ital entry it adds):
	# (pref name, title, function, needs STAT table, .ttf only)
	fixes = (
		("styleLinking", "Style linking", lambda font, mode: fixStyleLinking(font, setElidable=False), True, False),
		("normalNames", "Set names of normal axis values", lambda font, mode: setNormalNames(font, mode), True, False),
		("makeElidable", "Make normal values elidable", lambda font, mode: makeNormalValuesElidable(font), True, False),
		("removeDuplicates", "Remove Format 1 duplicates", lambda font, mode: removeFormat1Duplicates(font), True, False),
		("upgradeToRanges", "Upgrade discrete to ranges", lambda font, mode: upgradeToRanges(font), True, False),
		("italicNames", "Fix Italic PS names", lambda font, mode: fixItalicPSNames(font), False, False),
		("setOverlap", "Set overlap bits", lambda font, mode: setOverlap(font), False, True),
		("addDSIG", "Add empty DSIG table", lambda font, mode: addEmptyDSIG(font), False, True),
		("fixGDEF", "Fix GDEF class definition of legacy marks", lambda font, mode: fixGDEFLegacyMarks(font), False, False),
	)

	def __init__(self):
		windowWidth = 440
		windowHeight = 1  # Auto Layout grows the window to the height the content needs
		self.w = vanilla.FloatingWindow(
			(windowWidth, windowHeight),
			"Fix OTVAR Export",
			autosaveName=self.domain("mainwindow"),  # stores last window position and width
		)

		inset = 15

		self.w.descriptionText = vanilla.TextBox("auto", "Fixes the most recent OTVAR export:", sizeStyle="small", selectable=True)

		self.w.normalNames = vanilla.CheckBox("auto", "Set normal axis values to", value=True, callback=self.SavePreferences, sizeStyle="small")
		normalNamesTip = "Renames the normal axis value of every axis (wght=400, wdth=100, all others 0), adding the name to the name table if necessary. Pick the names in the popup. Typically only necessary in italic exports with two or more axes."
		self.w.normalNames.setToolTip(normalNamesTip)
		self.w.normalNamesMode = vanilla.PopUpButton("auto", self.normalNamesOptions, callback=self.SavePreferences, sizeStyle="small")
		self.w.normalNamesMode.setToolTip(normalNamesTip)
		self.w.makeElidable = vanilla.CheckBox("auto", "Make normal values elidable", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.makeElidable.setToolTip("Sets the elidable flag (Flags=2) on the normal axis values (wght=400, wdth=100, all others 0), so software leaves them out of composed style names.")
		self.w.styleLinking = vanilla.CheckBox("auto", "Style linking: wght 400→700, ital 0→1, slnt 0→−max", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.styleLinking.setToolTip("Turns the axis values wght=400 and ital=0 (or slnt=0 if there is no ital axis) into elidable Format 3 entries linking to wght=700, ital=1 or the most negative slnt. Does not touch the elidable flags, use the elidable option for that.")
		self.w.removeDuplicates = vanilla.CheckBox("auto", "Remove Format 1 duplicates of Format 3", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.removeDuplicates.setToolTip("If an axis value exists as Format 3 (style linking), an equivalent Format 1 entry must not exist. Deletes the Format 1 entry.")
		self.w.upgradeToRanges = vanilla.CheckBox("auto", "Upgrade discrete values to ranges (Format 2)", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.upgradeToRanges.setToolTip("Turns discrete axis values (Format 1) into ranges (Format 2) for axes with more than one axis value. Optional: ranges are still hardly supported by software, but may make sense as future-proofing.")

		self.w.divider = vanilla.HorizontalLine("auto")
		self.w.italicNames = vanilla.CheckBox("auto", "Fix Italic PS names", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.italicNames.setToolTip("Fixes double ‘Italic’ in the name table entries (e.g., ‘Regular Italic’ becomes ‘Italic’, ‘Italic-BoldItalic’ becomes ‘Italic-Bold’).")
		self.w.setOverlap = vanilla.CheckBox("auto", "Set overlap bits (.ttf only)", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.setOverlap.setToolTip("Sets OVERLAP_SIMPLE in the first flag of every simple glyph, and OVERLAP_COMPOUND in the first component of every composite glyph, in the glyf table of TrueType variable fonts (.ttf only). They tell rasterizers that contours and components may overlap, which variable fonts with overlapping contours need in order to render correctly. Fonts without glyf and gvar tables are skipped.")
		self.w.addDSIG = vanilla.CheckBox("auto", "Add empty DSIG table (.ttf only)", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.addDSIG.setToolTip("Adds an empty DSIG table to .ttf files. A hack for older versions of Windows, and for passing the MyFonts tests (onboarding of OTVAR TTFs); not needed otherwise. Only applies to desktop TTFs. Files that already have a DSIG table are left alone.")
		self.w.fixGDEF = vanilla.CheckBox("auto", "Fix GDEF class definition of legacy marks", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.fixGDEF.setToolTip("Works around an export error in Glyphs 3.2: spacing, non-combining marks (dieresis, acute, grave, circumflex, macron, cedilla, ogonek, etc.) end up as marks in GDEF. Switches their GDEF class to 1 (base glyph) and removes them from the mark glyph sets. Applies to all exported formats.")

		self.w.checkCheckBoxes = vanilla.TextBox("auto", "Select", sizeStyle="small", selectable=True)
		self.w.checkALL = vanilla.SquareButton("auto", "ALL", sizeStyle="small", callback=self.updateUI)
		self.w.checkALL.setToolTip("Enable all fixes.")
		self.w.checkNONE = vanilla.SquareButton("auto", "NONE", sizeStyle="small", callback=self.updateUI)
		self.w.checkNONE.setToolTip("Disable all fixes.")
		self.w.checkDEFAULT = vanilla.SquareButton("auto", "DEFAULT", sizeStyle="small", callback=self.updateUI)
		self.w.checkDEFAULT.setToolTip("Reset all fixes and the name popup to their defaults: all fixes on except the upgrade to ranges, and the third name option.")

		self.w.status = vanilla.TextBox("auto", "🤖 Ready. 💬 See tooltips for help.", sizeStyle="small", selectable=True)
		self.w.status.setToolTip("Reports what the script is doing, and how it ended.")
		self.w.runButton = vanilla.Button("auto", "Fix", callback=self.fixMain)
		self.w.runButton.setToolTip("Applies the selected fixes to the most recently exported variable font file(s), and saves them.")
		self.w.setDefaultButton(self.w.runButton)

		# checkboxes hug their titles, buttons never stretch:
		for checkBoxName in self.checkBoxNames:
			nsButton = getattr(self.w, checkBoxName).getNSButton()
			nsButton.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			nsButton.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)
		# checkboxes and square buttons stretch vertically by default; hugging them lets the window take the height of its content:
		for view in self.w.getNSWindow().contentView().subviews():
			view.setContentHuggingPriority_forOrientation_(NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationVertical)
		self.w.normalNamesMode.getNSPopUpButton().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		nsButton = self.w.runButton.getNSButton()
		nsButton.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
		nsButton.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)

		self.w.addAutoPosSizeRules(
			[
				"H:|-inset-[descriptionText]-inset-|",
				"H:|-inset-[normalNames]-gap-[normalNamesMode]-inset-|",
				"H:|-inset-[makeElidable]-(>=inset)-|",
				"H:|-inset-[styleLinking]-(>=inset)-|",
				"H:|-inset-[removeDuplicates]-(>=inset)-|",
				"H:|-inset-[upgradeToRanges]-(>=inset)-|",
				"H:|-inset-[divider]-inset-|",
				"H:|-inset-[italicNames]-(>=inset)-|",
				"H:|-inset-[setOverlap]-(>=inset)-|",
				"H:|-inset-[addDSIG]-(>=inset)-|",
				"H:|-inset-[fixGDEF]-(>=inset)-|",
				"H:|-inset-[checkCheckBoxes]-gap-[checkALL(>=50)]-gap-[checkNONE(>=50)]-gap-[checkDEFAULT(>=70)]-(>=inset)-|",
				"H:|-inset-[status]-(>=gap)-[runButton(>=70)]-inset-|",
				"V:|-inset-[descriptionText]-row-[normalNames]-stackRow-[makeElidable]-stackRow-[styleLinking]-stackRow-[removeDuplicates]-stackRow-[upgradeToRanges]-section-[divider(1)]-section-[italicNames]-stackRow-[setOverlap]-stackRow-[addDSIG]-stackRow-[fixGDEF]-section-[checkALL]-section-[runButton]-inset-|",
				{"view1": self.w.checkCheckBoxes, "attribute1": "centerY", "view2": self.w.checkALL, "attribute2": "centerY"},
				{"view1": self.w.normalNamesMode, "attribute1": "centerY", "view2": self.w.normalNames, "attribute2": "centerY"},
				{"view1": self.w.checkDEFAULT, "attribute1": "centerY", "view2": self.w.checkALL, "attribute2": "centerY"},
				{"view1": self.w.checkNONE, "attribute1": "centerY", "view2": self.w.checkALL, "attribute2": "centerY"},
				{"view1": self.w.status, "attribute1": "centerY", "view2": self.w.runButton, "attribute2": "centerY"},
			],
			metrics={"inset": inset, "gap": 8, "row": 8, "stackRow": 8, "section": 12},
		)

		makeWindowResizable(self.w)  # resizable horizontally only

		self.LoadPreferences()
		self.w.open()
		self.w.makeKey()

	def updateUI(self, sender=None):
		if sender in (self.w.checkALL, self.w.checkNONE, self.w.checkDEFAULT):
			for prefName in self.checkBoxNames:
				value = self.prefDict[prefName] if sender == self.w.checkDEFAULT else int(sender == self.w.checkALL)
				Glyphs.defaults[self.domain(prefName)] = value
			if sender == self.w.checkDEFAULT:
				Glyphs.defaults[self.domain("normalNamesMode")] = self.prefDict["normalNamesMode"]
			self.LoadPreferences()
			return  # LoadPreferences() calls updateUI() again
		self.w.normalNamesMode.enable(self.w.normalNames.get())
		self.w.runButton.enable(any(self.uiElement(prefName).get() for prefName in self.checkBoxNames))

	def SavePreferences(self, sender=None):
		super().SavePreferences(sender)

	def fixMain(self, sender=None):
		thisFont = Glyphs.font  # frontmost font
		if not thisFont:
			self.setStatus("❌ No font open.")
			return
		currentExportPath = currentOTVarExportPath()
		if not currentExportPath:
			self.setStatus("❌ No export path found.")
			Message(title="No Export Path", message="Could not determine the folder of the most recent variable font export.", OKButton=None)
			return

		Glyphs.clearLog()
		print("Report for Fix OTVAR Export\n")
		print(f"📄 {fontFileName(thisFont)}")
		print(f"- path: {currentExportPath}")

		suffixes = ["ttf"]
		for suffix in ("woff", "woff2"):
			if Glyphs.defaults[f"GXExport{suffix.upper()}"]:
				suffixes.append(suffix)
		print(f"- suffixes: {', '.join(suffixes)}")

		activeFixes = [(title, function, needsSTAT, ttfOnly) for prefName, title, function, needsSTAT, ttfOnly in self.fixes if self.prefBool(prefName)]
		normalNamesMode = self.prefInt("normalNamesMode")
		print(f"- fixes: {', '.join(title for title, function, needsSTAT, ttfOnly in activeFixes)}")

		variableFontSettings = [instance for instance in thisFont.instances if instance.type == INSTANCETYPEVARIABLE]
		if not variableFontSettings:
			variableFontSettings = [None]

		changedCount = 0
		fileCount = 0
		self.setStatus("🛠️")
		try:
			for variableFontExport in variableFontSettings:
				exportFolder = exportFolderOfInstance(thisFont, variableFontExport) if variableFontExport else None
				folderPath = path.join(currentExportPath, exportFolder) if exportFolder else currentExportPath
				for suffix in suffixes:
					fileName = otVarFileName(thisFont, thisInstance=variableFontExport, suffix=suffix)
					fontPath = path.join(folderPath, fileName)
					print(f"\n📄 {fontPath}")
					self.setStatus(f"🔠 {fileName}")
					if not path.isfile(fontPath):
						print("\t❌ No font file found. Skipping.")
						continue
					fileCount += 1
					font = ttLib.TTFont(fontPath)
					changesMade = False
					for title, function, needsSTAT, ttfOnly in activeFixes:
						if needsSTAT and "STAT" not in font:
							print(f"\t⚠️ No STAT table. Skipping: {title}")
							continue
						if ttfOnly and not isTrueTypeFile(fontPath):
							print(f"\t⚠️ Not a .ttf file. Skipping: {title}")
							continue
						print(f"\t👾 {title}:")
						if function(font, normalNamesMode):
							changesMade = True
					if changesMade:
						font.save(fontPath, reorderTables=False)
						changedCount += 1
						print("\t💾 Saved.")
					else:
						print("\t🤷🏻‍♀️ No changes made. File left unchanged.")
		except Exception:
			self.setStatus("❌ Error. Details in Macro Window.")
			raise

		if fileCount:
			self.setStatus(f"✅ Changed {changedCount} of {fileCount} files.")
		else:
			self.setStatus("⚠️ No font files found.")
		print(f"\n✅ Done. Changed {changedCount} of {fileCount} files.")
		Glyphs.showNotification("Fix OTVAR Export", f"Changed {changedCount} of {fileCount} files. Details in Macro Window.")


if Glyphs.versionNumber < 3.2:
	Message(
		title="Version Error",
		message="This script requires app version 3.2 or later. In Glyphs > Settings > Updates, activate Cutting Edge Versions, and check for updates.",
		OKButton=None,
	)
else:
	FixOTVARExport()
