# MenuTitle: Kink Finder
__doc__ = """
Finds kinks in interpolation space, reports them in the Macro window and opens a new tab with affected glyphs. The HOI Dekink button (Glyphs 4 or later) additionally adds HOI intermediate points to the kinky nodes, with the same algorithm as HOI Dekinker, but with the acceptable max kink size as threshold.
"""

from math import hypot
import vanilla
from mekkablue import mekkaObject, setMacroDivider, UpdateButton, SteppingEditText, decimalFormatter, makeWindowResizable, scopeChoices, scopeFlags, newLineControlLayer, fontsInScope, glyphsInScope, fontFileName
from mekkablue.hoi import dekinkGlyph, selectHOINodes
from GlyphsApp import Glyphs, GSInstance, GSAnnotation, CIRCLE, GSSMOOTH, GSOFFCURVE, Message, subtractPoints
from AppKit import (
	NSLayoutConstraintOrientationHorizontal,
	NSLayoutConstraintOrientationVertical,
	NSLayoutPriorityDefaultHigh,
	NSLayoutPriorityDefaultLow,
	NSLayoutPriorityRequired,
	NSLayoutPriorityWindowSizeStayPut,
	NSTextAlignmentRight,
	NSColor,
)
from Foundation import NSPoint

tempMarker = "###DELETEME###"
nodeMarker = "⛔️"


def distanceBetweenPoints(node1, node2):
	return hypot(node1.x - node2.x, node1.y - node2.y)


def intersect(pointA, pointB, pointC, pointD):
	"""
	Returns an NSPoint of the intersection AB with CD,
	or None if there is no intersection.
	pointA, pointB: NSPoints representing the first line AB,
	pointC, pointD: NSPoints representing the second line CD.
	"""
	x1, y1 = pointA
	x2, y2 = pointB
	x3, y3 = pointC
	x4, y4 = pointD

	xtop = (x4 - x3) * (x2 * y1 - x1 * y2) - (x2 - x1) * (x4 * y3 - x3 * y4)
	ytop = (y1 - y2) * (x4 * y3 - x3 * y4) - (y3 - y4) * (x2 * y1 - x1 * y2)
	divisor = (y4 - y3) * (x2 - x1) - (y2 - y1) * (x4 - x3)
	if divisor == 0:
		return None  # parallel lines, or A and B (or C and D) coincide

	x = xtop / divisor
	y = ytop / divisor

	return NSPoint(x, y)


def orthogonalDistance(pivot, A, B):
	try:
		x, y = subtractPoints(A, B)
		pivot2 = NSPoint(pivot.x + y, pivot.y - x)
		intersection = intersect(pivot, pivot2, A, B)
		if intersection is None:
			return 0  # previous and next node in the same spot: no line to measure against
		return distanceBetweenPoints(intersection, pivot)
	except:
		import traceback
		print(traceback.format_exc())
		return 0


"""
g = Layer.parent
for i in range(0,105,5):
	inst = Font.instances[0]
	Font.instances[0].weightValue = 100.0+i
	l =	 glyphInterpolation(g.name, inst)
	p = l.paths[0]
	point = p.nodes[0]
	print i, orthogonalDistance(point.position, point.prevNode.position, point.nextNode.position)
"""


class KinkFinder(mekkaObject):
	prefDict = {
		"maxKinkSize": 0.9,
		"scope": 0,
		"exportingOnly": 1,
		"markKinks": 0,
		"reportAllMasters": 0,
		"findKinksWhere": 0,
		"restrictToAxis": "",
		"reportIncompatibilities": 0,
		"bringMacroWindowToFront": 0,
	}

	instances = None

	def __init__(self):
		# Window 'self.w':
		windowWidth = 520
		windowHeight = 1  # Auto Layout grows the window to the height the content needs
		self.w = vanilla.FloatingWindow(
			(windowWidth, windowHeight),  # default window size
			"Kink Finder",  # window title
			autosaveName=self.domain("mainwindow"),  # stores last window position and width
		)

		# UI elements:
		inset = 15
		self.w.descriptionText = vanilla.TextBox("auto", "Find glyphs where kinks between triplets appear in interpolation, and the kink exceeds the given threshold size.", sizeStyle='small', selectable=True)
		# the description wraps: it takes the width it is given instead of demanding one long line
		self.w.descriptionText.getNSTextField().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)

		formatter = decimalFormatter(0, fractionDigits=2)
		self.w.text_1 = vanilla.TextBox("auto", "Acceptable max kink size:", sizeStyle='small')
		self.w.maxKinkSize = SteppingEditText("auto", "3", sizeStyle='small', callback=self.SavePreferences, formatter=formatter)
		tooltipText = "Largest accepted kink, in units: how far a node is from the line between its neighbors."
		self.w.text_1.setToolTip(tooltipText)
		self.w.maxKinkSize.setToolTip(tooltipText)

		self.findKinksWhereOptions = (
			"between all masters, one axis at a time",
			"between all masters (false positives with 6+ masters)",
			"between adjacent masters only (single axis, 3+ masters)",
			"in all current active instances",
			"in all current active and inactive instances",
			"in masters instead (not in interpolations)",
		)
		self.w.findKinksWhereText = vanilla.TextBox("auto", "Find kinks", sizeStyle='small', selectable=True)
		self.w.findKinksWhere = vanilla.PopUpButton("auto", self.findKinksWhereOptions, sizeStyle='small', callback=self.SavePreferences)
		tooltipText = "Where to look: halfway between masters, in the font's instances, or in the master layers."
		self.w.findKinksWhereText.setToolTip(tooltipText)
		self.w.findKinksWhere.setToolTip(tooltipText)

		self.w.restrictToAxisText = vanilla.TextBox("auto", "Restrict to axis", sizeStyle='small', selectable=True)
		self.w.restrictToAxis = vanilla.ComboBox("auto", [], callback=self.SavePreferences, sizeStyle='small')
		self.w.restrictToAxis.getNSComboBox().setPlaceholderString_("all axes")
		tooltipText = "Tests only masters that differ along this axis. Fewer false positives; kinks are then on one axis, which HOI Dekink needs. Empty: all axes."
		self.w.restrictToAxisText.setToolTip(tooltipText)
		self.w.restrictToAxis.setToolTip(tooltipText)
		self.w.restrictToAxisUpdate = UpdateButton("auto", callback=self.updateAxes)
		self.w.restrictToAxisUpdate.setToolTip("Reloads the axis tags from the fonts in the scope.")

		self.w.scopeText = vanilla.TextBox("auto", "Scope", sizeStyle='small', selectable=True)
		self.w.scope = vanilla.PopUpButton("auto", scopeChoices(warn=(2, )), sizeStyle='small', callback=self.scopeChanged)
		tooltipText = "Which glyphs to test: the selection, or all glyphs of the frontmost font or of all open fonts."
		self.w.scopeText.setToolTip(tooltipText)
		self.w.scope.setToolTip(tooltipText)

		self.w.exportingOnly = vanilla.CheckBox("auto", "Ignore non-exporting glyphs", value=True, callback=self.SavePreferences, sizeStyle='small')
		self.w.exportingOnly.setToolTip("Skips glyphs that do not export. Selected glyphs are always tested.")

		self.w.markKinks = vanilla.CheckBox("auto", "Mark kinky nodes in first layer", value=True, callback=self.SavePreferences, sizeStyle='small')
		self.w.markKinks.setToolTip("Names kinky nodes with ⛔️ and the kink size; uses an annotation where no such node exists.")

		self.w.reportAllMasters = vanilla.CheckBox("auto", "Report with all masters per glyph", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.reportAllMasters.setToolTip("The tab shows one glyph per line, with all its master and brace layers.")

		self.w.reportIncompatibilities = vanilla.CheckBox("auto", "Also report incompatibilities", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.reportIncompatibilities.setToolTip("Warns about incompatible glyphs. Usually off, especially with bracket layers.")

		self.w.bringMacroWindowToFront = vanilla.CheckBox("auto", "Macro Window to front", value=True, callback=self.SavePreferences, sizeStyle='small')
		self.w.bringMacroWindowToFront.setToolTip("Brings the Macro Window with the detailed report to the front on every run.")

		self.w.progress = vanilla.ProgressBar("auto")
		self.w.progress.set(0)  # set progress indicator to zero

		self.w.status = vanilla.TextBox("auto", "🤖 Ready. 💬 See tooltips for help.", sizeStyle="small")
		self.w.status.getNSTextField().setTextColor_(NSColor.tertiaryLabelColor())
		self.w.status.setToolTip("Reports what the script is doing, and how it ended.")
		self.w.status.getNSTextField().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		self.w.status.getNSTextField().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)

		# HOI Dekink Button:
		self.w.hoiButton = vanilla.Button("auto", "HOI Dekink", callback=self.HOIDekink)
		self.w.hoiButton.setToolTip("Finds kinks, then adds HOI intermediate points to the kinky nodes, with the max kink size as threshold. Glyphs 4+.")
		self.w.hoiButton.enable(Glyphs.versionNumber >= 4)
		# Run Button:
		self.w.runButton = vanilla.Button("auto", "Open Tab", callback=self.KinkFinderMain)
		self.w.runButton.setToolTip("Finds kinks in interpolation and opens a tab with the affected glyphs.")
		self.w.setDefaultButton(self.w.runButton)

		# buttons stay as wide as their titles; the status line takes the leftover width
		for button in (self.w.hoiButton, self.w.runButton):
			nsButton = button.getNSButton()
			nsButton.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			nsButton.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)

		# checkboxes stretch vertically by default; with everything hugging, the window
		# ends up exactly as tall as the content
		for view in self.w.getNSWindow().contentView().subviews():
			view.setContentHuggingPriority_forOrientation_(NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationVertical)

		# labels are right-aligned and share the width of the widest one, so the fields line up:
		for label in (self.w.text_1, self.w.findKinksWhereText, self.w.restrictToAxisText, self.w.scopeText):
			nsLabel = label.getNSTextField()
			nsLabel.setAlignment_(NSTextAlignmentRight)
			nsLabel.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			nsLabel.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)

		self.w.addAutoPosSizeRules(
			[
				"H:|-inset-[descriptionText]-inset-|",
				"H:|-inset-[text_1]-gap-[maxKinkSize(60)]-(>=inset)-|",
				"H:|-inset-[findKinksWhereText]-gap-[findKinksWhere]-inset-|",
				"H:|-inset-[restrictToAxisText]-gap-[restrictToAxis]-gap-[restrictToAxisUpdate]-inset-|",
				"H:|-inset-[scopeText]-gap-[scope]-inset-|",
				"H:[exportingOnly]-(>=inset)-|",
				"H:|-inset-[markKinks]-gap-[reportAllMasters]-(>=inset)-|",
				"H:|-inset-[reportIncompatibilities]-gap-[bringMacroWindowToFront]-(>=inset)-|",
				"H:|-inset-[progress]-inset-|",
				"H:|-inset-[status]-gap-[hoiButton(>=90)]-gap-[runButton(>=100)]-inset-|",
				"V:[hoiButton]-inset-|",
				{"view1": self.w.status, "attribute1": "centerY", "view2": self.w.runButton, "attribute2": "centerY"},
				"V:|-gap-[descriptionText(28)]-headlineGap-[maxKinkSize]-row-[findKinksWhere]-row-[restrictToAxis]-row-[scope]-checkRow-[exportingOnly]-headlineGap-[markKinks]-checkRow-[reportIncompatibilities]-barGap-[progress(16)]-inset-[runButton]-inset-|",
				{"view1": self.w.text_1, "attribute1": "centerY", "view2": self.w.maxKinkSize, "attribute2": "centerY"},
				{"view1": self.w.findKinksWhereText, "attribute1": "centerY", "view2": self.w.findKinksWhere, "attribute2": "centerY"},
				{"view1": self.w.reportAllMasters, "attribute1": "centerY", "view2": self.w.markKinks, "attribute2": "centerY"},
				{"view1": self.w.bringMacroWindowToFront, "attribute1": "centerY", "view2": self.w.reportIncompatibilities, "attribute2": "centerY"},
				{"view1": self.w.restrictToAxisText, "attribute1": "centerY", "view2": self.w.restrictToAxis, "attribute2": "centerY"},
				{"view1": self.w.restrictToAxisUpdate, "attribute1": "centerY", "view2": self.w.restrictToAxis, "attribute2": "centerY"},
				{"view1": self.w.findKinksWhereText, "attribute1": "width", "view2": self.w.text_1, "attribute2": "width"},
				{"view1": self.w.restrictToAxisText, "attribute1": "width", "view2": self.w.text_1, "attribute2": "width"},
				{"view1": self.w.exportingOnly, "attribute1": "leading", "view2": self.w.scope, "attribute2": "leading"},
				{"view1": self.w.scopeText, "attribute1": "centerY", "view2": self.w.scope, "attribute2": "centerY"},
				{"view1": self.w.scopeText, "attribute1": "width", "view2": self.w.text_1, "attribute2": "width"},
			],
			metrics={"inset": inset, "gap": 8, "row": 6, "checkRow": 5, "headlineGap": 10, "barGap": 12},
		)

		makeWindowResizable(self.w)  # resizable horizontally only

		# Load Settings:
		self.LoadPreferences()
		self.updateAxes()

		# Open window and focus on it:
		self.w.open()
		self.w.makeKey()

	def updateUI(self, sender=None):
		# 0: between all masters, one axis at a time
		# 1: between all masters (false positives with 6+ masters)
		# 2: between adjacent masters only (single axis, 3+ masters)
		# 3: in all current active instances
		# 4: in all current active and inactive instances
		# 5: in masters instead (not in interpolations)

		if self.pref("findKinksWhere") == 5:
			self.w.markKinks.setTitle("Mark kinky nodes")
		else:
			self.w.markKinks.setTitle("Mark kinky nodes in first layer")

		# the axis restriction selects pairs of masters, so it applies to the first two options only:
		self.w.restrictToAxis.enable(self.pref("findKinksWhere") in (1, 2))
		self.w.restrictToAxisUpdate.enable(self.pref("findKinksWhere") in (1, 2))

		# non-exporting glyphs are only ignored when more than the selection is tested:
		self.w.exportingOnly.enable(self.pref("scope") > 0)

		if self.pref("scope") > 0:
			self.w.runButton.setTitle("Open Tab")
		else:
			self.w.runButton.setTitle("Find Kinks")


	def axisTagsInFont(self):
		"""Axis tags of the fonts in the scope, each once."""
		if Glyphs.versionNumber < 3:
			return []
		allFonts, allGlyphs, allMasters = scopeFlags(self.pref("scope"))
		tags = []
		for font in fontsInScope(allFonts):
			for axis in font.axes:
				if axis.axisTag not in tags:
					tags.append(axis.axisTag)
		return tags

	def scopeChanged(self, sender=None):
		self.SavePreferences()
		self.updateAxes()

	def updateAxes(self, sender=None):
		self.w.restrictToAxis.setItems(self.axisTagsInFont())

	def masterPairs(self, thisFont, betweenAdjacentMastersOnly, axisTag=None):
		"""
		Returns (index, index) pairs of masters to test between. If an axis tag is entered under
		Restrict to axis (or axisTag, if given), only masters that differ along that axis alone are paired.
		"""
		masterIndexes = range(len(thisFont.masters))
		if axisTag is None:
			axisTag = self.pref("restrictToAxis").strip()
		if not axisTag or Glyphs.versionNumber < 3:
			return [(i, j) for i in masterIndexes for j in masterIndexes if i < j and (abs(i - j) == 1 or not betweenAdjacentMastersOnly)]

		axes = [axis for axis in thisFont.axes if axis.axisTag == axisTag]
		if not axes:
			print(f"⚠️ {fontFileName(thisFont)} has no axis '{axisTag}', testing all axes.")
			return [(i, j) for i in masterIndexes for j in masterIndexes if i < j and (abs(i - j) == 1 or not betweenAdjacentMastersOnly)]
		axisId = axes[0].axisId

		# masters with the same coordinates on all other axes form a line along the chosen axis:
		lines = {}
		for index in masterIndexes:
			master = thisFont.masters[index]
			otherCoordinates = tuple(master.internalAxesValues[axis.axisId] for axis in thisFont.axes if axis.axisId != axisId)
			lines.setdefault(otherCoordinates, []).append(index)
		pairs = []
		for indexes in lines.values():
			indexes.sort(key=lambda index: thisFont.masters[index].internalAxesValues[axisId])
			for position, i in enumerate(indexes[:-1]):
				for j in indexes[position + 1:]:
					pairs.append((i, j))
					if betweenAdjacentMastersOnly:
						break
		return sorted(pairs)

	def kinkSizeForNode(self, kinkNode):
		# print "node nr.", kinkNode.index, "pos:", kinkNode.position, "handles:", kinkNode.prevNode.type, kinkNode.nextNode.type
		return orthogonalDistance(kinkNode.position, kinkNode.prevNode.position, kinkNode.nextNode.position)


	def glyphInterpolation(self, thisGlyphName, thisInstance):
		"""
		Yields a layer.
		"""
		try:
			# calculate interpolation:
			if Glyphs.versionNumber >= 3.2:
				interpolatedFont = thisInstance.interpolatedFontProxy
			else:
				interpolatedFont = thisInstance.interpolatedFontProxy()
			interpolatedLayer = interpolatedFont.glyphs[thisGlyphName].layers[0]

			# round to grid if necessary:
			if interpolatedLayer.paths:
				if interpolatedFont.gridLength == 1.0:
					interpolatedLayer.roundCoordinates()
				return interpolatedLayer
			else:
				return None
		except:
			import traceback
			print(traceback.format_exc())
			return None


	def buildInstance(self, name, interpolationDict, font):
		instance = GSInstance()
		if Glyphs.buildNumber > 3198:
			instance.exports = False
		else:
			instance.active = False
		instance.name = name
		instance.manualInterpolation = True
		instance.instanceInterpolations = interpolationDict
		if font:
			instance.setFont_(font)
		return instance


	def buildHalfWayInstances(self, thisFont):
		# 0: between all masters, one axis at a time
		# 1: between all masters (false positives with 6+ masters)
		# 2: between adjacent masters only (single axis, 3+ masters)
		# 3: in all current active instances
		# 4: in all current active and inactive instances
		# 5: in masters instead (not in interpolations)
		self.instances = []
		self.instanceAxisTags = {}  # instance name: axis tag, for the option one axis at a time
		findKinksWhere = self.pref("findKinksWhere")
		if findKinksWhere in (3, 4):
			for i, thisInstance in enumerate(thisFont.instances):
				if Glyphs.buildNumber > 3198:
					instanceIsExporting = thisInstance.exports
				else:
					instanceIsExporting = thisInstance.active
				if instanceIsExporting or findKinksWhere == 4:
					interpolationDict = thisInstance.instanceInterpolations
					instanceName = "%03i-%s-%s" % (i, thisInstance.name, tempMarker)
					testInstance = self.buildInstance(instanceName, interpolationDict, thisFont)
					self.instances.append(testInstance)
		elif findKinksWhere == 5:
			for i, m in enumerate(thisFont.masters):
				interpolationDict = {
					m.id: 1.0
				}
				instanceName = "%03i-%s" % (i, tempMarker)
				testInstance = self.buildInstance(instanceName, interpolationDict, thisFont)
				if Glyphs.versionNumber >= 3:  # GLYPHS 3
					testInstance.axes = m.axes
				self.instances.append(testInstance)
		else:
			betweenAdjacentMastersOnly = findKinksWhere == 2
			if findKinksWhere == 0:
				# all masters, repeated for every axis; each pair differs along one axis at most:
				axisTagForPair = {}
				for axis in (thisFont.axes if Glyphs.versionNumber >= 3 else ()):
					for pair in self.masterPairs(thisFont, False, axis.axisTag):
						axisTagForPair[pair] = axis.axisTag
				if not axisTagForPair:
					axisTagForPair = {pair: "" for pair in self.masterPairs(thisFont, False, "")}
				pairs = sorted(axisTagForPair)
			else:
				axisTagForPair = {}
				pairs = self.masterPairs(thisFont, betweenAdjacentMastersOnly)
			for i, j in pairs:
				master1 = thisFont.masters[i]
				master2 = thisFont.masters[j]
				interpolationDict = {
					master1.id: 0.5,
					master2.id: 0.5
				}
				instanceName = "%i-%i-%s" % (i, j, tempMarker)
				testInstance = self.buildInstance(instanceName, interpolationDict, thisFont)
				if (i, j) in axisTagForPair:
					self.instanceAxisTags[instanceName] = axisTagForPair[(i, j)]

				# disable other masters:
				disabledMasters = []
				for m in range(len(thisFont.masters)):
					if m != i and m != j:
						disabledMasters.append(thisFont.masters[m].name)
				if disabledMasters:
					disabledMasters = tuple(disabledMasters)
					testInstance.customParameters["Disable Masters"] = disabledMasters

				# collect the instance in self.instance:
				self.instances.append(testInstance)

		# report:
		print(f"Testing in {len(self.instances)} instance{'s' if len(self.instances) != 1 else ''}:")
		for i in self.instances:
			print("- %s" % i.name.replace(tempMarker, "").rstrip("-"))
		print()


	def cleanNodeNamesInGlyph(self, glyph, nodeMarker):
		for thisLayer in glyph.layers:
			# reset node names:
			for thisPath in thisLayer.paths:
				for thisNode in thisPath.nodes:
					if thisNode.name:
						if nodeMarker in thisNode.name:
							thisNode.setName_(None)

			# delete possible annotation circles:
			annotations = thisLayer.annotations
			if annotations:
				for i in range(len(annotations))[::-1]:
					thisAnnotation = annotations[i]
					if thisAnnotation.text and nodeMarker in thisAnnotation.text:
						del thisLayer.annotations[i]


	def addAnnotationAtPosition(self, layer, position, width=25.0):
		circle = GSAnnotation()
		circle.type = CIRCLE
		circle.position = position
		circle.width = width
		circle.text = nodeMarker
		layer.annotations.append(circle)


	def markNodeAtPosition(self, layer, position, nodeName):
		# first all green (smooth) points, then all blue points:
		for considerOnlySmooth in (True, False):
			for thisPath in layer.paths:
				for thisNode in thisPath.nodes:
					if (thisNode.connection == GSSMOOTH and considerOnlySmooth) or (thisNode.connection != GSSMOOTH and not considerOnlySmooth):
						if thisNode.position == position:
							thisNode.name = nodeName
							return

		# no node found in paths, kinky node is likely in a corner component:
		self.addAnnotationAtPosition(layer, position)


	def findKinksInFont(self, thisFont, hoi, allGlyphs):
		maxKink = self.prefFloat("maxKinkSize")
		kinkyGlyphNames = []
		kinkyLayers = []
		kinkyNodes = {}  # glyph name: set of (path index, node index)
		kinkyGlyphNamesPerAxis = {}  # axis tag: glyph names, for the option one axis at a time
		glyphsToProbe = glyphsInScope(thisFont, allGlyphs)

		# prepare instances:
		findKinksInMastersInstead = self.pref("findKinksWhere") == 5
		if not findKinksInMastersInstead:
			self.buildHalfWayInstances(thisFont)

			# instance for first layer:
			firstInstanceInterpolationDict = {
				thisFont.masters[0].id: 1.0
			}
			firstInstanceName = f"First Master-{tempMarker}"
			firstInstance = self.buildInstance(firstInstanceName, firstInstanceInterpolationDict, thisFont)
		else:
			firstInstance = None

		skippedGlyphNames = []
		numOfGlyphs = len(glyphsToProbe)
		for index, thisGlyph in enumerate(glyphsToProbe):
			# update progress bar:
			self.w.progress.set(int(100 * (float(index) / numOfGlyphs)))
			self.setStatus(f"🔠 {thisGlyph.name}")

			# skip glyph if not exporting:
			if not thisGlyph.export and self.pref("exportingOnly"):
				skippedGlyphNames.append(thisGlyph.name)
				continue

			# clean node markers if necessary:
			if self.pref("markKinks"):
				self.cleanNodeNamesInGlyph(thisGlyph, nodeMarker)

			# OPTION A: find kinks in MASTERS
			if findKinksInMastersInstead:
				for kinkLayer in thisGlyph.layers:
					if kinkLayer is None:
						continue
					if not (kinkLayer.associatedMasterId == kinkLayer.layerId or kinkLayer.isSpecialLayer):
						continue

					for pathIndex, kinkPath in enumerate(kinkLayer.paths):
						if not kinkPath:
							print("❌ Could not determine same path in glyph %s, master %s." % (thisGlyph.name, kinkLayer.name))
							continue

						lastIndex = len(kinkPath.nodes) - 1
						for nodeIndex, kinkNode in enumerate(kinkPath.nodes):
							if kinkNode.type == GSOFFCURVE:
								continue
							if kinkNode.connection != GSSMOOTH:
								continue
							if not kinkPath.closed and nodeIndex in (0, lastIndex):
								continue

							thisKink = self.kinkSizeForNode(kinkNode)
							if thisKink <= maxKink:
								continue

							if kinkLayer not in kinkyLayers:
								kinkyLayers.append(kinkLayer)
							kinkyNodes.setdefault(thisGlyph.name, set()).add((pathIndex, nodeIndex))

							print(
								"%s Kink in %s on layer '%s', path %i, node %i: %.1f units" %
								(nodeMarker, thisGlyph.name, kinkLayer.name, pathIndex, nodeIndex, thisKink)
							)
							if self.pref("markKinks"):
								kinkNode.name = "%.1f %s" % (thisKink, nodeMarker)

			# OPTION B: find kinks in INTERPOLATIONS
			else:
				if not thisGlyph.layers[0].paths:
					skippedGlyphNames.append(thisGlyph.name)
					continue

				firstLayer = self.glyphInterpolation(thisGlyph.name, firstInstance)
				if not firstLayer:
					print("⚠️ Could not determine primary layer of %s, most likely cause: no paths." % thisGlyph.name)
					continue

				kinkLayers = [self.glyphInterpolation(thisGlyph.name, i) for i in self.instances]
				instanceNames = [i.name.replace(tempMarker, "") for i in self.instances]
				instanceAxisTags = [self.instanceAxisTags.get(i.name) for i in self.instances]
				for pathIndex in range(len(firstLayer.paths)):
					thisPath = firstLayer.paths[pathIndex]
					nodeCount = len(thisPath.nodes)
					lastIndex = nodeCount - 1
					for nodeIndex in range(nodeCount):
						thisNode = thisPath.nodes[nodeIndex]

						if thisNode.type == GSOFFCURVE:
							continue
						if thisNode.connection != GSSMOOTH:
							continue
						if not thisPath.closed and nodeIndex in (0, lastIndex):
							continue

						thisNodeMaxKink = 0
						for kinkLayer, instanceName, instanceAxisTag in zip(kinkLayers, instanceNames, instanceAxisTags):
							if not kinkLayer:
								if self.pref("reportIncompatibilities"):
									print("⚠️ ERROR: Could not calculate interpolation for: %s (%s)" % (thisGlyph.name, instanceName))
								continue
							elif not thisGlyph.mastersCompatibleForLayers_((firstLayer, kinkLayer)):
								if self.pref("reportIncompatibilities"):
									print("⚠️ interpolation incompatible for glyph %s: %s (most likely cause: cap or corner components, bracket layers)" % (thisGlyph.name, instanceName))
									print(firstLayer, firstLayer.shapes, firstLayer.anchors)
									print(kinkLayer, kinkLayer.shapes, kinkLayer.anchors)
								continue

							kinkNode = kinkLayer.paths[pathIndex].nodes[nodeIndex]
							thisKink = self.kinkSizeForNode(kinkNode)
							if thisKink > maxKink:
								kinkyGlyphNames.append(thisGlyph.name)
								if instanceAxisTag is not None:
									axisGlyphNames = kinkyGlyphNamesPerAxis.setdefault(instanceAxisTag, [])
									if thisGlyph.name not in axisGlyphNames:
										axisGlyphNames.append(thisGlyph.name)
								kinkyNodes.setdefault(thisGlyph.name, set()).add((pathIndex, nodeIndex))
								print(
									"%s Kink in %s between masters %s, path %i, node %i: %.1f units (%.1f, %.1f)" % (
										nodeMarker, thisGlyph.name, " and ".join(instanceName.split("-")[:2]),
										pathIndex, nodeIndex, thisKink, thisNode.x, thisNode.y
									)
								)
								if self.pref("markKinks"):
									if thisKink > thisNodeMaxKink:
										thisNodeMaxKink = thisKink
									nodeName = "%.1f %s" % (thisNodeMaxKink, nodeMarker)
									self.markNodeAtPosition(thisGlyph.layers[0], thisNode.position, nodeName)

							elif self.pref("markKinks"):
								thisNode.setName_(None)

		# Progress bar 100%
		self.w.progress.set(100.0)

		if skippedGlyphNames:
			print("\nSkipped %i glyphs:\n%s" % (len(skippedGlyphNames), ", ".join(skippedGlyphNames)))
		uniqueKinkyGlyphNames = set(kinkyGlyphNames)

		# HOI Dekink: apply the HOI Dekinker algorithm to the kinky nodes
		hoiCount = 0
		if hoi and kinkyNodes:
			self.setStatus("🛠️ Adding HOI intermediate points…")
			appVersion = int(Glyphs.versionNumber)
			if thisFont.formatVersion < appVersion:
				print(f"☑️ Font Info → Document → File format version was {thisFont.formatVersion}, setting it to {appVersion} for HOI.")
				thisFont.formatVersion = appVersion
			stats = {"spans": 0, "nodesWithHOI": 0}
			dekinkedGlyphNames = []
			print("\nHOI Dekink:")
			thisFont.disableUpdateInterface()
			try:
				for glyphName, nodeIndexes in kinkyNodes.items():
					self.setStatus(f"🔠 {glyphName}")
					count, skipped = dekinkGlyph(thisFont.glyphs[glyphName], thisFont.axes, stats, threshold=maxKink, nodeFilter=nodeIndexes)
					hoiCount += count
					if count:
						dekinkedGlyphNames.append(glyphName)
			finally:
				thisFont.enableUpdateInterface()
				if thisFont.currentTab:  # update the Edit view, which draws the changed content live
					thisFont.currentTab.redraw()
					thisFont.currentTab.reflow()
			selectHOINodes(thisFont, dekinkedGlyphNames)
			print(f"Added {hoiCount} HOI intermediate point{'s' if hoiCount != 1 else ''} in {len(dekinkedGlyphNames)} glyph{'s' if len(dekinkedGlyphNames) != 1 else ''}.")
			Glyphs.showNotification("Kink Finder", f"Added {hoiCount} HOI intermediate points. Details in Macro Window.")

		# a single glyph reports in the status line instead of a dialog:
		singleGlyph = len(glyphsToProbe) == 1
		if hoi and kinkyNodes:
			self.setStatus(f"✅ Added {hoiCount} HOI intermediate point{'s' if hoiCount != 1 else ''}.")
		elif kinkyNodes:
			self.setStatus(f"✅ Found kinks in {len(kinkyNodes)} glyph{'s' if len(kinkyNodes) != 1 else ''}.")
		else:
			if singleGlyph:
				self.setStatus(f"✅ No kinks found in {glyphsToProbe[0].name}.")
			else:
				self.setStatus("✅ No kinks found.")

		if self.pref("reportAllMasters") and kinkyNodes:
			# one glyph per line, followed by all its interpolating layers; with one axis at a time,
			# each group starts with a line with the axis tag, and an empty line separates the groups:
			groups = list(kinkyGlyphNamesPerAxis.items()) if kinkyGlyphNamesPerAxis else [("", list(kinkyNodes))]
			lines = []
			for axisTag, glyphNames in groups:
				if lines:
					lines.append([])
				if axisTag:
					lines.append(self.textLayers(thisFont, f"{axisTag}:"))
				for glyphName in glyphNames:
					lines.append([layer for layer in thisFont.glyphs[glyphName].layers if layer.isMasterLayer or layer.isBraceLayer])
			reportLayers = []
			for index, line in enumerate(lines):
				if index:
					reportLayers.append(newLineControlLayer())
				reportLayers += line
			kinkyTab = thisFont.newTab()
			kinkyTab.layers = reportLayers
		elif kinkyLayers:
			kinkyTab = thisFont.newTab()
			kinkyTab.layers = kinkyLayers
		elif uniqueKinkyGlyphNames:
			if kinkyGlyphNamesPerAxis:
				# one block per axis: the tag, a newline, the glyphs, and an empty line before the next block
				tabText = "\n\n".join(f"{axisTag}:\n/" + "/".join(glyphNames) if axisTag else "/" + "/".join(glyphNames) for axisTag, glyphNames in kinkyGlyphNamesPerAxis.items())
			else:
				tabText = "/" + "/".join(uniqueKinkyGlyphNames)
			thisFont.newTab(tabText)
		elif not singleGlyph:
			Message(
				title="No Kinks Found 🎉",
				message="Could not find any kinks larger than %.1f units in %s of %s. Congratulations!" % (
					maxKink,
					"master layers" if findKinksInMastersInstead else "interpolations",
					thisFont.familyName,
				),
				OKButton="🥂 Cheers!",
			)


	def textLayers(self, thisFont, text):
		"""Layers of the current master that spell out the text, skipping characters the font has no glyph for."""
		layers = []
		for character in text:
			glyphInfo = Glyphs.glyphInfoForUnicode(ord(character))
			glyph = thisFont.glyphs[glyphInfo.name] if glyphInfo else None
			if glyph:
				layers.append(glyph.layers[thisFont.selectedFontMaster.id])
		return layers

	def HOIDekink(self, sender):
		self.KinkFinderMain(sender, hoi=True)

	def KinkFinderMain(self, sender, hoi=False):
		try:
			self.setStatus("🛠️ Looking for kinks…")
			self.SavePreferences()

			# brings macro window to front and clears its log:
			Glyphs.clearLog()
			if self.pref("bringMacroWindowToFront"):
				setMacroDivider(0.1)
				Glyphs.showMacroWindow()

			# Turn on node labels if nodes are to  be marked:
			if self.pref("markKinks"):
				Glyphs.defaults["showNodeNames"] = True

			# query user settings:
			allFonts, allGlyphs, allMasters = scopeFlags(self.pref("scope"))
			fonts = fontsInScope(allFonts)
			if not fonts:
				Message(title="No Font Open", message="The script requires a font. Open a font and run the script again.", OKButton=None)
				return
			for thisFont in fonts:
				print(f"📄 {fontFileName(thisFont)}")
				self.findKinksInFont(thisFont, hoi, allGlyphs)

		except Exception as e:
			# brings macro window to front and reports error:
			Glyphs.showMacroWindow()
			self.setStatus("❌ Error. See Macro Window.")
			print("Kink Finder Error: %s" % e)
			import traceback
			print(traceback.format_exc())


KinkFinder()
