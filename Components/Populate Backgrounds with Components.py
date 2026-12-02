# MenuTitle: Populate Layer Backgrounds with Component
__doc__ = """
Adds a component to all backgrounds of all layers of all selected glyphs. Useful, e.g., for putting A in the background of (decomposed) Aogonek.
"""

import vanilla
from AppKit import (
	NSColor,
	NSEvent,
	NSLayoutConstraintOrientationHorizontal,
	NSLayoutConstraintOrientationVertical,
	NSLayoutPriorityDefaultLow,
	NSLayoutPriorityWindowSizeStayPut,
	NSLineBreakByTruncatingTail,
)
from GlyphsApp import Glyphs, GSComponent, Message
from mekkablue import mekkaObject, UpdateButton, makeWindowResizable
from mekkablue.geometry import transform


class PopulateAllBackgroundswithComponent(mekkaObject):
	prefDict = {
		"componentName": "a",
		"alignRight": 0,
		"replaceBackgrounds": 0,
	}

	def __init__(self):
		# Window 'self.w':
		windowWidth = 380
		windowHeight = 1  # Auto Layout grows the window to the required size
		# no minSize/maxSize: that keeps the window unresizable, and keeps the size limits
		# out of Auto Layout's way
		self.w = vanilla.FloatingWindow(
			(windowWidth, windowHeight),  # default window size
			"Populate Layer Backgrounds with Component",  # window title
			autosaveName=self.domain("mainwindow")  # stores last window position and width
		)

		# UI elements:
		inset = 15

		self.w.descriptionText = vanilla.TextBox("auto", "In selected glyphs, insert component in all layer backgrounds:", sizeStyle='small', selectable=True)

		self.w.text_1 = vanilla.TextBox("auto", "Add component:", sizeStyle='small')
		self.w.componentName = vanilla.EditText("auto", "a", sizeStyle='small', callback=self.SavePreferences)
		self.w.componentName.setToolTip("Name of the glyph that should be inserted as component in the background of all layers of the selected glyph(s).")
		self.w.updateButton = UpdateButton("auto", callback=self.update)
		self.w.updateButton.setToolTip("Guess the component name. Hold down OPTION to ignore the suffix.")

		self.w.alignRight = vanilla.CheckBox("auto", "Align with right edge of layer", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.alignRight.setToolTip("Right-aligns the component width with the layer width. Useful for the e in ae or oe, for example.")

		self.w.replaceBackgrounds = vanilla.CheckBox("auto", "Replace existing backgrounds", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.replaceBackgrounds.setToolTip("Deletes existing background content before it inserts the component. Recommended if you want to align selected nodes with the background.")

		# Run Button:
		self.w.runButton = vanilla.Button("auto", "Populate", callback=self.PopulateAllBackgroundswithComponentMain)
		self.w.runButton.setToolTip("Inserts the specified component in ALL layers of the current glyph(s).")
		self.w.setDefaultButton(self.w.runButton)

		self.w.alignButton = vanilla.Button("auto", "Align Nodes", callback=self.AlignNodesMain)
		self.w.alignButton.setToolTip("Aligns selected nodes with the (original) nodes in the background components. Only does this on the CURRENT layer.")

		self.w.nextMasterButton = vanilla.Button("auto", "Next Master", callback=self.NextMasterMain)
		self.w.nextMasterButton.setToolTip("Switches the current tab to the next master. Useful if you want to align the same nodes in every master.")

		self.w.status = vanilla.TextBox("auto", "🤖 Ready. 💬 See tooltips for help.", sizeStyle="small")
		self.w.status.setToolTip("Reports which glyph is being changed, and the result.")
		nsStatus = self.w.status.getNSTextField()
		nsStatus.setTextColor_(NSColor.tertiaryLabelColor())
		nsStatus.setLineBreakMode_(NSLineBreakByTruncatingTail)
		# the status line takes whatever width is left, and never widens the window:
		nsStatus.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		nsStatus.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)

		# checkboxes and square buttons do not resist vertical stretching by default; with
		# every control hugging vertically and no flexible gap in the chain, the window ends
		# up exactly as tall as Auto Layout needs. NSLayoutPriorityWindowSizeStayPut (500) is
		# the level at which a constraint starts outranking "keep the window size".
		for view in self.w.getNSWindow().contentView().subviews():
			view.setContentHuggingPriority_forOrientation_(NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationVertical)

		self.w.addAutoPosSizeRules(
			[
				"H:|-inset-[descriptionText]-inset-|",
				"H:|-inset-[text_1]-gap-[componentName]-gap-[updateButton(18)]-inset-|",
				"H:|-inset-[alignRight]-inset-|",
				"H:|-inset-[replaceBackgrounds]-inset-|",
				"H:|-inset-[status]-inset-|",
				"H:|-(>=inset)-[nextMasterButton(>=70)]-gap-[alignButton(>=70)]-gap-[runButton(>=70)]-inset-|",
				"V:|-gap-[descriptionText]-line-[componentName]-line-[alignRight]-line-[replaceBackgrounds]-inset-[status]-line-[runButton]-inset-|",
				"V:[updateButton(18)]",
				"V:[nextMasterButton]-inset-|",
				"V:[alignButton]-inset-|",
				# label and update button ride along with the text field:
				{"view1": self.w.text_1, "attribute1": "centerY", "view2": self.w.componentName, "attribute2": "centerY"},
				{"view1": self.w.updateButton, "attribute1": "centerY", "view2": self.w.componentName, "attribute2": "centerY"},
			],
			metrics={"inset": inset, "gap": 8, "line": 8},
		)

		makeWindowResizable(self.w)  # resizable horizontally only

		# Load Settings:
		self.LoadPreferences()

		# Open window and focus on it:
		self.w.open()
		self.w.makeKey()

	def update(self, sender):
		# check if Option key is pressed or not:
		optionKeyFlag = 524288
		optionKeyPressed = NSEvent.modifierFlags() & optionKeyFlag == optionKeyFlag

		# some predetermined guesses:
		betterGuesses = {
			"perthousand": "percent",
			"brokenbar": "bar",
			"daggerdbl": "dagger",
			"dollar": "S",
			"cent": "c",
			"Fhook": "florin",
			"endash": "hyphen",
			"emdash": "endash",
			"Eng": "N",
			"eng": "n",
			"thorn": "p",
			"Thorn": "I",
			"ae": "e",
			"oe": "e",
			"AE": "E",
			"OE": "E",
			"germandbls": "f",
			"Germandbls": "F",
		}

		thisFont = Glyphs.font
		if thisFont:
			if thisFont.selectedLayers:
				currentLayer = thisFont.selectedLayers[0]
				currentGlyph = currentLayer.parent

				# do predetermined guesses apply:
				if currentGlyph.name in betterGuesses:
					glyphName = betterGuesses[currentGlyph.name]
					self.w.componentName.set(glyphName)
					self.SavePreferences(sender)
					return True

				# check for the dot suffix:
				suffix = ""
				if "." in currentGlyph.name:
					offset = currentGlyph.name.find(".")
					suffix = currentGlyph.name[offset:]

				# if glyph info has components, take the base letter name:
				thisInfo = currentGlyph.glyphInfo
				if thisInfo and thisInfo.components:
					firstComponentName = thisInfo.components[0].name
					if firstComponentName:
						if not optionKeyPressed:  # hold down OPT to ignore suffix
							firstComponentName += suffix
						self.w.componentName.set(firstComponentName)
						self.SavePreferences(sender)
						return True

				# no first component found, so try same name without suffix:
				if suffix:
					self.w.componentName.set(currentGlyph.name[:offset])
					self.SavePreferences(sender)
					return True

		return False

	def NextMasterMain(self, sender=None):
		try:
			thisFont = Glyphs.font
			if thisFont:
				tab = thisFont.currentTab
				if tab:
					newMasterIndex = (tab.masterIndex + 1) % len(thisFont.masters)
					tab.setMasterIndex_(newMasterIndex)
		except Exception as e:
			# brings macro window to front and reports error:
			Glyphs.showMacroWindow()
			print("Error trying to switch to next master: %s" % e)
			import traceback
			print(traceback.format_exc())

	def PopulateAllBackgroundswithComponentMain(self, sender):
		lastItem = None
		try:

			# determine component:
			componentName = self.pref("componentName")
			if not componentName:
				self.setStatus("⚠️ No component name.")
				Message(title="Component Error", message="No component name specified. Please specify a valid glyph name.", OKButton=None)
			else:
				# determine frontmost font:
				thisFont = Glyphs.font
				if thisFont:
					# verify user input and selection:
					if not thisFont.glyphs[componentName]:
						self.setStatus(f"⚠️ No glyph called {componentName}.")
						Message(
							title="Component Name Error",
							message=u"There is no glyph called ‘%s’ in the frontmost font. Please specify a valid glyph name." % componentName,
							OKButton=None
						)
					elif not thisFont.selectedLayers:
						self.setStatus("⚠️ No glyphs selected.")
						Message(title="Selection Error", message="No glyphs are selected. Please select a glyph and try again.", OKButton=None)
					else:
						# brings macro window to front and clears its log:
						Glyphs.clearLog()
						# Glyphs.showMacroWindow()

						# go through all selected glyphs:
						self.setStatus("🛠️ Working…")
						glyphCount = 0
						for thisLayer in thisFont.selectedLayers:
							thisGlyph = thisLayer.parent
							if thisGlyph:
								lastItem = thisGlyph.name
								self.setStatus(f"🔠 {lastItem}")
								if thisGlyph.name == componentName:
									print("Skipping %s: cannot insert component of itself." % thisGlyph.name)
								else:
									glyphCount += 1
									numOfLayers = len(thisGlyph.layers)
									print("%s: adding %s as component in %i layer background%s." % (thisGlyph.name, componentName, numOfLayers, "s" if numOfLayers != 1 else ""))

									# go through all layers of each glyph:
									for glyphLayer in thisGlyph.layers:

										# delete existing background if user asked for it:
										if self.pref("replaceBackgrounds"):
											glyphLayer.background.clear()

										# add component:
										newComponent = GSComponent(componentName)
										glyphLayer.background.shapes.append(newComponent)

										# align right if user asked for it:
										if self.pref("alignRight"):

											# determine right edges:
											componentLayer = newComponent.componentLayer
											hShiftAmount = glyphLayer.width - componentLayer.width

											# layerBounds = glyphLayer.bounds
											# rightLayerEdge = layerBounds.origin.x + layerBounds.size.width
											# backgroundBounds = glyphLayer.background.bounds
											# rightBackgroundEdge = backgroundBounds.origin.x + backgroundBounds.size.width
											# hShiftAmount = rightLayerEdge - rightBackgroundEdge

											# move background component:
											newComponent.automaticAlignment = False
											hShift = transform(shiftX=hShiftAmount)
											hShiftMatrix = hShift.transformStruct()
											newComponent.applyTransform(hShiftMatrix)
						self.setStatus(f"✅ Added {componentName} to {glyphCount} glyph{'' if glyphCount == 1 else 's'}.")

			self.SavePreferences()

		except Exception as e:
			# brings macro window to front and reports error:
			self.setStatus(f"❌ Error at 🔠 {lastItem}" if lastItem else "❌ Error.")
			Glyphs.showMacroWindow()
			print("Populate All Backgrounds with Component Error: %s" % e)
			import traceback
			print(traceback.format_exc())

	def alignNodeWithNodeInOtherLayer(self, thisNode, otherLayer, tolerance=5, maxTolerance=80, alreadyTaken=[]):
		while tolerance < maxTolerance:
			try:
				# GLYPHS 3
				nearestNode = otherLayer.nodeAtPoint_excludeNodes_traverseComponents_ignoreLocked_tolerance_(thisNode.position, None, False, False, tolerance)
			except:
				# GLYPHS 2
				nearestNode = otherLayer.nodeAtPoint_excludeNodes_traversComponents_tollerance_(thisNode.position, None, False, tolerance)

			if nearestNode and (thisNode.type == nearestNode.type) and (nearestNode.position not in alreadyTaken):
				thisNode.position = nearestNode.position
				return True
			# else:
			# 	print tolerance
			# 	if nearestNode:
			# 		print "Type:", thisNode.type, nearestNode.type
			# 		print "Pos:", thisNode.position, nearestNode.position
			# 	else:
			# 		print "no Node", otherLayer.paths[0].nodes
			tolerance += 5
		return False

	def anchorWithNameFromAnchorList(self, anchorName, referenceAnchors):
		for thisAnchor in referenceAnchors:
			if thisAnchor.name == anchorName:
				return thisAnchor
		return None

	def syncAnchorPositionWithBackground(self, theseAnchorNames, thisLayer):
		# collect background anchors
		otherAnchorDict = {}
		for otherAnchor in thisLayer.background.anchorsTraversingComponents():
			otherAnchorDict[otherAnchor.name] = otherAnchor.position

		# move anchors in foreground
		if not otherAnchorDict:
			print("Anchors: could not find any anchors in components.")
			return 0
		else:
			count = 0
			for thisAnchorName in theseAnchorNames:
				otherAnchorPosition = otherAnchorDict[thisAnchorName]
				if otherAnchorPosition:
					thisAnchor = thisLayer.anchors[thisAnchorName]
					thisAnchor.position = otherAnchorPosition
					count += 1
			return count

	def alignNodesOnLayer(self, thisLayer):
		backgroundBackup = thisLayer.background.copy()
		for backgroundComponent in thisLayer.background.components:
			thisLayer.background.decomposeComponent_doAnchors_doHints_(backgroundComponent, False, False)

		alignedNodeCount = 0
		selectedNodeCount = 0
		appliedPositions = []

		for thisPath in thisLayer.paths:
			for thisNode in thisPath.nodes:
				if thisNode.selected:
					selectedNodeCount += 1
					if self.alignNodeWithNodeInOtherLayer(thisNode, thisLayer.background, alreadyTaken=appliedPositions):
						alignedNodeCount += 1
						appliedPositions.append(thisNode.position)

		thisLayer.background = backgroundBackup

		anchorsToAlign = []
		numberOfAnchorsMoved = 0
		for thisAnchor in thisLayer.anchors:
			if thisAnchor.selected:
				anchorsToAlign.append(thisAnchor.name)
		if anchorsToAlign:
			numberOfAnchorsMoved = self.syncAnchorPositionWithBackground(anchorsToAlign, thisLayer)

		return selectedNodeCount, alignedNodeCount, numberOfAnchorsMoved

	def AlignNodesMain(self, sender):
		thisFont = Glyphs.font  # frontmost font
		if not thisFont:
			self.setStatus("⚠️ No font open.")
			return
		lastItem = None
		try:
			self.setStatus("🛠️ Working…")
			selectedLayers = thisFont.selectedLayers  # active layers of selected glyphs
			# selection = selectedLayers[0].selection  # node selection in edit mode
			Glyphs.clearLog()  # clears log in Macro window

			for thisLayer in selectedLayers:
				thisGlyph = thisLayer.parent
				lastItem = thisGlyph.name
				self.setStatus(f"🔠 {lastItem}")
				# thisGlyph.beginUndo()  # undo grouping causes crashes
				selected, aligned, numberOfAnchorsMoved = self.alignNodesOnLayer(thisLayer)
				print("%s: aligned %i of %i selected nodes" % (thisGlyph.name, aligned, selected))
				print("%s: aligned %i of %i anchors." % (thisGlyph.name, numberOfAnchorsMoved, len(thisLayer.anchors)))
				# thisGlyph.endUndo()  # undo grouping causes crashes
			if thisFont.currentTab:  # update the Edit view, which draws the changed content live
				thisFont.currentTab.redraw()
				thisFont.currentTab.reflow()
			self.setStatus(f"✅ Aligned nodes in {len(selectedLayers)} glyph{'' if len(selectedLayers) == 1 else 's'}.")
		except Exception as e:
			self.setStatus(f"❌ Error at 🔠 {lastItem}" if lastItem else "❌ Error.")
			Glyphs.showMacroWindow()
			print("Align Nodes Error: %s" % e)
			import traceback
			print(traceback.format_exc())


PopulateAllBackgroundswithComponent()
