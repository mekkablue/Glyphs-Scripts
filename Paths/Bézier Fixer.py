# MenuTitle: Bézier Fixer
__doc__ = """
Small floating panel combining three curve cleanup steps for the selected glyphs: Tunnify (balances handle distribution), Realign BCPs (fixes out-of-sync handles of smooth nodes), and Harmonize (G2 continuity at smooth nodes). See the tooltips in the UI for details.
"""

import math
import vanilla
from AppKit import NSColor, NSLayoutConstraintOrientationHorizontal, NSLayoutPriorityDefaultHigh, NSLayoutPriorityDefaultLow, NSLayoutPriorityRequired, NSTextAlignmentLeft, NSWindowStyleMaskResizable
from Foundation import NSPoint
from GlyphsApp import Glyphs, GSSMOOTH, GSOFFCURVE, GSCURVE, Message, UPDATEINTERFACE
from mekkablue import mekkaObject

# ---------------------------------------------------------------------------
# Selection helper: when a set of selected nodes is passed to the layer
# functions, only segments/nodes that touch the selection are processed.
# selectedNodes=None means "no restriction, process the whole layer".
# ---------------------------------------------------------------------------


def nodesInSelection(selectedNodes, *nodes):
	"""True if the operation may proceed: either unrestricted (None) or at
	least one of the involved nodes is part of the selection."""
	if selectedNodes is None:
		return True
	return any(n in selectedNodes for n in nodes)


# ---------------------------------------------------------------------------
# Realign: fixes out-of-sync BCPs of smooth nodes.
# Algorithm: mekkablue Realign BCPs / RealignHandles.
# ---------------------------------------------------------------------------


def closestPointOnLine(P, A, B):
	AB = NSPoint(B.x - A.x, B.y - A.y)
	AP = NSPoint(P.x - A.x, P.y - A.y)
	dotProduct = AB.x * AP.x + AB.y * AP.y
	ABsquared = AB.x**2 + AB.y**2
	if ABsquared == 0.0:
		return NSPoint(P.x, P.y)  # A and B coincide: no line to project onto
	t = dotProduct / ABsquared
	return NSPoint(A.x + t * AB.x, A.y + t * AB.y)


def ortho(n1, n2):
	xDiff = n1.x - n2.x
	yDiff = n1.y - n2.y
	# must not have the same coordinates, and either vertical or horizontal:
	if xDiff != yDiff and xDiff * yDiff == 0.0:
		return True
	return False


def triplet(n1, n2, n3):
	return (*n1.position, *n2.position, *n3.position)


def realignLayer(layer, selectedNodes=None):
	handleCount = 0
	for p in layer.paths:
		for n in p.nodes:
			if n.connection != GSSMOOTH:
				continue
			nn, pn = n.nextNode, n.prevNode
			if not nodesInSelection(selectedNodes, n, nn, pn):
				continue
			if all((nn.type == GSOFFCURVE, pn.type == GSOFFCURVE)):
				# surrounding points are BCPs
				smoothen, center, opposite = None, None, None
				for handle in (nn, pn):
					if ortho(handle, n):
						center = n
						opposite = handle
						smoothen = nn if nn != handle else pn
						oldPos = triplet(smoothen, center, opposite)
						p.setSmooth_withCenterNode_oppositeNode_(smoothen, center, opposite)
						if oldPos != triplet(smoothen, center, opposite):
							handleCount += 1
						break
				if smoothen == center == opposite is None:
					oldPos = triplet(n, nn, pn)
					n.position = closestPointOnLine(n.position, nn, pn)
					if oldPos != triplet(n, nn, pn):
						handleCount += 1
			elif n.type != GSOFFCURVE and (nn.type, pn.type).count(GSOFFCURVE) == 1:
				# only one of the surrounding points is a BCP
				center = n
				if nn.type == GSOFFCURVE:
					smoothen, opposite = nn, pn
				elif pn.type == GSOFFCURVE:
					smoothen, opposite = pn, nn
				else:
					continue  # should never occur
				oldPos = triplet(smoothen, center, opposite)
				p.setSmooth_withCenterNode_oppositeNode_(smoothen, center, opposite)
				if oldPos != triplet(smoothen, center, opposite):
					handleCount += 1
	return handleCount


# ---------------------------------------------------------------------------
# Tunnify: balances the handle distribution of curve segments.
# A full (100%) Tunnify puts both handles at the *same* ratio along their
# respective on-curve→intersection lines. That is what makes the line
# through the handles parallel to the line through the on-curve points:
#     b = a + r * (I - a), c = d + r * (I - d)  ⟹  c - b = (1 - r) * (d - a)
# The remaining freedom, the ratio r itself, is chosen so that the curve
# still passes as closely as possible through the original point at t=0.5,
# i.e. the segment keeps its shape while the handles get balanced.
# strength (0.5–1.0) blends between the original handles (0.0) and the
# fully tunnified handles (1.0), e.g. 0.6 = 60% of a full Tunnify.
# ---------------------------------------------------------------------------


def segmentMaxHandle(a, b, c, d):
	"""
	Intersection of segments a-b and c-d with zero-handle fix.
	a, b, c, d are GSNode. Returns NSPoint or None.
	"""
	pa, pb, pc, pd = a.position, b.position, c.position, d.position

	# Zero-handle fixes
	if pa.x == pb.x and pa.y == pb.y:
		pb = pc
	if pc.x == pd.x and pc.y == pd.y:
		pc = pb

	x1, y1 = pa.x, pa.y
	x2, y2 = pb.x, pb.y
	x3, y3 = pc.x, pc.y
	x4, y4 = pd.x, pd.y

	den = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
	if den == 0:
		return None

	t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / den
	u = ((x1 - x3) * (y1 - y2) - (y1 - y3) * (x1 - x2)) / den

	if 0.0 <= t and u <= 1.0:
		return NSPoint(x1 + t * (x2 - x1), y1 + t * (y2 - y1))
	return None


def bezierPoint(a, b, c, d, t):
	"""Point on a cubic Bézier curve at parameter t. a, b, c, d are NSPoint."""
	x = (1 - t)**3 * a.x + 3 * (1 - t)**2 * t * b.x + 3 * (1 - t) * t**2 * c.x + t**3 * d.x
	y = (1 - t)**3 * a.y + 3 * (1 - t)**2 * t * b.y + 3 * (1 - t) * t**2 * c.y + t**3 * d.y
	return NSPoint(x, y)


def distance(p1, p2):
	return math.sqrt((p2.x - p1.x)**2 + (p2.y - p1.y)**2)


def mixPoints(p1, p2, t):
	"""Point at percentage t (0.0–1.0) between p1 and p2."""
	return NSPoint(p1.x + (p2.x - p1.x) * t, p1.y + (p2.y - p1.y) * t)


def tunnifiedHandles(a, d, intersection, ratio):
	"""
	Both handles at the same ratio along a→intersection and d→intersection.
	Equal ratios are what makes the handle line b→c parallel to the on-curve
	line a→d, because c - b = (1 - ratio) * (d - a).
	"""
	return mixPoints(a, intersection, ratio), mixPoints(d, intersection, ratio)


def bestTunnifyRatio(a, d, intersection, passThroughPoint, minT=0.3, maxT=0.7):
	"""
	Finds the common handle ratio whose curve comes closest to
	passThroughPoint, so a fully tunnified segment keeps its shape.
	"""
	tValues = [minT + i * (maxT - minT) / 50 for i in range(51)]

	def closestDistance(ratio):
		b, c = tunnifiedHandles(a, d, intersection, ratio)
		return min(distance(bezierPoint(a, b, c, d, t), passThroughPoint) for t in tValues)

	def bestOf(ratios):
		bestRatio, bestDist = None, float("inf")
		for ratio in ratios:
			dist = closestDistance(ratio)
			if dist < bestDist:
				bestRatio, bestDist = ratio, dist
		return bestRatio

	# coarse sweep over the whole plausible range, then refine around the winner
	coarse = bestOf(0.02 + i * 0.02 for i in range(50))
	if coarse is None:
		return None
	return bestOf(max(0.001, coarse - 0.02) + i * 0.001 for i in range(41))


def tunnifySegment(a, b, c, d, strength=1.0):
	intersection = segmentMaxHandle(a, b, c, d)
	if intersection is None:
		return
	origA, origB, origC, origD = a.position, b.position, c.position, d.position
	passThrough = bezierPoint(origA, origB, origC, origD, 0.5)
	ratio = bestTunnifyRatio(origA, origD, intersection, passThrough)
	if ratio is None:
		return
	newB, newC = tunnifiedHandles(origA, origD, intersection, ratio)
	if strength < 1.0:
		newB = mixPoints(origB, newB, strength)
		newC = mixPoints(origC, newC, strength)
	b.position = newB
	c.position = newC


def tunnifyLayer(layer, strength=1.0, selectedNodes=None):
	for p in layer.paths:
		for i, a in enumerate(p.nodes):
			if a.type == GSOFFCURVE:
				continue
			if p.closed is False and i > (len(p.nodes) - 4):
				continue
			b = a.nextNode
			if b.type != GSOFFCURVE:
				continue
			c, d = a.nextNode.nextNode, a.nextNode.nextNode.nextNode
			if c.type != GSOFFCURVE or d.type == GSOFFCURVE:
				continue
			if not nodesInSelection(selectedNodes, a, b, c, d):
				continue
			tunnifySegment(a, b, c, d, strength=strength)


# ---------------------------------------------------------------------------
# Harmonize: establishes G2 continuity at smooth on-curve nodes by moving
# the node (never the handles) to the position dictated by the curvature
# of the two adjoining segments. Algorithm: mekkablue Green Harmony.
# ---------------------------------------------------------------------------


def harmonizeIntersection(x1, y1, x2, y2, x3, y3, x4, y4):
	denom = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
	if denom == 0.0:
		return None
	px = ((x1 * y2 - y1 * x2) * (x3 - x4) - (x1 - x2) * (x3 * y4 - y3 * x4)) / denom
	py = ((x1 * y2 - y1 * x2) * (y3 - y4) - (y1 - y2) * (x3 * y4 - y3 * x4)) / denom
	return NSPoint(px, py)


def harmonizeRemap(oldValue, oldMin, oldMax, newMin, newMax):
	oldRange = oldMax - oldMin
	if oldRange == 0.0:
		return newMin
	newRange = newMax - newMin
	return (((oldValue - oldMin) * newRange) / oldRange) + newMin


def harmonizeNode(node):
	nextHandle, prevHandle = node.nextNode, node.prevNode
	if nextHandle is None or prevHandle is None:
		return False
	if nextHandle.type != GSOFFCURVE or prevHandle.type != GSOFFCURVE:
		return False

	farNext, farPrev = nextHandle.nextNode, prevHandle.prevNode
	if farNext is None or farPrev is None:
		return False

	intersection = harmonizeIntersection(
		nextHandle.x,
		nextHandle.y,
		farNext.x,
		farNext.y,
		prevHandle.x,
		prevHandle.y,
		farPrev.x,
		farPrev.y,
	)
	if intersection is None:
		return False

	distNextToIntersection = distance(nextHandle.position, intersection)
	distPrevToFarPrev = distance(prevHandle.position, farPrev.position)
	if distNextToIntersection == 0.0 or distPrevToFarPrev == 0.0:
		return False

	r0 = distance(farNext.position, nextHandle.position) / distNextToIntersection
	r1 = distance(intersection, prevHandle.position) / distPrevToFarPrev
	product = r0 * r1
	if product < 0.0:
		return False

	ratio = math.sqrt(product)
	t = ratio / (ratio + 1.0)

	newPosition = NSPoint(
		harmonizeRemap(t, 0.0, 1.0, nextHandle.x, prevHandle.x),
		harmonizeRemap(t, 0.0, 1.0, nextHandle.y, prevHandle.y),
	)
	if node.position == newPosition:
		return False
	node.position = newPosition
	return True


def harmonizeLayer(layer, selectedNodes=None):
	handleCount = 0
	for p in layer.paths:
		for n in p.nodes:
			if n.type == GSCURVE and n.connection == GSSMOOTH:
				if not nodesInSelection(selectedNodes, n, n.nextNode, n.prevNode):
					continue
				if harmonizeNode(n):
					handleCount += 1
	return handleCount


# ---------------------------------------------------------------------------
# Shared pipeline: used both for the live preview and for the Fix button,
# so the two can never diverge. If a snapshot is given, the layer is reset
# to that pristine geometry first, so repeated calls (e.g., while dragging
# the slider) never drift and always reflect the current settings only.
# ---------------------------------------------------------------------------


def snapshotLayer(layer):
	"""Captures the current x/y of every node in the layer, keyed by node."""
	return {n: (n.x, n.y) for p in layer.paths for n in p.nodes}


def restoreSnapshot(snapshot):
	for n, (x, y) in snapshot.items():
		n.x, n.y = x, y


def selectedNodesOfLayer(layer):
	"""Set of selected on-/off-curve GSNodes in the layer, ignoring anchors etc."""
	selectionSet = set(layer.selection)
	return {n for p in layer.paths for n in p.nodes if n in selectionSet}


def effectiveSelection(layer):
	"""
	The set of selected path nodes if they form a partial selection,
	or None if the whole layer should be processed. None is returned in
	exactly two cases: no (node) selection at all, and a full selection
	(⌘A, every node of the layer selected). Anything in between restricts
	the fixes to the segments touching the selected nodes, leaving all
	other segments untouched.
	"""
	selectedNodes = selectedNodesOfLayer(layer)
	if not selectedNodes:
		return None
	totalNodeCount = sum(len(p.nodes) for p in layer.paths)
	if len(selectedNodes) >= totalNodeCount:
		return None
	return selectedNodes


def selectedNodeIndices(layer):
	"""Set of (pathIndex, nodeIndex) for every selected node in the layer.
	Used to map a selection onto the corresponding nodes of other (compatible)
	master/special layers when propagating a fix to All Masters."""
	selectionSet = set(layer.selection)
	indices = set()
	for pathIndex, p in enumerate(layer.paths):
		for nodeIndex, n in enumerate(p.nodes):
			if n in selectionSet:
				indices.add((pathIndex, nodeIndex))
	return indices


def nodesAtIndices(layer, indices):
	"""Resolves (pathIndex, nodeIndex) tuples into the GSNodes of the given layer."""
	nodes = set()
	paths = layer.paths
	for pathIndex, nodeIndex in indices:
		if pathIndex < len(paths):
			layerNodes = paths[pathIndex].nodes
			if nodeIndex < len(layerNodes):
				nodes.add(layerNodes[nodeIndex])
	return nodes


def applyFixPipeline(layer, doRealign, doTunnify, tunnifyStrength, doHarmonize, snapshot=None, selectedNodes=None):
	if snapshot is not None:
		restoreSnapshot(snapshot)
	if doRealign:
		realignLayer(layer, selectedNodes=selectedNodes)
	if doTunnify:
		tunnifyLayer(layer, strength=tunnifyStrength, selectedNodes=selectedNodes)
	if doHarmonize:
		harmonizeLayer(layer, selectedNodes=selectedNodes)


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------


class BezierFixer(mekkaObject):
	prefDict = {
		"tunnify": True,
		"tunnifyStrength": 100,
		"realign": True,
		"harmonize": True,
		"allMasters": True,
		"preview": False,
		"backup": False,
	}

	def __init__(self):
		# live-preview state: which layers we last snapshotted, and their pristine geometry
		self.watchedLayerIDs = ()
		self.watchedSelectionIDs = ()
		self.watchedLayers = []
		self.snapshots = {}
		self.isApplyingPreview = False

		self.windowWidth = 300
		self.collapsedWindowHeight = 158
		self.expandedWindowHeight = 196
		self.settingsExpanded = False

		# The window height is not derived from the content here: the collapsible Settings section
		# switches between two fixed heights (see clamp()). The bottom button stays pinned to the window bottom.
		windowWidth = self.windowWidth
		self.w = vanilla.FloatingWindow(
			(windowWidth, self.collapsedWindowHeight),
			"Bézier Fixer",
			autosaveName=self.domain("mainwindow"),  # stores last window position and width
		)
		self.clamp(newHeight=self.collapsedWindowHeight)

		inset = 13

		self.w.tunnify = vanilla.CheckBox("auto", "Tunnify", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.tunnify.setToolTip("Evens out the Bézier handle ratio of each curve segment to balance handles (Tunnify 2 algorithm). Keeps the point at t=0.5 on the segment.")
		self.w.tunnifyStrengthLabel = vanilla.TextBox("auto", "100%", sizeStyle="small", alignment="right")

		self.w.tunnifyStrength = vanilla.Slider(
			"auto",
			minValue=50,
			maxValue=100,
			value=100,
			tickMarkCount=6,
			stopOnTickMarks=True,
			callback=self.SavePreferences,
			sizeStyle="small",
		)
		self.w.tunnifyStrength.setToolTip("How much of the full Tunnify to apply. E.g., 60% = 60% of a full Tunnify, 40% of the original handle distribution.")

		self.w.realign = vanilla.CheckBox("auto", "Realign BCPs", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.realign.setToolTip("Realigns out-of-sync BCPs (handles) of smooth nodes, e.g. after nudging, interpolating, or changing the grid.")

		self.w.harmonize = vanilla.CheckBox("auto", "Harmonize", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.harmonize.setToolTip("Establishes G2 continuity at smooth nodes by moving the node, not the handles (see the Green Harmony plug-in).")

		self.w.allMasters = vanilla.CheckBox("auto", "All Masters", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.allMasters.setToolTip("Applies the fixes to all masters and special layers of each selected glyph, not just the currently active layer.")

		# collapsible settings section:
		self.w.settingsButton = vanilla.Button("auto", "▶︎ Settings", callback=self.toggleSettings, sizeStyle="mini")
		settingsNSButton = self.w.settingsButton.getNSButton()
		settingsNSButton.setBordered_(False)
		settingsNSButton.setAlignment_(NSTextAlignmentLeft)
		self.w.settingsButton.setToolTip("Preview and backup options.")

		self.w.preview = vanilla.CheckBox("auto", "Preview", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.preview.setToolTip("Live-previews the current settings in the active layer without committing anything. Turning Preview off (or closing the panel without clicking Fix) reverts the preview.")

		self.w.backup = vanilla.CheckBox("auto", "Backup", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.backup.setToolTip("When you click Fix, first backs up the original state of each fixed layer into its background.")

		self.w.preview.show(False)
		self.w.backup.show(False)

		self.w.runButton = vanilla.Button("auto", "Fix", callback=self.BezierFixerMain)
		self.w.runButton.setToolTip("Commits the fixes and, if All Masters is on, propagates them to the other masters/special layers too. With Preview on, changes already preview live in the active layer beforehand; closing the panel without clicking Fix reverts the preview.")
		self.w.setDefaultButton(self.w.runButton)

		self.w.status = vanilla.TextBox("auto", "🤖 Ready. 💬 See tooltips for help.", sizeStyle="small")
		self.w.status.getNSTextField().setTextColor_(NSColor.tertiaryLabelColor())
		self.w.status.setToolTip("Shows what the script is doing: the glyph being fixed, and the result when it is done.")
		# the status line takes the leftover width, the button stays as wide as its title needs:
		self.w.status.getNSTextField().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		self.w.status.getNSTextField().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		self.w.runButton.getNSButton().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
		self.w.runButton.getNSButton().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)

		self.w.addAutoPosSizeRules(
			[
				"H:|-inset-[tunnify]-(>=gap)-[tunnifyStrengthLabel]-inset-|",
				"H:|-sliderInset-[tunnifyStrength]-inset-|",
				"H:|-inset-[realign]-(>=inset)-|",
				"H:|-inset-[harmonize]-(>=inset)-|",
				"H:|-inset-[allMasters]-(>=inset)-|",
				"H:|-inset-[settingsButton]-(>=inset)-|",
				"H:|-indent-[preview]-(>=inset)-|",
				"H:|-indent-[backup]-(>=inset)-|",
				"H:|-inset-[status]-gap-[runButton(>=70)]-inset-|",
				"V:|-top-[tunnify]-tight-[tunnifyStrength]-checkRow-[realign]-checkRow-[harmonize]-checkRow-[allMasters]-checkRow-[settingsButton]-checkRow-[preview]-checkRow-[backup]",
				"V:[runButton]-inset-|",
				{"view1": self.w.tunnifyStrengthLabel, "attribute1": "centerY", "view2": self.w.tunnify, "attribute2": "centerY"},
				{"view1": self.w.status, "attribute1": "centerY", "view2": self.w.runButton, "attribute2": "centerY"},
			],
			metrics={"inset": inset, "sliderInset": inset + 14, "indent": inset + 12, "gap": 4, "top": 9, "tight": 0, "checkRow": 4},
		)

		# Preview and Backup always start OFF, regardless of the last session:
		self.setPref("preview", False)
		self.setPref("backup", False)

		self.LoadPreferences()
		self.w.open()
		self.w.makeKey()

		# live preview: react to Glyphs' own selection/redraw events instead of polling
		Glyphs.addCallback(self.interfaceUpdated, UPDATEINTERFACE)
		self.w.bind("close", self.windowClose)
		self.interfaceUpdated()

	def windowClose(self, sender=None):
		Glyphs.removeCallback(self.interfaceUpdated)
		self.revertPreview()

	def revertPreview(self):
		"""
		Restores every watched layer back to its last committed baseline
		(the pristine original, or the result of the last Fix click if any),
		undoing whatever was only live-previewed but never committed.
		"""
		if not self.watchedLayers:
			return
		self.isApplyingPreview = True
		try:
			for layer in self.watchedLayers:
				snapshot = self.snapshots.get(layer)
				if snapshot is None:
					continue
				thisGlyph = layer.parent
				thisGlyph.beginUndo()
				try:
					restoreSnapshot(snapshot)
				finally:
					thisGlyph.endUndo()
			Glyphs.redraw()
		finally:
			self.isApplyingPreview = False

	def updateUI(self, sender=None):
		tunnifyOn = self.pref("tunnify")
		self.w.tunnifyStrength.enable(tunnifyOn)
		self.w.tunnifyStrengthLabel.set(f"{int(round(self.pref('tunnifyStrength')))}%")

	def toggleSettings(self, sender=None):
		"""Expands/collapses the Settings section and rescales the window height."""
		self.settingsExpanded = not self.settingsExpanded
		self.w.settingsButton.setTitle("▼ Settings" if self.settingsExpanded else "▶︎ Settings")
		self.w.preview.show(self.settingsExpanded)
		self.w.backup.show(self.settingsExpanded)
		newHeight = self.expandedWindowHeight if self.settingsExpanded else self.collapsedWindowHeight
		self.clamp(newHeight=newHeight)

	def clamp(self, sender=None, newHeight=None):
		if newHeight is None:
			return
		# the height is fixed per mode, but the width can be changed by the user (the slider and the button stretch):
		panel = self.w.getNSWindow()
		panel.setStyleMask_(panel.styleMask() | NSWindowStyleMaskResizable)
		currentWidth = max(self.windowWidth, panel.contentRectForFrameRect_(panel.frame()).size.width)
		panel.setContentMinSize_((self.windowWidth, newHeight))
		panel.setContentMaxSize_((2000, newHeight))
		panel.setContentSize_((currentWidth, newHeight))

	def interfaceUpdated(self, sender=None):
		"""
		Registered as the UPDATEINTERFACE callback, which fires very
		frequently (on almost any redraw, not just when the selection
		changes). Stays cheap on every one of those ticks: only when the
		watched layer(s) actually changed does it re-snapshot and re-run
		the (comparatively expensive) preview pipeline.
		"""
		if self.isApplyingPreview:
			return  # ignore redraw events triggered by our own writes below
		if not self.prefBool("preview"):
			return  # previewing is off, don't touch anything
		font = Glyphs.font
		layers = list(font.selectedLayers) if font else []
		layerIDs = tuple(id(layer) for layer in layers)
		selectionIDs = tuple(sorted(id(item) for layer in layers for item in layer.selection))
		if layerIDs == self.watchedLayerIDs:
			if selectionIDs == self.watchedSelectionIDs:
				return  # nothing relevant changed, don't recompute
			# same layer(s), but the node selection changed: re-run the preview
			# from the existing pristine snapshots, so segments that just left
			# the selection revert to their previous (uncommitted) state.
			self.watchedSelectionIDs = selectionIDs
			self.applyPreview()
			return
		self.watchedLayerIDs = layerIDs
		self.watchedSelectionIDs = selectionIDs
		self.watchedLayers = layers
		self.snapshots = {layer: snapshotLayer(layer) for layer in layers}
		self.applyPreview()

	def applyPreview(self, sender=None):
		"""
		Applies the current checkbox/slider settings to the watched
		layer(s). Always recomputes from the pristine snapshot taken when
		the layer was first seen, so dragging the slider or flipping a
		checkbox back and forth never drifts or compounds.
		"""
		if self.isApplyingPreview or not self.watchedLayers:
			return
		try:
			doTunnify = self.pref("tunnify")
			tunnifyStrength = self.pref("tunnifyStrength") / 100.0
			doRealign = self.pref("realign")
			doHarmonize = self.pref("harmonize")

			# respect a partial node selection when exactly one glyph is selected;
			# no selection or a full selection (⌘A) processes the whole layer
			restrictToSelection = len(self.watchedLayers) == 1

			self.isApplyingPreview = True
			try:
				for layer in self.watchedLayers:
					snapshot = self.snapshots.get(layer)
					if snapshot is None:
						continue
					selectedNodes = effectiveSelection(layer) if restrictToSelection else None
					thisGlyph = layer.parent
					thisGlyph.beginUndo()
					try:
						applyFixPipeline(layer, doRealign, doTunnify, tunnifyStrength, doHarmonize, snapshot=snapshot, selectedNodes=selectedNodes)
					finally:
						thisGlyph.endUndo()
				Glyphs.redraw()
			finally:
				self.isApplyingPreview = False
		except Exception:
			import traceback
			print("\n⚠️ Bézier Fixer live preview error\n")
			print(traceback.format_exc())

	def stopPreview(self):
		"""Reverts any live preview and stops watching layers until Preview is turned back on."""
		self.revertPreview()
		self.watchedLayerIDs = ()
		self.watchedSelectionIDs = ()
		self.watchedLayers = []
		self.snapshots = {}

	def SavePreferences(self, sender=None):
		super().SavePreferences(sender)
		if not self.prefBool("preview"):
			self.stopPreview()
		elif self.watchedLayers:
			self.applyPreview()
		else:
			self.interfaceUpdated()  # Preview was just turned on: snapshot the current layers and preview them

	def BezierFixerMain(self, sender=None):
		lastItem = ""
		try:
			Glyphs.clearLog()
			self.SavePreferences()

			thisFont = Glyphs.font
			if not thisFont:
				self.setStatus("⚠️ No font open.")
				Message(title="No Font Open", message="The script requires a font. Open a font and run the script again.", OKButton=None)
				return

			selectedLayers = thisFont.selectedLayers
			if not selectedLayers:
				self.setStatus("⚠️ No glyphs selected.")
				Message(title="No Selection", message="Select one or more glyphs and try again.", OKButton=None)
				return

			doTunnify = self.pref("tunnify")
			tunnifyStrength = self.pref("tunnifyStrength") / 100.0
			doRealign = self.pref("realign")
			doHarmonize = self.pref("harmonize")
			allMasters = self.pref("allMasters")
			doBackup = self.prefBool("backup")

			if not any((doTunnify, doRealign, doHarmonize)):
				self.setStatus("⚠️ Nothing to do. Enable Tunnify, Realign, and/or Harmonize.")
				Glyphs.showNotification("Bézier Fixer", "Nothing to do. Enable Tunnify, Realign, and/or Harmonize.")
				return

			print("Bézier Fixer Report\n")
			self.setStatus("🛠️ Fixing…")

			# respect a partial node selection when exactly one glyph is selected;
			# no selection or a full selection (⌘A) fixes the whole layer.
			# The selection is defined on the active layer only, so map it onto
			# the corresponding nodes of the other layers via node indices.
			restrictToSelection = len(selectedLayers) == 1 and effectiveSelection(selectedLayers[0]) is not None
			selectionIndices = selectedNodeIndices(selectedLayers[0]) if restrictToSelection else None

			processedGlyphNames = []
			thisFont.disableUpdateInterface()
			try:
				for thisLayer in selectedLayers:
					thisGlyph = thisLayer.parent
					if thisGlyph.name in processedGlyphNames:
						continue
					processedGlyphNames.append(thisGlyph.name)
					lastItem = thisGlyph.name
					self.setStatus(f"🔠 {thisGlyph.name}")

					if allMasters:
						layersToFix = [l for l in thisGlyph.layers if l.isMasterLayer or l.isSpecialLayer]
					else:
						layersToFix = [thisLayer]

					thisGlyph.beginUndo()
					try:
						for layer in layersToFix:
							# reuse the pristine snapshot for layers already live-previewed,
							# so Fix reproduces exactly what was on screen, never a double-application
							snapshot = self.snapshots.get(layer)
							if snapshot is not None:
								restoreSnapshot(snapshot)
							if doBackup:
								# back up the original (pre-fix) state into the background
								layer.contentToBackgroundCheckSelection_keepOldBackground_(False, False)
							selectedNodes = nodesAtIndices(layer, selectionIndices) if selectionIndices is not None else None
							applyFixPipeline(layer, doRealign, doTunnify, tunnifyStrength, doHarmonize, snapshot=None, selectedNodes=selectedNodes)
							if layer in self.snapshots:
								# this is now committed: closing the window should no longer revert past this point
								self.snapshots[layer] = snapshotLayer(layer)
					finally:
						thisGlyph.endUndo()

					print(f"\t✅ {thisGlyph.name}")
			finally:
				thisFont.enableUpdateInterface()
				if thisFont.currentTab:  # update the Edit view, which draws the changed content live
					thisFont.currentTab.redraw()
					thisFont.currentTab.reflow()

			glyphCount = len(processedGlyphNames)
			print(f"\nFixed {glyphCount} glyph{'' if glyphCount == 1 else 's'}.")
			self.setStatus(f"✅ Fixed {glyphCount} glyph{'' if glyphCount == 1 else 's'}.")
			Glyphs.showNotification("Bézier Fixer", f"Fixed {glyphCount} glyph{'' if glyphCount == 1 else 's'}. Details in Macro Window.")

		except Exception as e:
			self.setStatus(f"❌ Error at 🔠 {lastItem}" if lastItem else "❌ Error. See Macro Window.")
			Glyphs.showMacroWindow()
			print("\n⚠️ Error in Bézier Fixer\n")
			import traceback
			print(traceback.format_exc())
			print()
			raise e


BezierFixer()
