# MenuTitle: Mark Maker
__doc__ = """
Draws the 12 combining marks that correspond to the legacy marks (gravecomb, acutecomb, circumflexcomb, caroncomb, brevecomb, ringcomb, tildecomb, dieresiscomb, dotaccentcomb, hungarumlautcomb, cedillacomb, ogonekcomb) from a few measurements. All marks above the letter are centered on one line above the x-height (see the diacritics standards at learn.microsoft.com/typography), with _top on the x-height and top on the upper edge of the mark; cedilla and ogonek hang from the baseline with _bottom/_ogonek and bottom/ogonek. Optionally also .case and .narrow variants and the legacy marks as auto-aligned composites.
"""

import math
import vanilla
from mekkablue import mekkaObject, newGlyphWithName, newAnchorWithName, UpdateButton, SteppingEditText, integerFormatter, decimalFormatter, fontFileName, makeWindowResizable
from GlyphsApp import Glyphs, GSPath, GSNode, GSComponent, GSLINE, GSCURVE, GSOFFCURVE, GSMetricsTypeCapHeight, GSMetricsTypexHeight, Message
from AppKit import (
	NSAlert,
	NSAlertFirstButtonReturn,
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

# (legacy mark, combining mark, position, has a .narrow variant)
MARKS = (
	("grave", "gravecomb", "top", False),
	("acute", "acutecomb", "top", False),
	("circumflex", "circumflexcomb", "top", True),
	("caron", "caroncomb", "top", True),
	("breve", "brevecomb", "top", True),
	("ring", "ringcomb", "top", False),
	("tilde", "tildecomb", "top", True),
	("dieresis", "dieresiscomb", "top", True),
	("dotaccent", "dotaccentcomb", "top", False),
	("hungarumlaut", "hungarumlautcomb", "top", False),
	("cedilla", "cedillacomb", "bottom", False),
	("ogonek", "ogonekcomb", "bottom", False),
)
# anchors of the combining marks: the one in the mark (on the metric line) and the one for stacking (on the bbox edge)
ANCHOR_NAMES = {"cedilla": ("_bottom", "bottom"), "ogonek": ("_ogonek", "ogonek")}
DEFAULT_ANCHOR_NAMES = ("_top", "top")

# Width, height and angle are set for the breve, the tilde and the acute; all other marks derive from them:
ACUTE_HEIGHT = 1.5  # acute, grave and hungarumlaut: height relative to the height field
HUNGARUMLAUT_SPAN = 0.6  # bounding box of both strokes of the hungarumlaut, relative to the width field
CHEVRON_HEIGHT = 1.25  # circumflex and caron: height relative to the height field (their width is the width field)
BREVE_HEIGHT = 1.0  # breve: height relative to the height field (its width is the width field)
TILDE_WIDTH = 1.1  # tilde: width relative to the width field (its height is the height field)
RING_DIAMETER = 0.55  # ring: outer diameter relative to the width field
DIERESIS_SPAN = 0.7  # dieresis: bounding box of both dots, relative to the width field
CEDILLA_HEIGHT = 1.4  # cedilla: height relative to the height field
CEDILLA_WIDTH = 0.5  # cedilla: width relative to the width field
OGONEK_HEIGHT = 1.2  # ogonek: height relative to the height field
OGONEK_WIDTH = 0.6  # ogonek: width relative to the width field

KAPPA = 0.5522847498  # Bézier handle length for circles, relative to the radius
MIN_CUT = 0.7  # a vertical or horizontal end cut is turned toward the perpendicular if it would be longer than 1/MIN_CUT of the stroke
TILDE_HANDLE_START = 0.33  # Bézier handle lengths (fraction of a quarter wave) that approximate a sine wave
TILDE_HANDLE_END = 0.36
DIAGONAL_SHARE = 1 / 6  # acute: 1/3 of the black is left of the anchor, 2/3 right (grave reversed): the anchor is 1/6 off the bbox center
DOT_GAP = 1.3  # dieresis: the centers of the dots are at least this many dot sizes apart
fallbackThinnest = 40  # if the master has no horizontal stem
fallbackThickest = 70  # if the master has no vertical stem

styleChoices = (
	"🇫🇷🇵🇱 Vertical cuts",
	"🇪🇸🇲🇽🇧🇷🇵🇹 Rotated cuts",
	"🇨🇿🇸🇰 Horizontal cuts",
)
dotShapeChoices = ("Round", "Square")
scopeChoices = (
	"Current font, current master",
	"Current font, all masters",
	"All fonts, current master",
	"All fonts, all masters",
)


# ------------------------------------------------------------------------------
# Geometry. Pure functions, no Glyphs involved. A contour is a closed list of
# (x, y, isOffcurve) tuples; outer contours run counterclockwise.
# ------------------------------------------------------------------------------

def mapPoints(contour, function):
	result = []
	for x, y, isOffcurve in contour:
		newX, newY = function(x, y)
		result.append((newX, newY, isOffcurve))
	return result


def translate(contour, shiftX, shiftY):
	return mapPoints(contour, lambda x, y: (x + shiftX, y + shiftY))


def mirrorHorizontally(contour):
	"""Mirrors at x=0, and reverses the order so that the direction of the contour is kept."""
	return list(reversed(mapPoints(contour, lambda x, y: (-x, y))))


def mirrorVertically(contour):
	"""Mirrors at y=0, and reverses the order so that the direction of the contour is kept."""
	return list(reversed(mapPoints(contour, lambda x, y: (x, -y))))


def segmentsOf(contour):
	"""Returns (start, offcurves, end) tuples: a line if there are no offcurves, a cubic curve if there are two."""
	count = len(contour)
	start = next(index for index, node in enumerate(contour) if not node[2])
	segments = []
	previous = contour[start]
	offcurves = []
	for step in range(1, count + 1):
		node = contour[(start + step) % count]
		if node[2]:
			offcurves.append(node)
		else:
			segments.append((previous, offcurves, node))
			previous = node
			offcurves = []
	return segments


def cubicValue(p0, p1, p2, p3, t):
	u = 1 - t
	return u * u * u * p0 + 3 * u * u * t * p1 + 3 * u * t * t * p2 + t * t * t * p3


def cubicExtrema(p0, p1, p2, p3):
	"""The values of one coordinate of a cubic curve at its extremes inside the curve."""
	a = (p1 - p0) - 2 * (p2 - p1) + (p3 - p2)
	b = 2 * ((p2 - p1) - (p1 - p0))
	c = p1 - p0
	roots = []
	if abs(a) < 1e-9:
		if abs(b) > 1e-9:
			roots.append(-c / b)
	else:
		discriminant = b * b - 4 * a * c
		if discriminant >= 0:
			root = math.sqrt(discriminant)
			roots += [(-b + root) / (2 * a), (-b - root) / (2 * a)]
	return [cubicValue(p0, p1, p2, p3, t) for t in roots if 0 < t < 1]


def bounds(contours):
	"""Returns (minX, minY, maxX, maxY) of the exact outlines, curve extremes included."""
	xs, ys = [], []
	for contour in contours:
		for start, offcurves, end in segmentsOf(contour):
			xs += [start[0], end[0]]
			ys += [start[1], end[1]]
			if len(offcurves) == 2:
				xs += cubicExtrema(start[0], offcurves[0][0], offcurves[1][0], end[0])
				ys += cubicExtrema(start[1], offcurves[0][1], offcurves[1][1], end[1])
	return min(xs), min(ys), max(xs), max(ys)


def signedArea(contour):
	"""Area of the contour (positive: counterclockwise), curves flattened."""
	points = []
	for start, offcurves, end in segmentsOf(contour):
		points.append((start[0], start[1]))
		if len(offcurves) == 2:
			for step in range(1, 12):
				t = step / 12.0
				points.append((cubicValue(start[0], offcurves[0][0], offcurves[1][0], end[0], t), cubicValue(start[1], offcurves[0][1], offcurves[1][1], end[1], t)))
	area = 0.0
	for index, (x, y) in enumerate(points):
		nextX, nextY = points[(index + 1) % len(points)]
		area += x * nextY - nextX * y
	return area / 2.0


def oriented(contour, counterclockwise=True):
	if (signedArea(contour) > 0) != counterclockwise:
		return list(reversed(contour))
	return contour


def polygon(points):
	return [(x, y, False) for x, y in points]


def ellipseArc(centerX, centerY, radiusX, radiusY, startDegrees, endDegrees, curvature=None):
	"""
	Nodes of an elliptical arc in segments of at most 90°, from the first to the last on-curve node.
	A positive sweep is counterclockwise. curvature is the handle length relative to the radius (0.5523 is a true circle).
	"""
	sweep = endDegrees - startDegrees
	count = max(1, int(math.ceil(abs(sweep) / 90.0 - 1e-9)))
	step = sweep / count
	direction = 1 if step > 0 else -1
	factor = 4.0 / 3.0 * math.tan(math.radians(abs(step)) / 4.0)
	if curvature is not None:
		factor *= curvature / KAPPA
	nodes = []
	for index in range(count):
		angle0 = math.radians(startDegrees + index * step)
		angle1 = math.radians(startDegrees + (index + 1) * step)
		p0 = (centerX + radiusX * math.cos(angle0), centerY + radiusY * math.sin(angle0))
		p3 = (centerX + radiusX * math.cos(angle1), centerY + radiusY * math.sin(angle1))
		tangent0 = (-radiusX * math.sin(angle0), radiusY * math.cos(angle0))
		tangent3 = (-radiusX * math.sin(angle1), radiusY * math.cos(angle1))
		if index == 0:
			nodes.append((p0[0], p0[1], False))
		nodes.append((p0[0] + direction * factor * tangent0[0], p0[1] + direction * factor * tangent0[1], True))
		nodes.append((p3[0] - direction * factor * tangent3[0], p3[1] - direction * factor * tangent3[1], True))
		nodes.append((p3[0], p3[1], False))
	return nodes


def ellipseContour(centerX, centerY, radiusX, radiusY, curvature=None, counterclockwise=True):
	nodes = ellipseArc(centerX, centerY, radiusX, radiusY, 0, 360, curvature)[:-1]  # the last node is the first again
	return nodes if counterclockwise else list(reversed(nodes))


def rectangle(left, bottom, right, top):
	return polygon(((left, bottom), (right, bottom), (right, top), (left, top)))


def unit(vector):
	length = math.hypot(vector[0], vector[1]) or 1.0
	return (vector[0] / length, vector[1] / length)


def lineIntersection(pointA, directionA, pointB, directionB):
	"""Intersection of the lines pointA + s*directionA and pointB + t*directionB, or None if they are parallel."""
	cross = directionA[0] * directionB[1] - directionA[1] * directionB[0]
	if abs(cross) < 1e-9:
		return None
	s = ((pointB[0] - pointA[0]) * directionB[1] - (pointB[1] - pointA[1]) * directionB[0]) / cross
	return (pointA[0] + s * directionA[0], pointA[1] + s * directionA[1])


def cutDirection(style, direction):
	"""
	Unit vector along the cut at the end of a stroke that runs in this direction. Style 0: vertical cut, 1: perpendicular
	to the stroke (the stroke is a rotated rectangle), 2: horizontal cut. A vertical or horizontal cut that is nearly
	parallel to the stroke would be very long, so it is turned toward the perpendicular, to 45° against the perpendicular.
	"""
	normal = (-direction[1], direction[0])
	if style == 1:
		return normal
	cut = (0.0, 1.0) if style == 0 else (1.0, 0.0)
	acrossStroke = cut[0] * normal[0] + cut[1] * normal[1]
	if abs(acrossStroke) >= MIN_CUT:
		return cut
	alongStroke = cut[0] * direction[0] + cut[1] * direction[1]
	sideSign = 1.0 if acrossStroke >= 0 else -1.0
	alongSign = 1.0 if alongStroke >= 0 else -1.0
	return unit((normal[0] * MIN_CUT * sideSign + direction[0] * math.sqrt(1 - MIN_CUT**2) * alongSign, normal[1] * MIN_CUT * sideSign + direction[1] * math.sqrt(1 - MIN_CUT**2) * alongSign))


def endCorners(end, direction, thickness, style):
	"""The two corners of the cut at the end of a stroke: (on the left of the direction, on the right)."""
	normal = (-direction[1], direction[0])
	cut = cutDirection(style, direction)
	reach = thickness / (2.0 * (cut[0] * normal[0] + cut[1] * normal[1]))
	return (end[0] + cut[0] * reach, end[1] + cut[1] * reach), (end[0] - cut[0] * reach, end[1] - cut[1] * reach)


def strokePolygon(start, end, thickness, style):
	direction = unit((end[0] - start[0], end[1] - start[1]))
	startLeft, startRight = endCorners(start, direction, thickness, style)
	endLeft, endRight = endCorners(end, direction, thickness, style)
	return oriented(polygon((startRight, startLeft, endLeft, endRight)))


def acuteContours(height, angle, thickness, style, mirrored=False):
	"""A straight stroke leaning right by angle (degrees from vertical), exactly this tall. Mirrored: the grave."""
	tangent = math.tan(math.radians(angle))
	length = height
	for _ in range(8):  # the cuts add to the height, so the length is corrected until the bounding box fits
		contour = strokePolygon((0, 0), (length * tangent, length), thickness, style)
		_, minY, _, maxY = bounds([contour])
		length += height - (maxY - minY)
	return mirrorHorizontally(contour) if mirrored else contour


def hungarumlautContours(height, angle, thickness, style, span):
	"""Two parallel strokes, side by side without touching, together span wide (at least)."""
	left = acuteContours(height, angle, thickness, style)
	minX, _, maxX, _ = bounds([left])
	strokeWidth = maxX - minX
	spacing = max(span - strokeWidth, strokeWidth + thickness * 0.5)
	center = (minX + maxX) / 2.0
	return [translate(left, -spacing / 2.0 - center, 0), translate(left, spacing / 2.0 - center, 0)]


def chevronContours(width, height, thicknessLeft, thicknessRight, style):
	"""
	A circumflex: two straight arms that meet at an apex on the axis, drawn as two contours that overlap at the apex.
	The bounding box is width by height; the apex is up. The left arm goes up (thicknessLeft), the right one down.
	"""
	halfSpan, rise = width / 2.0, height
	for _ in range(10):  # corrected until the bounding box fits
		leftEnd, apex, rightEnd = (-halfSpan, 0.0), (0.0, rise), (halfSpan, 0.0)
		leftDirection = unit((apex[0] - leftEnd[0], apex[1] - leftEnd[1]))
		rightDirection = unit((rightEnd[0] - apex[0], rightEnd[1] - apex[1]))
		leftNormal = (-leftDirection[1], leftDirection[0])  # points outward (up) in both arms
		rightNormal = (-rightDirection[1], rightDirection[0])
		outerApex = lineIntersection(
			(apex[0] + leftNormal[0] * thicknessLeft / 2.0, apex[1] + leftNormal[1] * thicknessLeft / 2.0), leftDirection,
			(apex[0] + rightNormal[0] * thicknessRight / 2.0, apex[1] + rightNormal[1] * thicknessRight / 2.0), rightDirection,
		)
		innerApex = lineIntersection(
			(apex[0] - leftNormal[0] * thicknessLeft / 2.0, apex[1] - leftNormal[1] * thicknessLeft / 2.0), leftDirection,
			(apex[0] - rightNormal[0] * thicknessRight / 2.0, apex[1] - rightNormal[1] * thicknessRight / 2.0), rightDirection,
		)
		sine = abs(leftDirection[0] * rightDirection[1] - leftDirection[1] * rightDirection[0]) or 1.0
		leftOuterEnd, leftInnerEnd = endCorners(leftEnd, leftDirection, thicknessLeft, style)
		rightOuterEnd, rightInnerEnd = endCorners(rightEnd, rightDirection, thicknessRight, style)
		# each arm reaches into the other one along its inner edge (as far as the other arm is thick), so the contours overlap
		leftReach = 0.6 * thicknessRight / sine
		rightReach = 0.6 * thicknessLeft / sine
		leftInnerReach = (innerApex[0] + leftDirection[0] * leftReach, innerApex[1] + leftDirection[1] * leftReach)
		rightInnerReach = (innerApex[0] - rightDirection[0] * rightReach, innerApex[1] - rightDirection[1] * rightReach)
		# the end corners come as (left of the direction, right of it); on the outer side is the one with the normal's sign
		if (leftOuterEnd[0] - leftEnd[0]) * leftNormal[0] + (leftOuterEnd[1] - leftEnd[1]) * leftNormal[1] < 0:
			leftOuterEnd, leftInnerEnd = leftInnerEnd, leftOuterEnd
		if (rightOuterEnd[0] - rightEnd[0]) * rightNormal[0] + (rightOuterEnd[1] - rightEnd[1]) * rightNormal[1] < 0:
			rightOuterEnd, rightInnerEnd = rightInnerEnd, rightOuterEnd
		contours = [
			oriented(polygon((leftOuterEnd, leftInnerEnd, leftInnerReach, outerApex))),
			oriented(polygon((outerApex, rightInnerReach, rightInnerEnd, rightOuterEnd))),
		]
		minX, minY, maxX, maxY = bounds(contours)
		halfSpan += (width - (maxX - minX)) / 2.0
		rise += height - (maxY - minY)
	return contours


def breveContours(width, height, thinnest, thickest):
	"""A bowl: a half ellipse, thin at its ends (horizontally measured) and thick at the bottom."""
	radiusX, radiusY = width / 2.0, height
	innerX = max(radiusX - thinnest, radiusX * 0.1)
	innerY = max(radiusY - thickest, radiusY * 0.1)
	outer = ellipseArc(0, height, radiusX, radiusY, 180, 360)
	inner = ellipseArc(0, height, innerX, innerY, 360, 180)
	return [oriented(outer + inner)]


def tildeContours(width, height, thinnest, thickest):
	"""A sine wave of one period, flat strokes thin (the crest and the trough), steep strokes thick, with vertical cuts at the ends."""
	amplitude = max((height - thinnest) / 2.0, 1.0)  # the crest reaches amplitude + thinnest/2
	quarter = width / 4.0
	slope = 2 * math.pi * amplitude / width
	endThickness = (thinnest + thickest) / 2.0
	# on-curve nodes: x, y, thickness (vertical), and the handles around each as (before, after)
	nodes = [
		(-width / 2.0, 0.0, endThickness),
		(-quarter, amplitude, thinnest),
		(0.0, 0.0, thickest),
		(quarter, -amplitude, thinnest),
		(width / 2.0, 0.0, endThickness),
	]
	start, end = TILDE_HANDLE_START * quarter, TILDE_HANDLE_END * quarter
	handles = [
		(None, (start, slope * start)),
		((-end, 0.0), (end, 0.0)),
		((-start, start * slope), (start, -start * slope)),
		((-end, 0.0), (end, 0.0)),
		((-start, -slope * start), None),
	]

	def edge(sign):
		"""Nodes of the upper (+1) or lower (-1) edge, left to right."""
		contour = []
		for (x, y, thickness), (before, after) in zip(nodes, handles):
			shift = sign * thickness / 2.0
			if before:
				contour.append((x + before[0], y + before[1] + shift, True))
			contour.append((x, y + shift, False))
			if after:
				contour.append((x + after[0], y + after[1] + shift, True))
		return contour

	upper = edge(1)
	lower = list(reversed(edge(-1)))
	return [oriented(upper + lower)]


def ringContours(diameter, thinnest, thickest):
	"""Two ellipses: the walls on the sides are as thick as the thickest, those on top and bottom as the thinnest."""
	radius = diameter / 2.0
	innerX = max(radius - thickest, radius * 0.1)
	innerY = max(radius - thinnest, radius * 0.1)
	return [ellipseContour(0, 0, radius, radius), ellipseContour(0, 0, innerX, innerY, counterclockwise=False)]


def dotContour(centerX, size, ratio, rounded, curvature):
	"""One dot of this width (and ratio times as tall), round with the given handle length or square, centered on x and y=0."""
	if rounded:
		return ellipseContour(centerX, 0, size / 2.0, size * ratio / 2.0, curvature)
	return rectangle(centerX - size / 2.0, -size * ratio / 2.0, centerX + size / 2.0, size * ratio / 2.0)


def dieresisContours(span, size, ratio, rounded, curvature):
	distance = max(span - size, size * DOT_GAP)  # distance between the centers
	return [dotContour(-distance / 2.0, size, ratio, rounded, curvature), dotContour(distance / 2.0, size, ratio, rounded, curvature)]


def cedillaContours(width, height, thinnest, thickest):
	"""A stem from y=0 down, overlapping the upper end of a bowl that curves to the right and back, ending under the stem."""
	radiusY = height * 0.36
	radiusX = max(width - thickest / 2.0, thickest + 20)
	innerX = max(radiusX - thickest, radiusX * 0.1)
	innerY = max(radiusY - thinnest, radiusY * 0.1)
	centerY = -height + radiusY
	outer = ellipseArc(0, centerY, radiusX, radiusY, 90, -90)
	inner = ellipseArc(0, centerY, innerX, innerY, -90, 90)
	bowl = oriented(outer + inner)
	stem = rectangle(-thickest / 2.0, centerY + radiusY - thinnest / 2.0, thickest / 2.0, 0)
	return [stem, bowl]


def ogonekContour(width, height, thinnest, thickest):
	"""A hook: a stem from y=0 down, curving to the right, ending in a tip that points up."""
	width = max(width, thinnest + thickest + 20)
	radiusX = width / 2.0
	radiusY = max(height / 2.0, thinnest + 10)
	left = -thickest / 2.0
	centerX = left + radiusX
	centerY = -height + radiusY
	innerRadiusX = (width - thinnest - thickest) / 2.0
	innerCenterX = thickest / 2.0 + innerRadiusX
	outer = ellipseArc(centerX, centerY, radiusX, radiusY, 180, 360)
	inner = ellipseArc(innerCenterX, centerY, innerRadiusX, max(radiusY - thinnest, radiusY * 0.1), 360, 180)
	nodes = [(left, 0.0, False), (left, centerY, False)] + outer[1:] + inner + [(thickest / 2.0, 0.0, False)]
	return [oriented(nodes)]


def strokeThicknesses(thinnest, thickest, asymmetry):
	"""Returns (upstroke, downstroke): the same for asymmetry 0, the thinnest and the thickest for asymmetry 1."""
	mean = (thinnest + thickest) / 2.0
	return mean - asymmetry * (mean - thinnest), mean + asymmetry * (thickest - mean)


def markContours(markName, settings):
	"""
	Returns the contours of the mark around the axis x=0 (the y position is set later), and the x of the anchors.
	settings: thinnest, thickest, width, height, angle, style, asymmetry, dotShape, dotAccentSize, dotDieresisSize,
	dotRatio, dotCurvature, diagonal.
	"""
	thinnest, thickest = settings["thinnest"], settings["thickest"]
	width, height = settings["width"], settings["height"]
	style = settings["style"]
	anchorX = 0.0
	if markName in ("acute", "grave"):
		contours = [acuteContours(height * ACUTE_HEIGHT, settings["angle"], thickest, style, mirrored=markName == "grave")]
		minX, _, maxX, _ = bounds(contours)
		share = 0.5 - settings["diagonal"] * DIAGONAL_SHARE if markName == "acute" else 0.5 + settings["diagonal"] * DIAGONAL_SHARE
		anchorX = minX + share * (maxX - minX)  # the axis is where the black is divided 1/3 : 2/3 (acute) or 2/3 : 1/3 (grave)
	elif markName == "hungarumlaut":
		contours = hungarumlautContours(height * ACUTE_HEIGHT, settings["angle"], thickest, style, width * HUNGARUMLAUT_SPAN)
	elif markName in ("circumflex", "caron"):
		upstroke, downstroke = strokeThicknesses(thinnest, thickest, settings["asymmetry"])
		if markName == "circumflex":
			contours = chevronContours(width, height * CHEVRON_HEIGHT, upstroke, downstroke, style)
		else:  # the caron is the circumflex upside down: its left arm is the downstroke
			contours = [mirrorVertically(contour) for contour in chevronContours(width, height * CHEVRON_HEIGHT, upstroke, downstroke, style)]
			contours = [oriented(contour) for contour in contours]
	elif markName == "breve":
		contours = breveContours(width, height * BREVE_HEIGHT, thinnest, thickest)
	elif markName == "tilde":
		contours = tildeContours(width * TILDE_WIDTH, height, thinnest, thickest)
	elif markName == "ring":
		contours = ringContours(width * RING_DIAMETER, thinnest, thickest)
	elif markName == "dotaccent":
		contours = [dotContour(0, settings["dotAccentSize"], settings["dotRatio"], settings["dotShape"] == 0, settings["dotCurvature"])]
	elif markName == "dieresis":
		contours = dieresisContours(width * DIERESIS_SPAN, settings["dotDieresisSize"], settings["dotRatio"], settings["dotShape"] == 0, settings["dotCurvature"])
	elif markName == "cedilla":
		contours = cedillaContours(width * CEDILLA_WIDTH, height * CEDILLA_HEIGHT, thinnest, thickest)
	elif markName == "ogonek":
		contours = ogonekContour(width * OGONEK_WIDTH, height * OGONEK_HEIGHT, thinnest, thickest)
	else:
		raise ValueError("unknown mark " + markName)
	return contours, anchorX


def placedMark(markName, settings, referenceY, distance, italicAngle, sidebearing, position):
	"""
	Places the mark: the vertical center of the marks above the letter on referenceY + distance (marks below hang from
	the baseline), slanted around the metric line, in whole units, with the left sidebearing as given.
	Returns the contours, the width, and the anchors as (name, x, y) tuples.
	"""
	contours, anchorX = markContours(markName, settings)
	_, minY, _, maxY = bounds(contours)
	if position == "top":
		shiftY = referenceY + distance - (minY + maxY) / 2.0
		pivotY = referenceY
	else:
		shiftY = -maxY  # the upper edge of the mark is on the baseline
		pivotY = 0.0
	tangent = math.tan(math.radians(italicAngle))
	contours = [mapPoints(contour, lambda x, y: (round(x + tangent * (y + shiftY - pivotY)), round(y + shiftY))) for contour in contours]
	minX, minY, maxX, maxY = bounds(contours)
	shiftX = sidebearing - round(minX)
	contours = [translate(contour, shiftX, 0) for contour in contours]
	minX, minY, maxX, maxY = bounds(contours)
	width = int(round(maxX + sidebearing))
	innerName, outerName = ANCHOR_NAMES.get(markName, DEFAULT_ANCHOR_NAMES)
	edgeY = maxY if position == "top" else minY
	anchors = (
		(innerName, int(round(anchorX + shiftX)), int(round(pivotY))),
		(outerName, int(round(anchorX + shiftX + tangent * (edgeY - pivotY))), int(round(edgeY))),
	)
	return contours, width, anchors


# ------------------------------------------------------------------------------
# Glyphs helpers
# ------------------------------------------------------------------------------

def metricPosition(font, master, metricType):
	"""Returns the position of the (unfiltered) metric of that type in the master, or None."""
	for metric in font.metrics:
		if metric.type == metricType and metric.filter is None:
			return master.metrics[metric.id].position
	return None


def firstStem(font, master, horizontal):
	"""The first horizontal (or vertical) stem of the master, or None."""
	if Glyphs.versionNumber >= 4:
		# Glyphs 4: the stems of the master line up with font.stems, which flags each as horizontal or vertical
		for index, stem in enumerate(font.stems):
			if stem.horizontal == horizontal and master.stems[index] and master.stems[index] > 0:
				return master.stems[index]
		return None
	stems = master.horizontalStems if horizontal else master.verticalStems  # Glyphs 3 and earlier
	return stems[0] if stems else None


def pathFromContour(contour):
	"""A closed GSPath. An on-curve node is a curve node if it follows a handle, and smooth if handles are on both sides."""
	path = GSPath()
	count = len(contour)
	for index, (x, y, isOffcurve) in enumerate(contour):
		previousIsOffcurve = contour[index - 1][2]
		nextIsOffcurve = contour[(index + 1) % count][2]
		if isOffcurve:
			nodeType = GSOFFCURVE
		else:
			nodeType = GSCURVE if previousIsOffcurve else GSLINE
		node = GSNode(NSPoint(x, y), type=nodeType)
		if not isOffcurve and previousIsOffcurve and nextIsOffcurve:
			node.smooth = True
		path.nodes.append(node)
	path.closed = True
	return path


class MarkMaker(mekkaObject):
	prefDict = {
		"distance": 160,
		"width": 380,
		"height": 160,
		"angle": 20,
		"addCase": False,
		"addNarrow": False,
		"addLegacy": False,
		"caseDistance": 100,
		"caseWidth": 380,
		"caseHeight": 160,
		"caseAngle": 20,
		"narrowWidth": 300,
		"dotShape": 0,
		"dotRatio": 90,
		"dotCurvature": 58,
		"dotAccentSize": 100,
		"dotDieresisSize": 90,
		"style": 0,
		"diagonal": 100,
		"asymmetry": 0,
		"sidebearing": 50,
		"italicCompensation": -1,
		"overwrite": True,
		"backup": True,
		"scope": 0,
	}

	def __init__(self):
		windowWidth = 470
		windowHeight = 1  # Auto Layout grows the window to the height the content needs
		self.w = vanilla.FloatingWindow(
			(windowWidth, windowHeight),
			"Mark Maker",
			autosaveName=self.domain("mainwindow"),  # stores last window position and width
		)
		self.backedUp = set()  # layers whose previous outlines we already looked at in this session
		font = Glyphs.font

		self.w.descriptionText = vanilla.TextBox(
			"auto",
			"Draws the combining marks for the legacy marks, centered on one line above the x-height. Breve width, tilde height and acute angle set the proportions of all other marks.",
			sizeStyle="small",
			selectable=True,
		)

		def makeLabel(name, text, tooltipText):
			label = vanilla.TextBox("auto", text, sizeStyle="small")
			label.setToolTip(tooltipText)
			setattr(self.w, name, label)

		def addField(name, labelText, value, tooltipText, minimum, maximum=999, decimal=False):
			"""A stepping field wide enough for three figures, with a mini label behind it."""
			if labelText:
				label = vanilla.TextBox("auto", labelText, sizeStyle="small")
				label.setToolTip(tooltipText)
				setattr(self.w, name + "Label", label)
			formatter = decimalFormatter(minimum, maximum) if decimal else integerFormatter(minimum, maximum)
			field = SteppingEditText("auto", str(value), formatter=formatter, callback=self.SavePreferences, sizeStyle="small")
			field.setToolTip(tooltipText)
			setattr(self.w, name, field)
			return formatter

		tooltipText = "Thinnest and thickest stroke of the marks, in units. Preset from the first horizontal and vertical stem of the current master. The thickest is at least 1 unit more than the thinnest."
		makeLabel("strokesLabel", "Strokes", tooltipText)
		self.thinnestFormatter = addField("thinnest", "thinnest", fallbackThinnest, "Thinnest stroke in units: the ends of the breve, the flat parts of the tilde, the top and bottom of the ring, the bowl of the cedilla and the upstroke of circumflex and caron if they are asymmetric. Smaller than the thickest.", 0, 998)
		self.thickestFormatter = addField("thickest", "thickest", fallbackThickest, "Thickest stroke in units: acute, grave, hungarumlaut, the bottom of the breve, the steep parts of the tilde, the sides of the ring, the stems of cedilla and ogonek, and the downstroke of circumflex and caron if they are asymmetric. At least 1 unit more than the thinnest.", 1, 999)
		self.w.resetStrokes = UpdateButton("auto", callback=self.resetStrokes)
		self.w.resetStrokes.setToolTip("Resets thinnest and thickest to the first horizontal and vertical stem of the current master.")

		tooltipText = "Measurements of the marks above the letters. Distance: from the x-height to the center line, on which all of them are vertically centered. Width: of the breve (the other marks derive from it). Height: of the tilde (the others derive from it). Angle: of the acute against the italic angle (grave and hungarumlaut derive from it)."
		makeLabel("marksLabel", "Marks", tooltipText)
		addField("distance", "Distance", 160, "Distance from the x-height to the center line, in units: the vertical centers of all marks above the letter sit on this line, so the acute and grave are centered on it, and the other marks with them.", 0)
		addField("width", "Width", 380, "Width of the breve in units, bounding box included. Tilde, circumflex, caron, ring, dieresis, hungarumlaut, cedilla and ogonek derive their width from it.", 20)
		addField("height", "Height", 160, "Height of the tilde in units, bounding box included. Breve, circumflex, caron, acute, grave, hungarumlaut, cedilla and ogonek derive their height from it.", 20)
		addField("angle", "Angle", 20, "Angle of the acute in degrees, clockwise from vertical, relative to the italic angle: slanted masters slant it further. The grave is its mirror image, and the hungarumlaut has two acutes.", 0, 60)

		tooltipText = "Variants to add. .case: the marks above the capitals, with the _top anchor on the cap height and the Distance, Width, Height and Angle of the .case row. .narrow: dieresis, breve, caron, circumflex and tilde for narrow letters, with the Width of the .narrow row. Legacy marks: grave, acute… as composites of the combining marks, always auto-aligned."
		makeLabel("addLabel", "Add", tooltipText)
		self.w.addCase = vanilla.CheckBox("auto", ".case", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.addCase.setToolTip("Also draws the .case variants of the marks above the letters, with the _top anchor on the cap height. Enables the fields of the .case row.")
		self.w.addNarrow = vanilla.CheckBox("auto", ".narrow", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.addNarrow.setToolTip("Also draws the .narrow variants of dieresis, breve, caron, circumflex and tilde. Enables the Width field of the .narrow row.")
		self.w.addLegacy = vanilla.CheckBox("auto", "legacy marks as composites", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.addLegacy.setToolTip("Also builds grave, acute, circumflex… (and their .case and .narrow variants) as composites of the combining marks, with automatic alignment.")

		tooltipText = "Measurements of the .case marks, like those of the Marks row. Distance: from the cap height to the center line. Only used if .case is ticked."
		makeLabel("caseLabel", ".case", tooltipText)
		addField("caseDistance", "Distance", 100, "Distance from the cap height to the center line of the .case marks, in units. Uppercase accents are usually closer to the letters.", 0)
		addField("caseWidth", "Width", 380, "Width of the .case breve in units; the other .case marks derive from it.", 20)
		addField("caseHeight", "Height", 160, "Height of the .case tilde in units; the other .case marks derive from it.", 20)
		addField("caseAngle", "Angle", 20, "Angle of the .case acute in degrees from vertical, relative to the italic angle.", 0, 60)

		tooltipText = "Width of the .narrow marks. Only used if .narrow is ticked."
		makeLabel("narrowLabel", ".narrow", tooltipText)
		addField("narrowWidth", "Width", 300, "Width of the .narrow breve in units; the other .narrow marks (dieresis, caron, circumflex, tilde) derive from it. Distance, height and angle are those of the Marks row.", 20)

		tooltipText = "Shape of the dots of dotaccent and dieresis. The ratio is their height relative to their width."
		makeLabel("dotsLabel", "Dots", tooltipText)
		self.w.dotShape = vanilla.PopUpButton("auto", dotShapeChoices, callback=self.SavePreferences, sizeStyle="small")
		self.w.dotShape.setToolTip("Round: ellipses. Square: rectangles.")
		addField("dotRatio", "% ratio", 90, "Height of the dots relative to their width, in percent: 90 makes them slightly flat, 100 is a circle or a square.", 10, 300)
		addField("dotCurvature", "% curvature", 58, "Length of the handles of round dots relative to their radius, in percent. 55 is a true circle, more is squarer. Only for round dots.", 1, 100)

		tooltipText = "Width of the dots, in units: first the dot of the dotaccent, then the dots of the dieresis. Their height is the ratio of that."
		makeLabel("dotSizesLabel", "Dot sizes", tooltipText)
		addField("dotAccentSize", "dotaccent", 100, "Width of the dot of the dotaccent, in units.", 1)
		addField("dotDieresisSize", "dieresis", 90, "Width of each of the dots of the dieresis, in units.", 1)

		tooltipText = "Cut of the ends of the strokes of acute, grave, hungarumlaut, circumflex and caron. Vertical: cut along the italic angle. Rotated: perpendicular to the stroke, as if the stroke were a rotated rectangle. Horizontal: cut parallel to the baseline. Cuts that would run nearly along the stroke are turned toward the perpendicular. The diagonal compensation shifts the anchor of acute and grave."
		makeLabel("styleLabel", "Style", tooltipText)
		self.w.style = vanilla.PopUpButton("auto", styleChoices, callback=self.SavePreferences, sizeStyle="small")
		self.w.style.setToolTip(tooltipText)
		addField("diagonal", "% diagonal compensation", 100, "Anchor placement in acute and grave, in percent. 0: the anchor is in the center of the mark’s bounding box. 100: the black of the acute is divided 1/3 left, 2/3 right of the anchor, and that of the grave 2/3 left, 1/3 right, as in the Monotype and Linotype tradition.", 0, 100)

		tooltipText = "Circumflex and caron: from symmetric (both arms as thick as the mean of thinnest and thickest) to asymmetric (the upstroke is the thinnest, the downstroke the thickest: the left arm of the circumflex goes up, the left arm of the caron goes down)."
		makeLabel("contrastLabel", "Caron ^", tooltipText)
		self.w.symmetricLabel = vanilla.TextBox("auto", "symmetric", sizeStyle="small")
		self.w.symmetricLabel.setToolTip(tooltipText)
		self.w.asymmetry = vanilla.Slider("auto", minValue=0, maxValue=100, value=0, callback=self.SavePreferences, sizeStyle="small")
		self.w.asymmetry.setToolTip(tooltipText)
		self.w.asymmetricLabel = vanilla.TextBox("auto", "asymmetric", sizeStyle="small")
		self.w.asymmetricLabel.setToolTip(tooltipText)

		tooltipText = "Distance between the mark and the edge of the glyph, on each side, in units. The left one is a metric key =n, the right one is =|."
		makeLabel("sidebearingLabel", "Sidebearings", tooltipText)
		addField("sidebearing", None, 50, tooltipText, 0)
		self.w.sidebearingText = vanilla.TextBox("auto", "units, LSB =n and RSB =|", sizeStyle="small")

		tooltipText = "Added to the italic angle of each slanted master, in degrees: a negative value slants the marks less than the font. Upright masters stay upright."
		makeLabel("italicLabel", "Italic", tooltipText)
		addField("italicCompensation", None, -1, tooltipText, -45, 45, decimal=True)
		self.w.italicText = vanilla.TextBox("auto", "° compensation, slanted masters only", sizeStyle="small")
		self.w.italicText.setToolTip(tooltipText)

		self.w.overwrite = vanilla.CheckBox("auto", "Overwrite existing", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.overwrite.setToolTip("Replaces the outlines of marks that already have some. Off: layers with outlines are left alone, and only empty layers are drawn.")
		self.w.backup = vanilla.CheckBox("auto", "Backup in background", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.backup.setToolTip("Before a layer is overwritten for the first time in this session, copies its outlines into the background. Does nothing if the background already holds something.")
		self.w.clearBackgroundsButton = vanilla.Button("auto", "Clear backgrounds", callback=self.clearBackgrounds, sizeStyle="small")
		self.w.clearBackgroundsButton.setToolTip("Empties the background of the marks in the scope (the glyphs that are ticked above), in the masters of the scope. Asks for confirmation first.")

		tooltipText = "Which fonts and masters are drawn. Strokes, sidebearings and measurements are the same in all masters of the scope."
		makeLabel("scopeLabel", "Scope", tooltipText)
		self.w.scope = vanilla.PopUpButton("auto", scopeChoices, callback=self.SavePreferences, sizeStyle="small")
		self.w.scope.setToolTip(tooltipText)

		self.w.status = vanilla.TextBox("auto", "🤖 Ready. 💬 See tooltips for help.", sizeStyle="small")
		self.w.status.setToolTip("Reports what the script is doing, and how it ended.")

		self.w.tabButton = vanilla.Button("auto", "Open Tab", callback=self.openTab)
		self.w.tabButton.setToolTip("Opens a new Edit tab with the marks that are ticked.")
		self.w.drawButton = vanilla.Button("auto", "Draw", callback=self.drawButtonCallback)
		self.w.drawButton.setToolTip("Draws all marks with the current values, and reports in the Macro Window.")
		self.w.setDefaultButton(self.w.drawButton)

		# secondary info text takes a semantic color:
		for hint in (self.w.sidebearingText, self.w.italicText, self.w.symmetricLabel, self.w.asymmetricLabel):
			hint.getNSTextField().setTextColor_(NSColor.tertiaryLabelColor())
		# the status line shortens instead of widening the window:
		self.w.status.getNSTextField().setLineBreakMode_(NSLineBreakByTruncatingTail)
		self.w.status.getNSTextField().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		# the description wraps: it takes the width it is given instead of demanding one long line
		self.w.descriptionText.getNSTextField().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)

		# the labels end at one x-position:
		labelNames = ("strokesLabel", "marksLabel", "addLabel", "caseLabel", "narrowLabel", "dotsLabel", "dotSizesLabel", "styleLabel", "contrastLabel", "sidebearingLabel", "italicLabel", "scopeLabel")
		widestLabel = "sidebearingLabel"
		for labelName in labelNames:
			nsLabel = getattr(self.w, labelName).getNSTextField()
			nsLabel.setAlignment_(NSTextAlignmentRight)
			nsLabel.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			nsLabel.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)
		miniLabelNames = (
			"thinnestLabel", "thickestLabel", "distanceLabel", "widthLabel", "heightLabel", "angleLabel", "caseDistanceLabel", "caseWidthLabel", "caseHeightLabel", "caseAngleLabel",
			"narrowWidthLabel", "dotRatioLabel", "dotCurvatureLabel", "dotAccentSizeLabel", "dotDieresisSizeLabel", "diagonalLabel", "symmetricLabel", "asymmetricLabel",
		)
		for labelName in miniLabelNames:
			nsLabel = getattr(self.w, labelName).getNSTextField()
			nsLabel.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			nsLabel.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)
		# popups stretch, but not the one for the dots, which sits in a row of fields
		self.w.dotShape.getNSPopUpButton().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
		self.w.style.getNSPopUpButton().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		self.w.asymmetry.getNSSlider().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)

		# checkboxes and buttons stretch vertically by default; hugging makes the window as tall as the content
		for view in self.w.getNSWindow().contentView().subviews():
			view.setContentHuggingPriority_forOrientation_(NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationVertical)

		def aligned(viewName, otherName, attribute):
			return {"view1": getattr(self.w, viewName), "attribute1": attribute, "view2": getattr(self.w, otherName), "attribute2": attribute}

		rules = [
			"H:|-inset-[descriptionText]-inset-|",
			"H:|-inset-[strokesLabel]-gap-[thinnest(fieldWidth)]-tight-[thinnestLabel]-pair-[thickest(fieldWidth)]-tight-[thickestLabel]-gap-[resetStrokes]-(>=inset)-|",
			"H:|-inset-[marksLabel]-gap-[distance(fieldWidth)]-tight-[distanceLabel]-pair-[width(fieldWidth)]-tight-[widthLabel]-pair-[height(fieldWidth)]-tight-[heightLabel]-pair-[angle(fieldWidth)]-tight-[angleLabel]-(>=inset)-|",
			"H:|-inset-[addLabel]-gap-[addCase]-gap-[addNarrow]-gap-[addLegacy]-(>=inset)-|",
			"H:|-inset-[caseLabel]-gap-[caseDistance(fieldWidth)]-tight-[caseDistanceLabel]-pair-[caseWidth(fieldWidth)]-tight-[caseWidthLabel]-pair-[caseHeight(fieldWidth)]-tight-[caseHeightLabel]-pair-[caseAngle(fieldWidth)]-tight-[caseAngleLabel]-(>=inset)-|",
			"H:|-inset-[narrowLabel]-gap-[narrowWidth(fieldWidth)]-tight-[narrowWidthLabel]-(>=inset)-|",
			"H:|-inset-[dotsLabel]-gap-[dotShape]-gap-[dotRatio(fieldWidth)]-tight-[dotRatioLabel]-pair-[dotCurvature(fieldWidth)]-tight-[dotCurvatureLabel]-(>=inset)-|",
			"H:|-inset-[dotSizesLabel]-gap-[dotAccentSize(fieldWidth)]-tight-[dotAccentSizeLabel]-pair-[dotDieresisSize(fieldWidth)]-tight-[dotDieresisSizeLabel]-(>=inset)-|",
			"H:|-inset-[styleLabel]-gap-[style]-gap-[diagonal(fieldWidth)]-tight-[diagonalLabel]-inset-|",
			"H:|-inset-[contrastLabel]-gap-[symmetricLabel]-gap-[asymmetry(>=120)]-gap-[asymmetricLabel]-inset-|",
			"H:|-inset-[sidebearingLabel]-gap-[sidebearing(fieldWidth)]-gap-[sidebearingText]-(>=inset)-|",
			"H:|-inset-[italicLabel]-gap-[italicCompensation(fieldWidth)]-gap-[italicText]-(>=inset)-|",
			"H:|-inset-[scopeLabel]-gap-[scope]-inset-|",
			"H:[backup]-gap-[clearBackgroundsButton]-(>=inset)-|",
			"H:|-inset-[status]-inset-|",
			"H:|-inset-[tabButton]-(>=inset)-[drawButton(>=70)]-inset-|",
			(
				"V:|-inset-[descriptionText(42)]-section-[thinnest]-row-[distance]-row-[addCase]-row-[caseDistance]-row-[narrowWidth]"
				"-section-[dotShape]-row-[dotAccentSize]-section-[style]-row-[asymmetry]-section-[sidebearing]-row-[italicCompensation]"
				"-section-[scope]-section-[overwrite]-checkRow-[backup]-section-[status]-inset-[drawButton]-inset-|"
			),
			"V:[tabButton]-inset-|",
			# the options sit under the Scope popup:
			aligned("overwrite", "scope", "leading"),
			aligned("backup", "scope", "leading"),
			aligned("clearBackgroundsButton", "backup", "centerY"),
			# the mini labels of the columns stand above each other, the dots and the stroke fields too:
			aligned("caseDistanceLabel", "distanceLabel", "width"),
			aligned("caseWidthLabel", "widthLabel", "width"),
			aligned("caseHeightLabel", "heightLabel", "width"),
			aligned("caseAngleLabel", "angleLabel", "width"),
			aligned("thinnestLabel", "distanceLabel", "width"),
			aligned("thickestLabel", "widthLabel", "width"),
			aligned("narrowWidthLabel", "distanceLabel", "width"),
			aligned("dotAccentSizeLabel", "distanceLabel", "width"),
			aligned("dotDieresisSizeLabel", "widthLabel", "width"),
		]
		rules += [aligned(labelName, widestLabel, "width") for labelName in labelNames if labelName != widestLabel]
		# everything in a row sits on the vertical center of its field:
		rowFields = (
			("thinnest", ("strokesLabel", "thinnestLabel", "thickest", "thickestLabel", "resetStrokes")),
			("distance", ("marksLabel", "distanceLabel", "width", "widthLabel", "height", "heightLabel", "angle", "angleLabel")),
			("addCase", ("addLabel", "addNarrow", "addLegacy")),
			("caseDistance", ("caseLabel", "caseDistanceLabel", "caseWidth", "caseWidthLabel", "caseHeight", "caseHeightLabel", "caseAngle", "caseAngleLabel")),
			("narrowWidth", ("narrowLabel", "narrowWidthLabel")),
			("dotShape", ("dotsLabel", "dotRatio", "dotRatioLabel", "dotCurvature", "dotCurvatureLabel")),
			("dotAccentSize", ("dotSizesLabel", "dotAccentSizeLabel", "dotDieresisSize", "dotDieresisSizeLabel")),
			("style", ("styleLabel", "diagonal", "diagonalLabel")),
			("asymmetry", ("contrastLabel", "symmetricLabel", "asymmetricLabel")),
			("sidebearing", ("sidebearingLabel", "sidebearingText")),
			("italicCompensation", ("italicLabel", "italicText")),
			("scope", ("scopeLabel", )),
		)
		for fieldName, otherNames in rowFields:
			for otherName in otherNames:
				rules.append(aligned(otherName, fieldName, "centerY"))
		self.w.addAutoPosSizeRules(rules, metrics={"inset": 15, "gap": 8, "row": 8, "section": 12, "checkRow": 5, "tight": 5, "pair": 10, "fieldWidth": 35})

		# thinnest and thickest are properties of the font, not of this script, so they are preset and not remembered:
		self.presetStrokes(font)

		# resizable horizontally; the narrowest width at which every row fits is the minimum:
		makeWindowResizable(self.w, fitWidth=True)

		self.LoadPreferences()
		self.w.open()
		self.w.makeKey()

	# ------------------------------------------------------------------ UI

	def strokeValues(self):
		"""Returns (thinnest, thickest) as integers, or None while the fields hold no numbers."""
		try:
			return int(round(float(self.w.thinnest.get()))), int(round(float(self.w.thickest.get())))
		except (TypeError, ValueError):
			return None

	def updateUI(self, sender=None):
		addCase = self.w.addCase.get()
		for name in ("caseDistance", "caseWidth", "caseHeight", "caseAngle"):
			getattr(self.w, name).enable(addCase)
		self.w.narrowWidth.enable(self.w.addNarrow.get())
		self.w.dotCurvature.enable(self.w.dotShape.get() == 0)
		self.w.backup.enable(self.w.overwrite.get())
		# the thickest is at least 1 unit more than the thinnest: each field limits the other one
		values = self.strokeValues()
		if values:
			thinnest, thickest = values
			self.thinnestFormatter.setMaximum_(max(thickest - 1, 0))
			self.thickestFormatter.setMinimum_(thinnest + 1)

	def SavePreferences(self, sender=None):
		super().SavePreferences(sender)
		self.setStatus("🤖 Ready. 💬 See tooltips for help.")

	def presetStrokes(self, font):
		thinnest, thickest = fallbackThinnest, fallbackThickest
		if font:
			master = font.selectedFontMaster
			thinnest = int(round(firstStem(font, master, True) or fallbackThinnest))
			thickest = int(round(firstStem(font, master, False) or fallbackThickest))
		if thickest <= thinnest:
			thickest = thinnest + 1
		self.w.thinnest.set(str(thinnest))
		self.w.thickest.set(str(thickest))

	def resetStrokes(self, sender=None):
		self.presetStrokes(Glyphs.font)
		self.updateUI()

	def drawButtonCallback(self, sender):
		self.SavePreferences(sender)
		self.draw()

	def jobs(self, settings):
		"""Returns (legacy name, combining name, position, variant) tuples for all marks that are ticked, in the order of building."""
		jobs = []
		for legacyName, combiningName, position, narrowable in MARKS:
			jobs.append((legacyName, combiningName, position, ""))
			if settings["addCase"] and position == "top":
				jobs.append((legacyName, combiningName, position, ".case"))
			if settings["addNarrow"] and narrowable:
				jobs.append((legacyName, combiningName, position, ".narrow"))
		return jobs

	def tabText(self):
		settings = self.settings()
		if settings is None:
			return ""
		jobs = self.jobs(settings)
		lines = []
		for variant in ("", ".case", ".narrow"):
			lines.append("".join(f"/{combiningName}{variant}" for _, combiningName, _, jobVariant in jobs if jobVariant == variant))
		if settings["addLegacy"]:
			for variant in ("", ".case", ".narrow"):
				lines.append("".join(f"/{legacyName}{variant}" for legacyName, _, _, jobVariant in jobs if jobVariant == variant))
		return "\n".join(line for line in lines if line)

	def openTab(self, sender):
		font = Glyphs.font
		text = self.tabText()
		if font and text:
			font.newTab(text)
			font.tool = "TextTool"  # ready for typing

	def clearBackgrounds(self, sender):
		"""Empties the background of the marks in the scope, after asking."""
		settings = self.settings()
		if settings is None:
			self.setStatus("⚠️ Please enter numbers in the fields.")
			return
		names = []
		for legacyName, combiningName, _, variant in self.jobs(settings):
			names.append(combiningName + variant)
			if settings["addLegacy"]:
				names.append(legacyName + variant)
		layers = []
		for font, masterIDs in self.targets(settings["scope"]):
			for name in names:
				glyph = font.glyphs[name]
				if glyph is None:
					continue
				for master in font.masters:
					if masterIDs is None or master.id in masterIDs:
						layer = glyph.layers[master.id]
						if len(layer.background.shapes) > 0:
							layers.append((glyph, layer))
		if not layers:
			self.setStatus("ℹ️ No backgrounds to clear.")
			return
		alert = NSAlert.alloc().init()
		alert.setMessageText_("Clear backgrounds?")
		alert.setInformativeText_("This empties the background of %i layers of the marks in the scope, including backups made by this script. This cannot be undone easily.\n\nContinue?" % len(layers))
		alert.addButtonWithTitle_("Clear")
		alert.addButtonWithTitle_("Cancel")
		if alert.runModal() != NSAlertFirstButtonReturn:
			return
		for glyph, layer in layers:
			layer.background.clear()
			self.backedUp.discard((glyph.name, layer.layerId))  # a later draw may back up again
		self.setStatus("✅ Cleared %i backgrounds." % len(layers))

	# ------------------------------------------------------------------ Settings and plans

	def settings(self):
		"""Returns the settings as a dictionary, or None while the fields hold no valid numbers."""
		try:
			strokes = self.strokeValues()
			if strokes is None:
				return None
			settings = {
				"thinnest": strokes[0],
				"thickest": strokes[1],
				"distance": self.prefInt("distance"),
				"width": self.prefInt("width"),
				"height": self.prefInt("height"),
				"angle": self.prefFloat("angle"),
				"caseDistance": self.prefInt("caseDistance"),
				"caseWidth": self.prefInt("caseWidth"),
				"caseHeight": self.prefInt("caseHeight"),
				"caseAngle": self.prefFloat("caseAngle"),
				"narrowWidth": self.prefInt("narrowWidth"),
				"dotRatio": self.prefFloat("dotRatio") / 100.0,
				"dotCurvature": self.prefFloat("dotCurvature") / 100.0,
				"dotAccentSize": self.prefInt("dotAccentSize"),
				"dotDieresisSize": self.prefInt("dotDieresisSize"),
				"diagonal": self.prefFloat("diagonal") / 100.0,
				"asymmetry": self.prefFloat("asymmetry") / 100.0,
				"sidebearing": self.prefInt("sidebearing"),
				"italicCompensation": self.prefFloat("italicCompensation"),
			}
		except (TypeError, ValueError):
			return None
		if settings["thinnest"] < 0 or settings["thickest"] < settings["thinnest"] + 1 or settings["sidebearing"] < 0:
			return None
		if min(settings["width"], settings["height"], settings["caseWidth"], settings["caseHeight"], settings["narrowWidth"], settings["dotAccentSize"], settings["dotDieresisSize"]) < 1:
			return None
		if min(settings["distance"], settings["caseDistance"]) < 0 or settings["dotRatio"] <= 0 or settings["dotCurvature"] <= 0:
			return None
		settings["dotShape"] = self.prefInt("dotShape")
		settings["style"] = self.prefInt("style")
		for name in ("addCase", "addNarrow", "addLegacy", "overwrite"):
			settings[name] = self.prefBool(name)
		settings["backup"] = self.prefBool("backup") and settings["overwrite"]
		settings["scope"] = self.prefInt("scope")
		return settings

	def targets(self, scope):
		"""Returns (font, master IDs) tuples according to the scope. Master IDs are None for all masters."""
		fonts = list(Glyphs.fonts) if scope in (2, 3) else ([Glyphs.font] if Glyphs.font else [])
		return [(font, None if scope in (1, 3) else {font.selectedFontMaster.id}) for font in fonts]

	def planMaster(self, font, master, settings):
		"""Returns (plan, problem): the metrics of this master that the marks are placed on."""
		xHeight = metricPosition(font, master, GSMetricsTypexHeight)
		if xHeight is None:
			return None, "no x-height metric"
		capHeight = metricPosition(font, master, GSMetricsTypeCapHeight)
		if capHeight is None and settings["addCase"]:
			return None, "no cap height metric for the .case marks"
		italicAngle = master.italicAngle + settings["italicCompensation"] if master.italicAngle else 0.0  # upright masters stay upright
		return {"xHeight": xHeight, "capHeight": capHeight, "italicAngle": italicAngle}, None

	def markSettings(self, settings, variant):
		"""The values of the geometry functions for the base marks, the .case marks or the .narrow marks."""
		values = dict(settings)
		if variant == ".case":
			values.update({"width": settings["caseWidth"], "height": settings["caseHeight"], "angle": settings["caseAngle"]})
		elif variant == ".narrow":
			values["width"] = settings["narrowWidth"]
		return values

	# ------------------------------------------------------------------ Drawing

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
		glyph = font.glyphs[glyphName]
		if glyph is None:
			glyph = newGlyphWithName(glyphName)
			font.glyphs.append(glyph)
			glyph.updateGlyphInfo()
			if report:
				print(f"\t🔠 Created {glyphName}")
		return glyph

	def mayDraw(self, glyph, layer, settings, report, masterName):
		"""False if the layer has outlines and may not be overwritten."""
		if not settings["overwrite"] and len(layer.shapes) > 0:
			if report:
				print(f"\t☑️ {glyph.name} ({masterName}): has outlines, skipped")
			return False
		if settings["backup"]:
			self.backUp(glyph, layer)
		return True

	def drawFont(self, font, masterIDs, settings, report):
		"""Draws the marks in the masters of the font. All masters or none, so they stay compatible. Returns (layer count, skipped count, problems)."""
		masters = [master for master in font.masters if masterIDs is None or master.id in masterIDs]
		plans, problems = {}, []
		for master in masters:
			plan, problem = self.planMaster(font, master, settings)
			if problem:
				problems.append(f"{master.name}: {problem}")
			else:
				plans[master.id] = plan
		if problems:
			return 0, 0, problems

		jobs = self.jobs(settings)
		count = 0
		skipped = 0
		font.disableUpdateInterface()
		try:
			for legacyName, combiningName, position, variant in jobs:
				glyphName = combiningName + variant
				self.setStatus(f"🔠 {glyphName}")
				glyph = self.glyphNamed(font, glyphName, report)
				glyph.leftMetricsKey = "=%i" % settings["sidebearing"]
				glyph.rightMetricsKey = "=|"
				glyph.widthMetricsKey = None
				markSettings = self.markSettings(settings, variant)
				for master in masters:
					plan = plans[master.id]
					layer = glyph.layers[master.id]
					if not self.mayDraw(glyph, layer, settings, report, master.name):
						skipped += 1
						continue
					if variant == ".case":
						referenceY, distance = plan["capHeight"], settings["caseDistance"]
					else:
						referenceY, distance = plan["xHeight"], settings["distance"]
					contours, width, anchors = placedMark(legacyName, markSettings, referenceY, distance, plan["italicAngle"], settings["sidebearing"], position)
					layer.shapes = None
					for contour in contours:
						layer.shapes.append(pathFromContour(contour))
					for anchorName in ANCHOR_NAMES.get(legacyName, DEFAULT_ANCHOR_NAMES):
						if layer.anchors[anchorName]:
							del layer.anchors[anchorName]
					for anchorName, x, y in anchors:
						layer.anchors.append(newAnchorWithName(anchorName, NSPoint(x, y)))
					layer.width = width
					layer.updateMetrics()
					layer.syncMetrics()
					count += 1
					if report:
						print(f"\t✅ {glyphName} ({master.name}): width {width}, slanted by {plan['italicAngle']:.1f}°")

			if settings["addLegacy"]:
				for legacyName, combiningName, position, variant in jobs:
					glyphName = legacyName + variant
					self.setStatus(f"🔠 {glyphName}")
					if font.glyphs[combiningName + variant] is None:
						continue
					glyph = self.glyphNamed(font, glyphName, report)
					glyph.leftMetricsKey = None
					glyph.rightMetricsKey = None
					glyph.widthMetricsKey = None
					for master in masters:
						layer = glyph.layers[master.id]
						if not self.mayDraw(glyph, layer, settings, report, master.name):
							skipped += 1
							continue
						layer.shapes = None
						component = GSComponent(combiningName + variant)
						component.automaticAlignment = True
						layer.shapes.append(component)
						layer.updateMetrics()
						count += 1
						if report:
							print(f"\t✅ {glyphName} ({master.name}): composite of {combiningName + variant}")
		finally:
			font.enableUpdateInterface()
		if font.currentTab:
			font.currentTab.redraw()
		return count, skipped, []

	def draw(self):
		"""Draws the marks in the scope, with a report in the Macro Window."""
		settings = self.settings()
		if settings is None:
			self.setStatus("⚠️ Please enter numbers in the fields: the thickest stroke needs to be at least 1 unit more than the thinnest.")
			return
		targets = self.targets(settings["scope"])
		if not targets:
			self.setStatus("⚠️ No font open.")
			return

		Glyphs.clearLog()
		print("Mark Maker\n")
		self.setStatus("🛠️ Drawing…")
		total, skipped, firstProblem = 0, 0, None
		try:
			for font, masterIDs in targets:
				print(f"📄 {fontFileName(font)}")
				count, skippedCount, problems = self.drawFont(font, masterIDs, settings, True)
				total += count
				skipped += skippedCount
				for problem in problems:
					firstProblem = firstProblem or f"{font.familyName}: {problem}"
					print(f"\t⚠️ {problem}")
				if problems:
					print("\t⚠️ Nothing changed in this font, so that all its masters stay compatible.")
		except Exception:
			import traceback
			Glyphs.showMacroWindow()
			print(traceback.format_exc())
			self.setStatus("❌ Stopped by an error, see the Macro Window.")
			return
		if firstProblem:
			self.setStatus(f"⚠️ {firstProblem}")
		else:
			self.setStatus(f"✅ Drew {total} layers" + (f", skipped {skipped} with outlines." if skipped else "."))
			Glyphs.showNotification("Mark Maker", "Drew %i layers. Details in Macro Window." % total)


font = Glyphs.font
if font:
	MarkMaker()
else:
	Message(title="No Font Open", message="Mark Maker needs a font. Please open one and run the script again.", OKButton=None)
