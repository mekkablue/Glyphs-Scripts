# MenuTitle: Copy Layer to Layer
__doc__ = """
Copies one layer to another layer across selected glyphs:
- Copy within the same glyph
- Create target glyph & layer if not present
- Add to existing layer contents (append mode)
- Support for color palette layers
- Copy to background layer
- Selective copying of paths, components, anchors, hints, metrics
- Apply font-wide
"""

import vanilla
from mekkablue import mekkaObject, newGlyphWithName, UpdateButton, colorCountOfFirstPalette, makeWindowResizable
from GlyphsApp import Glyphs, Message, GSLayer
from AppKit import NSColor, NSTextAlignmentRight, NSLayoutConstraintOrientationHorizontal, NSLayoutConstraintOrientationVertical, NSLayoutPriorityDefaultHigh, NSLayoutPriorityDefaultLow, NSLayoutPriorityRequired, NSLayoutPriorityWindowSizeStayPut


def isColorLayer(layer):
	"""True if the layer carries a colorPalette attribute.
	Must test `is not None`: color index 0 is falsy."""
	attributes = getattr(layer, "attributes", None)
	if not attributes:
		return False
	return attributes.get("colorPalette") is not None


class CopyLayerToLayer(mekkaObject):
	prefDict = {
		"sourceFontPopup": 0,
		"targetFontPopup": 0,
		"sourceLayerPopup": 0,
		"targetLayerPopup": 0,
		"intoBackground": False,
		"createIfNotPresent": True,
		"addToContents": False,
		"applyFontWide": False,
		"includePaths": True,
		"includeComponents": True,
		"includeAnchors": True,
		"includeHints": True,
		"includeMetrics": True,
	}

	def __init__(self):
		# Layer specs parallel to the layer popup items: (masterID, masterName, colorIndex).
		# Initialised before any widget so that updateUI() is safe if called early.
		self.sourceLayerSpecs = []
		self.targetLayerSpecs = []

		# Window 'self.w':
		windowWidth = 380
		windowHeight = 1  # Auto Layout grows the window to the height the content needs
		self.w = vanilla.FloatingWindow(
			(windowWidth, windowHeight),
			"Copy Layer to Layer",
			autosaveName=self.domain("mainwindow")  # stores last window position and width
		)

		# UI elements:
		inset = 15

		self.w.descriptionText = vanilla.TextBox("auto", "Copy layer contents from one layer to another:", sizeStyle='small', selectable=True)

		self.w.sourceFontText = vanilla.TextBox("auto", "Source font:", sizeStyle='small', selectable=True)
		tooltipText = "The font that the layers are copied from."
		self.w.sourceFontPopup = vanilla.PopUpButton("auto", self.GetFonts(), sizeStyle='small', callback=self.UpdateSourceLayers)
		self.w.sourceFontPopup.setToolTip(tooltipText)
		self.w.sourceFontUpdateButton = UpdateButton("auto", callback=self.UpdateFontList)
		self.w.sourceFontText.setToolTip(tooltipText)
		self.w.sourceFontUpdateButton.setToolTip("Updates the font lists from the currently open fonts.")

		self.w.sourceLayerText = vanilla.TextBox("auto", "Source layer:", sizeStyle='small', selectable=True)
		tooltipText = "The layer that is copied, e.g. a master, the background or a special layer."
		self.w.sourceLayerPopup = vanilla.PopUpButton("auto", [], sizeStyle='small', callback=self.SavePreferences)
		self.w.sourceLayerPopup.setToolTip(tooltipText)
		self.w.sourceLayerText.setToolTip(tooltipText)

		self.w.targetFontText = vanilla.TextBox("auto", "Target font:", sizeStyle='small', selectable=True)
		tooltipText = "The font that the layers are copied into."
		self.w.targetFontPopup = vanilla.PopUpButton("auto", self.GetFonts(), sizeStyle='small', callback=self.UpdateTargetLayers)
		self.w.targetFontPopup.setToolTip(tooltipText)
		self.w.targetFontText.setToolTip(tooltipText)

		self.w.targetLayerText = vanilla.TextBox("auto", "Target layer:", sizeStyle='small', selectable=True)
		tooltipText = "The layer that receives the copied content."
		self.w.targetLayerPopup = vanilla.PopUpButton("auto", [], sizeStyle='small', callback=self.SavePreferences)
		self.w.targetLayerPopup.setToolTip(tooltipText)
		self.w.targetLayerText.setToolTip(tooltipText)

		# Include options
		self.w.includeText = vanilla.TextBox("auto", "Include:", sizeStyle='small', selectable=True)

		self.w.includePaths = vanilla.CheckBox("auto", "Paths", value=True, callback=self.SavePreferences, sizeStyle='small')
		self.w.includePaths.setToolTip("Copy all paths (outlines) from the source layer.")

		self.w.includeComponents = vanilla.CheckBox("auto", "Components", value=True, callback=self.SavePreferences, sizeStyle='small')
		self.w.includeComponents.setToolTip("Copy all components (references to other glyphs) from the source layer.")

		self.w.includeAnchors = vanilla.CheckBox("auto", "Anchors", value=True, callback=self.SavePreferences, sizeStyle='small')
		self.w.includeAnchors.setToolTip("Copy all anchors (attachment points) from the source layer. Anchors of the same name in the target are replaced.")

		self.w.includeMetrics = vanilla.CheckBox("auto", "Metrics", value=True, callback=self.SavePreferences, sizeStyle='small')
		self.w.includeMetrics.setToolTip("Copy layer width and sidebearing metrics from the source layer.")

		self.w.includeHints = vanilla.CheckBox("auto", "Hints", value=True, callback=self.SavePreferences, sizeStyle='small')
		self.w.includeHints.setToolTip("Copy all hints (TrueType instructions) from the source layer.")

		self.w.separator1 = vanilla.HorizontalLine("auto")

		# Options with tooltips
		self.w.intoBackground = vanilla.CheckBox("auto", "Copy into background instead", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.intoBackground.setToolTip("Copies source layer content into the background of the target layer instead of the foreground.")

		self.w.createIfNotPresent = vanilla.CheckBox("auto", "Create target glyph & layer if not already present", value=True, callback=self.SavePreferences, sizeStyle='small')
		self.w.createIfNotPresent.setToolTip("Automatically creates the target layer (and glyph if necessary) if it doesn't exist. Useful for adding new layers to all selected glyphs.")

		self.w.addToContents = vanilla.CheckBox("auto", "Add to layer contents (don't overwrite)", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.addToContents.setToolTip("Appends source content to target layer instead of replacing it. Useful for combining multiple design elements.")

		self.w.applyFontWide = vanilla.CheckBox("auto", "Apply font-wide (all glyphs in source font)", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.applyFontWide.setToolTip("Processes all glyphs in the source font instead of only selected glyphs in the target font. If not selected, will process only selected glyphs.")

		self.w.status = vanilla.TextBox("auto", "🤖 Ready. 💬 See tooltips for help.", sizeStyle="small")
		self.w.status.getNSTextField().setTextColor_(NSColor.tertiaryLabelColor())
		self.w.status.setToolTip("Shows the progress and the result of the run.")
		self.w.status.getNSTextField().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		self.w.status.getNSTextField().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)

		# Run Button:
		self.w.runButton = vanilla.Button("auto", "Copy Layers", sizeStyle='regular', callback=self.CopyLayerToLayerMain)
		self.w.runButton.setToolTip("Copies the chosen content from the source layer to the target layer.")
		self.w.setDefaultButton(self.w.runButton)
		self.w.runButton.getNSButton().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
		self.w.runButton.getNSButton().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)

		# checkboxes stretch vertically by default; with everything hugging, the window
		# ends up exactly as tall as the content
		for view in self.w.getNSWindow().contentView().subviews():
			view.setContentHuggingPriority_forOrientation_(NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationVertical)

		# right-aligned labels of one width, so the popups and checkboxes start at one x-position:
		labelNames = ("sourceFontText", "sourceLayerText", "targetFontText", "targetLayerText", "includeText")
		widestLabel = "sourceLayerText"
		for labelName in labelNames:
			nsLabel = getattr(self.w, labelName).getNSTextField()
			nsLabel.setAlignment_(NSTextAlignmentRight)
			nsLabel.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			nsLabel.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)
		widthRules = [
			{"view1": getattr(self.w, labelName), "attribute1": "width", "view2": getattr(self.w, widestLabel), "attribute2": "width"}
			for labelName in labelNames if labelName != widestLabel
		]

		# the cells of the Include grid share one width, so the columns line up:
		gridCheckBoxes = (self.w.includeComponents, self.w.includePaths, self.w.includeAnchors, self.w.includeMetrics, self.w.includeHints)
		columnRules = [
			{"view1": cell, "attribute1": "width", "view2": gridCheckBoxes[0], "attribute2": "width"}
			for cell in gridCheckBoxes[1:]
		]

		self.w.addAutoPosSizeRules(
			[
				"H:|-inset-[descriptionText]-inset-|",
				"H:|-inset-[sourceFontText]-gap-[sourceFontPopup]-gap-[sourceFontUpdateButton]-inset-|",
				"H:|-inset-[sourceLayerText]-gap-[sourceLayerPopup]-inset-|",
				"H:|-inset-[targetFontText]-gap-[targetFontPopup]-inset-|",
				"H:|-inset-[targetLayerText]-gap-[targetLayerPopup]-inset-|",
				"H:|-inset-[includeText]-gap-[includePaths]-gap-[includeComponents]-(>=inset)-|",
				"H:[includeText]-gap-[includeAnchors]-gap-[includeMetrics]-gap-[includeHints]-(>=inset)-|",
				"H:|-inset-[separator1]-inset-|",
				"H:|-inset-[intoBackground]-(>=inset)-|",
				"H:|-inset-[createIfNotPresent]-(>=inset)-|",
				"H:|-inset-[addToContents]-(>=inset)-|",
				"H:|-inset-[applyFontWide]-(>=inset)-|",
				"H:|-inset-[status]-gap-[runButton(>=120)]-inset-|",
				"V:|-inset-[descriptionText]-headlineGap-[sourceFontPopup]-row-[sourceLayerPopup]-row-[targetFontPopup]-row-[targetLayerPopup]-sectionGap-[includePaths]-checkRow-[includeAnchors]-sectionGap-[separator1(1)]-sectionGap-[intoBackground]-checkRow-[createIfNotPresent]-checkRow-[addToContents]-checkRow-[applyFontWide]-inset-[runButton]-inset-|",
				# one baseline per row:
				{"view1": self.w.sourceFontText, "attribute1": "centerY", "view2": self.w.sourceFontPopup, "attribute2": "centerY"},
				{"view1": self.w.sourceFontUpdateButton, "attribute1": "centerY", "view2": self.w.sourceFontPopup, "attribute2": "centerY"},
				{"view1": self.w.sourceLayerText, "attribute1": "centerY", "view2": self.w.sourceLayerPopup, "attribute2": "centerY"},
				{"view1": self.w.targetFontText, "attribute1": "centerY", "view2": self.w.targetFontPopup, "attribute2": "centerY"},
				{"view1": self.w.targetLayerText, "attribute1": "centerY", "view2": self.w.targetLayerPopup, "attribute2": "centerY"},
				{"view1": self.w.includeText, "attribute1": "centerY", "view2": self.w.includePaths, "attribute2": "centerY"},
				{"view1": self.w.includeComponents, "attribute1": "centerY", "view2": self.w.includePaths, "attribute2": "centerY"},
				{"view1": self.w.includeMetrics, "attribute1": "centerY", "view2": self.w.includeAnchors, "attribute2": "centerY"},
				{"view1": self.w.includeHints, "attribute1": "centerY", "view2": self.w.includeAnchors, "attribute2": "centerY"},
				{"view1": self.w.status, "attribute1": "centerY", "view2": self.w.runButton, "attribute2": "centerY"},
			] + widthRules + columnRules,
			metrics={"inset": inset, "gap": 8, "row": 6, "checkRow": 5, "headlineGap": 10, "sectionGap": 10},
		)

		makeWindowResizable(self.w)  # resizable horizontally only

		# Load Settings:
		self.LoadPreferences()

		# Restored font indices may exceed the number of currently open fonts:
		self.ClampFontPopups()

		# Update the layer popups after fonts are loaded
		self.UpdateSourceLayers(None)
		self.UpdateTargetLayers(None)

		# Now restore the layer popup indices, clamped to the current item counts:
		self.w.sourceLayerPopup.set(self.ClampedPref("sourceLayerPopup", len(self.sourceLayerSpecs)))
		self.w.targetLayerPopup.set(self.ClampedPref("targetLayerPopup", len(self.targetLayerSpecs)))

		self.updateUI()

		# Open window and focus on it:
		self.w.open()
		self.w.makeKey()

	def updateUI(self, sender=None):
		"""Disables the run button only when source and target resolve to the same
		font, master and color index, and we are not copying into the background
		(copying a layer into its own background is a legitimate operation)."""
		try:
			sourceFont = self.GetFont(self.w.sourceFontPopup)
			targetFont = self.GetFont(self.w.targetFontPopup)
			sourceSpec = self.SelectedSpec(self.w.sourceLayerPopup, self.sourceLayerSpecs)
			targetSpec = self.SelectedSpec(self.w.targetLayerPopup, self.targetLayerSpecs)

			identical = (
				sourceFont is not None
				and sourceFont == targetFont  # compare font objects, not popup indices
				and sourceSpec is not None
				and sourceSpec == targetSpec
				and not self.w.intoBackground.get()
			)
			self.w.runButton.enable(not identical)

		except Exception as e:
			print(e)
			# If there's any error, enable the button to be safe
			self.w.runButton.enable(True)

	def GetFonts(self):
		"""Returns a list of font names for the popups"""
		myFontList = ["Current Font"]
		for thisFont in Glyphs.fonts:
			if thisFont.filepath:
				myFontList.append('%s (family: %s)' % (thisFont.filepath.lastPathComponent(), thisFont.familyName))
			else:
				myFontList.append('%s (unsaved)' % thisFont.familyName)
		return myFontList

	def GetFont(self, fontPopup):
		"""Returns the font object based on popup selection.
		Bounds-checked: a stale preference or an empty selection must not index
		Glyphs.fonts negatively or out of range."""
		fontIndex = fontPopup.get()
		if fontIndex is None or fontIndex <= 0:
			return Glyphs.font
		if fontIndex - 1 < len(Glyphs.fonts):
			return Glyphs.fonts[fontIndex - 1]
		return Glyphs.font

	def ClampFontPopups(self):
		"""Resets font popups whose restored index is out of range."""
		itemCount = len(self.w.sourceFontPopup.getItems())
		for popup in (self.w.sourceFontPopup, self.w.targetFontPopup):
			index = popup.get()
			if index is None or index < 0 or index >= itemCount:
				popup.set(0)

	def ClampedPref(self, prefName, itemCount):
		"""Returns the stored popup index, or 0 if it is out of range."""
		try:
			index = int(self.pref(prefName))
		except (TypeError, ValueError):
			index = 0
		if index < 0 or index >= itemCount:
			index = 0
		return index

	def SelectedSpec(self, layerPopup, specs):
		"""(masterID, masterName, colorIndex) for the current popup selection, or None."""
		index = layerPopup.get()
		if specs and index is not None and 0 <= index < len(specs):
			return specs[index]
		return None

	def GetColorCount(self, font):
		"""Returns the number of colors in the first palette of font's Color Palettes parameter"""
		if font:
			return colorCountOfFirstPalette(font)
		return 0

	def GetLayerList(self, font):
		"""Returns (displayNames, specs).

		specs[i] is (masterID, masterName, colorIndex) for displayNames[i], with
		colorIndex None for plain master layers. Layers are identified by master
		ID rather than by name, because master names are not guaranteed unique."""
		if not font or not font.masters:
			return (["Regular"], [(None, "Regular", None)])

		displayNames = []
		specs = []
		masterEntries = []  # (masterID, masterName, displayName)
		usedNames = set()

		for masterIndex, master in enumerate(font.masters):
			displayName = master.name or "Master %d" % (masterIndex + 1)
			if displayName in usedNames:
				# Duplicate master names are legal; disambiguate for display only.
				displayName = "%s [%d]" % (displayName, masterIndex + 1)
			usedNames.add(displayName)

			masterEntries.append((master.id, master.name, displayName))
			displayNames.append(displayName)
			specs.append((master.id, master.name, None))

		numColors = self.GetColorCount(font)
		if numColors:
			for masterID, masterName, displayName in masterEntries:
				for colorIndex in range(numColors):
					displayNames.append("%s, Color %d" % (displayName, colorIndex))
					specs.append((masterID, masterName, colorIndex))

		return (displayNames, specs)

	def UpdateFontList(self, sender=None):
		"""Updates all font popups with currently opened fonts"""
		fontList = self.GetFonts()

		# Store current selections
		sourceSelection = self.w.sourceFontPopup.get()
		targetSelection = self.w.targetFontPopup.get()

		# Update popup lists
		self.w.sourceFontPopup.setItems(fontList)
		self.w.targetFontPopup.setItems(fontList)

		# Try to restore selections if still valid
		if 0 <= sourceSelection < len(fontList):
			self.w.sourceFontPopup.set(sourceSelection)
		else:
			self.w.sourceFontPopup.set(0)

		if 0 <= targetSelection < len(fontList):
			self.w.targetFontPopup.set(targetSelection)
		else:
			self.w.targetFontPopup.set(0)

		# Update layer lists
		self.UpdateSourceLayers(None)
		self.UpdateTargetLayers(None)

		if sender is self.w.sourceFontUpdateButton:
			self.LoadPreferences()
			# LoadPreferences() writes the stored indices straight into the popups,
			# which may be out of range for the refreshed lists; re-clamp them and
			# rebuild the layer lists for whatever font the prefs just selected.
			self.ClampFontPopups()
			self.UpdateSourceLayers(None)
			self.UpdateTargetLayers(None)
			self.w.sourceLayerPopup.set(self.ClampedPref("sourceLayerPopup", len(self.sourceLayerSpecs)))
			self.w.targetLayerPopup.set(self.ClampedPref("targetLayerPopup", len(self.targetLayerSpecs)))
			self.updateUI()
		else:
			self.SavePreferences()

	def UpdateSourceLayers(self, sender=None):
		"""Updates the source layer popup based on selected font"""
		font = self.GetFont(self.w.sourceFontPopup)
		previousSpec = self.SelectedSpec(self.w.sourceLayerPopup, self.sourceLayerSpecs)
		layerNames, self.sourceLayerSpecs = self.GetLayerList(font)
		self.w.sourceLayerPopup.setItems(layerNames)
		self.w.sourceLayerPopup.set(self.sourceLayerSpecs.index(previousSpec) if previousSpec in self.sourceLayerSpecs else 0)
		self.updateUI()

	def UpdateTargetLayers(self, sender):
		"""Updates the target layer popup based on selected font"""
		font = self.GetFont(self.w.targetFontPopup)
		previousSpec = self.SelectedSpec(self.w.targetLayerPopup, self.targetLayerSpecs)
		layerNames, self.targetLayerSpecs = self.GetLayerList(font)
		self.w.targetLayerPopup.setItems(layerNames)
		self.w.targetLayerPopup.set(self.targetLayerSpecs.index(previousSpec) if previousSpec in self.targetLayerSpecs else 0)
		self.updateUI()

	def GetMasterLayer(self, glyph, masterID):
		"""Returns the layer of `glyph` belonging to master `masterID`, or None."""
		if not masterID:
			return None
		for layer in glyph.layers:
			if layer.layerId == masterID:
				return layer
		return None

	def GetColorLayers(self, glyph, masterID, colorIndex):
		"""Returns all layers with the specified master and color palette index"""
		colorLayers = []
		if not masterID:
			return colorLayers
		for layer in glyph.layers:
			if layer.associatedMasterId == masterID and isColorLayer(layer):
				if layer.attributes.get('colorPalette') == colorIndex:
					colorLayers.append(layer)
		return colorLayers

	def CopyLayerToLayerMain(self, sender=None):
		"""Main function to copy layers"""
		glyphNameForStatus = "start"
		try:
			self.setStatus("🛠️ Processing …")
			# Get fonts
			sourceFont = self.GetFont(self.w.sourceFontPopup)
			targetFont = self.GetFont(self.w.targetFontPopup)

			if not sourceFont or not targetFont:
				self.setStatus("⚠️ Could not access source or target font.")
				Message("Error", "Could not access source or target font.", OKButton=None)
				return

			# Resolve the popup selections to (masterID, masterName, colorIndex)
			sourceSpec = self.SelectedSpec(self.w.sourceLayerPopup, self.sourceLayerSpecs)
			targetSpec = self.SelectedSpec(self.w.targetLayerPopup, self.targetLayerSpecs)

			if sourceSpec is None or targetSpec is None:
				self.setStatus("⚠️ Could not determine the source or target layer.")
				Message("Error", "Could not determine the source or target layer.", OKButton=None)
				return

			sourceMasterID, sourceMasterName, sourceColorIndex = sourceSpec
			targetMasterID, targetMasterName, targetColorIndex = targetSpec
			sourceIsColor = sourceColorIndex is not None
			targetIsColor = targetColorIndex is not None

			# Get preferences
			prefs = {
				"intoBackground": self.w.intoBackground.get(),
				"createIfNotPresent": self.w.createIfNotPresent.get(),
				"addToContents": self.w.addToContents.get(),
				"applyFontWide": self.w.applyFontWide.get(),
				"includePaths": self.w.includePaths.get(),
				"includeComponents": self.w.includeComponents.get(),
				"includeAnchors": self.w.includeAnchors.get(),
				"includeHints": self.w.includeHints.get(),
				"includeMetrics": self.w.includeMetrics.get(),
			}

			# Determine which glyphs to process
			if prefs["applyFontWide"]:
				# Process all glyphs in source font
				glyphsToProcess = [g.name for g in sourceFont.glyphs]
			else:
				# Process only selected glyphs in target font
				if targetFont.selectedLayers:
					glyphsToProcess = list(set([layer.parent.name for layer in targetFont.selectedLayers]))
				else:
					self.setStatus("⚠️ No glyphs selected.")
					Message("Error", "No glyphs selected.", OKButton=None)
					return

			# Counters for reporting
			processedCount = 0
			skippedCount = 0
			createdGlyphCount = 0
			createdLayerCount = 0

			# Process each glyph
			self.setStatus(f"🛠️ Processing {len(glyphsToProcess)} glyphs …")
			for glyphName in glyphsToProcess:
				glyphNameForStatus = glyphName
				self.setStatus(f"🔠 {glyphName}")
				print("🔡 Processing %s..." % glyphName)
				# Get source glyph
				sourceGlyph = sourceFont.glyphs[glyphName]
				if not sourceGlyph:
					skippedCount += 1
					continue

				# Get source layer(s)
				if sourceIsColor:
					# Get all color layers with this master and color index
					sourceLayers = self.GetColorLayers(sourceGlyph, sourceMasterID, sourceColorIndex)
				else:
					sourceLayer = self.GetMasterLayer(sourceGlyph, sourceMasterID)
					sourceLayers = [sourceLayer] if sourceLayer else []

				if not sourceLayers:
					skippedCount += 1
					continue

				# Find or create target glyph
				targetGlyph = targetFont.glyphs[glyphName]
				if not targetGlyph:
					if prefs["createIfNotPresent"]:
						targetGlyph = newGlyphWithName(glyphName)
						targetFont.glyphs.append(targetGlyph)
						createdGlyphCount += 1
					else:
						skippedCount += 1
						continue

				# Handle color to color copying (potentially multiple layers)
				if sourceIsColor and targetIsColor:
					# Copy each source color layer to corresponding target color layer
					targetColorLayers = self.GetColorLayers(targetGlyph, targetMasterID, targetColorIndex)

					for i, sourceLayer in enumerate(sourceLayers):
						# Find or create corresponding target layer
						if i < len(targetColorLayers):
							targetLayer = targetColorLayers[i]
						elif prefs["createIfNotPresent"]:
							# Create new color layer
							targetLayer = GSLayer()
							targetLayer.name = targetMasterName
							targetLayer.attributes['colorPalette'] = targetColorIndex
							# Associate with the selected master, not with layer 0's master
							targetLayer.associatedMasterId = targetMasterID
							targetGlyph.layers.append(targetLayer)
							createdLayerCount += 1
						else:
							continue

						self.CopyLayerContents(sourceLayer, targetLayer, prefs)
						processedCount += 1

				# Handle non-color to color copying
				elif not sourceIsColor and targetIsColor:
					sourceLayer = sourceLayers[0]
					# Find or create target layer with matching master and color index
					targetColorLayers = self.GetColorLayers(targetGlyph, targetMasterID, targetColorIndex)

					if targetColorLayers:
						# Use the first existing color layer with this color index
						targetLayer = targetColorLayers[0]
					elif prefs["createIfNotPresent"]:
						# Create new color layer only if it doesn't exist
						targetLayer = GSLayer()
						targetLayer.name = targetMasterName
						targetLayer.attributes['colorPalette'] = targetColorIndex
						targetLayer.associatedMasterId = targetMasterID
						targetGlyph.layers.append(targetLayer)
						createdLayerCount += 1
					else:
						skippedCount += 1
						continue

					self.CopyLayerContents(sourceLayer, targetLayer, prefs)
					processedCount += 1

				# Handle color to non-color copying
				elif sourceIsColor and not targetIsColor:
					# Copy first source color layer to target master layer
					sourceLayer = sourceLayers[0]

					targetLayer = self.GetMasterLayer(targetGlyph, targetMasterID)

					if not targetLayer and prefs["createIfNotPresent"]:
						targetLayer = GSLayer()
						targetLayer.name = targetMasterName
						targetLayer.associatedMasterId = targetMasterID
						targetLayer.layerId = targetMasterID
						targetGlyph.layers.append(targetLayer)
						createdLayerCount += 1

					if not targetLayer:
						skippedCount += 1
						continue

					self.CopyLayerContents(sourceLayer, targetLayer, prefs)
					processedCount += 1

				# Handle regular master to master layer copying
				else:
					sourceLayer = sourceLayers[0]

					targetLayer = self.GetMasterLayer(targetGlyph, targetMasterID)

					# Create layer if requested and not present
					if not targetLayer and prefs["createIfNotPresent"]:
						targetLayer = GSLayer()
						targetLayer.name = targetMasterName
						targetLayer.associatedMasterId = targetMasterID
						targetLayer.layerId = targetMasterID
						targetGlyph.layers.append(targetLayer)
						createdLayerCount += 1

					if not targetLayer:
						skippedCount += 1
						continue

					self.CopyLayerContents(sourceLayer, targetLayer, prefs)
					processedCount += 1

			# Show results
			resultMessage = "Processed %d layer(s)" % processedCount
			if createdGlyphCount > 0:
				resultMessage += "\nCreated %d new glyph(s)" % createdGlyphCount
			if createdLayerCount > 0:
				resultMessage += "\nCreated %d new layer(s)" % createdLayerCount
			if skippedCount > 0:
				resultMessage += "\nSkipped %d glyph(s)" % skippedCount

			self.setStatus(f"✅ Processed {processedCount} layers, skipped {skippedCount} glyphs.")
			if targetFont.currentTab:  # update the Edit view, which draws the changed content live
				targetFont.currentTab.redraw()
				targetFont.currentTab.reflow()
			Message("Copy Complete", resultMessage, OKButton=None)

			# Save preferences
			self.SavePreferences()

			# Close window
			self.w.close()

		except Exception as e:
			# Brings macro window to front and reports error:
			Glyphs.showMacroWindow()
			self.setStatus(f"❌ Error at {glyphNameForStatus}. Details in Macro Window.")
			print("Copy Layer to Layer Error: %s" % e)
			import traceback
			print(traceback.format_exc())

	def CopyLayerContents(self, sourceLayer, targetLayer, prefs):
		"""Copies contents from source layer to target layer based on preferences"""
		# Determine target for copying (foreground or background)
		if prefs["intoBackground"]:
			if not prefs["addToContents"]:
				targetLayer.background.clear()
			copyTarget = targetLayer.background
		else:
			if not prefs["addToContents"]:
				targetLayer.clear()
			copyTarget = targetLayer

		# Copy paths
		if prefs["includePaths"]:
			for path in sourceLayer.paths:
				newPath = path.copy()
				copyTarget.shapes.append(newPath)

		# Copy components
		if prefs["includeComponents"]:
			for component in sourceLayer.components:
				newComponent = component.copy()
				copyTarget.shapes.append(newComponent)

		# Copy hints
		if prefs["includeHints"]:
			for hint in sourceLayer.hints:
				newHint = hint.copy()
				copyTarget.hints.append(newHint)

		# Copy anchors. Assignment by name adds the anchor if absent and replaces
		# it if present, which matches Glyphs' own paste behaviour in append mode.
		if prefs["includeAnchors"]:
			for anchor in sourceLayer.anchors:
				copyTarget.anchors[anchor.name] = anchor.copy()

		# Copy metrics if requested and not copying to background
		if prefs["includeMetrics"] and not prefs["intoBackground"]:
			targetLayer.width = sourceLayer.width
			if hasattr(sourceLayer, 'leftMetricsKey') and sourceLayer.leftMetricsKey:
				targetLayer.leftMetricsKey = sourceLayer.leftMetricsKey
			if hasattr(sourceLayer, 'rightMetricsKey') and sourceLayer.rightMetricsKey:
				targetLayer.rightMetricsKey = sourceLayer.rightMetricsKey


# Run the script
CopyLayerToLayer()
