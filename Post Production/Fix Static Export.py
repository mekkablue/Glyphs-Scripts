# MenuTitle: Fix Static Export
__doc__ = """
Run this right after a static font export. Fixes the font files in your current static export folder. Choose the fixes you need: verify the style linking (name IDs 1 and 2, head, OS/2) based on name IDs 16/17, the WWS bit, an empty DSIG table (.ttf only, a hack for older versions of Windows, and for passing the MyFonts tests), an empty fvar table (.ttf only, a hack for OpenType compatibility in Windows apps), and the GDEF class definition of legacy marks. Needs the FontTools module.
"""

from os import listdir, path
import vanilla
from AppKit import NSLayoutConstraintOrientationHorizontal, NSLayoutConstraintOrientationVertical, NSLayoutPriorityDefaultHigh, NSLayoutPriorityRequired, NSLayoutPriorityWindowSizeStayPut
from fontTools import ttLib
from otvarLib import currentStaticExportPath
from exportFixes import addEmptyDSIG, addEmptyFvar, fixGDEFLegacyMarks, fixWWSBit, isTrueTypeFile, verifyStyleLinking
from mekkablue import mekkaObject, makeWindowResizable
from GlyphsApp import Glyphs, Message


class FixStaticExport(mekkaObject):
	prefDict = {
		"verifyStyleLinking": True,
		"fixWWS": True,
		"addDSIG": False,
		"addFvar": True,
		"fixGDEF": False,
	}

	checkBoxNames = ("verifyStyleLinking", "fixWWS", "addDSIG", "addFvar", "fixGDEF")
	suffixes = ("ttf", "otf", "woff", "woff2")

	# in the order they are applied: (pref name, title, function, .ttf only)
	fixes = (
		("verifyStyleLinking", "Verify style linking", verifyStyleLinking, False),
		("fixWWS", "Fix WWS bit", fixWWSBit, False),
		("addDSIG", "Add empty DSIG table", addEmptyDSIG, True),
		("addFvar", "Add empty fvar table", addEmptyFvar, True),
		("fixGDEF", "Fix GDEF class definition of legacy marks", fixGDEFLegacyMarks, False),
	)

	def __init__(self):
		windowWidth = 360
		windowHeight = 1  # Auto Layout grows the window to the height the content needs
		self.w = vanilla.FloatingWindow(
			(windowWidth, windowHeight),
			"Fix Static Export",
			autosaveName=self.domain("mainwindow"),  # stores last window position and width
		)

		inset = 15

		self.w.descriptionText = vanilla.TextBox("auto", "Fixes the font files in the static export folder:", sizeStyle="small", selectable=True)

		self.w.verifyStyleLinking = vanilla.CheckBox("auto", "Verify Style Linking (name, head, OS/2)", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.verifyStyleLinking.setToolTip("Derives bold and italic from the typographic subfamily (name ID 17, or 2 if there is no 17; the family is name ID 16). Verifies and corrects name IDs 1 and 2 (e.g., ‘Semibold Italic’ of ‘Foo’ becomes ID 1 ‘Foo Semibold’, ID 2 ‘Italic’), head.macStyle, and the bold, italic and regular bits of OS/2.fsSelection.")
		self.w.fixWWS = vanilla.CheckBox("auto", "Fix WWS Bit (OS/2.fsSelection)", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.fixWWS.setToolTip("Sets the WWS bit (OS/2.fsSelection bit 8) if the style name (name ID 17, or 2 if there is no 17) consists of weight, width and slope particles only, and no name ID 21/22 differs from 16/17. Never clears the bit; the Macro Window warns if the bit is set in a font that does not qualify.")
		self.w.addDSIG = vanilla.CheckBox("auto", "Add empty DSIG table (.ttf only)", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.addDSIG.setToolTip("Adds an empty DSIG table to .ttf files. A hack for older versions of Windows, and for passing the MyFonts tests; not needed otherwise. Only applies to desktop TTFs. Files that already have a DSIG table are left alone.")
		self.w.addFvar = vanilla.CheckBox("auto", "Add empty fvar table (.ttf only)", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.addFvar.setToolTip("A hack for static .ttf files only: adds a completely empty fvar table (no axes, no instances). It enables OpenType compatibility in Windows apps, so OpenType features work in apps like PowerPoint and Word. Files that already have an fvar table, or are variable, are left alone.")
		self.w.fixGDEF = vanilla.CheckBox("auto", "Fix GDEF class definition of legacy marks", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.fixGDEF.setToolTip("Works around an export error in Glyphs 3.2: spacing, non-combining marks (dieresis, acute, grave, circumflex, macron, cedilla, ogonek, etc.) end up as marks in GDEF. Switches their GDEF class to 1 (base glyph) and removes them from the mark glyph sets. Applies to all exported formats.")

		self.w.checkCheckBoxes = vanilla.TextBox("auto", "Select", sizeStyle="small", selectable=True)
		self.w.checkALL = vanilla.SquareButton("auto", "ALL", sizeStyle="small", callback=self.updateUI)
		self.w.checkALL.setToolTip("Enable all fixes.")
		self.w.checkNONE = vanilla.SquareButton("auto", "NONE", sizeStyle="small", callback=self.updateUI)
		self.w.checkNONE.setToolTip("Disable all fixes.")
		self.w.checkDEFAULT = vanilla.SquareButton("auto", "DEFAULT", sizeStyle="small", callback=self.updateUI)
		self.w.checkDEFAULT.setToolTip("Reset all fixes to their defaults: all on except the empty DSIG table and the GDEF fix.")

		self.w.status = vanilla.TextBox("auto", "🤖 Ready. 💬 See tooltips for help.", sizeStyle="small", selectable=True)
		self.w.status.setToolTip("Reports what the script is doing, and how it ended.")
		self.w.runButton = vanilla.Button("auto", "Fix", callback=self.fixMain)
		self.w.runButton.setToolTip("Applies the selected fixes to the .ttf, .otf, .woff and .woff2 files in the static export folder, and saves them.")
		self.w.setDefaultButton(self.w.runButton)

		# checkboxes hug their titles, buttons never stretch:
		for checkBoxName in self.checkBoxNames:
			nsButton = getattr(self.w, checkBoxName).getNSButton()
			nsButton.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			nsButton.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)
		nsButton = self.w.runButton.getNSButton()
		nsButton.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
		nsButton.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)
		# checkboxes stretch vertically by default; hugging them lets the window take the height of its content:
		for view in self.w.getNSWindow().contentView().subviews():
			view.setContentHuggingPriority_forOrientation_(NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationVertical)

		self.w.addAutoPosSizeRules(
			[
				"H:|-inset-[descriptionText]-inset-|",
				"H:|-inset-[verifyStyleLinking]-(>=inset)-|",
				"H:|-inset-[fixWWS]-(>=inset)-|",
				"H:|-inset-[addDSIG]-(>=inset)-|",
				"H:|-inset-[addFvar]-(>=inset)-|",
				"H:|-inset-[fixGDEF]-(>=inset)-|",
				"H:|-inset-[checkCheckBoxes]-gap-[checkALL(>=50)]-gap-[checkNONE(>=50)]-gap-[checkDEFAULT(>=70)]-(>=inset)-|",
				"H:|-inset-[status]-(>=gap)-[runButton(>=70)]-inset-|",
				"V:|-inset-[descriptionText]-row-[verifyStyleLinking]-stackRow-[fixWWS]-stackRow-[addDSIG]-stackRow-[addFvar]-stackRow-[fixGDEF]-section-[checkALL]-section-[runButton]-inset-|",
				{"view1": self.w.checkCheckBoxes, "attribute1": "centerY", "view2": self.w.checkALL, "attribute2": "centerY"},
				{"view1": self.w.checkNONE, "attribute1": "centerY", "view2": self.w.checkALL, "attribute2": "centerY"},
				{"view1": self.w.checkDEFAULT, "attribute1": "centerY", "view2": self.w.checkALL, "attribute2": "centerY"},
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
			self.LoadPreferences()
			return  # LoadPreferences() calls updateUI() again
		self.w.runButton.enable(any(self.uiElement(prefName).get() for prefName in self.checkBoxNames))

	def SavePreferences(self, sender=None):
		super().SavePreferences(sender)

	def fixMain(self, sender=None):
		exportPath = currentStaticExportPath()
		if not exportPath or not path.isdir(exportPath):
			self.setStatus("❌ No export folder found.")
			Message(title="No Export Path", message="Could not determine the folder of the most recent static font export.", OKButton=None)
			return

		Glyphs.clearLog()
		print("Report for Fix Static Export\n")
		print(f"- path: {exportPath}")

		activeFixes = [(title, function, ttfOnly) for prefName, title, function, ttfOnly in self.fixes if self.prefBool(prefName)]
		print(f"- fixes: {', '.join(title for title, function, ttfOnly in activeFixes)}")

		fileNames = sorted(fileName for fileName in listdir(exportPath) if fileName.lower().endswith(tuple(f".{suffix}" for suffix in self.suffixes)))

		changedCount = 0
		self.setStatus("🛠️")
		try:
			for fileName in fileNames:
				fontPath = path.join(exportPath, fileName)
				print(f"\n📄 {fontPath}")
				self.setStatus(f"🔠 {fileName}")
				font = ttLib.TTFont(fontPath)
				changesMade = False
				for title, function, ttfOnly in activeFixes:
					if ttfOnly and not isTrueTypeFile(fontPath):
						print(f"\t⚠️ Not a .ttf file. Skipping: {title}")
						continue
					print(f"\t👾 {title}:")
					if function(font):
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

		if fileNames:
			self.setStatus(f"✅ Changed {changedCount} of {len(fileNames)} files.")
		else:
			self.setStatus("⚠️ No font files found.")
		print(f"\n✅ Done. Changed {changedCount} of {len(fileNames)} files.")
		Glyphs.showNotification("Fix Static Export", f"Changed {changedCount} of {len(fileNames)} files. Details in Macro Window.")


if Glyphs.versionNumber < 3.2:
	Message(
		title="Version Error",
		message="This script requires app version 3.2 or later. In Glyphs > Settings > Updates, activate Cutting Edge Versions, and check for updates.",
		OKButton=None,
	)
else:
	FixStaticExport()
