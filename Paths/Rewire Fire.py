# MenuTitle: Rewire Fire
__doc__ = """
Finds, selects and marks duplicate coordinates. Two nodes on the same position typically can be rewired with Reconnect Nodes.
"""

import vanilla
from AppKit import NSLayoutConstraintOrientationVertical, NSLayoutPriorityWindowSizeStayPut
from Foundation import NSPoint, NSIntersectsRect
from GlyphsApp import Glyphs, GSAnnotation, GSOFFCURVE, CIRCLE, Message, distance
from mekkablue import mekkaObject


def isOnLine(p1, p2, p3, threshold=2.01**0.5):
	"""
	Returns True if p3 is on and within p1-p2.
	And not off more than threshold.
	"""
	x1, y1 = p1.x, p1.y
	x2, y2 = p2.x, p2.y
	x3, y3 = p3.x, p3.y

	dx = x2 - x1
	dy = y2 - y1
	d2 = dx**2 + dy**2
	nx = ((x3 - x1) * dx + (y3 - y1) * dy) / d2
	offset = distance(p3, NSPoint(dx * nx + x1, dy * nx + y1))
	if offset < threshold:
		if 0.0 < nx < 1.0:
			return True

	return False


class RewireFire(mekkaObject):
	prefDict = {
		"setFireToNode": 1,
		"dynamiteForOnSegment": 1,
		"tolerateZeroSegments": 0,
		"includeNonExporting": 1,
		"shouldSelect": 1,
		"reuseTab": 1,
		"allFonts": 0,
		"verbose": 0,
	}

	duplicateMarker = "🔥"
	onSegmentMarker = "🧨"

	def __init__(self):
		# Window 'self.w':
		windowWidth = 400
		windowHeight = 1  # Auto Layout grows the window to the height the content needs
		self.w = vanilla.FloatingWindow(
			(windowWidth, windowHeight),  # default window size
			f"{self.duplicateMarker} Rewire Fire {self.onSegmentMarker}",  # window title
			autosaveName=self.domain("mainwindow")  # stores last window position
		)

		# UI elements:
		inset = 15

		self.w.descriptionText = vanilla.TextBox("auto", "Finds candidates for rewiring with Reconnect Nodes.", sizeStyle='small', selectable=True)

		self.w.setFireToNode = vanilla.CheckBox("auto", f"Mark duplicate nodes with fire emoji {self.duplicateMarker}", value=True, callback=self.SavePreferences, sizeStyle='small')
		self.w.setFireToNode.setToolTip("Finds different on-curve nodes that share the same coordinates. Emoji will be added as a node name. Node names may disappear after reconnection and path cleanup.")

		self.w.tolerateZeroSegments = vanilla.CheckBox("auto", "Tolerate duplicate if it is neighboring node (OTVar)", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.tolerateZeroSegments.setToolTip("If node coordinates within the same segment share the same coordinates, they will not be marked with a fire emoji. Makes sense in variable fonts, where segments need to disappear in a point in one master.")

		# DISABLED
		# self.w.markWithCircle = vanilla.CheckBox("auto", "Circle duplicate coordinates with annotation ⭕️", value=False, callback=self.SavePreferences, sizeStyle='small')
		# self.w.markWithCircle.setToolTip("Circle annotations remain after reconnecting the nodes.")

		self.w.dynamiteForOnSegment = vanilla.CheckBox("auto", f"Mark nodes on top of line segments with dynamite emoji {self.onSegmentMarker}", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.dynamiteForOnSegment.setToolTip("Finds on-curve nodes that are located on line segments between (other) two on-curve nodes. Emoji will be added as a node name. Node names may disappear after reconnection and path cleanup.")

		self.w.shouldSelect = vanilla.CheckBox("auto", "Select nodes for rewiring on affected glyph layers", value=True, callback=self.SavePreferences, sizeStyle='small')
		self.w.shouldSelect.setToolTip("If nodes are found, will reset the layer selection and select only the affected nodes. In the best case, you should be able to right-click, hold down the Opt (Alt) key, and choose Reconnect Nodes on All Masters from the context menu.")

		self.w.includeNonExporting = vanilla.CheckBox("auto", "Include non-exporting glyphs", value=True, callback=self.SavePreferences, sizeStyle='small')
		self.w.includeNonExporting.setToolTip("Also check in glyphs that are not set to export. Recommended if you have modular components in the font.")
		self.w.reuseTab = vanilla.CheckBox("auto", "Reuse current tab", value=True, callback=self.SavePreferences, sizeStyle='small')
		self.w.reuseTab.setToolTip("If enabled, will only open a new tab if there is none open yet. Otherwise will always open a new tab.")

		self.w.verbose = vanilla.CheckBox("auto", "Verbose reporting in Macro Window (slow)", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.verbose.setToolTip("If enabled, will report extensively in Window > Macro Panel. Useful for debugging.")

		self.w.allFonts = vanilla.CheckBox("auto", "⚠️ Work through ALL open fonts", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.allFonts.setToolTip("If enabled, will look in all currently opened fonts.")

		self.w.progress = vanilla.ProgressBar("auto")
		self.w.progress.set(0)  # set progress indicator to zero

		self.w.statusText = vanilla.TextBox("auto", "🤖 Ready. 💬 See tooltips for help.", sizeStyle='small', selectable=True)

		# Run Button:
		self.w.runButton = vanilla.Button("auto", "Fire", callback=self.RewireFireMain)
		self.w.runButton.setToolTip("Finds nodes that are candidates for rewiring and marks or selects them.")
		self.w.setDefaultButton(self.w.runButton)

		# checkboxes stretch vertically by default; with everything hugging, the window
		# ends up exactly as tall as the content
		for view in self.w.getNSWindow().contentView().subviews():
			view.setContentHuggingPriority_forOrientation_(NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationVertical)

		self.w.addAutoPosSizeRules(
			[
				"H:|-inset-[descriptionText]-inset-|",
				"H:|-inset-[setFireToNode]-(>=inset)-|",
				"H:|-indent-[tolerateZeroSegments]-(>=inset)-|",
				"H:|-inset-[dynamiteForOnSegment]-(>=inset)-|",
				"H:|-inset-[shouldSelect]-(>=inset)-|",
				"H:|-inset-[includeNonExporting]-gap-[reuseTab]-(>=inset)-|",
				"H:|-inset-[verbose]-(>=inset)-|",
				"H:|-inset-[allFonts]-(>=inset)-|",
				"H:|-inset-[progress]-inset-|",
				"H:|-inset-[statusText]-(>=gap)-[runButton(>=70)]-inset-|",
				"V:|-inset-[descriptionText]-row-[setFireToNode]-checkRow-[tolerateZeroSegments]-checkRow-[dynamiteForOnSegment]-checkRow-[shouldSelect]-checkRow-[includeNonExporting]-checkRow-[verbose]-checkRow-[allFonts]-barGap-[progress(16)]-inset-[runButton]-inset-|",
				{"view1": self.w.reuseTab, "attribute1": "centerY", "view2": self.w.includeNonExporting, "attribute2": "centerY"},
				{"view1": self.w.statusText, "attribute1": "centerY", "view2": self.w.runButton, "attribute2": "centerY"},
			],
			metrics={"inset": inset, "indent": inset + 16, "gap": 8, "row": 8, "checkRow": 5, "barGap": 12},
		)

		# Load Settings:
		self.LoadPreferences()

		# Open window and focus on it:
		self.w.open()
		self.w.makeKey()

	def updateUI(self, sender=None):
		anyOptionSelected = self.w.setFireToNode.get() or self.w.dynamiteForOnSegment.get()
		self.w.runButton.enable(anyOptionSelected)
		# self.w.reuseTab.enable(self.w.openTabWithAffectedLayers.get())
		self.w.tolerateZeroSegments.enable(self.w.setFireToNode.get())

	def circleInLayerAtPosition(self, layer, position, width=25.0):
		circle = GSAnnotation()
		circle.type = CIRCLE
		circle.position = position
		circle.width = width
		layer.annotations.append(circle)

	def findNodesOnLines(self, layer, dynamiteForOnSegment=True, shouldSelect=True, verbose=False):
		affectedNodes = []

		# find line segments:
		for p in layer.paths:
			if p.closed:
				firstPathBounds = p.bounds
				for n1 in p.nodes:
					n2 = n1.nextNode
					if n2 and n1.type != GSOFFCURVE and n2.type != GSOFFCURVE:
						p1 = n1.position
						p2 = n2.position

						# make sure it is not a zero-lenth segment:
						if p1 != p2:

							# find other nodes that are exactly on the line segment:
							for pp in layer.paths:
								secondPathBounds = pp.bounds
								if pp.closed and NSIntersectsRect(firstPathBounds, secondPathBounds):
									for n3 in pp.nodes:
										if n3 != n1 and n3 != n2 and n3.type != GSOFFCURVE:
											p3 = n3.position
											# find projection with threshold:
											if isOnLine(p1, p2, p3):
												affectedNodes.append(n3)

		if affectedNodes:
			thisGlyph = layer.parent
			if verbose:
				print()
				print(f"🔠 {thisGlyph.name}, layer ‘{layer.name}’: {len(affectedNodes)} nodes on line segments")
				for node in affectedNodes:
					print(f"   {self.onSegmentMarker} x {node.x}, y {node.y}")

			for n3 in affectedNodes:
				if dynamiteForOnSegment:
					n3.name = self.onSegmentMarker
				if shouldSelect:
					layer.selection.append(n3)
			return True
		else:
			return False

	def findDuplicates(self, thisLayer, setFireToNode=True, markWithCircle=False, shouldSelect=True, tolerateZeroSegments=False, verbose=False):
		allCoordinates = []
		duplicateCoordinates = []
		for thisPath in thisLayer.paths:
			if not thisPath.closed:
				continue
			for thisNode in thisPath.nodes:
				if thisNode.type == GSOFFCURVE:
					continue
				if thisNode.position in allCoordinates:
					if not tolerateZeroSegments or thisNode.position not in (thisNode.nextNode.position, thisNode.prevNode.position):
						# select node:
						if shouldSelect and thisNode not in thisLayer.selection:
							thisLayer.selection.append(thisNode)
						duplicateCoordinates.append(thisNode.position)
						if setFireToNode:
							thisNode.name = self.duplicateMarker
				else:
					allCoordinates.append(thisNode.position)
					if thisNode.name == self.duplicateMarker:
						thisNode.setName_(None)

		if duplicateCoordinates:
			thisGlyph = thisLayer.parent
			if verbose:
				print()
				print(f"🔠 {thisGlyph.name}, layer ‘{thisLayer.name}’: {len(duplicateCoordinates)} duplicates")
				for dupe in duplicateCoordinates:
					print(f"   {self.duplicateMarker} x {dupe.x}, y {dupe.y}")

			# if markWithCircle:
			# 	coords = set([(p.x,p.y) for p in duplicateCoordinates])
			# 	for dupeCoord in coords:
			# 		x,y = dupeCoord
			# 		self.circleInLayerAtPosition(thisLayer, NSPoint(x,y))

			return True

		else:
			return False

	def RewireFireMain(self, sender):
		try:
			Glyphs.clearLog()

			# update settings to the latest user input:
			self.SavePreferences()

			includeNonExporting = self.pref("includeNonExporting")
			setFireToNode = self.pref("setFireToNode")
			shouldSelect = self.pref("shouldSelect")
			dynamiteForOnSegment = self.pref("dynamiteForOnSegment")
			tolerateZeroSegments = self.pref("tolerateZeroSegments")
			verbose = self.pref("verbose")
			# markWithCircle = self.pref("markWithCircle")

			if len(Glyphs.fonts) == 0:
				Message(
					title="No font open",
					message="This script requires at least one font open.",
					OKButton="Meh",
				)
				return

			if self.pref("allFonts"):
				theseFonts = Glyphs.fonts
			else:
				theseFonts = (Glyphs.font, )

			totalCountAffectedLayers = 0
			totalCountExaminedGlyphs = 0
			for fontIndex, thisFont in enumerate(theseFonts):
				print(f"🌟 Rewire Fire Report for {thisFont.familyName}")
				if thisFont.filepath:
					print(thisFont.filepath)
				else:
					print("⚠️ Warning: file has not been saved yet.")

				affectedLayers = []
				numGlyphs = float(len(thisFont.glyphs))

				for i, thisGlyph in enumerate(thisFont.glyphs):
					fontSector = 100 / len(theseFonts)
					self.w.progress.set(int(fontIndex * fontSector + i / numGlyphs * fontSector))
					self.w.statusText.set(f"🔠 {thisGlyph.name} 📄 {fontIndex + 1}")

					if thisGlyph.export or includeNonExporting:
						for thisLayer in thisGlyph.layers:
							if thisLayer.isMasterLayer or thisLayer.isSpecialLayer:
								# reset selection if necessary:
								if shouldSelect:
									thisLayer.selection = None

								# mark and select duplicate nodes:
								if setFireToNode and self.findDuplicates(thisLayer, shouldSelect=shouldSelect, tolerateZeroSegments=tolerateZeroSegments, verbose=verbose):
									affectedLayers.append(thisLayer)

								# mark and select nodes on line segments:
								if dynamiteForOnSegment and self.findNodesOnLines(thisLayer, shouldSelect=shouldSelect, verbose=verbose):
									if thisLayer not in affectedLayers:
										affectedLayers.append(thisLayer)

				if affectedLayers:
					# opens new Edit tab:
					if thisFont.currentTab and self.pref("reuseTab"):
						thisFont.currentTab.layers = affectedLayers
					else:
						newTab = thisFont.newTab()
						newTab.layers = affectedLayers

				totalCountAffectedLayers += len(affectedLayers)
				totalCountExaminedGlyphs += len(thisFont.glyphs)

			if totalCountAffectedLayers == 0:
				Message(
					title="Rewire Fire: All Good",
					message=f"Could not find any nodes for rewiring in a total of {totalCountExaminedGlyphs} glyphs in {len(theseFonts)} font{'s' if len(theseFonts) > 1 else ''} examined.",
					OKButton="😇 Cool",
				)
			else:
				Message(
					title="Rewire Fire found issues",
					message=f"Found issues on {totalCountAffectedLayers} layers in a total of {totalCountExaminedGlyphs} glyphs in {len(theseFonts)} font{'s' if len(theseFonts) > 1 else ''} examined.",
					OKButton=None,
				)

			self.w.progress.set(0)
			self.w.statusText.set("✅ Done.")

			self.w.close()  # delete if you want window to stay open
			if thisFont.currentTab:  # update the Edit view, which draws the changed content live
				thisFont.currentTab.redraw()
				thisFont.currentTab.reflow()
		except Exception as e:
			# brings macro window to front and reports error:
			Glyphs.showMacroWindow()
			print(f"Rewire Fire Error: {e}")
			import traceback
			print(traceback.format_exc())


RewireFire()
