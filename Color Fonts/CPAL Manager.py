# MenuTitle: CPAL Manager
__doc__ = """
Manage color palette (CPAL) indices in color layers: for specified color indexes, delete, disable, reassign or duplicate color layers.
"""

import vanilla
from mekkablue import mekkaObject, SteppingEditText, integerFormatter, makeWindowResizable, scopeChoices, scopeFlags, fontsInScope, glyphsInScope, fontFileName
from GlyphsApp import Glyphs, Message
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


class CPALManager(mekkaObject):
	prefDict = {
		"removeIndex": 0,
		"disableIndex": 0,
		"duplicateFromIndex": 0,
		"duplicateToIndex": 1,
		"changeFromIndex": 0,
		"changeToIndex": 1,
		"scope": 0,
	}

	def __init__(self):
		# Window 'self.w':
		windowWidth = 340
		windowHeight = 1  # Auto Layout grows the window to the height the content needs
		self.w = vanilla.FloatingWindow(
			(windowWidth, windowHeight),  # default window size
			"CPAL Manager",  # window title
			autosaveName=self.domain("mainwindow")  # stores last window position and width
		)

		# UI elements:
		inset = 15

		# Option 1: Remove color index
		self.w.removeText = vanilla.TextBox("auto", "Remove color index:", sizeStyle='small', selectable=True)
		self.w.removeIndex = SteppingEditText("auto", "0", callback=self.SavePreferences, sizeStyle='small', formatter=integerFormatter(minimum=0))
		self.w.removeButton = vanilla.Button("auto", "Remove", callback=self.removeColorIndex, sizeStyle='small')
		tooltipText = "Index of color palette layers to remove completely."
		self.w.removeText.setToolTip(tooltipText)
		self.w.removeIndex.setToolTip(tooltipText)
		self.w.removeButton.setToolTip("Removes all layers with the specified color palette index from the layers in the scope.")

		# Option 2: Disable color index
		self.w.disableText = vanilla.TextBox("auto", "Disable color index:", sizeStyle='small', selectable=True)
		self.w.disableIndex = SteppingEditText("auto", "0", callback=self.SavePreferences, sizeStyle='small', formatter=integerFormatter(minimum=0))
		self.w.disableButton = vanilla.Button("auto", "Disable", callback=self.disableColorIndex, sizeStyle='small')
		tooltipText = "Index of color palette layers to disable (convert to backup layers)."
		self.w.disableText.setToolTip(tooltipText)
		self.w.disableIndex.setToolTip(tooltipText)
		self.w.disableButton.setToolTip("Removes the color palette attribute and converts layers to backup layers.")

		# Option 3: Duplicate color index
		self.w.duplicateText = vanilla.TextBox("auto", "Duplicate color index:", sizeStyle='small', selectable=True)
		self.w.duplicateFromIndex = SteppingEditText("auto", "0", callback=self.SavePreferences, sizeStyle='small', formatter=integerFormatter(minimum=0))
		self.w.duplicateArrow = vanilla.TextBox("auto", "→", sizeStyle='small')
		self.w.duplicateToIndex = SteppingEditText("auto", "1", callback=self.SavePreferences, sizeStyle='small', formatter=integerFormatter(minimum=0))
		self.w.duplicateButton = vanilla.Button("auto", "Duplicate", callback=self.duplicateColorIndex, sizeStyle='small')
		self.w.duplicateText.setToolTip("Duplicate layers from the source index to the target index.")
		self.w.duplicateFromIndex.setToolTip("Source color palette index to duplicate.")
		self.w.duplicateToIndex.setToolTip("Target color palette index for the duplicate.")
		self.w.duplicateButton.setToolTip("Creates a copy of layers with the source index and assigns them the target index.")

		# Option 4: Change color index
		self.w.changeText = vanilla.TextBox("auto", "Change color index:", sizeStyle='small', selectable=True)
		self.w.changeFromIndex = SteppingEditText("auto", "0", callback=self.SavePreferences, sizeStyle='small', formatter=integerFormatter(minimum=0))
		self.w.changeArrow = vanilla.TextBox("auto", "→", sizeStyle='small')
		self.w.changeToIndex = SteppingEditText("auto", "1", callback=self.SavePreferences, sizeStyle='small', formatter=integerFormatter(minimum=0))
		self.w.changeButton = vanilla.Button("auto", "Reassign", callback=self.changeColorIndex, sizeStyle='small')
		self.w.changeText.setToolTip("Change the color palette index from the source to the target index.")
		self.w.changeFromIndex.setToolTip("Source color palette index to change from.")
		self.w.changeToIndex.setToolTip("Target color palette index to change to.")
		self.w.changeButton.setToolTip("Changes the color palette index from source to target.")

		# Option 5: Cycle color indexes
		self.w.cycleText = vanilla.TextBox("auto", "Rotate color indexes  (0→1→2→0):", sizeStyle='small', selectable=True)
		self.w.cycleButton = vanilla.Button("auto", "Cycle", callback=self.cycleColorIndexes, sizeStyle='small')
		tooltipText = "Rotates color palette indexes: 0→1, 1→2, 2→3, etc. Last index becomes 0."
		self.w.cycleText.setToolTip(tooltipText)
		self.w.cycleButton.setToolTip(tooltipText)

		# Option 6: Reverse color indexes
		self.w.reverseText = vanilla.TextBox("auto", "Reverse color indexes  (0,1,2↔2,1,0):", sizeStyle='small', selectable=True)
		self.w.reverseButton = vanilla.Button("auto", "Reverse", callback=self.reverseColorIndexes, sizeStyle='small')
		tooltipText = "Reverses color palette indexes: 0↔highest, 1↔second-highest, etc."
		self.w.reverseText.setToolTip(tooltipText)
		self.w.reverseButton.setToolTip(tooltipText)

		# Separator
		self.w.separator = vanilla.HorizontalLine("auto")

		# Scope
		tooltipText = "Which layers to process: the current master or all masters, of the selected glyphs, of all glyphs in the frontmost font, or of all glyphs in all open fonts."
		self.w.textScope = vanilla.TextBox("auto", "Scope", sizeStyle='small', selectable=True)
		self.w.scope = vanilla.PopUpButton("auto", scopeChoices(withMasters=True, warn=(2, 3, 4)), callback=self.SavePreferences, sizeStyle='small')
		self.w.textScope.setToolTip(tooltipText)
		self.w.scope.setToolTip(tooltipText)

		# Status line
		self.w.status = vanilla.TextBox("auto", "🤖 Ready. 💬 See tooltips for help.", sizeStyle='small')
		self.w.status.getNSTextField().setTextColor_(NSColor.tertiaryLabelColor())
		self.w.status.setToolTip("Shows the result of the last action.")

		# labels: right-aligned, same width, hugging their text
		labelNames = ("removeText", "disableText", "duplicateText", "changeText", "cycleText", "reverseText", "textScope")
		for labelName in labelNames:
			nsLabel = getattr(self.w, labelName).getNSTextField()
			nsLabel.setAlignment_(NSTextAlignmentRight)
			nsLabel.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			nsLabel.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)

		# the scope popup takes the leftover width, and its long entries may be truncated in a narrow window
		nsScope = self.w.scope.getNSPopUpButton()
		nsScope.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		nsScope.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)

		# controls stretch vertically by default; hug so the window is as tall as its content
		for view in self.w.getNSWindow().contentView().subviews():
			view.setContentHuggingPriority_forOrientation_(NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationVertical)

		# the four labels in front of fields share one width, all buttons share one width
		fieldLabelNames = ("removeText", "disableText", "duplicateText", "changeText")
		widestLabel = "duplicateText"
		buttonNames = ("removeButton", "disableButton", "changeButton", "cycleButton", "reverseButton")
		widestButton = "duplicateButton"
		widthRules = [
			{"view1": getattr(self.w, labelName), "attribute1": "width", "view2": getattr(self.w, widestLabel), "attribute2": "width"}
			for labelName in fieldLabelNames if labelName != widestLabel
		]
		widthRules += [
			{"view1": getattr(self.w, buttonName), "attribute1": "width", "view2": getattr(self.w, widestButton), "attribute2": "width"}
			for buttonName in buttonNames
		]

		self.w.addAutoPosSizeRules(
			[
				"H:|-inset-[removeText]-gap-[removeIndex(50)]-(>=gap)-[removeButton(>=70)]-inset-|",
				"H:|-inset-[disableText]-gap-[disableIndex(50)]-(>=gap)-[disableButton(>=70)]-inset-|",
				"H:|-inset-[duplicateText]-gap-[duplicateFromIndex(50)]-arrowGap-[duplicateArrow]-arrowGap-[duplicateToIndex(50)]-(>=gap)-[duplicateButton(>=70)]-inset-|",
				"H:|-inset-[changeText]-gap-[changeFromIndex(50)]-arrowGap-[changeArrow]-arrowGap-[changeToIndex(50)]-(>=gap)-[changeButton(>=70)]-inset-|",
				"H:|-inset-[cycleText]-gap-[cycleButton(>=70)]-inset-|",
				"H:|-inset-[reverseText]-gap-[reverseButton(>=70)]-inset-|",
				"H:|-inset-[separator]-inset-|",
				"H:|-inset-[textScope]-gap-[scope]-inset-|",
				"H:|-inset-[status]-inset-|",
				"V:|-gap-[removeIndex]-row-[disableIndex]-row-[duplicateFromIndex]-row-[changeFromIndex]-row-[cycleButton]-row-[reverseButton]-inset-[separator(1)]-inset-[scope]-inset-[status]-inset-|",
				{"view1": self.w.removeText, "attribute1": "centerY", "view2": self.w.removeIndex, "attribute2": "centerY"},
				{"view1": self.w.removeButton, "attribute1": "centerY", "view2": self.w.removeIndex, "attribute2": "centerY"},
				{"view1": self.w.disableText, "attribute1": "centerY", "view2": self.w.disableIndex, "attribute2": "centerY"},
				{"view1": self.w.disableButton, "attribute1": "centerY", "view2": self.w.disableIndex, "attribute2": "centerY"},
				{"view1": self.w.duplicateText, "attribute1": "centerY", "view2": self.w.duplicateFromIndex, "attribute2": "centerY"},
				{"view1": self.w.duplicateArrow, "attribute1": "centerY", "view2": self.w.duplicateFromIndex, "attribute2": "centerY"},
				{"view1": self.w.duplicateToIndex, "attribute1": "centerY", "view2": self.w.duplicateFromIndex, "attribute2": "centerY"},
				{"view1": self.w.duplicateButton, "attribute1": "centerY", "view2": self.w.duplicateFromIndex, "attribute2": "centerY"},
				{"view1": self.w.changeText, "attribute1": "centerY", "view2": self.w.changeFromIndex, "attribute2": "centerY"},
				{"view1": self.w.changeArrow, "attribute1": "centerY", "view2": self.w.changeFromIndex, "attribute2": "centerY"},
				{"view1": self.w.changeToIndex, "attribute1": "centerY", "view2": self.w.changeFromIndex, "attribute2": "centerY"},
				{"view1": self.w.changeButton, "attribute1": "centerY", "view2": self.w.changeFromIndex, "attribute2": "centerY"},
				{"view1": self.w.cycleText, "attribute1": "centerY", "view2": self.w.cycleButton, "attribute2": "centerY"},
				{"view1": self.w.reverseText, "attribute1": "centerY", "view2": self.w.reverseButton, "attribute2": "centerY"},
				{"view1": self.w.textScope, "attribute1": "centerY", "view2": self.w.scope, "attribute2": "centerY"},
			] + widthRules,
			metrics={"inset": inset, "gap": 8, "row": 6, "arrowGap": 4},
		)

		makeWindowResizable(self.w)  # resizable horizontally only

		# Load Settings:
		self.LoadPreferences()

		# Open window and focus on it:
		self.w.open()
		self.w.makeKey()

	def layersOfGlyph(self, glyph, font, allMasters):
		"""Returns the layers of the glyph to process: of all masters, or of the current master of the font only."""
		if allMasters:
			return list(glyph.layers)
		currentMasterID = font.selectedFontMaster.id
		return [layer for layer in glyph.layers if layer.associatedMasterId == currentMasterID]

	def runOnScope(self, resultVerb, action):
		"""
		Calls action(font, glyphs, allMasters) for every font in the scope, and reports the result.
		action returns a tuple (number of changed layers, number of changed glyphs).
		"""
		self.lastItem = "start"
		try:
			self.setStatus("🛠️ Processing …")
			Glyphs.clearLog()
			self.SavePreferences()
			allFonts, allGlyphs, allMasters = scopeFlags(self.pref("scope"), withMasters=True)
			fonts = fontsInScope(allFonts)
			if not fonts:
				self.setStatus("⚠️ No font open.")
				Message("No font open", "Please open a font first.", OKButton=None)
				return

			fontsAndGlyphs = [(font, glyphsInScope(font, allGlyphs)) for font in fonts]
			if not any(glyphs for font, glyphs in fontsAndGlyphs):
				self.setStatus("⚠️ No glyphs in the scope.")
				Message("No glyphs to process", "Please select glyphs or choose a scope with all glyphs.", OKButton=None)
				return

			print("CPAL Manager Report\n")
			layerCount = 0
			glyphCount = 0
			for font, glyphs in fontsAndGlyphs:
				print(f"📄 {fontFileName(font)}")
				font.disableUpdateInterface()
				try:
					fontLayerCount, fontGlyphCount = action(font, glyphs, allMasters)
				finally:
					font.enableUpdateInterface()
				layerCount += fontLayerCount
				glyphCount += fontGlyphCount
				print(f"\t✅ {resultVerb.capitalize()} {fontLayerCount} layer(s) in {fontGlyphCount} glyph(s).")
				if font.currentTab:  # update the Edit view, which draws the changed content live
					font.currentTab.redraw()
					font.currentTab.reflow()

			if layerCount == 0 and resultVerb in ("cycled", "reversed"):
				self.setStatus("⚠️ No color layers found.")
			else:
				self.setStatus(f"✅ {resultVerb.capitalize()} {layerCount} layer(s) in {glyphCount} glyph(s).")
		except Exception as e:
			# brings macro window to front and reports error:
			Glyphs.showMacroWindow()
			self.setStatus(f"❌ Error at {self.lastItem}. Details in Macro Window.")
			print(f"CPAL Manager Error: {e}")
			import traceback
			print(traceback.format_exc())

	def processLayers(self, operation, fromIndex, toIndex=None):
		"""
		Generic method to process layers based on operation type.

		operation: 'remove', 'disable', 'duplicate', or 'change'
		fromIndex: the color palette index to look for
		toIndex: the target index (for duplicate and change operations)
		"""
		operationNames = {
			'remove': 'removed',
			'disable': 'disabled',
			'duplicate': 'duplicated',
			'change': 'changed'
		}

		def action(font, glyphs, allMasters):
			processedCount = 0
			glyphCount = 0
			for glyph in glyphs:
				self.lastItem = glyph.name
				self.setStatus(f"🔠 {glyph.name}")
				glyphModified = False
				layers = self.layersOfGlyph(glyph, font, allMasters)

				for i in range(len(layers) - 1, -1, -1):
					layer = layers[i]
					layerID = layer.layerId

					# Check if layer has color palette attribute
					colorPalette = layer.attributes.get('colorPalette')
					if colorPalette is None:
						continue

					if colorPalette == fromIndex:
						if operation == 'remove':
							# Remove the layer
							glyph.removeLayerForId_(layerID)
							processedCount += 1
							glyphModified = True

						elif operation == 'disable':
							# Remove color palette attribute
							del layer.attributes['colorPalette']
							layer.name = f"Color {fromIndex} (disabled)"
							layer.elementDidChange_(1)  # force updates the palette view
							processedCount += 1
							glyphModified = True

						elif operation == 'duplicate':
							# Create a duplicate layer
							newLayer = layer.copy()
							newLayer.attributes['colorPalette'] = toIndex
							glyph.layers.append(newLayer)
							processedCount += 1
							glyphModified = True

						elif operation == 'change':
							# Change the color palette index
							layer.attributes['colorPalette'] = toIndex
							processedCount += 1
							glyphModified = True

				if glyphModified:
					glyphCount += 1
			return processedCount, glyphCount

		self.runOnScope(operationNames.get(operation, 'processed'), action)

	def removeColorIndex(self, sender=None):
		"""Remove all layers with the specified color index."""
		self.processLayers('remove', self.prefInt("removeIndex"))

	def disableColorIndex(self, sender=None):
		"""Disable color layers (convert to backup layers)."""
		self.processLayers('disable', self.prefInt("disableIndex"))

	def duplicateColorIndex(self, sender=None):
		"""Duplicate layers from one color index to another."""
		fromIndex = self.prefInt("duplicateFromIndex")
		toIndex = self.prefInt("duplicateToIndex")
		self.processLayers('duplicate', fromIndex, toIndex)

	def changeColorIndex(self, sender=None):
		"""Change color palette index from one value to another."""
		fromIndex = self.prefInt("changeFromIndex")
		toIndex = self.prefInt("changeToIndex")
		self.processLayers('change', fromIndex, toIndex)

	def maxColorIndex(self, font, glyphs, allMasters):
		"""Returns the highest color palette index of the layers to process, or -1 if there is none."""
		maxIndex = -1
		for glyph in glyphs:
			for layer in self.layersOfGlyph(glyph, font, allMasters):
				colorPalette = layer.attributes.get('colorPalette')
				if colorPalette is not None and colorPalette > maxIndex:
					maxIndex = colorPalette
		return maxIndex

	def cycleColorIndexes(self, sender=None):
		"""Cycle color palette indexes: 0→1, 1→2, 2→3, etc."""

		def action(font, glyphs, allMasters):
			maxIndex = self.maxColorIndex(font, glyphs, allMasters)
			if maxIndex < 0:
				return 0, 0

			# Cycle: use negative indices as temporary markers to avoid conflicts
			processedCount = 0
			glyphCount = 0
			for glyph in glyphs:
				self.lastItem = glyph.name
				self.setStatus(f"🔠 {glyph.name}")
				glyphModified = False
				for layer in self.layersOfGlyph(glyph, font, allMasters):
					colorPalette = layer.attributes.get('colorPalette')
					if colorPalette is not None:
						# First pass: mark with negative indices
						newIndex = -((colorPalette + 1) % (maxIndex + 1)) - 1
						layer.attributes['colorPalette'] = newIndex
						processedCount += 1
						glyphModified = True

				if glyphModified:
					glyphCount += 1

			# Second pass: convert negative indices back to positive
			for glyph in glyphs:
				for layer in self.layersOfGlyph(glyph, font, allMasters):
					colorPalette = layer.attributes.get('colorPalette')
					if colorPalette is not None and colorPalette < 0:
						layer.attributes['colorPalette'] = -(colorPalette + 1)
			return processedCount, glyphCount

		self.runOnScope("cycled", action)

	def reverseColorIndexes(self, sender=None):
		"""Reverse color palette indexes: 0↔highest, 1↔second-highest, etc."""

		def action(font, glyphs, allMasters):
			maxIndex = self.maxColorIndex(font, glyphs, allMasters)
			if maxIndex < 0:
				return 0, 0

			processedCount = 0
			glyphCount = 0
			for glyph in glyphs:
				self.lastItem = glyph.name
				self.setStatus(f"🔠 {glyph.name}")
				glyphModified = False
				for layer in self.layersOfGlyph(glyph, font, allMasters):
					colorPalette = layer.attributes.get('colorPalette')
					if colorPalette is not None:
						layer.attributes['colorPalette'] = maxIndex - colorPalette
						processedCount += 1
						glyphModified = True

				if glyphModified:
					glyphCount += 1
			return processedCount, glyphCount

		self.runOnScope("reversed", action)


CPALManager()
