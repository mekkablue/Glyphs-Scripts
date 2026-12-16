# MenuTitle: Build Arrows
__doc__ = """
Draws ↑↓→← (optionally also ↗↘↙↖) from a few measurements: either as a stroked path with a _head component (Glyphs 4 and later), or as plain outlines with two overlapping paths for head and body. All arrows are rotations of the north-facing arrow around a #rotation anchor, which sits at the height of your choice.
"""

import math
import vanilla
from mekkablue import mekkaObject, StatusQuo, newAnchorWithName, SteppingEditText, integerFormatter, fontFileName, makeWindowResizable, enableRadioGroup
from GlyphsApp import Glyphs, GSPath, GSNode, GSHint, GSComponent, GSLINE, GSCURVE, GSOFFCURVE, GSSMOOTH, GSMetricsTypeAscender, GSMetricsTypeCapHeight, GSMetricsTypexHeight, Message
from AppKit import (
	NSColor,
	NSLayoutConstraintOrientationHorizontal,
	NSLayoutConstraintOrientationVertical,
	NSLayoutPriorityDefaultHigh,
	NSLayoutPriorityDefaultLow,
	NSLayoutPriorityRequired,
	NSLayoutPriorityWindowSizeStayPut,
	NSLineBreakByTruncatingTail,
	NSTextAlignmentRight,
)
from Foundation import NSPoint

# WORKAROUND (Glyphs 4.2, 4208): GlyphsApp exports CORNER, CAP, BRUSH and SEGMENT, but no constant for head components,
# whose hint type is GSHintTypeHead = 20 in the Core. To be reported at https://github.com/schriftgestalt/GlyphsSDK
HEAD = 20

headGlyphName = "_head.arrow"
rotationAnchorName = "#rotation"
directionDistance = 100  # of the direction anchor below the origin anchor in the head glyph
snapDistance = 12  # of the height slider to a stop, in permille of the ascender
fallbackAscender, fallbackCapHeight, fallbackXHeight = 800, 700, 500

# (character, rotation of the north arrow in degrees counterclockwise), the vertical arrow first:
cardinalArrows = (("↑", 0), ("→", -90), ("↓", 180), ("←", 90))
diagonalArrows = (("↗", -45), ("↘", -135), ("↙", 135), ("↖", 45))
doubleArrows = (("↕", 0), ("↔", -90))  # the vertical one first, the horizontal one is its rotation

heightStopNames = (
	"baseline",
	"half x-height",
	"average of half x-height and half cap height",
	"half cap height",
	"x-height",
	"ascender",
)

heightStopShortNames = ("baseline", "1/2 x-height", "avg of 1/2 x-height and 1/2 cap height", "1/2 cap height", "x-height", "ascender")

scopeChoices = (
	"Current master of frontmost font",
	"All masters of frontmost font",
	"All masters of all open fonts",
)


# ------------------------------------------------------------------------------
# Geometry. Pure functions, no Glyphs involved. Contours are lists of (x, y) tuples.
# ------------------------------------------------------------------------------

def lineIntersection(pointA, directionA, pointB, directionB):
	"""Where the two lines cross, or None if they are parallel."""
	determinant = directionA[0] * directionB[1] - directionA[1] * directionB[0]
	if abs(determinant) < 1e-9:
		return None
	factor = ((pointB[0] - pointA[0]) * directionB[1] - (pointB[1] - pointA[1]) * directionB[0]) / determinant
	return (pointA[0] + factor * directionA[0], pointA[1] + factor * directionA[1])


def unit(vector):
	length = math.hypot(vector[0], vector[1])
	return (vector[0] / length, vector[1] / length)


def roundEnd(startPoint, endPoint, startTangent, endTangent, curvature):
	"""
	An arch from startPoint to endPoint, built as two quarter curves that meet in an extremum. It leaves the start point in the direction of
	startTangent and arrives at the end point travelling in the direction of endTangent (a U-turn, so the two point roughly in opposite
	directions). It bulges along the difference of the two by half the chord. The handles are the curvature times the extent of the quarter,
	as for a circle. Returns (points, offcurve indexes, extremum index). The extremum is removed again when the path is made (see closedPath()).
	"""
	bulge = unit((startTangent[0] - endTangent[0], startTangent[1] - endTangent[1]))
	chord = (endPoint[0] - startPoint[0], endPoint[1] - startPoint[1])
	halfChord = math.hypot(chord[0], chord[1]) / 2.0
	along = unit(chord)
	across = along[0] * bulge[0] + along[1] * bulge[1]
	direction = unit((along[0] - across * bulge[0], along[1] - across * bulge[1]))  # at the extremum, from the start side to the end side
	middle = ((startPoint[0] + endPoint[0]) / 2.0, (startPoint[1] + endPoint[1]) / 2.0)
	extremum = (middle[0] + bulge[0] * halfChord, middle[1] + bulge[1] * halfChord)

	def extent(point, vector):
		return abs((extremum[0] - point[0]) * vector[0] + (extremum[1] - point[1]) * vector[1])

	startLength, endLength = curvature * extent(startPoint, bulge), curvature * extent(endPoint, bulge)
	startAcross, endAcross = curvature * extent(startPoint, direction), curvature * extent(endPoint, direction)
	points = [
		startPoint,
		(startPoint[0] + startTangent[0] * startLength, startPoint[1] + startTangent[1] * startLength),
		(extremum[0] - direction[0] * startAcross, extremum[1] - direction[1] * startAcross),
		extremum,
		(extremum[0] + direction[0] * endAcross, extremum[1] + direction[1] * endAcross),
		(endPoint[0] - endTangent[0] * endLength, endPoint[1] - endTangent[1] * endLength),
		endPoint,
	]
	return points, {1, 2, 4, 5}, 3


def arrowGeometry(bodyThickness, bodyLength, headThickness, headThin, headAngle, headSize, endAngle=0, fullShare=1.0, taperShare=1.0, curvature=None, stroked=False, roundHead=True):
	"""
	The north-facing arrow with its bottom end at (0, 0) and its tip at (0, bodyLength).
	Returns (geometry, problem). Exactly one of them is None.

	The head is one contour with an overlap, like the head of a chevron: the tip, the outer ends of the arms, and the inner edges,
	which run on past the axis and cross there. Their end points are connected by a short line. The arms are headThickness thick
	where the inner edges meet at the axis and headThin thick at their outer ends (both measured across the arm), so they taper.
	The outer ends are cut at endAngle: 0 is a vertical cut, 90 a horizontal one.
	The outline body (not the stroked one) is parallel up to the share fullShare (0 to 1) of its length, and then tapers to
	taperShare (0 to 1) of its thickness at the head.
	With a curvature (0 to 1, 0.5523 is a circle) the outer ends of the head arms are round (unless roundHead is False), and so is the bottom end of the outline body.
	The arches are within the measurements: the lowest point of the head is still at the head size. In the stroked mode the path starts
	half a thickness higher, so that its round cap ends at the bottom of the arrow too. Without a curvature the ends are straight.
	The result carries the indexes of the points that are handles (headOffcurves, bodyOffcurves) and of the extrema of the arches
	(headExtrema, bodyExtrema), which are removed when the paths are made.
	"""
	half = math.radians(headAngle / 2.0)
	sine, cosine, tangent = math.sin(half), math.cos(half), math.tan(half)
	ends = math.radians(endAngle)
	cut = headThin / math.sin(ends + half)  # length of the cut across the end of an arm
	arm = (headSize - cut * math.cos(ends)) / cosine  # length of the outer edge, from the tip to the outer corner of the end
	if arm <= 0:
		return None, "The head must be longer than the thin end of its arms."
	outer = (arm * sine, -arm * cosine)  # outer corner of the end of the right arm
	inner = (outer[0] - cut * math.sin(ends), outer[1] - cut * math.cos(ends))  # inner corner of the end, the lowest point of the head
	vertexY = -headThickness / sine  # of the inner edges, relative to the tip
	cutDirection = (-math.sin(ends), -math.cos(ends))
	armDirection = (sine, -cosine)  # of the outer edge of the right arm, toward its end
	arch = None
	if curvature is not None and roundHead:
		# The arch needs room: the cut moves back by the radius, and the arch makes up for it. It leaves the outer edge and runs back along the inner one
		# without a kink, so the arch follows the angles of the head.
		radius = cut / 2.0
		toVertex = unit((0.0 - inner[0], vertexY - inner[1]))
		bulge = unit((armDirection[0] - toVertex[0], armDirection[1] - toVertex[1]))
		movedPoint = (outer[0] - bulge[0] * radius, outer[1] - bulge[1] * radius)
		movedOuter = lineIntersection((0.0, 0.0), armDirection, movedPoint, cutDirection)
		movedInner = lineIntersection((0.0, vertexY), (inner[0], inner[1] - vertexY), movedPoint, cutDirection)
		if movedOuter is None or movedInner is None or movedOuter[1] >= 0:
			return None, "The head is too small for round ends."
		outer, inner = movedOuter, movedInner
		arch = roundEnd(outer, inner, armDirection, unit((0.0 - inner[0], vertexY - inner[1])), curvature)
	if inner[0] <= bodyThickness / 2.0:
		return None, "The head is not wider than the body. Increase head size or thighs, or decrease body thickness or head thin."
	if vertexY <= inner[1]:
		return None, "The head is too short for this thickness and angle."
	slope = (inner[1] - vertexY) / inner[0]  # of the right inner edge, negative: falls toward the end
	overlap = headThickness / 2.0
	overlapY = vertexY - overlap * slope  # where the inner edges end, above their crossing
	# counterclockwise, relative to the tip:
	head, headOffcurves, headExtrema = [(0.0, 0.0)], set(), set()
	if arch:
		archPoints, archOffcurves, archExtremum = arch
		leftArch = [(-x, y) for x, y in archPoints]  # from the outer corner to the inner corner
		rightArch = list(reversed(archPoints))  # from the inner corner to the outer corner
		head += leftArch
		headOffcurves |= {1 + index for index in archOffcurves}
		headExtrema.add(1 + archExtremum)
		head += [(overlap, overlapY), (-overlap, overlapY)]
		start = len(head)
		head += rightArch
		headOffcurves |= {start + index for index in archOffcurves}
		headExtrema.add(start + len(archPoints) - 1 - archExtremum)
	else:
		head += [(-outer[0], outer[1]), (-inner[0], inner[1]), (overlap, overlapY), (-overlap, overlapY), inner, outer]
	# the body ends inside the head, halfway between its outer and its inner edge at the edge of the body:
	outerEdgeY = -(bodyThickness / 2.0) / tangent
	innerEdgeY = vertexY + (bodyThickness / 2.0) * slope
	endY = (outerEdgeY + innerEdgeY) / 2.0  # relative to the tip
	halfBottom, halfTop = bodyThickness / 2.0, bodyThickness * taperShare / 2.0
	tapered = taperShare < 1.0 and fullShare < 1.0
	# The body must end above the crossing of the inner edges of the thighs, or its top and the thighs enclose a hole, but still inside the head,
	# below its outer edges, where the body is as wide as it is at its top:
	topHalf = halfTop if tapered and not stroked else halfBottom
	highest = -topHalf / tangent - 0.5
	lowest = vertexY + max(2.0, headThickness / 10.0)
	gapUnavoidable = lowest > highest and not stroked  # a thin head on a thick body: the body cannot reach above the crossing without leaving the head
	endY = min(max(endY, lowest), highest)
	if stroked:
		# the stroked path ends at the origin anchor of the head: always halfway between the crossing of the inner edges and the tip
		endY = vertexY / 2.0
	if bodyLength + endY <= 0:
		return None, "The body is too short for this head."
	bodyTop = bodyLength + endY
	parallelTop = fullShare * bodyTop
	rounded = curvature is not None and not stroked and bodyTop > halfBottom
	startY = halfBottom if curvature is not None and stroked else 0.0
	rightSide = []  # from the bottom to the top
	if tapered:
		if parallelTop > (halfBottom if rounded else 0):
			rightSide.append((halfBottom, parallelTop))
		rightSide.append((halfTop, bodyTop))
	else:
		rightSide.append((halfBottom, bodyTop))
	leftSide = [(-x, y) for x, y in reversed(rightSide)]  # from the top to the bottom
	# In the unavoidable case, a point in the middle of the top segment is pulled up, to halfway between the crossing of the inner edges and the tip:
	topPeak = [(0.0, bodyLength + vertexY / 2.0)] if gapUnavoidable and not stroked else []
	bodyOffcurves, bodyExtrema = set(), set()
	if rounded:
		# the arch from the right side of the body to the left one, through the bottom: its extremum is the first point
		archPoints, archOffcurves, archExtremum = roundEnd((halfBottom, halfBottom), (-halfBottom, halfBottom), (0.0, -1.0), (0.0, 1.0), curvature)
		bottom = archPoints  # from the right side to the left one
		body = [bottom[3], bottom[2], bottom[1], bottom[0]] + rightSide + topPeak + leftSide + [bottom[6], bottom[5], bottom[4]]
		bodyOffcurves = {1, 2, len(body) - 2, len(body) - 1}
		bodyExtrema = {0}
	else:
		body = [(-halfBottom, 0.0), (halfBottom, 0.0)] + rightSide + topPeak + leftSide
	return {
		"head": head,
		"headOffcurves": headOffcurves,
		"headExtrema": headExtrema,
		"headOrigin": (0.0, endY),  # relative to the tip; the origin anchor of the head glyph
		"body": body,
		"bodyOffcurves": bodyOffcurves,
		"bodyExtrema": bodyExtrema,
		"line": [(0.0, startY), (0.0, bodyTop)],
		"tip": (0.0, float(bodyLength)),
		"length": float(bodyLength),
		"bodyTop": bodyTop,
	}, None


def doubleArrowGeometry(single, headGeometry, length, bodyThickness, fullShare, taperShare, stroked):
	"""
	The north-facing double arrow, from its bottom tip at (0, 0) to its top tip at (0, length). The heads come from headGeometry (an
	arrow of that length), the lower one is the upper one turned around. The body is parallel in the middle, for as long as the parallel
	part of the single arrow (the geometry `single`) is, and tapers toward both heads within the space that is left.
	Returns (geometry, problem). Exactly one of them is None.
	"""
	endY = headGeometry["headOrigin"][1]  # relative to the tip, negative: the body ends inside the head
	bottom, top = -endY, length + endY
	if top <= bottom:
		return None, "The body is too short for two heads."
	half = bodyThickness / 2.0
	right = [(half, bottom), (half, top)]
	if taperShare < 1.0 and fullShare < 1.0 and not stroked:
		parallel = min(fullShare * single["bodyTop"], top - bottom)
		taper = (top - bottom - parallel) / 2.0
		thin = half * taperShare
		if taper > 0.5:
			right = [(thin, bottom), (half, bottom + taper), (half, top - taper), (thin, top)]
	body = right + [(-x, y) for x, y in reversed(right)]
	return {
		"head": headGeometry["head"],
		"headOffcurves": headGeometry["headOffcurves"],
		"headExtrema": headGeometry["headExtrema"],
		"head2": [(-x, -y) for x, y in headGeometry["head"]],  # absolute, the lower head
		"head2Offcurves": headGeometry["headOffcurves"],
		"head2Extrema": headGeometry["headExtrema"],
		"body": body,
		"bodyOffcurves": set(),
		"bodyExtrema": set(),
		"line": [(0.0, bottom), (0.0, top)],
		"tip": (0.0, float(length)),
		"length": float(length),
	}, None


def rotatedAround(point, pivot, degrees):
	cosine, sine = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
	x, y = point[0] - pivot[0], point[1] - pivot[1]
	return (pivot[0] + x * cosine - y * sine, pivot[1] + x * sine + y * cosine)


def placedArrow(geometry, shiftY, degrees, sidebearing, rotationShare):
	"""
	The arrow lifted by shiftY, rotated around the #rotation anchor, and moved to the right so that its left sidebearing is the sidebearing.
	The anchor is at the given share (0 to 1) of the body length on the axis, and its height does not change by the rotation.
	Returns a dict with integer coordinates: head, body, line, anchor (x, y) and width.
	"""
	pivot = (0.0, rotationShare * geometry["length"] + shiftY)
	headPoints = [(x + geometry["tip"][0], y + geometry["tip"][1]) for x, y in geometry["head"]]
	contours = {"head": headPoints, "body": geometry["body"], "line": geometry["line"]}
	headKeys = ("head", "head2") if "head2" in geometry else ("head", )  # a double arrow has a second head
	if "head2" in geometry:
		contours["head2"] = geometry["head2"]
	moved = {}
	for key, points in contours.items():
		moved[key] = [rotatedAround((x, y + shiftY), pivot, degrees) for x, y in points]
	# the extent: the points that are on the curve (the handles of the round ends lie outside of it)
	onCurve = [point for key in headKeys + ("body", ) for index, point in enumerate(moved[key]) if index not in geometry[key + "Offcurves"]]
	left = min(x for x, y in onCurve)
	right = max(x for x, y in onCurve)
	shiftX = sidebearing - left
	placed = {key: [(int(round(x + shiftX)), int(round(y))) for x, y in points] for key, points in moved.items()}
	placed["anchor"] = (int(round(pivot[0] + shiftX)), int(round(pivot[1])))
	for key in [name + kind for name in headKeys + ("body", ) for kind in ("Offcurves", "Extrema")]:
		placed[key] = geometry[key]
	placed["width"] = int(round(right - left + 2 * sidebearing))
	return placed


def headOutline(geometry):
	"""The contour of the head glyph: the tip at the origin of the glyph, rounded to integers, and the anchors."""
	head = [(int(round(x)), int(round(y))) for x, y in geometry["head"]]
	originX, originY = int(round(geometry["headOrigin"][0])), int(round(geometry["headOrigin"][1]))
	onCurve = [point for index, point in enumerate(head) if index not in geometry["headOffcurves"]]
	left = min(x for x, y in onCurve)
	right = max(x for x, y in onCurve)
	return {
		"head": head,
		"offcurves": geometry["headOffcurves"],
		"extrema": geometry["headExtrema"],
		"origin": (originX, originY),
		"direction": (originX, originY - directionDistance),
		"width": right - left,
	}


# ------------------------------------------------------------------------------
# Glyphs helpers
# ------------------------------------------------------------------------------

def metricPosition(font, master, metricType, fallback):
	"""The position of the (unfiltered) metric of that type in the master, or the fallback."""
	for metric in font.metrics:
		if metric.type == metricType and metric.filter is None:
			position = master.metrics[metric.id].position
			if position and position > 0:
				return position
	return fallback


def heightStops(font, master):
	"""The six positions the height slider snaps to in the master, in the order of heightStopNames."""
	xHeight = metricPosition(font, master, GSMetricsTypexHeight, fallbackXHeight)
	capHeight = metricPosition(font, master, GSMetricsTypeCapHeight, fallbackCapHeight)
	ascender = metricPosition(font, master, GSMetricsTypeAscender, fallbackAscender)
	halfX, halfCap = xHeight / 2.0, capHeight / 2.0
	return [0.0, halfX, (halfX + halfCap) / 2.0, halfCap, float(xHeight), float(ascender)]


def closedPath(points, offcurves=(), extrema=(), smoothEnds=False):
	"""
	A closed GSPath. The points with these indexes are handles; an on-curve point after a handle is a curve point, smooth if a handle follows.
	The extrema are on-curve points that were needed to construct arches; they are removed again, keeping the shape and normalizing the handles.
	With smoothEnds, the on-curve points where an arch meets a straight segment become smooth (green) nodes, and their handles are
	realigned with that segment, so that the arch runs tangentially into the edge.
	"""
	path = GSPath()
	count = len(points)
	for index, (x, y) in enumerate(points):
		if index in offcurves:
			nodeType = GSOFFCURVE
		else:
			nodeType = GSCURVE if (index - 1) % count in offcurves else GSLINE
		node = GSNode(NSPoint(x, y), type=nodeType)
		if nodeType == GSCURVE and (index + 1) % count in offcurves:
			node.smooth = True
		path.nodes.append(node)
	path.closed = True
	extremumNodes = [path.nodes[index] for index in extrema]
	for node in extremumNodes:
		path.removeNodeCheckKeepShape_normalizeHandles_(node, True)
	if smoothEnds:
		nodes = list(path.nodes)
		for index, node in enumerate(nodes):
			if node.type == GSOFFCURVE:
				continue
			previousNode, nextNode = nodes[index - 1], nodes[(index + 1) % len(nodes)]
			if (previousNode.type == GSOFFCURVE) == (nextNode.type == GSOFFCURVE):
				continue  # a corner between two lines, or a node inside a curve
			handle, lineNeighbor = (previousNode, nextNode) if previousNode.type == GSOFFCURVE else (nextNode, previousNode)
			node.connection = GSSMOOTH
			path.setSmooth_withCenterNode_oppositeNode_(handle, node, lineNeighbor)
	return path


def openPath(points):
	path = GSPath()
	for x, y in points:
		path.nodes.append(GSNode(NSPoint(x, y), type=GSLINE))
	path.closed = False
	return path


def centerBackground(layer, center=None):
	"""
	Moves the background horizontally so that the center of its bounding box is at the center of the one of the foreground (or at `center`).
	Glyphs lets the background drift sideways when the foreground is redrawn, so this is done after each edit.
	"""
	background = layer.background
	if len(background.shapes) == 0:
		return
	if center is None:
		bounds = layer.bounds
		center = bounds.origin.x + bounds.size.width / 2.0
	backgroundBounds = background.bounds
	shift = int(round(center - (backgroundBounds.origin.x + backgroundBounds.size.width / 2.0)))
	if shift:
		background.applyTransform((1, 0, 0, 1, shift, 0))


def clearHints(layer):
	for index in reversed(range(len(layer.hints))):
		del layer.hints[index]


def setAnchor(layer, anchorName, position):
	if anchorName in layer.anchors:
		del layer.anchors[anchorName]
	layer.anchors[anchorName] = newAnchorWithName(anchorName, NSPoint(*position))


class BuildArrows(mekkaObject):
	prefDict = {
		"drawMode": 0,
		"includeDiagonals": False,
		"includeDoubles": False,
		"buildComposites": False,
		"headThickness": 50,
		"headThin": 40,
		"endAngle": 0,
		"headAngle": 90,
		"headSize": 300,
		"bodyThickness": 50,
		"bodyLength": 500,
		"bodyFull": 100,
		"bodyTaper": 100,
		"butt": 0,
		"buttCurvature": 58,
		"keepHeadStraight": False,
		"horizontalLength": 100,
		"diagonalLength": 100,
		"doubleHorizontal": 140,
		"doubleVertical": 140,
		"sidebearing": 70,
		"rotation": 50,
		"height": 500,  # in permille of the ascender; replaced by the stop if the slider is snapped
		"backup": True,
		"scope": 0,
	}

	def __init__(self):
		windowWidth = 420
		windowHeight = 1  # Auto Layout grows the window to the height the content needs
		self.w = vanilla.FloatingWindow(
			(windowWidth, windowHeight),
			"Build Arrows",
			autosaveName=self.domain("mainwindow"),  # stores last window position and width
		)
		self.backedUp = set()  # layers whose previous outlines we already looked at in this session
		self.statusQuo = StatusQuo()  # what the glyphs looked like before this script touched them, for Cancel
		storedStop = Glyphs.defaults[self.domain("heightStop")]
		self.stopIndex = 2 if storedStop is None else int(storedStop)  # the stop the height slider is snapped to, or -1

		self.w.descriptionText = vanilla.TextBox(
			"auto",
			"Draws the north-facing arrow first, then rotates it around the #rotation anchor to build the other directions. The anchor sits at the height set below. Changes show live in the font.",
			sizeStyle="small",
			selectable=True,
		)

		self.w.drawMode = vanilla.VerticalRadioGroup("auto", ("Stroked path and _head component (Glyphs 4)", "Outlines: separate paths for head and body"), callback=self.SavePreferences, sizeStyle="small")
		self.w.drawMode.setToolTip("Stroked: the body is an open path with a stroke width, and the head is the glyph %s, attached to the end of the path (anchors: origin and direction). Outlines: the body is a rectangle and the head a contour that overlaps it, both filled outlines." % headGlyphName)

		self.w.includeDiagonals = vanilla.CheckBox("auto", "Also build diagonal arrows ↗↘↙↖", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.includeDiagonals.setToolTip("Off: only the arrows facing north, south, east and west. On: also the four diagonal ones.")

		self.w.includeDoubles = vanilla.CheckBox("auto", "Also build double arrows ↔↕", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.includeDoubles.setToolTip("Also draws leftrightarrow and updownarrow, with a head at each end. Their lengths are set in the Adjustments row.")

		self.w.drawModeLine = vanilla.HorizontalLine("auto")

		self.w.buildComposites = vanilla.CheckBox("auto", "Build composites", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.buildComposites.setToolTip("Off: every arrow gets its own outlines. On: the north-facing arrow is drawn, and the other arrows are made of it as unaligned components, rotated around its #rotation anchor, so the anchor stays at its height. The horizontal placement comes from the sidebearings, which are metrics keys. Then the adjustments of the lengths do not apply.")

		# the measurements: one row for the head, one for the body, a mini label behind each field
		measurements = (
			("headThickness", "Thick", "Thickness of the head arms where the inner edges meet at the axis, in units.", integerFormatter(1, 999), "50"),
			("headThin", "Thin", "Thickness of the head arms at their outer ends, in units. The smaller it is, the more the arms taper.", integerFormatter(1, 999), "40"),
			("headSize", "Size", "Size of the head in units: from its tip to the lowest point of its outer ends.", integerFormatter(1, 3000), "300"),
			("endAngle", "Ends", "Angle of the cut at the outer ends of the head arms in degrees. 0 cuts vertically, 90 horizontally.", integerFormatter(0, 90), "0"),
			("headAngle", "Thighs", "Opening angle of the head in degrees. 90 means 45° to the left and 45° to the right of the axis.", integerFormatter(10, 170), "90"),
			("bodyThickness", "Thick", "Thickness of the body in units. It is the stroke width in the stroked mode.", integerFormatter(1, 999), "50"),
			("bodyLength", "Length", "Length of the arrow in units: from the bottom end of the body to the tip of the head (in the north-facing arrow).", integerFormatter(1, 3000), "500"),
			("bodyFull", "% full width", "Outlines only. How much of the body, from its bottom end to the head, keeps the full thickness. Below 100% the body stays parallel up to there and then tapers. 100% is a body that does not taper.", integerFormatter(0, 100), "100"),
			("bodyTaper", "% at head", "Outlines only. Thickness of the body where it meets the head, in percent of the body thickness. 100% is no taper, 0% a body that tapers to a point. Works only if the full width is below 100%.", integerFormatter(0, 100), "100"),
		)
		self.measurementNames = [name for name, label, tooltip, formatter, value in measurements]
		for name, label, tooltip, formatter, value in measurements:
			labelView = vanilla.TextBox("auto", label, sizeStyle="small")
			labelView.setToolTip(tooltip)
			setattr(self.w, name + "Text", labelView)
			field = SteppingEditText("auto", value, formatter=formatter, callback=self.SavePreferences, sizeStyle="small")
			field.setToolTip(tooltip + " Use the arrow keys to step.")
			field.getNSTextField().setAlignment_(NSTextAlignmentRight)
			setattr(self.w, name, field)
		for rowName, rowText in (("head", "Head"), ("angles", "Angles"), ("body", "Body"), ("taper", "Taper")):
			rowLabel = vanilla.TextBox("auto", rowText, sizeStyle="small")
			rowLabel.setToolTip("The %s of the arrow." % {"angles": "angles of the head", "taper": "taper of the outline body (outlines only)"}.get(rowName, "measurements of the " + rowName))
			setattr(self.w, rowName + "Label", rowLabel)

		self.w.adjustmentsLabel = vanilla.TextBox("auto", "Adjustments", sizeStyle="small")
		tooltipText = "Stretches the body, including the position of the #rotation anchor on it, before the ends are rounded, so that the arches are not distorted. The head does not change."
		self.w.adjustmentsLabel.setToolTip(tooltipText)
		self.w.horizontalLength = SteppingEditText("auto", "100", formatter=integerFormatter(10, 500), callback=self.SavePreferences, sizeStyle="small")
		self.w.horizontalLength.setToolTip("Length of the body of the horizontal arrows (east and west) in percent of the Length above. " + tooltipText + " Use the arrow keys to step.")
		self.w.horizontalLengthText = vanilla.TextBox("auto", "% ←→", sizeStyle="small")
		self.w.horizontalLengthText.setToolTip("Length of the body of the horizontal arrows (east and west) in percent of the Length above. " + tooltipText)
		self.w.diagonalLength = SteppingEditText("auto", "100", formatter=integerFormatter(10, 500), callback=self.SavePreferences, sizeStyle="small")
		self.w.diagonalLength.setToolTip("Length of the body of the diagonal arrows in percent of the Length above. " + tooltipText + " Use the arrow keys to step.")
		self.w.diagonalLengthText = vanilla.TextBox("auto", "% ↖↘↙↗", sizeStyle="small")
		self.w.diagonalLengthText.setToolTip("Length of the body of the diagonal arrows in percent of the Length above. " + tooltipText)
		tooltipText = "Length of the double arrows in percent of the single arrow body of the same direction. The thick middle of the body stays as long as in the single arrow, the tapers get squeezed into the rest."
		self.w.doubleLabel = vanilla.TextBox("auto", "", sizeStyle="small")
		self.w.doubleHorizontal = SteppingEditText("auto", "140", formatter=integerFormatter(10, 500), callback=self.SavePreferences, sizeStyle="small")
		self.w.doubleHorizontal.setToolTip("Length of ↔. " + tooltipText + " Use the arrow keys to step.")
		self.w.doubleHorizontalText = vanilla.TextBox("auto", "% ↔", sizeStyle="small")
		self.w.doubleHorizontalText.setToolTip("Length of ↔. " + tooltipText)
		self.w.doubleVertical = SteppingEditText("auto", "140", formatter=integerFormatter(10, 500), callback=self.SavePreferences, sizeStyle="small")
		self.w.doubleVertical.setToolTip("Length of ↕. " + tooltipText + " Use the arrow keys to step.")
		self.w.doubleVerticalText = vanilla.TextBox("auto", "% ↕", sizeStyle="small")
		self.w.doubleVerticalText.setToolTip("Length of ↕. " + tooltipText)
		for field in (self.w.horizontalLength, self.w.diagonalLength, self.w.doubleHorizontal, self.w.doubleVertical):
			field.getNSTextField().setAlignment_(NSTextAlignmentRight)

		tooltipText = "The ends of the arrow: the bottom end of the body and the outer ends of the thighs of the head. Straight: cut off. Round: arches with the curvature next to it. In the stroked mode the body gets a round line cap instead, and only the head is drawn with the arches."
		self.w.buttLabel = vanilla.TextBox("auto", "Butts", sizeStyle="small")
		self.w.buttLabel.setToolTip(tooltipText)
		self.w.butt = vanilla.PopUpButton("auto", ("Straight", "Round"), callback=self.SavePreferences, sizeStyle="small")
		self.w.butt.setToolTip(tooltipText)
		tooltipText = "Curv. is short for curvature. Only with round butts: length of the handles of the arches in percent of their radius (in the stroked mode: only those of the head). 55% is closest to a circle; 0% turns the round end into a bevel."
		self.w.buttCurvature = SteppingEditText("auto", "58", formatter=integerFormatter(0, 100), callback=self.SavePreferences, sizeStyle="small")
		self.w.buttCurvature.setToolTip(tooltipText + " Use the arrow keys to step.")
		self.w.buttCurvature.getNSTextField().setAlignment_(NSTextAlignmentRight)
		self.w.buttCurvatureText = vanilla.TextBox("auto", "% curv.", sizeStyle="small")
		self.w.buttCurvatureText.setToolTip(tooltipText)
		self.w.keepHeadStraight = vanilla.CheckBox("auto", "Keep head butts straight", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.keepHeadStraight.setToolTip("Only with round butts: the ends of the head thighs stay cut off, and only the bottom end of the body is round, with the curv. (curvature) next to it.")

		tooltipText = "Distance between the arrow and the edge of the glyph, on each side, in units. The right sidebearing is kept as =|, the left one."
		self.w.sidebearingLabel = vanilla.TextBox("auto", "Sidebearings", sizeStyle="small")
		self.w.sidebearingLabel.setToolTip(tooltipText)
		self.w.sidebearing = SteppingEditText("auto", "70", formatter=integerFormatter(0, 999), callback=self.SavePreferences, sizeStyle="small")
		self.w.sidebearing.setToolTip(tooltipText + " Use the arrow keys to step.")
		self.w.sidebearing.getNSTextField().setAlignment_(NSTextAlignmentRight)
		self.w.sidebearingText = vanilla.TextBox("auto", "units, RSB =|", sizeStyle="small")

		tooltipText = "Where the #rotation anchor sits along the body of the north-facing arrow: 0% is the bottom end, 100% the tip. All other arrows are this arrow rotated around the anchor."
		self.w.rotationLabel = vanilla.TextBox("auto", "Rotation", sizeStyle="small")
		self.w.rotationLabel.setToolTip(tooltipText)
		self.w.rotation = vanilla.Slider("auto", minValue=0, maxValue=100, value=50, callback=self.SavePreferences, sizeStyle="small")
		self.w.rotation.setToolTip(tooltipText)
		self.w.rotationValue = vanilla.TextBox("auto", "50%", sizeStyle="small")
		self.w.rotationValue.setToolTip(tooltipText)

		tooltipText = "The height of the #rotation anchor: the north-facing arrow is moved up or down until the anchor sits here. From the baseline to the ascender. The slider snaps to useful heights of the master, and the text below tells which one."
		self.w.heightLabel = vanilla.TextBox("auto", "Height", sizeStyle="small")
		self.w.heightLabel.setToolTip(tooltipText)
		self.w.height = vanilla.Slider("auto", minValue=0, maxValue=1000, value=500, callback=self.heightChanged, sizeStyle="small")
		self.w.height.setToolTip(tooltipText)
		self.w.heightValue = vanilla.TextBox("auto", "", sizeStyle="small")
		self.w.heightValue.setToolTip(tooltipText)
		self.w.heightText = vanilla.TextBox("auto", "", sizeStyle="mini")
		self.w.heightText.setToolTip("Names the height the slider is snapped to. Stops: " + ", ".join(heightStopNames) + ".")

		self.w.backup = vanilla.CheckBox("auto", "Backup in background", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.backup.setToolTip("Before a layer is overwritten for the first time in this session, copies its outlines into the background. Does nothing if the background already holds something.")

		tooltipText = "Which fonts and masters are drawn. All measurements are the same in all masters; only the height of the anchor follows the metrics of each master."
		self.w.scopeLabel = vanilla.TextBox("auto", "Scope", sizeStyle="small")
		self.w.scopeLabel.setToolTip(tooltipText)
		self.w.scope = vanilla.PopUpButton("auto", scopeChoices, callback=self.SavePreferences, sizeStyle="small")
		self.w.scope.setToolTip(tooltipText)

		self.w.status = vanilla.TextBox("auto", "🤖 Ready. 💬 See tooltips for help.", sizeStyle="small")
		self.w.status.setToolTip("Reports what the script is doing, and what it did.")

		self.w.cancelButton = vanilla.Button("auto", "Cancel", callback=self.cancel)
		self.w.cancelButton.setToolTip("Puts all glyphs back as they were when the script started, deletes the glyphs it created, and closes the window.")
		self.w.tabButton = vanilla.Button("auto", "Open Tab", callback=self.openTab)
		self.w.tabButton.setToolTip("Opens a new Edit tab with the arrows.")
		self.w.drawButton = vanilla.Button("auto", "Draw", callback=self.drawButtonCallback)
		self.w.drawButton.setToolTip("Draws the arrows with the current values, and reports in the Macro Window.")
		self.w.setDefaultButton(self.w.drawButton)

		# secondary info text takes a semantic color:
		for hint in (self.w.sidebearingText, self.w.heightText, self.w.rotationValue, self.w.heightValue):
			hint.getNSTextField().setTextColor_(NSColor.tertiaryLabelColor())
		for valueView in (self.w.rotationValue, self.w.heightValue):
			valueView.getNSTextField().setAlignment_(NSTextAlignmentRight)
			valueView.getNSTextField().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			valueView.getNSTextField().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)
		# long texts shorten instead of widening the window:
		for textView in (self.w.status, self.w.heightText):
			nsTextField = textView.getNSTextField()
			nsTextField.setLineBreakMode_(NSLineBreakByTruncatingTail)
			nsTextField.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		# the description wraps: it takes the width it is given instead of demanding one long line
		self.w.descriptionText.getNSTextField().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		# sliders and the popup take the leftover width:
		for slider in (self.w.rotation, self.w.height):
			slider.getNSSlider().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		self.w.scope.getNSPopUpButton().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)

		# the labels in front of the rows end at one x-position:
		labelNames = ("headLabel", "anglesLabel", "bodyLabel", "taperLabel", "buttLabel", "adjustmentsLabel", "doubleLabel", "sidebearingLabel", "rotationLabel", "heightLabel", "scopeLabel")
		widestLabel = "sidebearingLabel"
		for labelName in labelNames:
			nsLabel = getattr(self.w, labelName).getNSTextField()
			nsLabel.setAlignment_(NSTextAlignmentRight)
			nsLabel.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			nsLabel.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)

		# checkboxes and buttons stretch vertically by default; hugging makes the window as tall as the content
		for view in self.w.getNSWindow().contentView().subviews():
			view.setContentHuggingPriority_forOrientation_(NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationVertical)

		def aligned(viewName, otherName, attribute):
			return {"view1": getattr(self.w, viewName), "attribute1": attribute, "view2": getattr(self.w, otherName), "attribute2": attribute}

		rules = [
			"H:|-inset-[descriptionText]-inset-|",
			"H:|-inset-[drawMode]-(>=inset)-|",
			"H:|-inset-[drawModeLine]-inset-|",
			"H:|-inset-[includeDiagonals]-(>=inset)-|",
			"H:|-inset-[includeDoubles]-(>=inset)-|",
			"H:|-inset-[buildComposites]-(>=inset)-|",
			"H:|-inset-[headLabel]-gap-[headThickness(fieldWidth)]-tight-[headThicknessText]-pair-[headThin(fieldWidth)]-tight-[headThinText]-pair-[headSize(fieldWidth)]-tight-[headSizeText]-(>=inset)-|",
			"H:|-inset-[anglesLabel]-gap-[endAngle(fieldWidth)]-tight-[endAngleText]-pair-[headAngle(fieldWidth)]-tight-[headAngleText]-(>=inset)-|",
			"H:|-inset-[bodyLabel]-gap-[bodyThickness(fieldWidth)]-tight-[bodyThicknessText]-pair-[bodyLength(fieldWidth)]-tight-[bodyLengthText]-(>=inset)-|",
			"H:|-inset-[taperLabel]-gap-[bodyFull(fieldWidth)]-tight-[bodyFullText]-pair-[bodyTaper(fieldWidth)]-tight-[bodyTaperText]-(>=inset)-|",
			"H:|-inset-[buttLabel]-gap-[butt(>=90)]-gap-[buttCurvature(fieldWidth)]-tight-[buttCurvatureText]-pair-[keepHeadStraight]-(>=inset)-|",
			"H:|-inset-[adjustmentsLabel]-gap-[horizontalLength(fieldWidth)]-tight-[horizontalLengthText]-pair-[diagonalLength(fieldWidth)]-tight-[diagonalLengthText]-(>=inset)-|",
			"H:|-inset-[doubleLabel]-gap-[doubleHorizontal(fieldWidth)]-tight-[doubleHorizontalText]-pair-[doubleVertical(fieldWidth)]-tight-[doubleVerticalText]-(>=inset)-|",
			"H:|-inset-[sidebearingLabel]-gap-[sidebearing(fieldWidth)]-gap-[sidebearingText]-(>=inset)-|",
			"H:|-inset-[rotationLabel]-gap-[rotation(>=100)]-gap-[rotationValue(40)]-inset-|",
			"H:|-inset-[heightLabel]-gap-[height(>=100)]-gap-[heightValue(40)]-inset-|",
			"H:[heightText]-inset-|",
			"H:|-inset-[scopeLabel]-gap-[scope]-inset-|",
			"H:|-inset-[backup]-(>=inset)-|",
			"H:|-inset-[status]-inset-|",
			"H:|-inset-[cancelButton(>=70)]-gap-[tabButton]-(>=inset)-[drawButton(>=70)]-inset-|",
			(
				"V:|-inset-[descriptionText(42)]-row-[drawMode(radioHeight)]-row-[drawModeLine(1)]-row-[includeDiagonals]-checkRow-[includeDoubles]-checkRow-[buildComposites]"
				"-section-[headThickness]-row-[endAngle]-row-[bodyThickness]-row-[bodyFull]-row-[butt]-row-[horizontalLength]-row-[doubleHorizontal]-section-[sidebearing]-row-[rotation]-row-[height]-tight-[heightText]"
				"-section-[scope]-row-[backup]-section-[status]-inset-[drawButton]-inset-|"
			),
			"V:[tabButton]-inset-|",
			"V:[cancelButton]-inset-|",
			aligned("heightText", "height", "leading"),
		]
		# everything in a measurement row sits on the vertical center of its first field:
		for fieldName, otherNames in (
			("headThickness", ("headLabel", "headThicknessText", "headThin", "headThinText", "headSize", "headSizeText")),
			("endAngle", ("anglesLabel", "endAngleText", "headAngle", "headAngleText")),
			("horizontalLength", ("adjustmentsLabel", "horizontalLengthText", "diagonalLength", "diagonalLengthText")),
			("doubleHorizontal", ("doubleLabel", "doubleHorizontalText", "doubleVertical", "doubleVerticalText")),
			("butt", ("buttLabel", "buttCurvature", "buttCurvatureText", "keepHeadStraight")),
			("bodyFull", ("taperLabel", "bodyFullText", "bodyTaper", "bodyTaperText")),
			("bodyThickness", ("bodyLabel", "bodyThicknessText", "bodyLength", "bodyLengthText")),
		):
			for otherName in otherNames:
				rules.append(aligned(otherName, fieldName, "centerY"))
		rules += [aligned("doubleHorizontalText", "horizontalLengthText", "width"), aligned("doubleVerticalText", "diagonalLengthText", "width")]
		rules += [aligned(labelName, widestLabel, "width") for labelName in labelNames if labelName != widestLabel]
		# everything in a row sits on the vertical center of its field:
		rowFields = (
			("sidebearing", ("sidebearingLabel", "sidebearingText")),
			("rotation", ("rotationLabel", "rotationValue")),
			("height", ("heightLabel", "heightValue")),
			("scope", ("scopeLabel", )),
		)
		for fieldName, otherNames in rowFields:
			for otherName in otherNames:
				rules.append(aligned(otherName, fieldName, "centerY"))
		self.w.addAutoPosSizeRules(rules, metrics={"inset": 15, "gap": 8, "row": 8, "section": 12, "checkRow": 5, "tight": 4, "pair": 10, "fieldWidth": 45, "radioHeight": self.w.drawMode.getFittingHeight()})

		# resizable horizontally; the narrowest width at which every row fits is the minimum:
		makeWindowResizable(self.w, fitWidth=True)

		self.LoadPreferences()
		if Glyphs.versionNumber < 4.0:
			# stroked paths and head components exist in Glyphs 4 and later:
			self.w.drawMode.set(1)
			enableRadioGroup(self.w.drawMode, False)
		self.syncHeightSlider()
		self.updateUI()
		self.draw()  # show the current values right away; the previous outlines go to the background if that option is on
		self.w.open()
		self.fitHeightKeepingTop()
		self.w.makeKey()

	# ------------------------------------------------------------------ UI

	def fitHeightKeepingTop(self):
		"""
		The window is exactly as tall as its content needs, and keeps its top edge where it is. A height restored from an earlier
		layout (the frame is autosaved) differs from the fixed height limits, and the first resize would then jump to the limit
		and move the window up or down.
		"""
		nsWindow = self.w.getNSWindow()
		fittingHeight = nsWindow.contentView().fittingSize().height
		frame = nsWindow.frame()
		delta = fittingHeight - nsWindow.contentRectForFrameRect_(frame).size.height
		if abs(delta) > 0.5:
			frame.origin.y -= delta
			frame.size.height += delta
			nsWindow.setFrame_display_(frame, True)
		# the height limits were measured before the window was open and laid out; they must match the height it has now:
		minSize, maxSize = nsWindow.contentMinSize(), nsWindow.contentMaxSize()
		nsWindow.setContentMinSize_((minSize.width, fittingHeight))
		nsWindow.setContentMaxSize_((maxSize.width, fittingHeight))

	def referenceStops(self):
		"""The stops of the frontmost font's current master, in permille of its ascender, and the ascender in units."""
		font = Glyphs.font
		if not font:
			return [0.0, 250.0, 400.0, 500.0, 700.0, 1000.0], fallbackAscender
		stops = heightStops(font, font.selectedFontMaster)
		ascender = stops[-1] or fallbackAscender
		return [stop / ascender * 1000.0 for stop in stops], ascender

	def syncHeightSlider(self):
		"""If the slider is snapped, it sits on that stop of the current master, whatever the stored permille says."""
		if self.stopIndex >= 0:
			stops, ascender = self.referenceStops()
			self.w.height.set(stops[self.stopIndex])

	def heightChanged(self, sender):
		stops, ascender = self.referenceStops()
		value = self.w.height.get()
		nearest = min(range(len(stops)), key=lambda index: abs(stops[index] - value))
		if abs(stops[nearest] - value) <= snapDistance:
			self.stopIndex = nearest
			self.w.height.set(stops[nearest])
		else:
			self.stopIndex = -1
		self.SavePreferences(sender)

	def updateUI(self, sender=None):
		# the taper of the body exists in the outline mode only:
		outlines = self.w.drawMode.get() == 1
		for name in ("taperLabel", "bodyFull", "bodyFullText", "bodyTaper", "bodyTaperText"):
			getattr(self.w, name).enable(outlines)
		for name in ("adjustmentsLabel", "horizontalLength", "horizontalLengthText", "diagonalLength", "diagonalLengthText"):
			getattr(self.w, name).enable(not self.w.buildComposites.get())
		doubles = self.w.includeDoubles.get()
		for name in ("doubleVertical", "doubleVerticalText"):
			getattr(self.w, name).enable(bool(doubles))
		for name in ("doubleHorizontal", "doubleHorizontalText"):
			getattr(self.w, name).enable(bool(doubles) and not self.w.buildComposites.get())  # composites: ↔ is ↕ turned around
		for name in ("buttCurvature", "buttCurvatureText", "keepHeadStraight"):
			getattr(self.w, name).enable(self.w.butt.get() == 1)
		self.w.rotationValue.set("%i%%" % int(round(self.w.rotation.get())))
		stops, ascender = self.referenceStops()
		self.w.heightValue.set("%i" % int(round(self.w.height.get() / 1000.0 * ascender)))
		if self.stopIndex >= 0:
			self.w.heightText.set("📌 " + heightStopNames[self.stopIndex])
		else:
			value = self.w.height.get()
			above = max(index for index, stop in enumerate(stops) if stop <= value)
			below = min(above + 1, len(stops) - 1)
			self.w.heightText.set(f"between {heightStopShortNames[above]} and {heightStopShortNames[below]}")

	def SavePreferences(self, sender=None):
		super().SavePreferences(sender)
		self.setPref("heightStop", self.stopIndex)
		# live preview: touching any control redraws the arrows
		self.draw()

	def setStatus(self, text):
		"""Sets the status line and redraws it right away, so it shows while the script is busy."""
		self.w.status.set(text)
		self.w.status.getNSTextField().display()

	def drawButtonCallback(self, sender):
		super().SavePreferences(sender)  # take the current UI state, but do not preview twice
		self.setPref("heightStop", self.stopIndex)
		self.draw(report=True)

	def arrowCharacters(self):
		characters = [character for character, degrees in cardinalArrows]
		if self.prefBool("includeDiagonals"):
			characters += [character for character, degrees in diagonalArrows]
		if self.prefBool("includeDoubles"):
			characters += [character for character, degrees in doubleArrows]
		return characters

	def cancel(self, sender):
		"""Recreates the state from before the script started, and closes the window."""
		self.w.close()  # first, so that no live preview draws again
		layers, deleted = self.statusQuo.restore()
		Glyphs.showNotification("Build Arrows", f"Cancelled: restored {layers} layers, deleted {deleted} new glyphs.")

	def openTab(self, sender):
		font = Glyphs.font
		if font:
			lines = [cardinalArrows] + ([diagonalArrows] if self.w.includeDiagonals.get() else []) + ([doubleArrows] if self.w.includeDoubles.get() else [])
			text = "\n".join("".join("/%s" % Glyphs.niceGlyphName(character) for character, degrees in line) for line in lines)
			font.newTab(text)
			font.tool = "TextTool"  # ready for typing

	# ------------------------------------------------------------------ Drawing

	def settings(self):
		return {
			"stroked": self.prefInt("drawMode") == 0 and Glyphs.versionNumber >= 4.0,
			"headThickness": self.prefInt("headThickness"),
			"headThin": self.prefInt("headThin"),
			"endAngle": self.prefInt("endAngle"),
			"headAngle": self.prefInt("headAngle"),
			"headSize": self.prefInt("headSize"),
			"bodyThickness": self.prefInt("bodyThickness"),
			"bodyLength": self.prefInt("bodyLength"),
			"butt": self.prefInt("butt"),
			"buttCurvature": self.prefInt("buttCurvature") / 100.0,
			"keepHeadStraight": self.prefBool("keepHeadStraight"),
			"composites": self.prefBool("buildComposites"),
			"horizontalLength": 1.0 if self.prefBool("buildComposites") else self.prefInt("horizontalLength") / 100.0,
			"diagonalLength": 1.0 if self.prefBool("buildComposites") else self.prefInt("diagonalLength") / 100.0,
			"doubleVertical": self.prefInt("doubleVertical") / 100.0,
			"doubleHorizontal": (self.prefInt("doubleVertical") if self.prefBool("buildComposites") else self.prefInt("doubleHorizontal")) / 100.0,
			"bodyFull": self.prefInt("bodyFull") / 100.0,
			"bodyTaper": self.prefInt("bodyTaper") / 100.0,
			"sidebearing": self.prefInt("sidebearing"),
			"rotationShare": self.prefFloat("rotation") / 100.0,
			"height": self.prefFloat("height"),
			"stopIndex": self.stopIndex,
			"backup": self.prefBool("backup"),
			"scope": self.prefInt("scope"),
			"arrows": [arrow for arrow in cardinalArrows + (diagonalArrows if self.prefBool("includeDiagonals") else ()) + (doubleArrows if self.prefBool("includeDoubles") else ())],
		}

	def targets(self, scope):
		"""Returns (font, master IDs) tuples according to the scope. Master IDs are None for all masters."""
		fonts = list(Glyphs.fonts) if scope == 2 else ([Glyphs.font] if Glyphs.font else [])
		return [(font, {font.selectedFontMaster.id} if scope == 0 else None) for font in fonts]

	def backUp(self, glyph, layer):
		"""Once per session, copies the outlines into the background, unless the background holds something already."""
		key = (glyph.name, layer.layerId)
		if key in self.backedUp:
			return
		self.backedUp.add(key)
		if len(layer.shapes) == 0 or len(layer.background.shapes) > 0:
			return
		for shape in layer.shapes:
			layer.background.shapes.append(shape.copy())
		layer.background.decomposeComponents()

	def glyphNamed(self, font, glyphName, report):
		existed = font.glyphs[glyphName] is not None
		glyph = self.statusQuo.glyphNamed(font, glyphName)
		if not existed and report:
			print(f"\t🔠 Created {glyphName}")
		return glyph

	def heightInMaster(self, font, master, settings):
		stops = heightStops(font, master)
		if settings["stopIndex"] >= 0:
			return stops[settings["stopIndex"]]
		return settings["height"] / 1000.0 * stops[-1]

	def drawHeadGlyph(self, glyph, layer, geometry, settings):
		if settings["backup"]:
			self.backUp(glyph, layer)
		outline = headOutline(geometry)
		layer.shapes = None
		clearHints(layer)
		layer.shapes.append(closedPath(outline["head"], outline["offcurves"], outline["extrema"], smoothEnds=True))
		layer.cleanUpPaths()
		setAnchor(layer, "origin", outline["origin"])
		setAnchor(layer, "direction", outline["direction"])
		layer.width = outline["width"]
		centerBackground(layer)

	def drawArrowGlyph(self, glyph, layer, geometry, character, degrees, settings, heightY, rotationShare=None):
		"""Double arrows pass 0.5: their #rotation anchor is in the middle of the body."""
		double = "head2" in geometry
		rotationShare = settings["rotationShare"] if rotationShare is None else rotationShare
		shiftY = heightY - rotationShare * geometry["length"]
		placed = placedArrow(geometry, shiftY, degrees, settings["sidebearing"], rotationShare)
		if settings["backup"]:
			self.backUp(glyph, layer)
		layer.shapes = None
		clearHints(layer)
		if settings["stroked"]:
			path = openPath(placed["line"])
			path.attributes["strokeWidth"] = settings["bodyThickness"]
			if settings["butt"] == 1 and not double:
				path.attributes["lineCapStart"] = "1"  # round (wide), the first of the line caps in Glyphs, the bottom end of the arrow
			layer.shapes.append(path)
			# the head docks on the end of the path, a double arrow has one at the start too:
			for node in ((path.nodes[0], path.nodes[-1]) if double else (path.nodes[-1], )):
				hint = GSHint()
				hint.type = HEAD
				hint.name = headGlyphName
				hint.originNode = node
				layer.hints.append(hint)
		else:
			layer.shapes.append(closedPath(placed["body"], placed["bodyOffcurves"], placed["bodyExtrema"]))
			layer.shapes.append(closedPath(placed["head"], placed["headOffcurves"], placed["headExtrema"], smoothEnds=True))
			if double:
				layer.shapes.append(closedPath(placed["head2"], placed["head2Offcurves"], placed["head2Extrema"], smoothEnds=True))
		setAnchor(layer, rotationAnchorName, placed["anchor"])
		layer.width = placed["width"]
		if not settings["stroked"]:
			layer.cleanUpPaths()  # the end of the shaping
			# the sidebearings are set last: the extent of the finished curves (after fitting the arches) is measured, not the one of the construction
			bounds = layer.bounds
			shiftX = int(round(settings["sidebearing"] - bounds.origin.x))
			if shiftX != 0:
				for path in layer.paths:
					for node in path.nodes:
						node.position = NSPoint(node.position.x + shiftX, node.position.y)
				anchor = layer.anchors[rotationAnchorName]
				anchor.position = NSPoint(anchor.position.x + shiftX, anchor.position.y)
			layer.width = int(round(bounds.origin.x + shiftX + bounds.size.width + settings["sidebearing"]))
		layer.updateMetrics()
		layer.syncMetrics()
		# the bounds of a stroked path do not include its stroke and the heads; the sidebearings are equal, so the center is half the width:
		centerBackground(layer, layer.width / 2.0 if settings["stroked"] else None)
		return placed

	def drawComposite(self, glyph, layer, northGlyph, northLayer, degrees, settings):
		"""
		The arrow as an unaligned component of the north-facing arrow, rotated around its #rotation anchor, so the anchor does not move.
		The horizontal placement is left to the metrics keys of the glyph (sidebearings), the vertical one is the one of the anchor.
		"""
		anchorPosition = northLayer.anchors[rotationAnchorName].position
		anchorX, anchorY = anchorPosition.x, anchorPosition.y
		cosine, sine = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
		shiftX = anchorX - (anchorX * cosine - anchorY * sine)
		shiftY = anchorY - (anchorX * sine + anchorY * cosine)
		if settings["backup"]:
			self.backUp(glyph, layer)
		layer.shapes = None
		clearHints(layer)
		component = GSComponent(northGlyph.name)
		layer.shapes.append(component)
		component.automaticAlignment = False
		component.transform = (cosine, sine, -sine, cosine, shiftX, shiftY)
		layer.width = northLayer.width
		layer.updateMetrics()
		layer.syncMetrics()
		# the anchor lives in the north-facing arrow only; one left from drawing the arrow with outlines is removed:
		if rotationAnchorName in layer.anchors:
			del layer.anchors[rotationAnchorName]
		centerBackground(layer)

	def drawFont(self, font, masterIDs, settings, report):
		"""Draws the arrows in the masters of the font. Returns (layer count, problem)."""
		# The length adjustments stretch the body before its ends are rounded, so the arches are not distorted. The head stays the same.
		geometries = {}
		fullShare = 1.0 if settings["stroked"] else settings["bodyFull"]
		taperShare = 1.0 if settings["stroked"] else settings["bodyTaper"]

		def buildGeometry(length):
			return arrowGeometry(settings["bodyThickness"], length, settings["headThickness"], settings["headThin"], settings["headAngle"], settings["headSize"], settings["endAngle"], fullShare, taperShare, settings["buttCurvature"] if settings["butt"] == 1 else None, settings["stroked"], not settings["keepHeadStraight"])

		for factor in {1.0, settings["horizontalLength"], settings["diagonalLength"]}:
			geometries[factor], problem = buildGeometry(settings["bodyLength"] * factor)
			if problem:
				return 0, problem if factor == 1.0 else f"{problem} (adjusted length: {int(round(settings['bodyLength'] * factor))})"
		geometry = geometries[1.0]
		# double arrows: a percentage of the body of the single arrow in the same direction
		doubleGeometries = {}
		for character, degrees in settings["arrows"]:
			if (character, degrees) in doubleArrows:
				singleFactor, doubleFactor = (1.0, settings["doubleVertical"]) if degrees == 0 else (settings["horizontalLength"], settings["doubleHorizontal"])
				length = settings["bodyLength"] * singleFactor * doubleFactor
				headGeometry, problem = buildGeometry(length)
				if headGeometry:
					doubleGeometries[degrees], problem = doubleArrowGeometry(geometries[singleFactor], headGeometry, length, settings["bodyThickness"], fullShare, taperShare, settings["stroked"])
				if problem:
					return 0, f"{problem} (double arrow, length: {int(round(length))})"
		masters = [master for master in font.masters if masterIDs is None or master.id in masterIDs]
		glyphs = {character: self.glyphNamed(font, Glyphs.niceGlyphName(character), report) for character, degrees in settings["arrows"]}
		headGlyph = self.glyphNamed(font, headGlyphName, report) if settings["stroked"] else None
		count = 0
		font.disableUpdateInterface()
		try:
			for master in masters:
				heightY = self.heightInMaster(font, master, settings)
				if headGlyph is not None:
					self.setStatus(f"🔠 {headGlyph.name}")
					self.statusQuo.layer(font, headGlyph, headGlyph.layers[master.id])
					self.drawHeadGlyph(headGlyph, headGlyph.layers[master.id], geometry, settings)
					count += 1
				for character, degrees in settings["arrows"]:
					glyph = glyphs[character]
					self.setStatus(f"🔠 {glyph.name}")
					# the sidebearings are metrics keys: the left one a number, the right one the same as the left:
					glyph.leftMetricsKey = "=%i" % settings["sidebearing"]
					glyph.rightMetricsKey = "=|"
					glyph.widthMetricsKey = None
					layer = glyph.layers[master.id]
					self.statusQuo.layer(font, glyph, layer)
					double = (character, degrees) in doubleArrows
					northCharacter = doubleArrows[0][0] if double else cardinalArrows[0][0]
					if settings["composites"] and character != northCharacter:
						northGlyph = glyphs[northCharacter]
						self.drawComposite(glyph, layer, northGlyph, northGlyph.layers[master.id], degrees, settings)
						count += 1
						continue
					if double:
						self.drawArrowGlyph(glyph, layer, doubleGeometries[degrees], character, degrees, settings, heightY, 0.5)
						count += 1
						continue
					factor = 1.0 if degrees % 180 == 0 else (settings["horizontalLength"] if degrees % 180 == 90 else settings["diagonalLength"])
					self.drawArrowGlyph(glyph, layer, geometries[factor], character, degrees, settings, heightY)
					count += 1
				if report:
					print(f"\t✅ {master.name}: anchor at height {int(round(heightY))}")
		finally:
			font.enableUpdateInterface()
		if font.currentTab:
			font.currentTab.redraw()
		return count, None

	def draw(self, report=False):
		"""Draws the arrows in the scope. Quiet for the live preview, with a report for the Draw button."""
		settings = self.settings()
		targets = self.targets(settings["scope"])
		if not targets:
			self.setStatus("⚠️ No font open.")
			return
		if report:
			Glyphs.clearLog()
			print("Build Arrows\n")
		self.setStatus("🛠️ Drawing…")
		total, firstProblem = 0, None
		try:
			for font, masterIDs in targets:
				if report:
					print(f"📄 {fontFileName(font)}")
				count, problem = self.drawFont(font, masterIDs, settings, report)
				total += count
				if problem:
					firstProblem = firstProblem or problem
					if report:
						print(f"\t⚠️ {problem}")
		except Exception:
			import traceback
			print(traceback.format_exc())
			Glyphs.showMacroWindow()
			return
		if firstProblem:
			self.setStatus(f"⚠️ {firstProblem}")
		else:
			self.setStatus(f"✅ Drew {total} layers.")
			if report:
				Glyphs.showNotification("Build Arrows", f"Drew {total} layers. Details in Macro Window.")


font = Glyphs.font
if font:
	BuildArrows()
else:
	Message(title="No Font Open", message="Build Arrows needs a font. Please open one and run the script again.", OKButton=None)
