# MenuTitle: Path Problem Finder
__doc__ = """
Finds all kinds of potential problems in outlines, and opens a new tab with affected layers.
"""

import math
from timeit import default_timer as timer

import vanilla
from AppKit import NSTextAlignmentRight, NSLayoutConstraintOrientationHorizontal, NSLayoutConstraintOrientationVertical, NSLayoutPriorityDefaultHigh, NSLayoutPriorityRequired, NSLayoutPriorityWindowSizeStayPut
from Foundation import NSPoint
from GlyphsApp import Glyphs, GSPath, GSShapeTypePath, GSLINE, GSCURVE, CURVE, GSOFFCURVE, QCURVE, Message, distance
import importlib
import mekkablue
importlib.reload(mekkablue)
from mekkablue import mekkaObject, newLineControlLayer, reportTimeInNaturalLanguage, SteppingEditText, decimalFormatter, makeWindowResizable, scopeChoices, scopeFlags, fontsInScope, glyphsInScope


canHaveOpenOutlines = (
	"_cap",
	"_corner",
	"_line",
	"_segment",
)


def hasStrayPoints(thisLayer):
	for p in thisLayer.paths:
		if len(p.nodes) == 1:
			return True
	return False


def hasDecimalCoordinates(thisLayer):
	for p in thisLayer.paths:
		for n in p.nodes:
			for coord in (n.x, n.y):
				if coord % 1.0 != 0.0:
					return True
	return False


def hasQuadraticCurves(thisLayer):
	for p in thisLayer.paths:
		for n in p.nodes:
			if n.type == QCURVE:
				return True
	return False


def hasOffcurveAsStartPoint(Layer):
	for p in Layer.paths:
		if len(p.nodes) < 2:
			continue
		scenario1 = p.nodes[0].type == GSOFFCURVE and p.nodes[1].type != GSOFFCURVE
		scenario2 = p.nodes[0].type == CURVE and p.nodes[-1].type == GSOFFCURVE
		if scenario1 or scenario2:
			return True
	return False


def hasShallowCurveSegment(thisLayer, minSize):
	for thisPath in thisLayer.paths:
		for thisNode in thisPath.nodes:
			if thisNode.type == CURVE:
				thisSegment = (
					thisNode.prevNode.prevNode.prevNode,
					thisNode.prevNode.prevNode,
					thisNode.prevNode,
					thisNode,
				)
				xCoords = [p.x for p in thisSegment]
				yCoords = [p.y for p in thisSegment]
				xDist = abs(min(xCoords) - max(xCoords))
				yDist = abs(min(yCoords) - max(yCoords))
				if xDist < minSize or yDist < minSize:
					for affectedNode in thisSegment:
						thisLayer.selection.append(affectedNode)
					return True
	return False


def hasZeroHandles(thisLayer):
	for thisPath in thisLayer.paths:
		numberOfNodes = len(thisPath.nodes)
		for i in range(numberOfNodes):
			thisNode = thisPath.nodes[i]
			if thisNode.type == GSOFFCURVE:
				prevNodeIndex = (i - 1) % numberOfNodes
				nextNodeIndex = (i + 1) % numberOfNodes
				prevNode = thisPath.nodes[prevNodeIndex]
				nextNode = thisPath.nodes[nextNodeIndex]
				if thisNode.position == prevNode.position or thisNode.position == nextNode.position:
					return True
	return False


def hasTwoPointOutlines(thisLayer):
	for thisPath in thisLayer.paths:
		onCurveNodes = [n for n in thisPath.nodes if n.type != GSOFFCURVE]
		if len(onCurveNodes) < 3:
			return True
	return False


def hasOpenPaths(thisLayer):
	for thisPath in thisLayer.paths:
		if not thisPath.closed:
			return True
	return False


def hasBadOutlineOrder(thisLayer):
	firstPath = None
	if Glyphs.versionNumber >= 3:
		# GLYPHS 3
		if thisLayer.shapes:
			for thisShape in thisLayer.shapes:
				if isinstance(thisShape, GSPath):
					firstPath = thisShape
					break
	else:
		# GLYPHS 2
		if thisLayer.paths:
			firstPath = thisLayer.paths[0]

	if firstPath and firstPath.direction != -1 and len(thisLayer.paths) > 1:
		return True
	else:
		return False


def hasAlmostOrthogonalLines(thisLayer, threshold=3.0, minLength=50, minLengthCheck=False):
	for thisPath in thisLayer.paths:
		for i, thisNode in enumerate(thisPath.nodes):
			if thisNode.type == GSLINE:
				prevNodeIndex = (i - 1) % len(thisPath.nodes)
				prevNode = thisPath.nodes[prevNodeIndex]
				if minLengthCheck:
					length = distance(thisNode.position, prevNode.position)
					if length < minLength:
						continue
				xDiff = abs(thisNode.x - prevNode.x)
				yDiff = abs(thisNode.y - prevNode.y)
				if (0.1 < xDiff and xDiff < threshold) or (0.1 < yDiff and threshold > yDiff):
					return True
	return False


def hasShortSegment(thisLayer, threshold=8.0):
	for thisPath in thisLayer.paths:
		for thisSegment in thisPath.segments:
			if thisSegment.length() < threshold:
				return True
	return False


def hasShallowCurve(thisLayer, threshold=5.0):
	for thisPath in thisLayer.paths:
		for i, thisNode in enumerate(thisPath.nodes):
			if thisNode.type == GSCURVE:
				pointA = thisNode.position
				pointB = thisPath.nodes[(i - 1) % len(thisPath.nodes)].position
				pointC = thisPath.nodes[(i - 2) % len(thisPath.nodes)].position
				pointD = thisPath.nodes[(i - 3) % len(thisPath.nodes)].position
				for handle in (pointB, pointC):
					dist, vect = distanceAndRelativePosition(pointA, pointD, handle)
					if 0.0 < vect < 1.0 and dist < threshold:
						return True
	return False


def hasBadPathDirections(thisLayer):
	copyLayer = thisLayer.copy()
	copyLayer.correctPathDirection()
	for i in range(len(copyLayer.paths)):
		originalPath = thisLayer.paths[i]
		copyPath = copyLayer.paths[i]
		if copyPath.direction != originalPath.direction:
			return True
	return False


def hasShallowCurveBBox(thisLayer, threshold=10.0):
	for thisPath in thisLayer.paths:
		for i, thisNode in enumerate(thisPath.nodes):
			if thisNode.type == GSCURVE:
				pointA = thisNode.position
				pointD = thisPath.nodes[(i - 3) % len(thisPath.nodes)].position
				if abs(pointA.x - pointD.x) < threshold or abs(pointA.y - pointD.y) < threshold:
					minX, maxX = sorted((pointA.x, pointD.x))
					minY, maxY = sorted((pointA.y, pointD.y))
					pointB = thisPath.nodes[(i - 1) % len(thisPath.nodes)].position
					pointC = thisPath.nodes[(i - 2) % len(thisPath.nodes)].position
					horizontallyWithin = minX - 1 < min(pointB.x, pointC.x) and maxX + 1 > max(pointB.x, pointC.x)
					verticallyWithin = minY - 1 < min(pointB.y, pointC.y) and maxY + 1 > max(pointB.y, pointC.y)
					if horizontallyWithin and verticallyWithin:
						return True
	return False


def angleBetweenPoints(firstPoint, secondPoint):
	"""
	Returns the angle (in degrees) of the straight line between firstPoint and secondPoint,
	0 degrees being the second point to the right of first point.
	firstPoint, secondPoint: must be NSPoint or GSNode
	"""
	xDiff = secondPoint.x - firstPoint.x
	yDiff = secondPoint.y - firstPoint.y
	return math.degrees(math.atan2(yDiff, xDiff))


def hasAngledHandles(thisLayer, threshold=8):
	for thisPath in thisLayer.paths:
		for i, handle in enumerate(thisPath.nodes):
			if handle.type == GSOFFCURVE:
				onCurveNodeIndex = (i - 1) % len(thisPath.nodes)
				onCurveNode = thisPath.nodes[onCurveNodeIndex]
				if onCurveNode.type == GSOFFCURVE:
					onCurveNodeIndex = (i + 1) % len(thisPath.nodes)
					onCurveNode = thisPath.nodes[onCurveNodeIndex]
				handleIsOrthogonal = handle.x == onCurveNode.x or handle.y == onCurveNode.y
				if not handleIsOrthogonal:
					angle = math.fabs(math.fmod(angleBetweenPoints(handle.position, onCurveNode.position), 90.0))
					if angle < threshold or angle > (90 - threshold):
						return True
	return False


def hasShortHandles(thisLayer, threshold=10.0):
	for thisPath in thisLayer.paths:
		for i, handle in enumerate(thisPath.nodes):
			if handle.type == GSOFFCURVE:
				onCurveNodeIndex = (i - 1) % len(thisPath.nodes)
				onCurveNode = thisPath.nodes[onCurveNodeIndex]
				if onCurveNode.type == GSOFFCURVE:
					onCurveNodeIndex = (i + 1) % len(thisPath.nodes)
					onCurveNode = thisPath.nodes[onCurveNodeIndex]
				if 0.0 < distance(handle.position, onCurveNode.position) < threshold:
					return True
	return False


def hasEmptyPaths(thisLayer):
	for thisShape in thisLayer.shapes:
		if thisShape.shapeType == GSShapeTypePath and len(thisShape.nodes) == 0:
			return True
	return False


def intersect(pointA, pointB, pointC, pointD):
	"""
	Returns an NSPoint of the intersection AB with CD,
	or None if there is no intersection.
	pointA, pointB: NSPoints or GSNodes representing the first line AB,
	pointC, pointD: NSPoints or GSNodes representing the second line CD.
	"""
	xA, yA = pointA.x, pointA.y
	xB, yB = pointB.x, pointB.y
	xC, yC = pointC.x, pointC.y
	xD, yD = pointD.x, pointD.y

	try:
		slopeAB = (float(yB) - float(yA)) / (float(xB) - float(xA))
	except:
		slopeAB = None  # division by zero if vertical

	try:
		slopeCD = (float(yD) - float(yC)) / (float(xD) - float(xC))
	except:
		slopeCD = None  # division by zero if vertical

	if slopeAB == slopeCD:  # parallel, no intersection
		return None
	elif slopeAB is None:  # first line is vertical
		x = xA
		y = slopeCD * (x - xC) + yC
	elif slopeCD is None:  # second line is vertical
		x = xC
		y = slopeAB * (x - xA) + yA
	else:  # both lines have different angles other than vertical
		x = (slopeAB * xA - yA - slopeCD * xC + yC) / (slopeAB - slopeCD)
		y = slopeAB * (x - xA) + yA
	return NSPoint(x, y)


def hasLargeHandles(thisLayer):
	for thisPath in thisLayer.paths:
		for i, thisNode in enumerate(thisPath.nodes):
			if thisNode.type == GSCURVE:
				pointA = thisNode.position
				pointB = thisPath.nodes[(i - 1) % len(thisPath.nodes)].position
				pointC = thisPath.nodes[(i - 2) % len(thisPath.nodes)].position
				pointD = thisPath.nodes[(i - 3) % len(thisPath.nodes)].position
				intersection = intersect(pointA, pointB, pointC, pointD)
				if intersection:
					firstHandleTooLong = distance(pointA, pointB) >= distance(pointA, intersection)
					secondHandleTooLong = distance(pointD, pointC) >= distance(pointD, intersection)
					if firstHandleTooLong or secondHandleTooLong:
						return True
	return False


def hasOutwardHandles(thisLayer):
	for thisPath in thisLayer.paths:
		for i, thisNode in enumerate(thisPath.nodes):
			if thisNode.type == GSCURVE:
				pointA = thisNode.position
				pointB = thisPath.nodes[(i - 1) % len(thisPath.nodes)].position
				pointC = thisPath.nodes[(i - 2) % len(thisPath.nodes)].position
				pointD = thisPath.nodes[(i - 3) % len(thisPath.nodes)].position
				if isOutside(pointA, pointD, pointB) or isOutside(pointA, pointD, pointC):
					return True
	return False


def hasCuspingHandles(thisLayer):
	for thisPath in thisLayer.paths:
		for n in thisPath.nodes:
			if n.type == GSOFFCURVE and n.nextNode.type == GSOFFCURVE:
				distAC = distance(n.prevNode.position, n.nextNode.position)
				distAB = distance(n.prevNode.position, n.position)
				distBD = distance(n.position, n.nextNode.nextNode.position)
				distCD = distance(n.nextNode.position, n.nextNode.nextNode.position)
				if distAC < distAB and distBD < distCD:
					thisLayer.selection = (n, n.nextNode)
					return True


def isOutside(p1, p2, p3):
	"""
	Returns True if p3 is outside p1-p2.
	"""
	deviation, nx = distanceAndRelativePosition(p1, p2, p3)
	if nx < 0.0 or nx > 1.0:
		return True
	return False


def distanceAndRelativePosition(p1, p2, p3):
	"""
	Returns:
	1. distance from p3 to nearest point of p1-p2
	2. relative position (0...1) of p3 between p1 & p2
	"""
	x1, y1 = p1.x, p1.y
	x2, y2 = p2.x, p2.y
	x3, y3 = p3.x, p3.y

	dx = x2 - x1
	dy = y2 - y1
	d2 = dx * dx + dy * dy
	try:
		nx = ((x3 - x1) * dx + (y3 - y1) * dy) / d2
	except:
		# division by zero
		nx = 0.0

	deviation = distance(p3, NSPoint(dx * nx + x1, dy * nx + y1))
	return deviation, nx


def curvatureRadiusAtEnd(p1, p2, p3):
	"""
	Radius of curvature at the end (t=1) of a cubic Bézier segment P0–P1–P2–P3.
	P0 is not needed; only P1, P2, P3 are required.
	Returns the radius as a positive float, or None for degenerate cases.
	"""
	# P'(1) = 3*(P3 - P2)
	dx = 3.0 * (p3.x - p2.x)
	dy = 3.0 * (p3.y - p2.y)
	# P''(1) = 6*(P3 - 2*P2 + P1)
	ddx = 6.0 * (p3.x - 2.0 * p2.x + p1.x)
	ddy = 6.0 * (p3.y - 2.0 * p2.y + p1.y)
	denom = (dx * dx + dy * dy) ** 1.5
	if denom < 1e-6:
		return None
	kappa = abs(dx * ddy - dy * ddx) / denom
	if kappa < 1e-9:
		return None  # near-straight; skip
	return 1.0 / kappa


def curvatureRadiusAtStart(p0, p1, p2):
	"""
	Radius of curvature at the start (t=0) of a cubic Bézier segment P0–P1–P2–P3.
	P3 is not needed; only P0, P1, P2 are required.
	Returns the radius as a positive float, or None for degenerate cases.
	"""
	# P'(0) = 3*(P1 - P0)
	dx = 3.0 * (p1.x - p0.x)
	dy = 3.0 * (p1.y - p0.y)
	# P''(0) = 6*(P0 - 2*P1 + P2)
	ddx = 6.0 * (p0.x - 2.0 * p1.x + p2.x)
	ddy = 6.0 * (p0.y - 2.0 * p1.y + p2.y)
	denom = (dx * dx + dy * dy) ** 1.5
	if denom < 1e-6:
		return None
	kappa = abs(dx * ddy - dy * ddx) / denom
	if kappa < 1e-9:
		return None  # near-straight; skip
	return 1.0 / kappa


def findGreenDiscontinuity(layer, tolerance=0.11):
	"""
	Find G2 discontinuities at smooth nodes connecting two cubic curve segments.

	A smooth node (green node in Glyphs) with off-curve neighbors on both sides
	signals the designer's intent for continuous curvature (G2). This function
	detects where the curvature radius actually jumps.

	The relative deviation formula |R1 - R2| / (R1 + R2) is scale-independent
	and matches the standard used by professional CAD tools (CATIA, Rhino, Alias).

	Tolerance guidelines:
	  0.05 (5%)  — strict, for high-end/display work
	  0.11 (11%) — standard default, professional work
	  0.15 (15%) — relaxed, rough QA or small-size fonts

	Args:
		layer: GSLayer to analyze
		tolerance: relative curvature deviation threshold (0.0–1.0), default 0.11

	Returns:
		List of (node, deviationRatio, inRadius, outRadius) tuples where
		deviationRatio >= tolerance, sorted by deviation descending.
	"""
	discontinuities = []

	for path in layer.paths:
		nodeCount = len(path.nodes)

		for i, node in enumerate(path.nodes):
			if not node.smooth:
				continue

			# Indices of the four surrounding nodes
			iP1in = (i - 2) % nodeCount  # P1 of incoming segment
			iP2in = (i - 1) % nodeCount  # P2 of incoming segment (handle before node)
			iP1out = (i + 1) % nodeCount  # P1 of outgoing segment (handle after node)
			iP2out = (i + 2) % nodeCount  # P2 of outgoing segment

			p2in = path.nodes[iP2in]
			p1out = path.nodes[iP1out]

			# Both immediate neighbors must be off-curve (curve–curve junction)
			if p2in.type != GSOFFCURVE or p1out.type != GSOFFCURVE:
				continue

			p1in = path.nodes[iP1in]
			p2out = path.nodes[iP2out]

			# The second handles must also be off-curve (full cubic bezier on each side)
			if p1in.type != GSOFFCURVE or p2out.type != GSOFFCURVE:
				continue

			inRadius = curvatureRadiusAtEnd(p1in, p2in, node)
			outRadius = curvatureRadiusAtStart(node, p1out, p2out)

			if inRadius is None or outRadius is None:
				continue

			# Scale-independent relative deviation
			deviation = abs(inRadius - outRadius) / (inRadius + outRadius)

			if deviation >= tolerance:
				discontinuities.append((node, deviation, inRadius, outRadius))

	discontinuities.sort(key=lambda x: x[1], reverse=True)
	return discontinuities


class PathProblemFinder(mekkaObject):
	title = "Path Problem Finder"
	prefDict = {
		# "prefName": defaultValue,
		"zeroHandles": 1,
		"outwardHandles": 0,
		"cuspingHandles": 0,
		"largeHandles": 0,
		"offcurveAsStartPoint": 1,
		"shortHandles": 0,
		"shortHandlesThreshold": 12,
		"angledHandles": 1,
		"angledHandlesAngle": 8,
		"shallowCurveBBox": 0,
		"shallowCurveBBoxThreshold": 5,
		"shallowCurve": 0,
		"shallowCurveThreshold": 10,
		"almostOrthogonalLines": 1,
		"almostOrthogonalLinesThreshold": 3,
		"almostOrthogonalLinesMinLengthCheck": 0,
		"almostOrthogonalLinesMinLength": 50,
		"shortSegment": 0,
		"shortSegmentThreshold": 8,
		"badOutlineOrder": 1,
		"badPathDirections": 1,
		"strayPoints": 1,
		"twoPointOutlines": 0,
		"openPaths": 0,
		"emptyPaths": 1,
		"quadraticCurves": 0,
		"decimalCoordinates": 0,
		"greenDiscontinuity": 0,
		"greenDiscontinuityTolerance": 11,
		"scope": 1,
		"includeNonExporting": 0,
		"reuseTab": 1,
		"verbose": 0,
		"exclude": "notdef, apple, estimated, .ornm, .00",
	}

	def __init__(self):
		# Window 'self.w':
		windowWidth = 370
		windowHeight = 1  # Auto Layout grows the window to the height the content needs
		self.w = vanilla.FloatingWindow(
			(windowWidth, windowHeight),  # default window size
			self.title,  # window title
			autosaveName=self.domain("mainwindow")  # stores last window position and width
		)

		# UI elements:
		inset = 15

		self.w.descriptionText = vanilla.TextBox("auto", "New tab with layers containing path problems", sizeStyle='small', selectable=True)

		self.w.zeroHandles = vanilla.CheckBox("auto", "Zero handles", value=True, callback=self.SavePreferences, sizeStyle='small')
		self.w.zeroHandles.setToolTip("Zero handles (a.k.a. half-dead curves) can cause problems with screen rendering, hinting and interpolation. Indicated with purple disks in the Show Angled Handles plug-in.")
		self.w.outwardHandles = vanilla.CheckBox("auto", "Outward-bent handles", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.outwardHandles.setToolTip("Will find handles that point outside the stretch of their enclosing on-curves. Usually unwanted.")

		self.w.largeHandles = vanilla.CheckBox("auto", "Overshooting handles (larger than 100%)", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.largeHandles.setToolTip("Handles that are longer than 100%, i.e. going beyond the intersection with the opposing handle. Indicated with laser beams in the Show Angled Handles plug-in.")

		self.w.offcurveAsStartPoint = vanilla.CheckBox("auto", "BCP as startpoint", value=True, callback=self.SavePreferences, sizeStyle='small')
		self.w.offcurveAsStartPoint.setToolTip("Finds paths where the first point happens to be a handle (off-curve point, BCP). Not really an issue, but you’ll like it if you are going full OCD on your font.")
		self.w.cuspingHandles = vanilla.CheckBox("auto", "Cusping handles", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.cuspingHandles.setToolTip("Will find situations where, on a curve segment, the second handle comes before the first handle, i.e., is closer to the first on-curve. Usually unintended.")

		self.w.shortHandles = vanilla.CheckBox("auto", "Handles shorter than", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.shortHandlesThreshold = SteppingEditText("auto", self.prefDict["shortHandlesThreshold"], callback=self.SavePreferences, sizeStyle='small', formatter=decimalFormatter(0))
		self.w.shortHandlesText = vanilla.TextBox("auto", "units", sizeStyle='small', selectable=True)
		tooltipText = "Will find handles shorter than the specified amount in units. Short handles may cause kinks when rounded to the grid."
		self.w.shortHandlesThreshold.setToolTip(tooltipText)
		self.w.shortHandles.setToolTip(tooltipText)

		self.w.angledHandles = vanilla.CheckBox("auto", "Angled handles up to", value=True, callback=self.SavePreferences, sizeStyle='small')
		self.w.angledHandlesAngle = SteppingEditText("auto", self.prefDict["angledHandlesAngle"], callback=self.SavePreferences, sizeStyle='small', formatter=decimalFormatter(0, 45))
		self.w.angledHandlesText = vanilla.TextBox("auto", "degrees", sizeStyle='small', selectable=True)
		tooltipText = "Finds handles that deviate from horizontal or vertical by less than the given angle. Often unintentional; indicated with orange circles in the Show Angled Handles plug-in."
		self.w.angledHandles.setToolTip(tooltipText)
		self.w.angledHandlesAngle.setToolTip(tooltipText)

		self.w.shallowCurveBBox = vanilla.CheckBox("auto", "Curve bbox smaller than", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.shallowCurveBBoxThreshold = SteppingEditText("auto", self.prefDict["shallowCurveBBoxThreshold"], callback=self.SavePreferences, sizeStyle='small', formatter=decimalFormatter(0))
		self.w.shallowCurveBBoxText = vanilla.TextBox("auto", "units", sizeStyle='small', selectable=True)
		tooltipText = "Will find very flat curve segments. Flat curves leave little manœuvring space for handles (BCPs), or cause very short handles, which in turn causes grid rounding problems. Can usually be fixed by removing an extremum point or adding an overlap."
		self.w.shallowCurveBBoxThreshold.setToolTip(tooltipText)
		self.w.shallowCurveBBox.setToolTip(tooltipText)

		self.w.shallowCurve = vanilla.CheckBox("auto", "Curves shallower than", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.shallowCurveThreshold = SteppingEditText("auto", self.prefDict["shallowCurveThreshold"], callback=self.SavePreferences, sizeStyle='small', formatter=decimalFormatter(0))
		self.w.shallowCurveText = vanilla.TextBox("auto", "units", sizeStyle='small', selectable=True)
		tooltipText = "Finds curve segments where the handles deviate less than the specified threshold from the enclosing on-curves."
		self.w.shallowCurveThreshold.setToolTip(tooltipText)
		self.w.shallowCurve.setToolTip(tooltipText)

		self.w.shortSegment = vanilla.CheckBox("auto", "Segments shorter than", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.shortSegmentThreshold = SteppingEditText("auto", self.prefDict["shortSegmentThreshold"], callback=self.SavePreferences, sizeStyle='small', formatter=decimalFormatter(0))
		self.w.shortSegmentText = vanilla.TextBox("auto", "units", sizeStyle='small', selectable=True)
		tooltipText = "Finds line segments (two consecutive on-curve nodes) shorter than the specified threshold length. Very short line segments may be deleted because they are barely visible. Also, if not orthogonal, may pose grid rounding problems."
		self.w.shortSegmentThreshold.setToolTip(tooltipText)
		self.w.shortSegment.setToolTip(tooltipText)

		self.w.greenDiscontinuity = vanilla.CheckBox("auto", "Green disharmony above", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.greenDiscontinuityTolerance = SteppingEditText("auto", self.prefDict["greenDiscontinuityTolerance"], callback=self.SavePreferences, sizeStyle='small', formatter=decimalFormatter(0, 100))
		self.w.greenDiscontinuityToleranceText = vanilla.TextBox("auto", "%", sizeStyle='small', selectable=True)
		tooltipText = "Finds G2 discontinuities (curvature jumps) at smooth green nodes where two curve segments meet. Same curvature measure used by the Green Harmony, SpeedPunk, and SuperTool plug-ins. 11% is the recommended default; 5% is strict; 15% is relaxed."
		self.w.greenDiscontinuity.setToolTip(tooltipText)
		self.w.greenDiscontinuityTolerance.setToolTip(tooltipText)

		self.w.almostOrthogonalLines = vanilla.CheckBox("auto", "Non-orthogonal lines", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.almostOrthogonalLinesThreshold = SteppingEditText("auto", self.prefDict["almostOrthogonalLinesThreshold"], callback=self.SavePreferences, sizeStyle='small', formatter=decimalFormatter(0))
		self.w.almostOrthogonalLinesText = vanilla.TextBox("auto", "units off", sizeStyle='small', selectable=True)
		tooltipText = "Will find line segments that are close to, but not completely horizontal or vertical. Will look for segments where the x or y distance between the two nodes is less than the specified threshold. Often unintentional."
		self.w.almostOrthogonalLinesThreshold.setToolTip(tooltipText)
		self.w.almostOrthogonalLines.setToolTip(tooltipText)

		self.w.almostOrthogonalLinesMinLengthCheck = vanilla.CheckBox("auto", "min segment length", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.almostOrthogonalLinesMinLength = SteppingEditText("auto", self.prefDict["almostOrthogonalLinesMinLength"], callback=self.SavePreferences, sizeStyle="small", formatter=decimalFormatter(0))
		self.w.almostOrthogonalLinesMinLengthText = vanilla.TextBox("auto", "units", sizeStyle="small", selectable=True)
		tooltipText = "If enabled, skips line segments shorter than this length. Useful to avoid false positives on short connecting strokes."
		self.w.almostOrthogonalLinesMinLengthCheck.setToolTip(tooltipText)
		self.w.almostOrthogonalLinesMinLength.setToolTip(tooltipText)

		self.w.badOutlineOrder = vanilla.CheckBox("auto", "Bad outline order", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.badOutlineOrder.setToolTip("If the first path is clockwise, paths are most likely in the wrong order.")
		self.w.badPathDirections = vanilla.CheckBox("auto", "Bad path directions", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.badPathDirections.setToolTip("Tries to find paths that have wrong orientations (clockwise vs. counterclockwise).\n⚠️ In complex setups, false positives are likely.")

		self.w.openPaths = vanilla.CheckBox("auto", "Open paths", value=True, callback=self.SavePreferences, sizeStyle='small')
		self.w.openPaths.setToolTip("Finds unclosed paths. Special glyphs that are supposed to have open paths, like corner and cap components, are ignored.")
		self.w.emptyPaths = vanilla.CheckBox("auto", "Empty paths", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.emptyPaths.setToolTip("Tries to find paths that have no nodes at all. Should not happen but can be the result of an automated processing. Used to be a bug in Magic Remover. Can be fixed with Path > Tidy Up Paths, or with the mekkablue script Paths > Remove Stray Points and Empty Paths.")

		self.w.strayPoints = vanilla.CheckBox("auto", "Stray points", value=True, callback=self.SavePreferences, sizeStyle='small')
		self.w.strayPoints.setToolTip("In Glyphs 1, paths with only one node (‘single-node paths’ or ‘stray points’) used to be a method for disabling auto-alignment of components. But they are probably a mistake. Can be fixed wth mekkablue script Paths > Remove Stray Points and Empty Paths.")
		self.w.twoPointOutlines = vanilla.CheckBox("auto", "Two-node paths", value=True, callback=self.SavePreferences, sizeStyle='small')
		self.w.twoPointOutlines.setToolTip("Paths with only two on-curve nodes are most likely leftover debris from a previous operation.")

		self.w.quadraticCurves = vanilla.CheckBox("auto", "Quadratic curves", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.quadraticCurves.setToolTip("Finds quadratic (TrueType) curves. Useful if quadratic curves were not intended.")
		self.w.decimalCoordinates = vanilla.CheckBox("auto", "Decimal coordinates", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.decimalCoordinates.setToolTip("Nodes and handles with decimal coordinates, i.e., points not exactly on the unit grid.")

		self.w.checkCheckBoxes = vanilla.TextBox("auto", "Select", sizeStyle="small", selectable=True)
		self.w.checkALL = vanilla.SquareButton("auto", "ALL", sizeStyle="small", callback=self.updateUI)
		self.w.checkALL.setToolTip("Enable all checks.")
		self.w.checkNONE = vanilla.SquareButton("auto", "NONE", sizeStyle="small", callback=self.updateUI)
		self.w.checkNONE.setToolTip("Disable all checks.")
		self.w.checkDEFAULT = vanilla.SquareButton("auto", "DEFAULT", sizeStyle="small", callback=self.updateUI)
		self.w.checkDEFAULT.setToolTip("Reset all checks to their default values.")

		# Line Separator:
		self.w.line = vanilla.HorizontalLine("auto")

		# Script Options:
		tooltipText = "Which glyphs to check: the glyphs currently selected in the frontmost font, all glyphs of the frontmost font (recommended), or all glyphs of all open fonts (can take quite some time). Non-exporting and excluded glyphs can be skipped when checking all glyphs, see following options."
		self.w.textScope = vanilla.TextBox("auto", "Scope", sizeStyle='small', selectable=True)
		self.w.scope = vanilla.PopUpButton("auto", scopeChoices(withMasters=False, warn=(2, )), callback=self.SavePreferences, sizeStyle='small')
		self.w.textScope.setToolTip(tooltipText)
		self.w.scope.setToolTip(tooltipText)

		self.w.includeNonExporting = vanilla.CheckBox("auto", "Include non-exporting glyphs", value=True, callback=self.SavePreferences, sizeStyle='small')
		self.w.includeNonExporting.setToolTip("If disabled, will ignore glyphs that are set to not export. Only applies to the ‘all glyphs’ scopes.")

		tooltipText = "Glyphs containing any of these (comma-separated) name particles will be skipped. Only applies to the ‘all glyphs’ scopes."
		self.w.excludeText = vanilla.TextBox("auto", "Exclude glyphs", sizeStyle="small", selectable=True)
		self.w.excludeText.setToolTip(tooltipText)
		self.w.exclude = vanilla.EditText("auto", "notdef, apple, .ornm", callback=self.SavePreferences, sizeStyle="small")
		self.w.exclude.setToolTip(tooltipText)

		self.w.reuseTab = vanilla.CheckBox("auto", "Reuse existing tab", value=True, callback=self.SavePreferences, sizeStyle='small')
		self.w.reuseTab.setToolTip("If enabled, will only open a new tab if none is open. Recommended.")
		self.w.verbose = vanilla.CheckBox("auto", "Verbose (slow)", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.verbose.setToolTip("If checked will document all findings in the Macro window. Use this only for debugging.")

		# Progress Bar and Status text:
		self.w.progress = vanilla.ProgressBar("auto")
		self.w.progress.set(0)  # set progress indicator to zero
		self.w.status = vanilla.TextBox("auto", "🤖 Ready. 💬 See tooltips for help.", sizeStyle='small', selectable=True)

		# Run Button:
		self.w.runButton = vanilla.Button("auto", "Report", callback=self.PathProblemFinderMain)
		self.w.runButton.setToolTip("Run the selected checks on the glyphs in the scope and open a new tab with all affected layers.")
		self.w.setDefaultButton(self.w.runButton)

		# checkboxes and square buttons stretch vertically by default; with everything hugging,
		# the window ends up exactly as tall as the content
		for view in self.w.getNSWindow().contentView().subviews():
			view.setContentHuggingPriority_forOrientation_(NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationVertical)

		# checkboxes hug their titles, the label behind exclude hugs its text:
		firstColumnNames = (
			"zeroHandles", "offcurveAsStartPoint", "shortHandles", "angledHandles", "shallowCurveBBox", "shallowCurve", "shortSegment", "greenDiscontinuity",
			"almostOrthogonalLines", "badOutlineOrder", "openPaths", "strayPoints", "quadraticCurves", "reuseTab"
		)
		secondColumnNames = (
			"outwardHandles", "cuspingHandles", "badPathDirections", "emptyPaths", "twoPointOutlines", "decimalCoordinates", "verbose"
		)
		for checkBoxName in firstColumnNames + secondColumnNames + ("largeHandles", "includeNonExporting"):
			nsButton = getattr(self.w, checkBoxName).getNSButton()
			nsButton.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			nsButton.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)
		for label in (self.w.excludeText, self.w.textScope):
			nsLabel = label.getNSTextField()
			nsLabel.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			nsLabel.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)
		self.w.textScope.getNSTextField().setAlignment_(NSTextAlignmentRight)

		# all checkboxes of the first column share one width, so the second column and the fields line up:
		columnRules = [
			{"view1": getattr(self.w, checkBoxName), "attribute1": "width", "view2": self.w.zeroHandles, "attribute2": "width"}
			for checkBoxName in firstColumnNames[1:]
		]
		# followers of the first column, tied to their checkbox:
		followerRules = []
		for checkBoxName, followerName, textName in (
			("shortHandles", "shortHandlesThreshold", "shortHandlesText"),
			("angledHandles", "angledHandlesAngle", "angledHandlesText"),
			("shallowCurveBBox", "shallowCurveBBoxThreshold", "shallowCurveBBoxText"),
			("shallowCurve", "shallowCurveThreshold", "shallowCurveText"),
			("shortSegment", "shortSegmentThreshold", "shortSegmentText"),
			("greenDiscontinuity", "greenDiscontinuityTolerance", "greenDiscontinuityToleranceText"),
			("almostOrthogonalLines", "almostOrthogonalLinesThreshold", "almostOrthogonalLinesText"),
			("almostOrthogonalLinesMinLengthCheck", "almostOrthogonalLinesMinLength", "almostOrthogonalLinesMinLengthText"),
		):
			followerRules.append({"view1": getattr(self.w, checkBoxName), "attribute1": "centerY", "view2": getattr(self.w, followerName), "attribute2": "centerY"})
			followerRules.append({"view1": getattr(self.w, textName), "attribute1": "centerY", "view2": getattr(self.w, followerName), "attribute2": "centerY"})
		# the indented min-length field starts where the other fields start:
		followerRules.append({"view1": self.w.almostOrthogonalLinesMinLength, "attribute1": "leading", "view2": self.w.almostOrthogonalLinesThreshold, "attribute2": "leading"})

		# partners in the second column share the baseline of their first-column neighbor:
		partnerRules = [
			{"view1": getattr(self.w, secondName), "attribute1": "centerY", "view2": getattr(self.w, firstName), "attribute2": "centerY"} for firstName, secondName in (
				("zeroHandles", "outwardHandles"),
				("offcurveAsStartPoint", "cuspingHandles"),
				("badOutlineOrder", "badPathDirections"),
				("openPaths", "emptyPaths"),
				("strayPoints", "twoPointOutlines"),
				("quadraticCurves", "decimalCoordinates"),
				("reuseTab", "verbose"),
			)
		]

		self.w.addAutoPosSizeRules(
			[
				"H:|-inset-[descriptionText]-inset-|",
				"H:|-inset-[zeroHandles]-gap-[outwardHandles]-(>=inset)-|",
				"H:|-inset-[largeHandles]-(>=inset)-|",
				"H:|-inset-[offcurveAsStartPoint]-gap-[cuspingHandles]-(>=inset)-|",
				"H:|-inset-[shortHandles]-gap-[shortHandlesThreshold(60)]-gap-[shortHandlesText]-(>=inset)-|",
				"H:|-inset-[angledHandles]-gap-[angledHandlesAngle(60)]-gap-[angledHandlesText]-(>=inset)-|",
				"H:|-inset-[shallowCurveBBox]-gap-[shallowCurveBBoxThreshold(60)]-gap-[shallowCurveBBoxText]-(>=inset)-|",
				"H:|-inset-[shallowCurve]-gap-[shallowCurveThreshold(60)]-gap-[shallowCurveText]-(>=inset)-|",
				"H:|-inset-[shortSegment]-gap-[shortSegmentThreshold(60)]-gap-[shortSegmentText]-(>=inset)-|",
				"H:|-inset-[greenDiscontinuity]-gap-[greenDiscontinuityTolerance(60)]-gap-[greenDiscontinuityToleranceText]-(>=inset)-|",
				"H:|-inset-[almostOrthogonalLines]-gap-[almostOrthogonalLinesThreshold(60)]-gap-[almostOrthogonalLinesText]-(>=inset)-|",
				"H:|-indent-[almostOrthogonalLinesMinLengthCheck]-(>=gap)-[almostOrthogonalLinesMinLength(60)]-gap-[almostOrthogonalLinesMinLengthText]-(>=inset)-|",
				"H:|-inset-[badOutlineOrder]-gap-[badPathDirections]-(>=inset)-|",
				"H:|-inset-[openPaths]-gap-[emptyPaths]-(>=inset)-|",
				"H:|-inset-[strayPoints]-gap-[twoPointOutlines]-(>=inset)-|",
				"H:|-inset-[quadraticCurves]-gap-[decimalCoordinates]-(>=inset)-|",
				"H:|-inset-[checkCheckBoxes]-gap-[checkALL(>=50)]-gap-[checkNONE(>=50)]-gap-[checkDEFAULT(>=70)]-(>=inset)-|",
				"H:|-inset-[line]-inset-|",
				"H:|-inset-[textScope]-gap-[scope]-inset-|",
				"H:[includeNonExporting]-(>=inset)-|",
				"H:[excludeText]-gap-[exclude]-inset-|",
				"H:|-inset-[reuseTab]-gap-[verbose]-(>=inset)-|",
				"H:|-inset-[progress]-inset-|",
				"H:|-inset-[status]-(>=gap)-[runButton(>=70)]-inset-|",
				(
					"V:|-inset-[descriptionText]-row-[zeroHandles]-stackRow-[largeHandles]-stackRow-[offcurveAsStartPoint]-stackRow-[shortHandles]-stackRow-[angledHandles]"
					"-stackRow-[shallowCurveBBox]-stackRow-[shallowCurve]-stackRow-[shortSegment]-stackRow-[greenDiscontinuity]-stackRow-[almostOrthogonalLines]"
					"-stackRow-[almostOrthogonalLinesMinLengthCheck]-stackRow-[badOutlineOrder]-stackRow-[openPaths]-stackRow-[strayPoints]-stackRow-[quadraticCurves]"
					"-section-[checkALL]-section-[line(1)]-section-[scope]-stackRow-[includeNonExporting]-stackRow-[exclude]-stackRow-[reuseTab]"
					"-barGap-[progress(16)]-inset-[runButton]-inset-|"
				),
				{"view1": self.w.checkCheckBoxes, "attribute1": "centerY", "view2": self.w.checkALL, "attribute2": "centerY"},
				{"view1": self.w.checkNONE, "attribute1": "centerY", "view2": self.w.checkALL, "attribute2": "centerY"},
				{"view1": self.w.checkDEFAULT, "attribute1": "centerY", "view2": self.w.checkALL, "attribute2": "centerY"},
				{"view1": self.w.textScope, "attribute1": "centerY", "view2": self.w.scope, "attribute2": "centerY"},
				{"view1": self.w.includeNonExporting, "attribute1": "leading", "view2": self.w.scope, "attribute2": "leading"},
				{"view1": self.w.excludeText, "attribute1": "leading", "view2": self.w.scope, "attribute2": "leading"},
				{"view1": self.w.excludeText, "attribute1": "centerY", "view2": self.w.exclude, "attribute2": "centerY"},
				{"view1": self.w.status, "attribute1": "centerY", "view2": self.w.runButton, "attribute2": "centerY"},
			] + columnRules + followerRules + partnerRules,
			metrics={"inset": inset, "indent": inset + 16, "gap": 8, "row": 8, "stackRow": 8, "section": 12, "barGap": 12},
		)

		makeWindowResizable(self.w)  # resizable horizontally only

		# Load Settings:
		self.LoadPreferences()

		# Open window and focus on it:
		self.w.open()
		self.w.makeKey()

	def updateUI(self, sender=None):
		if sender in (self.w.checkALL, self.w.checkNONE, self.w.checkDEFAULT):
			excludedCheckSettings = ("scope", "includeNonExporting", "reuseTab", "verbose", "exclude")
			checkSettings = [
				k for k in self.prefDict.keys() if k not in excludedCheckSettings and (
					not k.endswith("Threshold") and not k.endswith("Angle") and not k.endswith("Tolerance") and not k.endswith("MinLength")
					or sender == self.w.checkDEFAULT
				)
			]
			for prefName in checkSettings:
				value = 0
				if sender == self.w.checkALL:
					value = 1
				elif sender == self.w.checkDEFAULT:
					value = self.prefDict[prefName]
				Glyphs.defaults[self.domain(prefName)] = value
			self.LoadPreferences()

		self.w.almostOrthogonalLinesMinLengthCheck.enable(self.w.almostOrthogonalLines.get())
		self.w.almostOrthogonalLinesMinLength.enable(self.w.almostOrthogonalLines.get() and self.w.almostOrthogonalLinesMinLengthCheck.get())

		allGlyphsInScope = self.w.scope.get() >= 1
		self.w.excludeText.enable(allGlyphsInScope)
		self.w.exclude.enable(allGlyphsInScope)
		self.w.includeNonExporting.enable(allGlyphsInScope)

		self.w.shallowCurveThreshold.enable(self.w.shallowCurve.get())
		self.w.shallowCurveBBoxThreshold.enable(self.w.shallowCurveBBox.get())
		self.w.almostOrthogonalLinesThreshold.enable(self.w.almostOrthogonalLines.get())
		self.w.shortHandlesThreshold.enable(self.w.shortHandles.get())
		self.w.angledHandlesAngle.enable(self.w.angledHandles.get())
		self.w.shortSegmentThreshold.enable(self.w.shortSegment.get())
		self.w.greenDiscontinuityTolerance.enable(self.w.greenDiscontinuity.get())

		anyOptionIsOn = (
			self.w.zeroHandles.get() or self.w.outwardHandles.get() or self.w.cuspingHandles.get() or self.w.largeHandles.get() or self.w.shortHandles.get()
			or self.w.angledHandles.get() or self.w.shallowCurveBBox.get() or self.w.shallowCurve.get() or self.w.shortSegment.get() or self.w.almostOrthogonalLines.get()
			or self.w.badOutlineOrder.get() or self.w.badPathDirections.get() or self.w.strayPoints.get() or self.w.twoPointOutlines.get() or self.w.offcurveAsStartPoint.get()
			or self.w.openPaths.get() or self.w.quadraticCurves.get() or self.w.decimalCoordinates.get() or self.w.emptyPaths.get() or self.w.greenDiscontinuity.get()
		)
		self.w.runButton.enable(anyOptionIsOn)

	def PathProblemFinderMain(self, sender):
		# clear macro window log:
		Glyphs.clearLog()

		# start taking time:
		start = timer()

		# update settings to the latest user input:
		self.SavePreferences()

		# Query user settings:
		zeroHandles = self.pref("zeroHandles")
		outwardHandles = self.pref("outwardHandles")
		cuspingHandles = self.pref("cuspingHandles")
		largeHandles = self.pref("largeHandles")
		offcurveAsStartPoint = self.pref("offcurveAsStartPoint")
		shortHandles = self.pref("shortHandles")
		shortHandlesThreshold = self.pref("shortHandlesThreshold")
		angledHandles = self.pref("angledHandles")
		angledHandlesAngle = float(self.pref("angledHandlesAngle"))
		shallowCurveBBox = self.pref("shallowCurveBBox")
		shallowCurveBBoxThreshold = self.pref("shallowCurveBBoxThreshold")
		shallowCurve = self.pref("shallowCurve")
		shallowCurveThreshold = self.pref("shallowCurveThreshold")
		almostOrthogonalLines = self.pref("almostOrthogonalLines")
		almostOrthogonalLinesThreshold = self.pref("almostOrthogonalLinesThreshold")
		almostOrthogonalLinesMinLengthCheck = self.pref("almostOrthogonalLinesMinLengthCheck")
		almostOrthogonalLinesMinLength = self.pref("almostOrthogonalLinesMinLength")
		shortSegment = self.pref("shortSegment")
		shortSegmentThreshold = self.pref("shortSegmentThreshold")
		badOutlineOrder = self.pref("badOutlineOrder")
		badPathDirections = self.pref("badPathDirections")
		strayPoints = self.pref("strayPoints")
		twoPointOutlines = self.pref("twoPointOutlines")
		openPaths = self.pref("openPaths")
		emptyPaths = self.pref("emptyPaths")
		quadraticCurves = self.pref("quadraticCurves")
		decimalCoordinates = self.pref("decimalCoordinates")
		greenDiscontinuity = self.pref("greenDiscontinuity")
		greenDiscontinuityTolerance = float(self.pref("greenDiscontinuityTolerance")) / 100.0
		allFonts, allGlyphs, _ = scopeFlags(self.prefInt("scope"))
		includeNonExporting = self.pref("includeNonExporting")
		reuseTab = self.pref("reuseTab")
		verbose = self.pref("verbose")
		exclude = str(self.pref("exclude")).strip()
		if exclude:
			excludedParticles = [name.strip().replace(" ", "") for name in exclude.split(",")]
		else:
			excludedParticles = []
			# make sure we avoid [""],
			# which would always make
			# the following method return True

		def nameIsExcluded(name):
			for particle in excludedParticles:
				if particle in name:
					return True
			return False

		theseFonts = fontsInScope(allFonts)
		countOfFontsWithIssues = 0
		totalLayerCount = 0
		totalGlyphCount = 0
		if not theseFonts:
			Message(
				title="No Font Open",
				message="The script requires a font. Open a font and run the script again.",
				OKButton=None,
			)
			return

		for fontIndex, thisFont in enumerate(theseFonts):
			try:
				thisFont.disableUpdateInterface()  # suppresses UI updates in Font View

				print(f"\n🪐 {self.title} Report for {thisFont.familyName}")
				if thisFont.filepath:
					print(thisFont.filepath)
				else:
					print("⚠️ The font file has not been saved yet.")
				print()

				# determine the glyphs to work through:
				if allGlyphs:
					glyphs = [g for g in glyphsInScope(thisFont, True) if (includeNonExporting or g.export) and not nameIsExcluded(g.name)]
				else:
					glyphs = glyphsInScope(thisFont, False)

				glyphCount = len(glyphs)
				print(f"Processing {glyphCount} glyphs:")

				allTestLayers = []
				allTestReports = []

				layersWithZeroHandles = []
				allTestLayers.append(layersWithZeroHandles)
				allTestReports.append("Zero Handles")
				layersWithOutwardHandles = []
				allTestLayers.append(layersWithOutwardHandles)
				allTestReports.append("Outward Handles")
				layersWithCuspingHandles = []
				allTestLayers.append(layersWithCuspingHandles)
				allTestReports.append("Cusping Handles")
				layersWithLargeHandles = []
				allTestLayers.append(layersWithLargeHandles)
				allTestReports.append("Large Handles")
				layersWithShortHandles = []
				allTestLayers.append(layersWithShortHandles)
				allTestReports.append("Short Handles")
				layersWithAngledHandles = []
				allTestLayers.append(layersWithAngledHandles)
				allTestReports.append("Angled Handles")
				layersWithShallowCurve = []
				allTestLayers.append(layersWithShallowCurve)
				allTestReports.append("Shallow Curve")
				layersWithShallowCurveBBox = []
				allTestLayers.append(layersWithShallowCurveBBox)
				allTestReports.append("Small Curve BBox")
				layersWithAlmostOrthogonalLines = []
				allTestLayers.append(layersWithAlmostOrthogonalLines)
				allTestReports.append("Almost Orthogonal Lines")
				layersWithshortSegments = []
				allTestLayers.append(layersWithshortSegments)
				allTestReports.append("Short Line Segments")
				layersWithBadOutlineOrder = []
				allTestLayers.append(layersWithBadOutlineOrder)
				allTestReports.append("Bad Outline Order")
				layersWithBadPathDirections = []
				allTestLayers.append(layersWithBadPathDirections)
				allTestReports.append("Bad Path Orientation")
				layersWithOffcurveAsStartpoint = []
				allTestLayers.append(layersWithOffcurveAsStartpoint)
				allTestReports.append("Off-curve as start point")
				layersWithStrayPoints = []
				allTestLayers.append(layersWithStrayPoints)
				allTestReports.append("Stray Points")
				layersWithTwoPointOutlines = []
				allTestLayers.append(layersWithTwoPointOutlines)
				allTestReports.append("Two-Point Outlines")
				layersWithOpenPaths = []
				allTestLayers.append(layersWithOpenPaths)
				allTestReports.append("Open Paths")
				layersWithQuadraticCurves = []
				allTestLayers.append(layersWithQuadraticCurves)
				allTestReports.append("Quadratic Curves")
				layersWithDecimalCoordinates = []
				allTestLayers.append(layersWithDecimalCoordinates)
				allTestReports.append("Decimal Coordinates")
				layersWithEmptyPaths = []
				allTestLayers.append(layersWithEmptyPaths)
				allTestReports.append("Empty Paths")
				layersWithGreenDiscontinuity = []
				allTestLayers.append(layersWithGreenDiscontinuity)
				allTestReports.append("G2 Discontinuity")

				progressSteps = glyphCount / 10
				progressCounter = 0
				stepsPerFont = 100 / len(theseFonts)
				firstStepPerFont = stepsPerFont * fontIndex
				for i, thisGlyph in enumerate(glyphs):
					# status update:
					if progressCounter > progressSteps:
						self.w.progress.set(firstStepPerFont + stepsPerFont * (i / glyphCount))
						progressCounter = 0
					progressCounter += 1
					self.w.status.set(f"🔠 {thisGlyph.name} 📄 {fontIndex + 1}")
					# print(f"{i + 1}. {thisGlyph.name}")

					# step through layers
					for thisLayer in thisGlyph.layers:
						if thisLayer.isMasterLayer or thisLayer.isSpecialLayer:

							if zeroHandles and hasZeroHandles(thisLayer):
								layersWithZeroHandles.append(thisLayer)
								if verbose:
									print(f"  ❌ Zero handle(s) on layer: {thisLayer.name}")

							if outwardHandles and hasOutwardHandles(thisLayer):
								layersWithOutwardHandles.append(thisLayer)
								if verbose:
									print(f"  ❌ Outward handle(s) on layer: {thisLayer.name}")

							if cuspingHandles and hasCuspingHandles(thisLayer):
								layersWithCuspingHandles.append(thisLayer)
								if verbose:
									print(f"  ❌ Cusping handle(s) on layer: {thisLayer.name}")

							if largeHandles and hasLargeHandles(thisLayer):
								layersWithLargeHandles.append(thisLayer)
								if verbose:
									print(f"  ❌ Large handle(s) on layer: {thisLayer.name}")

							if offcurveAsStartPoint and hasOffcurveAsStartPoint(thisLayer):
								layersWithOffcurveAsStartpoint.append(thisLayer)
								if verbose:
									print(f"  ❌ Off-curve as start point on layer: {thisLayer.name}")

							if shortHandles and hasShortHandles(thisLayer, threshold=float(shortHandlesThreshold)):
								layersWithShortHandles.append(thisLayer)
								if verbose:
									print(f"  ❌ Short handle(s) on layer: {thisLayer.name}")

							if angledHandles and hasAngledHandles(thisLayer, angledHandlesAngle):
								layersWithAngledHandles.append(thisLayer)
								if verbose:
									print(f"  ❌ Angled handle(s) on layer: {thisLayer.name}")

							if shallowCurve and hasShallowCurve(thisLayer, threshold=float(shallowCurveThreshold)):
								layersWithShallowCurve.append(thisLayer)
								if verbose:
									print(f"  ❌ Shallow curve(s) on layer: {thisLayer.name}")

							if shallowCurveBBox and hasShallowCurveBBox(thisLayer, threshold=float(shallowCurveBBoxThreshold)):
								layersWithShallowCurveBBox.append(thisLayer)
								if verbose:
									print(f"  ❌ Shallow curve bbox(es) on layer: {thisLayer.name}")

							if almostOrthogonalLines and hasAlmostOrthogonalLines(thisLayer, threshold=float(almostOrthogonalLinesThreshold), minLength=float(almostOrthogonalLinesMinLength), minLengthCheck=almostOrthogonalLinesMinLengthCheck):
								layersWithAlmostOrthogonalLines.append(thisLayer)
								if verbose:
									print(f"  ❌ Almost orthogonal line(s) on layer: {thisLayer.name}")

							if shortSegment and hasShortSegment(thisLayer, threshold=float(shortSegmentThreshold)):
								layersWithshortSegments.append(thisLayer)
								if verbose:
									print(f"  ❌ Short line(s) on layer: {thisLayer.name}")

							if badOutlineOrder and hasBadOutlineOrder(thisLayer):
								layersWithBadOutlineOrder.append(thisLayer)
								if verbose:
									print(f"  ❌ Bad outline order(s) on layer: {thisLayer.name}")

							if badPathDirections and hasBadPathDirections(thisLayer):
								layersWithBadPathDirections.append(thisLayer)
								if verbose:
									print(f"  ❌ Bad path direction(s) on layer: {thisLayer.name}")

							if strayPoints and hasStrayPoints(thisLayer):
								layersWithStrayPoints.append(thisLayer)
								if verbose:
									print(f"  ❌ Stray points on layer: {thisLayer.name}")

							if twoPointOutlines and hasTwoPointOutlines(thisLayer):
								layersWithTwoPointOutlines.append(thisLayer)
								if verbose:
									print(f"  ❌ Two-point outline(s) on layer: {thisLayer.name}")

							if openPaths:
								shouldProcess = True
								for nameStart in canHaveOpenOutlines:
									if nameStart in thisGlyph.name:
										shouldProcess = False
								if shouldProcess and hasOpenPaths(thisLayer):
									layersWithOpenPaths.append(thisLayer)
									if verbose:
										print(f"  ❌ Open path(s) on layer: {thisLayer.name}")

							if decimalCoordinates and hasDecimalCoordinates(thisLayer):
								layersWithDecimalCoordinates.append(thisLayer)
								if verbose:
									print(f"  ❌ Decimal coordinates in layer: {thisLayer.name}")

							if quadraticCurves and hasQuadraticCurves(thisLayer):
								layersWithQuadraticCurves.append(thisLayer)
								if verbose:
									print(f"  ❌ Quadratic curves in layer: {thisLayer.name}")

							if emptyPaths and hasEmptyPaths(thisLayer):
								layersWithEmptyPaths.append(thisLayer)
								if verbose:
									print(f"  ❌ Empty paths in layer: {thisLayer.name}")

							if greenDiscontinuity:
								greenIssues = findGreenDiscontinuity(thisLayer, tolerance=greenDiscontinuityTolerance)
								if greenIssues:
									layersWithGreenDiscontinuity.append(thisLayer)
									for node, deviation, inRadius, outRadius in greenIssues:
										node.selected = True
									if verbose:
										for node, deviation, inRadius, outRadius in greenIssues:
											print(f"  ❌ G2 {deviation * 100:.1f}% in '{thisGlyph.name}' ({thisLayer.name}) at ({node.x:.0f}, {node.y:.0f})")
									else:
										worstDeviation = greenIssues[0][1]
										nodeCount = len(greenIssues)
										print(f"  ❌ G2 {worstDeviation * 100:.1f}% (worst of {nodeCount}) in '{thisGlyph.name}' ({thisLayer.name})")

				anyIssueFound = any(allTestLayers)
				countOfLayers = 0
				if anyIssueFound:
					countOfFontsWithIssues += 1
					tab = thisFont.currentTab
					if not tab or not reuseTab:
						# opens new Edit tab:
						tab = thisFont.newTab()
					tab.direction = 0  # force LTR
					layers = []

					currentMaster = thisFont.masters[tab.masterIndex]
					masterID = currentMaster.id

					# collect reports:
					for affectedLayers, reportTitle in zip(allTestLayers, allTestReports):
						countOfLayers += self.reportInTabAndMacroWindow(affectedLayers, reportTitle, layers, thisFont, masterID)

					tab.layers = layers

				totalLayerCount += countOfLayers
				totalGlyphCount += glyphCount

			except Exception as e:
				Glyphs.showMacroWindow()
				print(f"\n⚠️ Error in script:{e} \n")
				import traceback
				print(traceback.format_exc())
				print(thisFont)
				print()
			finally:
				thisFont.enableUpdateInterface()  # re-enables UI updates in Font View
				if thisFont.currentTab:  # update the Edit view, which draws the changed content live
					thisFont.currentTab.redraw()
					thisFont.currentTab.reflow()

		# take time:
		end = timer()
		timereport = reportTimeInNaturalLanguage(end - start)
		print(f"\nTotal time elapsed: {timereport}.\nDone.")
		self.w.status.set(f"✅ Done. {timereport}.")
		self.w.progress.set(100)

		if len(theseFonts) == 1:
			if countOfFontsWithIssues:
				Message(
					title=f"{thisFont.familyName}: found path problems",
					message=f"{self.title} found {countOfLayers} issue{'s' if countOfLayers != 1 else ''} in {glyphCount} glyph{'s' if glyphCount != 1 else ''}. Details in Macro Window.",
					OKButton=None
				)
			else:
				Message(
					title=f"{thisFont.familyName}: all clear!",
					message=f"{self.title} found no issues, congratulations! Details in Macro Window.",
					OKButton=None,
				)
		else:
			if countOfFontsWithIssues:
				Message(
					title=f"Found path problems in {countOfFontsWithIssues} fonts",
					message=f"{self.title} found {totalLayerCount} issue{'s' if totalLayerCount != 1 else ''} in {totalGlyphCount} glyph{'s' if totalGlyphCount != 1 else ''} of {len(theseFonts)} fonts. Details in Macro Window.",
					OKButton=None
				)
			else:
				Message(
					title=f"All clear in {len(theseFonts)} fonts!",
					message=f"{self.title} found no issues, congratulations! Details in Macro Window.",
					OKButton=None,
				)

	def reportInTabAndMacroWindow(self, layerList, title, layers, font, masterID):
		if layerList and font:
			# report in Tab:
			tabtext = f"{title}:"

			# split description into layers, so we do not use layers
			# (simply adding to tab.text will reset all layers to the current master)
			for letter in tabtext:
				g = font.glyphs[letter]
				if g:
					layer = g.layers[masterID]
					if layer:
						layers.append(layer)
			layers.append(newLineControlLayer())
			for layer in layerList:
				layers.append(layer)
			for i in range(2):
				layers.append(newLineControlLayer())

			# report in Macro Window:
			glyphNames = "/" + "/".join(set([layer.parent.name for layer in layerList]))
			print(f"\n🔠 {title}:\n{glyphNames}")

		return len(layerList)


PathProblemFinder()
