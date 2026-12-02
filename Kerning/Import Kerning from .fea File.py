# MenuTitle: Import Kerning from .fea File
__doc__ = """
Choose an .fea file containing a kern feature in AFDKO code, and this script will attempt to import the kerning values into the frontmost font master (see Window > Kerning).
"""

"""
originally: importFea.py
Created by Georg Seifert on 2010-04-03.
Copyright (c) 2010 schriftgestaltung.de. All rights reserved.
"""

import os

import vanilla

from mekkablue import mekkaObject

from GlyphsApp import Glyphs, Message, GetOpenFile
if Glyphs.versionNumber < 4.0:
	# Glyphs 3 only had the old name, dropped in Glyphs 4:
	from GlyphsApp import RTL as GSRTL
else:
	from GlyphsApp import GSRTL

from AppKit import NSColor, NSLayoutConstraintOrientationVertical, NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationHorizontal, NSLayoutPriorityDefaultHigh, NSLayoutPriorityDefaultLow, NSLayoutPriorityRequired

leftSideMarkers = ("MMK_L_", "_1ST", "_first")
rightSideMarkers = ("MMK_R_", "_2ND", "_second")


def importFeaFileToMaster(font, master, filePath, isRTL=False, statusCallback=None):
	"""
	Imports groups and kerning pairs from the .fea file into the master.
	Calls statusCallback(text) for every group and pair it works on, and
	returns (number of groups, number of pairs), or None if there is no such file.
	"""
	if not os.path.isfile(filePath):
		Message(
			title="No .fea File",
			message=f"Could not import .fea file because there appears to be no such file at {filePath}.",
			OKButton=None,
			)
		return

	groupCount = 0
	pairCount = 0
	kerningLines = []
	with open(filePath, encoding="utf-8") as feaFile:
		feaLines = feaFile.readlines()
	groupNameDict = {}
	for currentLine in feaLines:
		if currentLine.startswith("@"):
			while "  " in currentLine:
				currentLine = currentLine.replace("  ", " ")
			groupName = currentLine[currentLine.find("@"):currentLine.find("=")].strip()
			glyphNames = currentLine[currentLine.find("[") + 1:currentLine.find("]")].strip().split(" ")
			left = True
			right = True
			if any(subString in groupName for subString in leftSideMarkers):
				right = False
			elif any(subString in groupName for subString in rightSideMarkers):
				left = False
			oldGroupName = groupName
			for nameParticle in leftSideMarkers + rightSideMarkers + ("@", "."):
				groupName = groupName.replace(nameParticle, "")
			# groupName = Glyphs.niceGlyphName(groupName)
			for glyphName in glyphNames:
				glyphName = Glyphs.niceGlyphName(glyphName)
				glyph = font.glyphs[glyphName]
				if glyph:
					if isRTL:
						# mirrored: the visually leading side swaps for RTL text
						if right:
							glyph.rightKerningGroup = groupName
						if left:
							glyph.leftKerningGroup = groupName
					else:
						if left:
							glyph.rightKerningGroup = groupName
						if right:
							glyph.leftKerningGroup = groupName
			if isRTL:
				newGroupName = f"@MMK_{'L' if right else 'R'}_{groupName}"
			else:
				newGroupName = f"@MMK_{'L' if left else 'R'}_{groupName}"
			groupNameDict[oldGroupName] = newGroupName
			groupCount += 1
			if statusCallback:
				statusCallback(oldGroupName)
		elif currentLine.strip().find("pos") == 0:
			kerningLines.append(currentLine.strip())

	if len(kerningLines) > 0:
		for i in range(len(kerningLines) - 1, -1, -1):
			line = kerningLines[i]
			keys = line.split(" ")
			leftKey = keys[1]
			rightKey = keys[2]
			kernValue = keys[3]
			if statusCallback:
				statusCallback(f"{leftKey} {rightKey}")

			if leftKey[0] == "@":
				if leftKey in groupNameDict.keys():
					leftKey = groupNameDict[leftKey]
			else:
				leftKey = leftKey.strip("[]")
				leftGlyph = font.glyphs[leftKey]
				if not leftGlyph:
					continue
				leftKey = leftGlyph.id

			if rightKey[0] == "@":
				if rightKey in groupNameDict.keys():
					rightKey = groupNameDict[rightKey]
			else:
				rightKey = rightKey.strip("[]")
				rightGlyph = font.glyphs[rightKey]
				if not rightGlyph:
					continue
				rightKey = rightGlyph.id

			kernValue = float(kernValue.replace(";", ""))
			if isRTL:
				font.setKerningForPair(
					master.id, # fontMasterId (str) – The id of the FontMaster
					leftKey, # leftKey (str) – either a glyph name or a class name
					rightKey, # rightKey (str) – either a glyph name or a class name
					kernValue, # value (float) – kerning value
					direction=GSRTL,
					)
			else:
				font.setKerningForPair(
					master.id, # fontMasterId (str) – The id of the FontMaster
					leftKey, # leftKey (str) – either a glyph name or a class name
					rightKey, # rightKey (str) – either a glyph name or a class name
					kernValue, # value (float) – kerning value
					)
			pairCount += 1

	return groupCount, pairCount


class ImportKerningFromFeaFile(mekkaObject):
	prefDict = {
		"RTL": False,
	}

	def __init__(self):
		windowWidth = 380
		windowHeight = 1 # Auto Layout grows the window to the height the content needs
		self.w = vanilla.FloatingWindow(
			(windowWidth, windowHeight),
			"Import Kerning from .fea File",
			autosaveName=self.domain("mainwindow"),
			)

		inset = 15

		self.w.chooseButton = vanilla.Button("auto", "Choose .fea…", callback=self.chooseFile)
		self.w.chooseButton.setToolTip("Chooses the .fea file that contains the kern feature.")
		self.w.filePathText = vanilla.TextBox("auto", "No file chosen", sizeStyle="small", selectable=True)

		self.w.RTL = vanilla.CheckBox("auto", "Kerning is for a Right-to-Left script", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.RTL.setToolTip("Enable if the .fea file contains kerning for a Right-to-Left script, so kerning classes and pairs are imported with the correct direction.")

		self.w.status = vanilla.TextBox("auto", "🤖 Ready. 💬 See tooltips for help.", sizeStyle="small")
		self.w.status.getNSTextField().setTextColor_(NSColor.tertiaryLabelColor())
		self.w.status.setToolTip("Shows what the script is doing, and how the import ended.")

		self.w.importButton = vanilla.Button("auto", "Import", callback=self.importFeaFileToCurrentMaster)
		self.w.importButton.setToolTip("Imports the kerning from the chosen .fea file into the current master of the frontmost font.")
		self.w.closeButton = vanilla.Button("auto", "Close", callback=self.closeWindow)
		self.w.closeButton.setToolTip("Closes this window.")
		self.w.setDefaultButton(self.w.importButton)

		for view in self.w.getNSWindow().contentView().subviews():
			view.setContentHuggingPriority_forOrientation_(NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationVertical)

		# the status line takes the leftover width and truncates instead of widening the window:
		self.w.status.getNSTextField().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		self.w.status.getNSTextField().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)

		# buttons in a row with other elements stay as wide as their titles need:
		for nsButton in (self.w.chooseButton.getNSButton(),):
			nsButton.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			nsButton.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)

		self.w.addAutoPosSizeRules(
			[
				"H:|-inset-[chooseButton]-gap-[filePathText]-inset-|",
				"H:|-inset-[RTL]-(>=inset)-|",
				"H:|-inset-[status]-inset-|",
				"H:|-(>=inset)-[closeButton(>=70)]-gap-[importButton(>=70)]-inset-|",
				"V:|-inset-[chooseButton]-row-[RTL]-inset-[status]-row-[importButton]-inset-|",
				"V:[closeButton]-inset-|",
				{"view1": self.w.chooseButton, "attribute1": "centerY", "view2": self.w.filePathText, "attribute2": "centerY"},
			],
			metrics={"inset": inset, "gap": 8, "row": 8},
			)

		self.selectedPath = None
		self.lastItem = ""

		self.LoadPreferences()
		self.w.open()
		self.w.makeKey()

	def chooseFile(self, sender):
		font = Glyphs.font
		if not font:
			Message(
				title="No Font Open",
				message="This script requires one font for importing kerning.",
				OKButton=None,
				)
			return
		feaFile = GetOpenFile(
			message="Choose .fea file containing kerning.",
			allowsMultipleSelection=False,
			filetypes=["fea"],
			path=os.path.dirname(font.filepath) if font.filepath else None,
			)
		if feaFile:
			self.selectedPath = feaFile
			self.w.filePathText.set(self.selectedPath)
		else:
			self.selectedPath = None
			self.w.filePathText.set("No file chosen")

	def reportItem(self, itemName):
		"""Remembers the group or pair the import is working on, and shows it in the status line."""
		self.lastItem = itemName
		self.setStatus(f"🔠 {itemName}")

	def importFeaFileToCurrentMaster(self, sender):
		font = Glyphs.font
		if not font:
			self.setStatus("⚠️ No font open.")
			Message(
				title="No Font Open",
				message="This script requires one font for importing kerning.",
				OKButton=None,
				)
			return

		master = font.selectedFontMaster
		if not master:
			self.setStatus("⚠️ No font master selected.")
			Message(
				title="No Font Master Selected",
				message=f"Could not import .fea file because there is no font master selected in font ‘{font.familyName}’.",
				OKButton=None,
				)
			return

		if not self.selectedPath:
			self.setStatus("⚠️ No .fea file chosen.")
			Message(
				title="No .fea File",
				message="Please choose a .fea file first.",
				OKButton=None,
				)
			return

		isRTL = bool(self.w.RTL.get())
		self.lastItem = ""
		self.setStatus("🛠️ Reading .fea file…")
		try:
			result = importFeaFileToMaster(font, master, self.selectedPath, isRTL=isRTL, statusCallback=self.reportItem)
			if result is None:
				self.setStatus("⚠️ Could not find the .fea file.")
				return
			groupCount, pairCount = result
			if font.currentTab:  # update the Edit view, which draws the changed content live
				font.currentTab.redraw()
				font.currentTab.reflow()
			self.setStatus(f"✅ Imported {pairCount} pairs and {groupCount} groups.")
		except Exception:
			self.setStatus(f"❌ Error at 🔠 {self.lastItem}" if self.lastItem else "❌ Error.")
			Glyphs.showMacroWindow()
			import traceback
			print(traceback.format_exc())
			raise

		Glyphs.showNotification("Import Kerning from .fea File", "Done! Details in Macro Window.")

	def closeWindow(self, sender):
		self.w.close()


ImportKerningFromFeaFile()
