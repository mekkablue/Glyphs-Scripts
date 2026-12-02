# MenuTitle: Steal Anchors
__doc__ = """
Batch-copy the anchors from one font master to another.
"""

import vanilla
from AppKit import (
	NSColor,
	NSLayoutConstraintOrientationHorizontal,
	NSLayoutConstraintOrientationVertical,
	NSLayoutPriorityDefaultHigh,
	NSLayoutPriorityDefaultLow,
	NSLayoutPriorityRequired,
	NSLayoutPriorityWindowSizeStayPut,
	NSTextAlignmentRight,
)
from Foundation import NSPoint
from GlyphsApp import Glyphs, Message
from mekkablue import mekkaObject, newAnchorWithName, UpdateButton, makeWindowResizable
from mekkablue.geometry import italicize


class StealAnchors(mekkaObject):
	prefDict = {
		"originFont": 0,
		"originMaster": 0,
		"targetFont": 0,
		"targetMaster": 0,
		"scope": 2,
		"respectItalicAngle": 1,
		"respectWidths": 1,
		"overwriteExistingAnchors": 0,
		"includeNonExportingGlyphs": 1,
		"excludeSpecialAnchors": 1,
	}

	def __init__(self):
		self.orderedFonts = list(Glyphs.fonts)

		# Window 'self.w':
		windowWidth = 540
		windowHeight = 1  # Auto Layout grows the window to the height the content needs
		self.w = vanilla.FloatingWindow(
			(windowWidth, windowHeight),
			"Steal Anchors",
			autosaveName=self.domain("mainwindow"),  # stores last window position and width
		)

		# UI elements:
		inset = 15
		self.w.textFont = vanilla.TextBox("auto", "Font:", sizeStyle="small", selectable=True)
		self.w.textMaster = vanilla.TextBox("auto", "Master:", sizeStyle="small", selectable=True)
		self.w.updateButton = UpdateButton("auto", callback=self.updateUI)
		self.w.updateButton.setToolTip("Will update the popup menus below. Use this if you opened a new font after opening this dialog.")

		self.w.originText = vanilla.TextBox("auto", "Copy anchors from:", sizeStyle="small", selectable=True)
		self.w.originFont = vanilla.PopUpButton("auto", self.availableFonts(), sizeStyle="small", callback=self.SavePreferences)
		self.w.originMaster = vanilla.PopUpButton("auto", self.availableOriginMasters(), sizeStyle="small", callback=self.SavePreferences)
		tooltip = "The font/master combination that serves as source for anchors to be copied. Depending on the scope below, only the chosen master or all masters are used."
		self.w.originText.setToolTip(tooltip)
		self.w.originFont.setToolTip(tooltip)
		self.w.originMaster.setToolTip(tooltip)

		self.w.targetText = vanilla.TextBox("auto", "Paste them into:", sizeStyle="small", selectable=True)
		self.w.targetFont = vanilla.PopUpButton("auto", self.availableFonts(), sizeStyle="small", callback=self.SavePreferences)
		self.w.targetMaster = vanilla.PopUpButton("auto", self.availableTargetMasters(), sizeStyle="small", callback=self.SavePreferences)
		tooltip = "The font/master combination that serves as target for anchors to be pasted."
		self.w.targetText.setToolTip(tooltip)
		self.w.targetFont.setToolTip(tooltip)
		self.w.targetMaster.setToolTip(tooltip)

		tooltip = "Which glyphs and masters to copy into. 'Chosen masters' means the origin and target masters chosen above; 'all masters' copies from every master of the source font into the corresponding master of the target font (and ignores the master popups). 'Selected glyphs' refers to the glyphs selected in the target font."
		self.w.textScope = vanilla.TextBox("auto", "Scope", sizeStyle="small", selectable=True)
		self.w.scope = vanilla.PopUpButton("auto", self.scopeChoices, callback=self.SavePreferences, sizeStyle="small")
		self.w.textScope.setToolTip(tooltip)
		self.w.scope.setToolTip(tooltip)

		self.w.includeNonExportingGlyphs = vanilla.CheckBox("auto", "Include non-exporting glyphs", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.includeNonExportingGlyphs.setToolTip("If enabled, will also copy anchors into glyphs that are set to not export. If disabled, will skip them, which is useful for not messing up helper glyphs. Does not apply to selected glyphs.")

		self.w.excludeSpecialAnchors = vanilla.CheckBox("auto", "Exclude special anchors", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.excludeSpecialAnchors.setToolTip("If enabled, will ignore the special glyphs carrying the anchors _cap, _corner, _segment, _brush and _head (glyph names starting with these), no matter what the other settings say. Strongly recommended.")

		self.w.overwriteExistingAnchors = vanilla.CheckBox("auto", "Delete existing anchors in target before copying", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.overwriteExistingAnchors.setToolTip("If enabled, will reset the anchors in the target font to whatever is in the source font. If disabled, will skip anchors that are already in the target font, and only add the ones that are missing.")

		self.w.respectItalicAngle = vanilla.CheckBox("auto", "Adjust for italic angles", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.respectItalicAngle.setToolTip("If enabled, will slant the anchor positions according to the italic angles in both fonts. Useful for transferring from Roman to Italic.")
		self.w.respectWidths = vanilla.CheckBox("auto", "Adjust for widths", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.respectWidths.setToolTip("If enabled, will scale the x coordinates of the anchors so they fit into the width of the target glyph.")

		self.w.status = vanilla.TextBox("auto", "🤖 Ready. 💬 See tooltips for help.", sizeStyle="small")
		self.w.status.setToolTip("Shows the progress and the result of the run.")
		self.w.status.getNSTextField().setTextColor_(NSColor.tertiaryLabelColor())

		# Run Button:
		self.w.runButton = vanilla.Button("auto", "Steal", callback=self.StealAnchorsMain)
		self.w.runButton.setToolTip("Copy the anchors from the origin to the target.")
		self.w.setDefaultButton(self.w.runButton)

		# right-align the row labels and let them hug their text:
		for labelName in ("originText", "targetText", "textScope"):
			nsLabel = getattr(self.w, labelName).getNSTextField()
			nsLabel.setAlignment_(NSTextAlignmentRight)
			nsLabel.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			nsLabel.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)

		# the font popups keep the width of their longest family name:
		for popupName in ("originFont", "targetFont"):
			nsPopup = getattr(self.w, popupName).getNSPopUpButton()
			nsPopup.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			nsPopup.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)

		# the master popups list long IDs: they take the leftover width and truncate instead of widening the window
		for popupName in ("originMaster", "targetMaster"):
			nsPopup = getattr(self.w, popupName).getNSPopUpButton()
			nsPopup.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
			nsPopup.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)

		# the status line takes the leftover width, the button stays as wide as its title needs:
		nsStatus = self.w.status.getNSTextField()
		nsStatus.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		nsStatus.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		nsRunButton = self.w.runButton.getNSButton()
		nsRunButton.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
		nsRunButton.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)

		for view in self.w.getNSWindow().contentView().subviews():
			view.setContentHuggingPriority_forOrientation_(NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationVertical)

		self.w.addAutoPosSizeRules(
			[
				"H:|-inset-[originText]-gap-[originFont]-gap-[originMaster]-inset-|",
				"H:|-inset-[targetText]-gap-[targetFont]-gap-[targetMaster]-inset-|",
				"H:[updateButton(>=20)]-inset-|",
				"H:|-inset-[textScope]-gap-[scope]-inset-|",
				"H:[includeNonExportingGlyphs]-(>=inset)-|",
				"H:[excludeSpecialAnchors]-(>=inset)-|",
				"H:|-inset-[overwriteExistingAnchors]-(>=inset)-|",
				"H:|-inset-[respectItalicAngle]-gap-[respectWidths]-(>=inset)-|",
				"H:|-inset-[status]-gap-[runButton(>=70)]-inset-|",
				"V:|-gap-[updateButton]-row-[originFont]-row-[targetFont]-row-[scope]-checkRow-[includeNonExportingGlyphs]-checkRow-[excludeSpecialAnchors]-inset-[overwriteExistingAnchors]-checkRow-[respectItalicAngle]-inset-[runButton]-inset-|",
				# column headers sit above their popups:
				{"view1": self.w.textFont, "attribute1": "left", "view2": self.w.originFont, "attribute2": "left"},
				{"view1": self.w.textMaster, "attribute1": "left", "view2": self.w.originMaster, "attribute2": "left"},
				{"view1": self.w.textFont, "attribute1": "centerY", "view2": self.w.updateButton, "attribute2": "centerY"},
				{"view1": self.w.textMaster, "attribute1": "centerY", "view2": self.w.updateButton, "attribute2": "centerY"},
				# labels share the baseline of their popups:
				{"view1": self.w.originText, "attribute1": "centerY", "view2": self.w.originFont, "attribute2": "centerY"},
				{"view1": self.w.originMaster, "attribute1": "centerY", "view2": self.w.originFont, "attribute2": "centerY"},
				{"view1": self.w.targetText, "attribute1": "centerY", "view2": self.w.targetFont, "attribute2": "centerY"},
				{"view1": self.w.targetMaster, "attribute1": "centerY", "view2": self.w.targetFont, "attribute2": "centerY"},
				{"view1": self.w.respectWidths, "attribute1": "centerY", "view2": self.w.respectItalicAngle, "attribute2": "centerY"},
				{"view1": self.w.textScope, "attribute1": "centerY", "view2": self.w.scope, "attribute2": "centerY"},
				{"view1": self.w.status, "attribute1": "centerY", "view2": self.w.runButton, "attribute2": "centerY"},
				# options under the scope popup are indented to its leading edge:
				{"view1": self.w.includeNonExportingGlyphs, "attribute1": "leading", "view2": self.w.scope, "attribute2": "leading"},
				{"view1": self.w.excludeSpecialAnchors, "attribute1": "leading", "view2": self.w.scope, "attribute2": "leading"},
				# columns of the two popup rows line up:
				{"view1": self.w.targetText, "attribute1": "width", "view2": self.w.originText, "attribute2": "width"},
				{"view1": self.w.textScope, "attribute1": "width", "view2": self.w.originText, "attribute2": "width"},
				{"view1": self.w.targetFont, "attribute1": "width", "view2": self.w.originFont, "attribute2": "width"},
				{"view1": self.w.targetMaster, "attribute1": "width", "view2": self.w.originMaster, "attribute2": "width"},
			],
			metrics={"inset": inset, "gap": 8, "row": 6, "checkRow": 5},
		)

		makeWindowResizable(self.w)  # resizable horizontally only

		# Load Settings:
		self.LoadPreferences()

		# Open window and focus on it:
		self.w.open()
		self.w.makeKey()

	scopeChoices = (
		"Chosen masters of selected glyphs in target font",
		"All masters of selected glyphs in target font",
		"Chosen masters of all glyphs in target font",
		"All masters of all glyphs in target font",
	)

	def availableFonts(self, sender=None):
		return [f"{i}: {f.familyName}" for i, f in enumerate(Glyphs.fonts)]

	def availableMasters(self, sender=None, fontPref="originFont"):
		returnList = []
		fontIndex = self.pref(fontPref)
		if fontIndex is None:
			fontIndex = 0
		if fontIndex < len(Glyphs.fonts):
			font = Glyphs.fonts[fontIndex]
			for i, master in enumerate(font.masters):
				returnList.append(f"{i}: {master.name} (ID: {master.id})")
		return returnList

	def availableOriginMasters(self, sender=None):
		return self.availableMasters(fontPref="originFont")

	def availableTargetMasters(self, sender=None):
		return self.availableMasters(fontPref="targetFont")

	def updateFontPopups(self, sender=None):
		availableFonts = self.availableFonts()
		for popupButton in (self.w.originFont, self.w.targetFont):
			if popupButton.getItems() != availableFonts:
				self.orderedFonts = list(Glyphs.fonts)
				popupButton.setItems(availableFonts)

	def updateMasterPopups(self, sender=None):
		popups = (
			{
				"fontPref": "originFont",
				"button": self.w.originMaster,
			},
			{
				"fontPref": "targetFont",
				"button": self.w.targetMaster,
			},
		)
		for popup in popups:
			availableMasters = self.availableMasters(fontPref=popup["fontPref"])
			popupButton = popup["button"]
			if popupButton.getItems() != availableMasters:
				popupButton.setItems(availableMasters)

	def updateUI(self, sender=None):
		self.updateFontPopups()
		self.updateMasterPopups()
		scope = self.prefInt("scope")
		allMasters = scope in (1, 3)  # the master popups only matter for the chosen-masters scopes
		for popUpButton in (self.w.originMaster, self.w.targetMaster):
			popUpButton.enable(not allMasters)
		sameFonts = self.pref("originFont") == self.pref("targetFont")
		sameMasters = (self.pref("originMaster") == self.pref("targetMaster")) or allMasters
		self.w.runButton.enable(not (sameFonts and sameMasters))

	def StealAnchorsMain(self, sender=None):
		try:
			# clear macro window log:
			Glyphs.clearLog()
			excludedPrefixes = ("_cap", "_corner", "_brush", "_segment", "_head")  # matched as prefixes of glyph names

			# update settings to the latest user input:
			self.SavePreferences()

			if Glyphs.font is None:
				self.setStatus("❌ No font open.")
				Message(title="No Font Open", message="The script requires at least one font. Open a font and run the script again.", OKButton=None)
				return

			originFont = self.orderedFonts[self.pref("originFont")]
			targetFont = self.orderedFonts[self.pref("targetFont")]

			originMaster = originFont.masters[self.pref("originMaster")]
			targetMaster = targetFont.masters[self.pref("targetMaster")]

			scope = self.prefInt("scope")
			allMasters = scope in (1, 3)
			selectedGlyphsOnly = scope in (0, 1)
			overwriteExistingAnchors = self.prefBool("overwriteExistingAnchors")
			respectItalicAngle = self.prefBool("respectItalicAngle")
			respectWidths = self.prefBool("respectWidths")
			excludeSpecialAnchors = self.prefBool("excludeSpecialAnchors")
			includeNonExportingGlyphs = self.prefBool("includeNonExportingGlyphs")

			print(f"Steal Anchors\nOrigin: {originFont.familyName}, {originMaster.name}\nTarget: {targetFont.familyName}, {targetMaster.name}\n")

			if selectedGlyphsOnly:
				targetGlyphs = []
				for layer in targetFont.selectedLayers:  # several layers of one glyph may be selected
					if layer.parent not in targetGlyphs:
						targetGlyphs.append(layer.parent)
			else:
				targetGlyphs = [g for g in targetFont.glyphs if g.export or includeNonExportingGlyphs]

			self.setStatus("🛠️")
			totalAnchors = 0
			glyphCount = 0
			for targetGlyph in targetGlyphs:
				self.setStatus(f"🔠 {targetGlyph.name}")
				originGlyph = originFont.glyphs[targetGlyph.name]
				if not originGlyph:
					print(f"\t⚠️ Missing in origin font: {targetGlyph.name}. Skipping.")
					continue
				if excludeSpecialAnchors and targetGlyph.name.startswith(excludedPrefixes):
					continue

				anchorCount = 0
				for i, stepMaster in enumerate(targetFont.masters):
					originLayer = None
					if allMasters:
						originIndex = min(len(originFont.masters) - 1, i)
						originStepMaster = originFont.masters[originIndex]
						originLayer = originGlyph.layers[originStepMaster.id]
					elif stepMaster == targetMaster:
						originLayer = originGlyph.layers[originMaster.id]

					if originLayer is None:
						continue

					targetLayers = [targetGlyph.layers[stepMaster.id]]
					for specialLayer in targetGlyph.layers:
						# special layers (brace, bracket) belong to the master they are associated with:
						if specialLayer.isSpecialLayer and not specialLayer.isMasterLayer and specialLayer.associatedMasterId == stepMaster.id:
							targetLayers.append(specialLayer)

					for targetLayer in targetLayers:
						# TODO: find better origin layer if exists (for brace/bracket layers)
						if overwriteExistingAnchors:
							targetLayer.anchors = None
						for originAnchor in originLayer.anchors:
							if targetLayer.anchors[originAnchor.name]:
								continue
							targetAnchor = newAnchorWithName(originAnchor.name, originAnchor.position)
							if respectItalicAngle and targetLayer.italicAngle != originLayer.italicAngle:
								pivot = targetLayer.master.slantHeightForLayer_(targetLayer)
								if not pivot:
									pivot = targetLayer.master.xHeight * 0.5
								targetAnchor.position = italicize(
									targetAnchor.position,
									italicAngle=targetLayer.italicAngle - originLayer.italicAngle,
									pivotalY=pivot,
								)
							if respectWidths and originLayer.width and targetLayer.width != originLayer.width:  # origin width may be zero
								horizontalScaleFactor = targetLayer.width / originLayer.width
								targetAnchor.position = NSPoint(
									round(targetAnchor.position.x * horizontalScaleFactor),
									round(targetAnchor.position.y),
								)
							targetLayer.anchors.append(targetAnchor)
							anchorCount += 1

				totalAnchors += anchorCount
				glyphCount += 1
				print(f"\t🔤 {targetGlyph.name}: copied {anchorCount} anchor{'' if anchorCount == 1 else 's'}.")

			if targetFont.currentTab:  # update the Edit view, which draws the changed content live
				targetFont.currentTab.redraw()
				targetFont.currentTab.reflow()

			summary = f"Copied {totalAnchors} anchor{'' if totalAnchors == 1 else 's'} into {glyphCount} glyph{'' if glyphCount == 1 else 's'}."
			self.setStatus(f"✅ {summary}")
			print(f"\n✅ {summary}")
			Glyphs.showNotification("Steal Anchors", f"{summary} Details in Macro Window.")

		except Exception as e:
			# the status line keeps the last glyph the script worked on; brings macro window to front and reports error:
			Glyphs.showMacroWindow()
			print(f"Steal Anchors Error: {e}")
			import traceback
			print(traceback.format_exc())


StealAnchors()
