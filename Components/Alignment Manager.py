# MenuTitle: Alignment Manager
__doc__ = """
Manage Automatic Alignment for the selected glyphs, for all glyphs in the frontmost font, or for all glyphs in all open fonts.
"""

import vanilla
from GlyphsApp import Glyphs
from mekkablue import mekkaObject, makeWindowResizable, scopeChoices, scopeFlags, fontsInScope, glyphsInScope, fontFileName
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


class AutoAlignmentManager(mekkaObject):
	prefDict = {
		# "prefName": defaultValue,
		"scope": 1,
		"differentiation": 0,
	}

	def __init__(self):
		# Window 'self.w':
		windowWidth = 420
		windowHeight = 1  # Auto Layout grows the window to the required size
		self.w = vanilla.FloatingWindow(
			(windowWidth, windowHeight),  # default window size
			"Alignment Manager",  # window title
			autosaveName=self.domain("mainwindow")  # stores last window position and width
		)

		# UI elements:
		inset = 15

		self.w.descriptionText = vanilla.TextBox("auto", "Manage component alignment in the glyphs of the scope:", sizeStyle="small", selectable=True)

		tooltipText = "Which glyphs and layers to enable/disable component alignment for: the current master or all masters, special layers included (brace and bracket layers, but not backup layers with a timestamp), of the selected glyphs, of all glyphs in the frontmost font, or of all glyphs in all open fonts."
		self.w.scopeText = vanilla.TextBox("auto", "Scope", sizeStyle="small", selectable=True)
		self.w.scope = vanilla.PopUpButton("auto", scopeChoices(withMasters=True, warn=(2, 3, 4)), sizeStyle="small", callback=self.SavePreferences)
		self.w.scopeText.setToolTip(tooltipText)
		self.w.scope.setToolTip(tooltipText)

		self.w.differentiationText = vanilla.TextBox("auto", "Differentiate", sizeStyle="small", selectable=True)
		self.w.differentiation = vanilla.PopUpButton("auto", ("Treat all components equally", "Ignore first component", "Only apply to first component"), sizeStyle="small", callback=self.SavePreferences)
		tooltipText = "You can choose to exclude the first component (usually the base letter) from toggling auto-alignment. This can be useful if you want to keep the diacritic marks aligned to the base, but still move the base. Or if you want to keep the base letter aligned, and place the marks freely."
		self.w.differentiationText.setToolTip(tooltipText)
		self.w.differentiation.setToolTip(tooltipText)

		self.w.alignVertical = vanilla.SquareButton("auto", "↕", sizeStyle="small", callback=self.AutoAlignmentManagerMain)
		self.w.alignVertical.setToolTip("Vertical align: aligns the component, but makes it shiftable in the italic angle.")
		self.w.alignFull = vanilla.SquareButton("auto", "☯", sizeStyle="small", callback=self.AutoAlignmentManagerMain)
		self.w.alignFull.setToolTip("Full align: aligns the component according to base glyph position and/or anchors.")
		self.w.alignmentTypeText = vanilla.TextBox("auto", "Quick change for selected components: alignment type", sizeStyle="small", selectable=True)

		# Run Button:
		self.w.enableButton = vanilla.Button("auto", "✅ Enable", callback=self.AutoAlignmentManagerMain)
		self.w.enableButton.setToolTip("Enables automatic alignment with the current span and settings.")
		self.w.disableButton = vanilla.Button("auto", "🚫 Disable", callback=self.AutoAlignmentManagerMain)
		self.w.disableButton.setToolTip("Disables automatic alignment with the current span and settings.")
		self.w.rotateButton = vanilla.Button("auto", "🔄 Rotate", callback=self.rotateComponents)
		self.w.rotateButton.setToolTip("Moves the last component into first place in the selected glyphs of the frontmost font. Useful if you quickly want to fix component order without leaving the script UI. Only available for the scopes with selected glyphs.")

		# Status line:
		self.w.status = vanilla.TextBox("auto", "🤖 Ready. 💬 See tooltips for help.", sizeStyle="small")
		self.w.status.getNSTextField().setTextColor_(NSColor.tertiaryLabelColor())
		self.w.status.setToolTip("Shows the progress and the result of the run.")
		# the status line takes the full width of its own row above the buttons:
		self.w.status.getNSTextField().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		self.w.status.getNSTextField().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)

		# labels are right-aligned, hug their text and share one width, so both popups start at the same x and take the leftover width:
		for label in (self.w.scopeText, self.w.differentiationText):
			nsLabel = label.getNSTextField()
			nsLabel.setAlignment_(NSTextAlignmentRight)
			nsLabel.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			nsLabel.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)

		# checkboxes and square buttons do not resist vertical stretching by default; with
		# every control hugging vertically and no flexible gap in the chain, the window ends
		# up exactly as tall as Auto Layout needs. NSLayoutPriorityWindowSizeStayPut (500) is
		# the level at which a constraint starts outranking "keep the window size".
		for view in self.w.getNSWindow().contentView().subviews():
			view.setContentHuggingPriority_forOrientation_(NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationVertical)

		self.w.addAutoPosSizeRules(
			[
				"H:|-inset-[descriptionText]-inset-|",
				"H:|-inset-[scopeText]-gap-[scope]-inset-|",
				"H:|-inset-[differentiationText]-gap-[differentiation]-inset-|",
				"H:|-inset-[alignVertical(20)]-gap-[alignFull(20)]-gap-[alignmentTypeText]-inset-|",
				"H:|-inset-[rotateButton(>=70)]-(>=gap)-[disableButton(>=70)]-gap-[enableButton(>=70)]-inset-|",
				"H:|-inset-[status]-inset-|",
				"V:|-gap-[descriptionText]-line-[scope]-line-[differentiation]-line-[alignVertical(18)]-inset-[status]-gap-[enableButton]-inset-|",
				"V:[alignFull(18)]",
				"V:[rotateButton]-inset-|",
				"V:[disableButton]-inset-|",
				# labels ride along with the control they belong to:
				{"view1": self.w.scopeText, "attribute1": "centerY", "view2": self.w.scope, "attribute2": "centerY"},
				{"view1": self.w.differentiationText, "attribute1": "width", "view2": self.w.scopeText, "attribute2": "width"},
				{"view1": self.w.differentiationText, "attribute1": "centerY", "view2": self.w.differentiation, "attribute2": "centerY"},
				{"view1": self.w.alignFull, "attribute1": "centerY", "view2": self.w.alignVertical, "attribute2": "centerY"},
				{"view1": self.w.alignmentTypeText, "attribute1": "centerY", "view2": self.w.alignVertical, "attribute2": "centerY"},
			],
			metrics={"inset": inset, "gap": 8, "line": 8},
		)

		makeWindowResizable(self.w)  # resizable horizontally only

		# Load Settings:
		self.LoadPreferences()

		# Open window and focus on it:
		self.w.open()
		self.w.makeKey()
		self.updateUI()

	def updateUI(self, sender=None):
		# rotating works on the selected glyphs of the frontmost font only:
		self.w.rotateButton.enable(self.prefInt("scope") in (0, 1))

	def rotateComponents(self, sender=None):
		thisFont = Glyphs.font  # frontmost font
		selectedGlyphs = [layer.parent for layer in thisFont.selectedLayers]

		self.setStatus(f"🛠️ Processing {len(selectedGlyphs)} glyph{'' if len(selectedGlyphs) == 1 else 's'}…")
		rotatedCount = 0
		for thisGlyph in selectedGlyphs:
			self.setStatus(f"🔠 {thisGlyph.name}")
			print(f"Rotating: {thisGlyph.name}")
			for thisLayer in thisGlyph.layers:
				if thisLayer.isMasterLayer or thisLayer.isSpecialLayer:
					if len(thisLayer.components) > 1:
						thisLayer.selection = None

						if Glyphs.versionNumber >= 3:
							lastComponent = thisLayer.components.objectAtIndex_(thisLayer.components.count() - 1)
							lastComponent.makeFirst()
						else:
							lastComponent = thisLayer.components[-1]
							thisLayer.makeFirstComponent_(lastComponent)
						rotatedCount += 1
					else:
						print("⚠️ Not enough components for rotating.")

		if rotatedCount:
			self.setStatus(f"✅ Rotated components on {rotatedCount} layer{'' if rotatedCount == 1 else 's'}.")
		else:
			self.setStatus("⚠️ Nothing to rotate.")

	def enableOrDisableLayer(self, thisLayer, differentiation=0, sender=None):
		if thisLayer.components:
			treatAll = differentiation == 0
			ignoreFirst = differentiation == 1
			onlyFirst = differentiation == 2
			for i, thisComponent in enumerate(thisLayer.components):
				if treatAll or (i == 0 and onlyFirst) or (i > 0 and ignoreFirst):
					if sender is self.w.enableButton:
						thisComponent.setDisableAlignment_(False)
						print(f"\tEnabling alignment on: {thisLayer.name}")
					elif sender is self.w.disableButton:
						thisComponent.setDisableAlignment_(True)
						print(f"\tDisabling alignment on: {thisLayer.name}")
					else:
						return False
		return True

	def AutoAlignmentManagerMain(self, sender):
		currentGlyphName = None
		try:
			# update settings to the latest user input:
			self.SavePreferences()

			allFonts, allGlyphs, allMasters = scopeFlags(self.prefInt("scope"), withMasters=True)
			isQuickChange = sender == self.w.alignVertical or sender == self.w.alignFull
			Glyphs.clearLog()
			print("Auto Alignment Manager Report\n")

			componentDifferentiation = self.prefInt("differentiation")
			self.setStatus("🛠️ Processing…")
			changedCount = 0

			if isQuickChange:
				# works on the selected components of the frontmost font only, the scope decides about the masters:
				thisFont = Glyphs.font
				if not thisFont or not thisFont.selectedLayers:
					self.setStatus("⚠️ No glyph selected.")
					return
				print(f"📄 {fontFileName(thisFont)}")
				alignmentType = 1
				if sender == self.w.alignVertical:
					alignmentType = 3
				selectedLayer = thisFont.selectedLayers[0]
				selectionDoesNotCount = not selectedLayer.selection
				if allMasters:
					compIndexes = []
					for i, c in enumerate(selectedLayer.components):
						if c.selected or selectionDoesNotCount:
							compIndexes.append(i)
					if compIndexes:
						thisGlyph = selectedLayer.parent
						for layer in thisGlyph.layers:
							if layer.isMasterLayer and layer.compareString() == selectedLayer.compareString():
								for index in compIndexes:
									layer.components[index].alignment = alignmentType
									changedCount += 1
				else:
					for c in selectedLayer.components:
						if c.selected:
							c.alignment = alignmentType
							changedCount += 1
			else:
				for thisFont in fontsInScope(allFonts):
					print(f"📄 {fontFileName(thisFont)}")
					if allMasters:
						for thisGlyph in glyphsInScope(thisFont, allGlyphs):
							currentGlyphName = thisGlyph.name
							self.setStatus(f"🔠 {thisGlyph.name}")
							print(f"\tProcessing: {thisGlyph.name}")
							for thisLayer in thisGlyph.layers:
								if thisLayer.isMasterLayer or thisLayer.isSpecialLayer:
									if not self.enableOrDisableLayer(thisLayer, differentiation=componentDifferentiation, sender=sender):
										print("⚠️ Error setting alignment.")
									else:
										changedCount += 1
					else:
						if allGlyphs:
							currentMasterID = thisFont.selectedFontMaster.id
							layersToBeProcessed = [g.layers[currentMasterID] for g in thisFont.glyphs]
						else:
							# just the visible layer selection (maybe non-master, non-special layer too):
							layersToBeProcessed = thisFont.selectedLayers

						for thisLayer in layersToBeProcessed:
							currentGlyphName = thisLayer.parent.name
							self.setStatus(f"🔠 {thisLayer.parent.name}")
							print(f"\tProcessing: {thisLayer.parent.name}")
							if not self.enableOrDisableLayer(thisLayer, differentiation=componentDifferentiation, sender=sender):
								print("⚠️ Error setting alignment.")
							else:
								changedCount += 1

			if changedCount:
				self.setStatus(f"✅ Changed {changedCount} item{'' if changedCount == 1 else 's'}.")
			else:
				self.setStatus("⚠️ Nothing changed.")

		except Exception as e:
			self.setStatus(f"❌ Error at {currentGlyphName}. Details in Macro Window." if currentGlyphName else "❌ Error. Details in Macro Window.")
			# brings macro window to front and reports error:
			Glyphs.showMacroWindow()
			print(f"Auto Alignment Manager Error: {e}")
			import traceback
			print(traceback.format_exc())


AutoAlignmentManager()
