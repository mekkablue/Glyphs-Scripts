# MenuTitle: Mark Maker
__doc__ = """
Draws the 13 combining marks that correspond to the legacy marks (gravecomb, acutecomb, circumflexcomb, caroncomb, brevecomb, ringcomb, tildecomb, dieresiscomb, dotaccentcomb, hungarumlautcomb, macroncomb, cedillacomb, ogonekcomb) from a few measurements. All marks above the letter are centered on one line above the x-height (see the diacritics standards at learn.microsoft.com/typography), with _top on the x-height and top on the upper edge of the mark; cedilla and ogonek hang from the baseline with _bottom/_ogonek and bottom/ogonek. Optionally also .case and .narrow variants and the legacy marks as auto-aligned composites. Acute, grave, hungarumlaut, circumflex, caron and tilde come in three styles, the round shapes have curvature fields.
"""

import math
import vanilla
from mekkablue import mekkaObject, newGlyphWithName, newAnchorWithName, UpdateButton, SteppingEditText, integerFormatter, decimalFormatter, fontFileName, makeWindowResizable
from GlyphsApp import Glyphs, GSPath, GSNode, GSComponent, GSLINE, GSCURVE, GSOFFCURVE, GSMetricsTypeCapHeight, GSMetricsTypeDescender, GSMetricsTypexHeight, Message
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
	("macron", "macroncomb", "top", False),
	("cedilla", "cedillacomb", "bottom", False),
	("ogonek", "ogonekcomb", "bottom", False),
)
# anchors of the combining marks: the one in the mark (on the metric line) and the one for stacking (on the bbox edge)
ANCHOR_NAMES = {"cedilla": ("_bottom", "bottom"), "ogonek": ("_ogonek", "ogonek")}
DEFAULT_ANCHOR_NAMES = ("_top", "top")

# Width, height and angle are set for the macron, the tilde and the acute; most other marks derive from them. Macron, breve, circumflex, caron
# and dieresis are as wide as the width field says (the breve times its compensation), the ring depends on the height only:
ACCENT_HEIGHT = 1.4  # acute, grave, hungarumlaut, circumflex and caron are all this tall, relative to the height field
HUNGARUMLAUT_SPAN = 0.6  # bounding box of both strokes of the hungarumlaut, relative to the macron width
BREVE_HEIGHT = 1.0  # breve: height relative to the height field
TILDE_WIDTH = 1.1  # tilde: width relative to the macron width (its height is the height field)
RING_DIAMETER = 1.3  # ring: outer diameter relative to the height field (the width does not matter)
CEDILLA_HEIGHT = 1.4  # cedilla: height relative to the height field, only if the master has no descender
CEDILLA_DEFAULT_SIZE = 0.90  # the default size of the cedilla, as a fraction of the descender
CEDILLA_WIDTH = 0.5  # cedilla: width relative to the macron width
OGONEK_HEIGHT = 1.2  # ogonek: height relative to the height field, only if the master has no descender; else it reaches the descender
OGONEK_WIDTH = 0.4  # ogonek: default width relative to the macron width, at least twice the thickest plus 30 units

KAPPA = 0.5522847498  # Bézier handle length for circles, relative to the radius
TILDE_HANDLE_START = 0.33  # Bézier handle length of the slope of the tilde (fraction of a quarter wave) that approximates a sine wave
DIAGONAL_SHARE = 1 / 6  # acute: 1/3 of the black is left of the anchor, 2/3 right (grave reversed): the anchor is 1/6 off the bbox center
DOT_GAP = 1.3  # dieresis: the centers of the dots are at least this many dot sizes apart
fallbackThinnest = 20  # default of the thinnest stroke, also when the field is empty
fallbackThickest = 80  # default of the thickest stroke, also when the field is empty

styleChoices = (
	"🇫🇷🇵🇱 Vertical",
	"🇪🇸🇲🇽🇧🇷🇵🇹 Rotated",
	"🇨🇿🇸🇰 Horizontal",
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


def outlinePoints(contour, steps=16):
	"""The points of the contour with the curves flattened, for tests like pointInPolygon()."""
	points = []
	for start, offcurves, end in segmentsOf(contour):
		points.append((start[0], start[1]))
		if len(offcurves) == 2:
			for step in range(1, steps):
				t = step / float(steps)
				points.append((cubicValue(start[0], offcurves[0][0], offcurves[1][0], end[0], t), cubicValue(start[1], offcurves[0][1], offcurves[1][1], end[1], t)))
	return points


def splitCubic(p0, p1, p2, p3, t):
	"""Splits a cubic curve (four (x, y) points) at the parameter t (de Casteljau). Returns both halves as four points each."""
	def mix(first, second):
		return (first[0] + (second[0] - first[0]) * t, first[1] + (second[1] - first[1]) * t)

	a, b, c = mix(p0, p1), mix(p1, p2), mix(p2, p3)
	d, e = mix(a, b), mix(b, c)
	f = mix(d, e)
	return (p0, a, d, f), (f, e, c, p3)


def balanceCurve(contour, index):
	"""
	Balances the handles of the curve that starts at the on-curve node `index`, as Glyphs' Balance Handles does: the handles keep
	their directions, and both get the same length relative to the distance from their end to the intersection of the two handle
	lines, the mean of the two ratios they had. Returns the contour unchanged (the same list) if the handle lines do not meet in
	front of both handles (S-curves, parallel handles).
	"""
	count = len(contour)
	(x0, y0, _), (x1, y1, _), (x2, y2, _), (x3, y3, _) = (contour[(index + step) % count] for step in range(4))
	denominator = (x0 - x1) * (y2 - y3) - (y0 - y1) * (x2 - x3)
	if denominator == 0:
		return contour
	meetX = ((x0 * y1 - y0 * x1) * (x2 - x3) - (x0 - x1) * (x2 * y3 - y2 * x3)) / denominator
	meetY = ((x0 * y1 - y0 * x1) * (y2 - y3) - (y0 - y1) * (x2 * y3 - y2 * x3)) / denominator
	startReach, endReach = math.hypot(meetX - x0, meetY - y0), math.hypot(meetX - x3, meetY - y3)
	startLength, endLength = math.hypot(x1 - x0, y1 - y0), math.hypot(x2 - x3, y2 - y3)
	inFront = (x1 - x0) * (meetX - x0) + (y1 - y0) * (meetY - y0) > 0 and (x2 - x3) * (meetX - x3) + (y2 - y3) * (meetY - y3) > 0
	if not (inFront and startLength > 0 and endLength > 0 and startReach > 0 and endReach > 0):
		return contour
	ratio = (startLength / startReach + endLength / endReach) / 2.0
	result = list(contour)
	result[(index + 1) % count] = (x0 + (meetX - x0) * ratio, y0 + (meetY - y0) * ratio, True)
	result[(index + 2) % count] = (x3 + (meetX - x3) * ratio, y3 + (meetY - y3) * ratio, True)
	return result


def isG2Smooth(contour):
	"""True if the curvature is the same on both sides of every green node (smooth node between two curves), with the same sign."""
	count = len(contour)
	for index, (x, y, isOffcurve) in enumerate(contour):
		if isOffcurve or count < 6:
			continue
		prevFar, prevNear, nextNear, nextFar = contour[index - 2], contour[index - 1], contour[(index + 1) % count], contour[(index + 2) % count]
		if not (prevFar[2] and prevNear[2] and nextNear[2] and nextFar[2]):
			continue
		incoming = math.hypot(x - prevNear[0], y - prevNear[1])
		outgoing = math.hypot(nextNear[0] - x, nextNear[1] - y)
		if incoming == 0 or outgoing == 0:
			continue
		before = 2.0 / 3.0 * ((prevNear[0] - prevFar[0]) * (y - prevNear[1]) - (prevNear[1] - prevFar[1]) * (x - prevNear[0])) / incoming ** 3
		after = 2.0 / 3.0 * ((nextNear[0] - x) * (nextFar[1] - nextNear[1]) - (nextNear[1] - y) * (nextFar[0] - nextNear[0])) / outgoing ** 3
		if (abs(before) > 1e-6 or abs(after) > 1e-6) and abs(before - after) > 1e-3 * max(abs(before), abs(after)):
			return False
	return True


def middleTangentSound(contour, steepest=80.0):
	"""
	False if the middle of an S-curve (a curve with a horizontal handle at each end, as the tilde has between crest and trough) bends
	backwards: the tangent at t=0.5 must never become vertical, it stays within `steepest` degrees of the horizontal.
	"""
	count = len(contour)
	for index in range(count):
		points = [contour[(index + step) % count] for step in range(4)]
		if points[0][2] or points[3][2] or not (points[1][2] and points[2][2]):
			continue
		if abs(points[1][1] - points[0][1]) > 1e-6 or abs(points[2][1] - points[3][1]) > 1e-6 or abs(points[3][1] - points[0][1]) < 1e-6:
			continue
		across = 0.75 * (points[3][0] + points[2][0] - points[1][0] - points[0][0])
		along = 0.75 * (points[3][1] + points[2][1] - points[1][1] - points[0][1])
		if math.degrees(math.atan2(abs(along), abs(across))) > steepest or across * (points[3][0] - points[0][0]) < 0:
			return False
	return True


def balancedAndHarmonized(contour, extraCheck=None):
	"""
	Post-treatment of the curves: balances the handles of each curve, then G2-harmonizes the green nodes. A curve whose balancing
	would leave a green node without G2 continuity (the sine-like curves of the tilde, an inflection with near zero curvature)
	keeps its handles.
	"""
	result = contour
	best = harmonized(contour)
	count = len(contour)
	for index in range(count):
		if contour[index][2] or not (contour[(index + 1) % count][2] and contour[(index + 2) % count][2]):
			continue
		trial = balanceCurve(result, index)
		if trial is result:
			continue
		harmonizedTrial = harmonized(trial)
		if isG2Smooth(harmonizedTrial) and (extraCheck is None or extraCheck(harmonizedTrial)):
			result, best = trial, harmonizedTrial
	return best


def harmonized(contour):
	"""
	G2-harmonizes the green nodes, the smooth on-curve nodes between two curves: each moves along the line between its two handles
	to the position where the curvature of both curves is the same. The handles stay, the node moves. Algorithm by Simon Cozens,
	as in Green Harmony by Alex Slobzheninov, Green Blue Manager and Bézier Fixer.
	"""
	count = len(contour)
	result = list(contour)
	for index, (x, y, isOffcurve) in enumerate(contour):
		if isOffcurve or count < 6:
			continue
		nextHandle, farNext = contour[(index + 1) % count], contour[(index + 2) % count]
		prevHandle, farPrev = contour[index - 1], contour[index - 2]
		if not (nextHandle[2] and farNext[2] and prevHandle[2] and farPrev[2]):
			continue
		x1, y1, x2, y2 = nextHandle[0], nextHandle[1], farNext[0], farNext[1]
		x3, y3, x4, y4 = prevHandle[0], prevHandle[1], farPrev[0], farPrev[1]
		# the intersection of the lines through the handles of each curve:
		denominator = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
		if denominator == 0:
			continue
		intersectionX = ((x1 * y2 - y1 * x2) * (x3 - x4) - (x1 - x2) * (x3 * y4 - y3 * x4)) / denominator
		intersectionY = ((x1 * y2 - y1 * x2) * (y3 - y4) - (y1 - y2) * (x3 * y4 - y3 * x4)) / denominator
		nextDistance = math.hypot(intersectionX - x1, intersectionY - y1)
		prevFarDistance = math.hypot(x4 - x3, y4 - y3)
		if nextDistance == 0 or prevFarDistance == 0:
			continue
		ratio = math.sqrt(math.hypot(x1 - x2, y1 - y2) / nextDistance * math.hypot(x3 - intersectionX, y3 - intersectionY) / prevFarDistance)
		if ratio == 0:
			continue
		t = ratio / (ratio + 1.0)
		result[index] = (x1 + t * (x3 - x1), y1 + t * (y3 - y1), False)
	return result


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


def pointInPolygon(point, points):
	x, y = point
	inside = False
	count = len(points)
	for index in range(count):
		x1, y1 = points[index]
		x2, y2 = points[(index + 1) % count]
		if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
			inside = not inside
	return inside


def lineX(point, direction, y):
	"""The x of the line through the point with that direction, at the height y."""
	return point[0] + (y - point[1]) * direction[0] / direction[1]


def innerCurvature(outerPercent, thinnest, thickest):
	"""The inner curvature in percent: 2% more than the outer one, plus 1% times thickest divided by thinnest, rounded down."""
	return int(math.floor(outerPercent + 2 + thickest / max(thinnest, 1)))


def wedgeContour(style, height, angle, thin, thick):
	"""
	The acute as four points, thin at the bottom (or on the left) and thick at the top (or on the right). The grave is its mirror image.
	Style 0, vertical: top and bottom segments are horizontal; the left segment leans by the angle (from the vertical).
	Style 1, rotated: a symmetric trapezoid with the thinnest at the bottom and the thickest at the top, rotated clockwise by the angle.
	Style 2, horizontal: left and right segments are vertical, the left as long as the thinnest, the right as long as the thickest;
	the stroke leans by the angle from the vertical, so the bottom segment is 90° minus the angle from the horizontal.
	"""
	angle = min(max(angle, 0.0), 80.0)
	tangent = math.tan(math.radians(angle))
	if style == 0:
		points = ((0.0, 0.0), (thin, 0.0), (height * tangent + thick, height), (height * tangent, height))
	elif style == 2:
		rise = max(height - thick, 1.0)  # height of the bottom segment at the right
		width = max(rise * max(tangent, 0.02), 1.0)
		points = ((0.0, 0.0), (width, rise), (width, rise + thick), (0.0, thin))
	else:
		sine, cosine = math.sin(math.radians(angle)), math.cos(math.radians(angle))
		trapezoidHeight = height
		for _ in range(8):  # the rotation changes the height, so the trapezoid is corrected until the bounding box fits
			base = ((-thin / 2.0, -trapezoidHeight / 2.0), (thin / 2.0, -trapezoidHeight / 2.0), (thick / 2.0, trapezoidHeight / 2.0), (-thick / 2.0, trapezoidHeight / 2.0))
			points = [(x * cosine + y * sine, -x * sine + y * cosine) for x, y in base]
			ys = [y for _, y in points]
			trapezoidHeight += height - (max(ys) - min(ys))
	return oriented(polygon(points))


def hungarumlautContours(style, height, angle, thin, thick, upright, rightUpright, span, correction=0.0):
	"""
	Two acutes side by side without touching, together at least span wide. Both are more upright than the acute by `upright`
	degrees, so that they do not look as if they were falling over, and the right one is more upright than the left by `rightUpright`.
	The correction, in units, is added to the distance between the two strokes, after the default distance: negative moves them closer.
	"""
	left = wedgeContour(style, height, max(angle - upright, 0.0), thin, thick)
	right = wedgeContour(style, height, max(angle - upright - rightUpright, 0.0), thin, thick)
	left = translate(left, 0, -bounds([left])[1])  # both strokes start at y=0, whatever their angle
	right = translate(right, 0, -bounds([right])[1])
	leftMinX, _, leftMaxX, _ = bounds([left])
	rightMinX, _, rightMaxX, _ = bounds([right])
	leftWidth, rightWidth = leftMaxX - leftMinX, rightMaxX - rightMinX
	spacing = max(span - (leftWidth + rightWidth) / 2.0, (leftWidth + rightWidth) / 2.0 + thick * 0.5) + correction  # distance between the centers
	return [translate(left, -spacing / 2.0 - (leftMinX + leftMaxX) / 2.0, 0), translate(right, spacing / 2.0 - (rightMinX + rightMaxX) / 2.0, 0)]


def chevronPieces(style, parameter, angle, leftEnd, rightEnd, thick):
	"""
	The corners of the free ends of the arms of a circumflex (apex up, free ends at the bottom), the lines of the outer edges
	and the point where the inner edges cross. The angle is that of the inner edges, from the vertical.
	Style 0: horizontal ends, the arms get as thick as the thickest at the apex. Style 2: vertical ends, the arm is as thick as
	the thickest at the axis. Style 1: the arms are trapezoids with the axis leaning by the angle.
	"""
	tangent = math.tan(math.radians(angle))
	if style == 0:
		overlap = thick / 2.0
		tangent = max(tangent, (overlap + 1.0) / parameter)  # the inner edges must not cross the axis before the bottom
		innerX = overlap - parameter * tangent
		leftInner, leftOuter = (innerX, 0.0), (innerX - leftEnd, 0.0)
		rightInner, rightOuter = (-innerX, 0.0), (-innerX + rightEnd, 0.0)
		leftEdge = (leftOuter, (-thick / 2.0 - leftOuter[0], parameter))
		rightEdge = (rightOuter, (thick / 2.0 - rightOuter[0], parameter))
		cross = (0.0, parameter - overlap / tangent)
	elif style == 2:
		crossY = max(parameter - thick, parameter * 0.25)
		innerX = -max(tangent, 0.02) * crossY
		leftInner, leftOuter = (innerX, 0.0), (innerX, leftEnd)
		rightInner, rightOuter = (-innerX, 0.0), (-innerX, rightEnd)
		leftEdge = (leftOuter, (-innerX, parameter - leftEnd))
		rightEdge = (rightOuter, (innerX, parameter - rightEnd))
		cross = (0.0, crossY)
	else:
		sine, cosine = math.sin(math.radians(angle)), math.cos(math.radians(angle))
		normal = (cosine, -sine)  # across the arm, pointing to its inner side
		free = (-parameter * tangent, 0.0)  # center of the free end; the axis ends on the center line at the height `parameter`
		axisEnd = (0.0, parameter)

		def shifted(point, distance):
			return (point[0] + normal[0] * distance, point[1] + normal[1] * distance)

		def mirrored(point):
			return (-point[0], point[1])

		leftOuter, leftInner = shifted(free, -leftEnd / 2.0), shifted(free, leftEnd / 2.0)
		outerEnd, innerEnd = shifted(axisEnd, -thick / 2.0), shifted(axisEnd, thick / 2.0)
		rightOuter, rightInner = mirrored(shifted(free, -rightEnd / 2.0)), mirrored(shifted(free, rightEnd / 2.0))
		leftEdge = (leftOuter, (outerEnd[0] - leftOuter[0], outerEnd[1] - leftOuter[1]))
		mirroredOuterEnd, mirroredInnerEnd = mirrored(outerEnd), mirrored(innerEnd)
		rightEdge = (rightOuter, (mirroredOuterEnd[0] - rightOuter[0], mirroredOuterEnd[1] - rightOuter[1]))
		cross = lineIntersection(
			leftInner, (innerEnd[0] - leftInner[0], innerEnd[1] - leftInner[1]),
			rightInner, (mirroredInnerEnd[0] - rightInner[0], mirroredInnerEnd[1] - rightInner[1]),
		) or (0.0, parameter / 2.0)
	return leftOuter, leftInner, rightInner, rightOuter, leftEdge, rightEdge, cross


def chevronFromPieces(pieces, thick, miter, kneeCap, slide=0.0, thinSide="left"):
	"""
	One outline for the whole circumflex. The outer apex is cut off by a horizontal line where the blunt end is miter percent of the
	thickest long (0: a sharp tip); the inner apex is drawn kneeCap units toward the outer apex. The inner edges run on past
	their crossing into the other arm, which makes a triangular overlap on the inside.
	The slide (0 to 1) is the asymmetry: the node in the overlap at the end of the inner edge of the thick arm (the right one for a
	thin left arm, thinSide says which) moves parallel to the outer edge of the thin arm toward the thin arm's free end, by that share
	of the way to where it would leave the shape. The inner edge of the thick arm turns with it, and the inner apex moves down along
	the inner edge of the thin arm.
	"""
	leftOuter, leftInner, rightInner, rightOuter, leftEdge, rightEdge, cross = pieces
	tip = lineIntersection(leftEdge[0], leftEdge[1], rightEdge[0], rightEdge[1]) or (cross[0], cross[1] + thick)
	cutLength = thick * miter / 100.0
	if cutLength > 0:
		def gap(y):
			return lineX(rightEdge[0], rightEdge[1], y) - lineX(leftEdge[0], leftEdge[1], y)

		slope = (gap(tip[1] - 100.0) - gap(tip[1])) / -100.0  # the gap grows by this much per unit of height
		cutY = tip[1] + (cutLength - gap(tip[1])) / slope if abs(slope) > 1e-9 else tip[1]
		cutY = min(max(cutY, cross[1] + 0.05 * (tip[1] - cross[1])), tip[1])  # never cut beyond the crossing, that would tear the arms apart
		top = [(lineX(rightEdge[0], rightEdge[1], cutY), cutY), (lineX(leftEdge[0], leftEdge[1], cutY), cutY)]
		topY = cutY
	else:
		top = [tip]
		topY = tip[1]
	notch = (cross[0], max(cross[1], min(cross[1] + kneeCap, topY - 0.25 * thick)))  # the inner apex, never close to the outer one
	leftDirection = unit((notch[0] - leftInner[0], notch[1] - leftInner[1]))
	rightDirection = unit((notch[0] - rightInner[0], notch[1] - rightInner[1]))
	clean = [leftOuter, leftInner, notch, rightInner, rightOuter] + top
	reach = max(math.hypot(top[0][0] - notch[0], top[0][1] - notch[1]), 1.0) * 0.6
	for _ in range(24):  # the overlap must stay inside the shape
		first = (notch[0] + leftDirection[0] * reach, notch[1] + leftDirection[1] * reach)
		second = (notch[0] + rightDirection[0] * reach, notch[1] + rightDirection[1] * reach)
		if pointInPolygon(first, clean) and pointInPolygon(second, clean):
			break
		reach *= 0.8
	if slide > 0:
		moving, edge = (second, leftEdge) if thinSide == "left" else (first, rightEdge)
		direction = unit((-edge[1][0], -edge[1][1]))  # along the outer edge of the thin arm, toward its free end
		low, high = 0.0, math.hypot(edge[1][0], edge[1][1])
		for _ in range(30):  # how far the node can go and still be inside the shape
			middle = (low + high) / 2.0
			if pointInPolygon((moving[0] + direction[0] * middle, moving[1] + direction[1] * middle), clean):
				low = middle
			else:
				high = middle
		distance = min(max(slide, 0.0), 1.0) * 0.95 * low
		moved = (moving[0] + direction[0] * distance, moving[1] + direction[1] * distance)
		if thinSide == "left":
			second = moved
		else:
			first = moved
	return oriented(polygon([leftOuter, leftInner, first, second, rightInner, rightOuter] + top))


def chevronOutline(style, height, angle, leftEnd, rightEnd, thick, miter, kneeCap, slide=0.0, thinSide="left"):
	"""The circumflex with the bounding box this tall. The width follows from the angle."""
	angle = min(max(angle, 2.0), 85.0)

	def drawn(parameter):
		contour = chevronFromPieces(chevronPieces(style, parameter, angle, leftEnd, rightEnd, thick), thick, miter, kneeCap, slide, thinSide)
		_, minY, _, maxY = bounds([contour])
		return contour, (maxY - minY) - height  # how much too tall

	# the secant method: the parameter is the height of the shape before cutting off the apex, which is not the height of the
	# bounding box. A very steep angle with a sharp tip can overshoot, so the parameter never gets below 1
	previous, previousError = height, None
	current = height
	contour, error = drawn(current)
	for _ in range(30):
		if abs(error) < 1e-4:
			break
		if previousError is None or abs(error - previousError) < 1e-9 or abs(current - previous) < 1e-12:
			slope = 1.0
		else:
			slope = (error - previousError) / (current - previous)
			if slope < 0.2:
				slope = 1.0
		previous, previousError = current, error
		current = max(current - error / slope, 1.0)
		contour, error = drawn(current)
	return contour


def chevronContours(style, height, angle, leftEnd, rightEnd, thick, miter, kneeCap, width=None, slide=0.0, thinSide="left"):
	"""The circumflex. With a width, the angle is searched for that gives this bounding box width (the wider, the larger the angle)."""
	if width is not None:
		low, high = 2.0, 85.0
		for _ in range(30):
			middle = (low + high) / 2.0
			minX, _, maxX, _ = bounds([chevronOutline(style, height, middle, leftEnd, rightEnd, thick, miter, kneeCap, slide, thinSide)])
			if maxX - minX < width:
				low = middle
			else:
				high = middle
		angle = (low + high) / 2.0
	return [chevronOutline(style, height, angle, leftEnd, rightEnd, thick, miter, kneeCap, slide, thinSide)]


def breveContours(width, height, thinnest, thickest, curvatureOuter, curvatureInner):
	"""A bowl: a half ellipse, thin at its ends (horizontally measured) and thick at the bottom."""
	radiusX, radiusY = width / 2.0, height
	innerX = max(radiusX - thinnest, radiusX * 0.1)
	innerY = max(radiusY - thickest, radiusY * 0.1)
	outer = ellipseArc(0, height, radiusX, radiusY, 180, 360, curvatureOuter)
	inner = ellipseArc(0, height, innerX, innerY, 360, 180, curvatureInner)
	return [oriented(outer + inner)]


def tildeEnd(style, x, y, cutLength, slope):
	"""The upper and the lower corner of the cut at an end of the wave, where its center line is at (x, y), rising with this slope."""
	if style == 2:  # vertical cut
		return (x, y + cutLength / 2.0), (x, y - cutLength / 2.0)
	if style == 0:  # horizontal cut
		return (x - cutLength / 2.0, y), (x + cutLength / 2.0, y)
	norm = math.hypot(1.0, slope)  # across the stroke
	return (x - cutLength / 2.0 * slope / norm, y + cutLength / 2.0 / norm), (x + cutLength / 2.0 * slope / norm, y - cutLength / 2.0 / norm)


def turnedHandle(end, handle, degrees):
	"""
	Turns the handle at the end of a curve counterclockwise by that many degrees around the end (clockwise if negative). It is then
	as long as it has to be to keep its height, because the height of this handle above the horizontal tangent at the other end of
	the curve is what sets the curvature there: the curvature of the crest (or trough) does not change, only the angle of the end.
	The handle never turns closer than 3 degrees to the horizontal, where it would run along the tangent.
	"""
	vectorX, vectorY = handle[0] - end[0], handle[1] - end[1]
	length = math.hypot(vectorX, vectorY)
	if length == 0 or vectorY == 0:
		return handle
	limit = math.radians(3.0)
	angle = math.atan2(vectorY, vectorX) + math.radians(degrees)
	if vectorY > 0:
		angle = min(max(angle, limit), math.pi - limit)
	else:
		angle = max(min(angle, -limit), -math.pi + limit)
	turnedX, turnedY = math.cos(angle), math.sin(angle)
	newLength = min(max(vectorY / turnedY, 0.3 * length), 3.0 * length)
	return (end[0] + turnedX * newLength, end[1] + turnedY * newLength)


def steepness(end, handle):
	"""Angle of a handle against the horizontal in degrees (0 to 90), and +1 if turning it counterclockwise makes it steeper, else -1."""
	vectorX, vectorY = handle[0] - end[0], handle[1] - end[1]
	return math.degrees(math.atan2(abs(vectorY), abs(vectorX))), (1 if vectorX * vectorY > 0 else -1)


def setHandlePair(firstEnd, firstHandle, secondEnd, secondHandle, average, spread):
	"""
	The two handles at one end cut, one on each edge of the stroke. average is the mean of their angles against the horizontal in
	degrees, 0 keeps the mean they have. spread is the angle between them in degrees: positive turns them apart (the first
	counterclockwise, the second clockwise), negative toward each other, 0 makes them parallel. Returns both new handles; each is
	given the length that keeps its height, see turnedHandle().
	"""
	if not average and not spread:
		return firstHandle, secondHandle
	firstAngle, firstSign = steepness(firstEnd, firstHandle)
	secondAngle, secondSign = steepness(secondEnd, secondHandle)
	base = min(max(average, 3.0), 87.0) if average > 0 else (firstAngle + secondAngle) / 2.0
	firstTarget = min(max(base + firstSign * spread / 2.0, 3.0), 87.0)
	secondTarget = min(max(base - secondSign * spread / 2.0, 3.0), 87.0)
	return (
		turnedHandle(firstEnd, firstHandle, firstSign * (firstTarget - firstAngle)),
		turnedHandle(secondEnd, secondHandle, secondSign * (secondTarget - secondAngle)),
	)


def inflectionOffset(p0, p1, p2, p3):
	"""
	For a curve from the crest of the upper edge of the tilde to its trough: twice the distance of the origin (the center of the
	wave) from the tangent at the inflection point of the curve, measured at right angles to the tangent and positive if the
	tangent runs above the origin. The lower edge is the upper one turned by 180 degrees around the origin, so this is the thickness
	of the stroke between the two inflection points, at right angles to their parallel tangents. None if the curve has no inflection.
	"""
	def derivatives(u):
		first = [3 * (1 - u) ** 2 * (b - a) + 6 * (1 - u) * u * (c - b) + 3 * u * u * (d - c) for a, b, c, d in zip(p0, p1, p2, p3)]
		second = [6 * (1 - u) * (c - 2 * b + a) + 6 * u * (d - 2 * c + b) for a, b, c, d in zip(p0, p1, p2, p3)]
		return first, second

	def bend(u):
		first, second = derivatives(u)
		return first[0] * second[1] - first[1] * second[0]

	steps = 60
	previous = bend(0.0)
	for step in range(1, steps + 1):
		u = step / float(steps)
		current = bend(u)
		if previous == 0 or previous * current < 0:
			low, high = (step - 1) / float(steps), u
			for _ in range(40):
				middle = (low + high) / 2.0
				if bend(middle) * bend(low) > 0:
					low = middle
				else:
					high = middle
			u = (low + high) / 2.0
			first, _ = derivatives(u)
			length = math.hypot(first[0], first[1])
			if length == 0:
				return None
			normal = (-first[1] / length, first[0] / length)
			if normal[1] < 0:
				normal = (-normal[0], -normal[1])
			x, y = (cubicValue(a, b, c, d, u) for a, b, c, d in zip(p0, p1, p2, p3))
			return 2.0 * (x * normal[0] + y * normal[1])
		previous = current
	return None


def tildeLongHandle(quarter, amplitude, thinnest, thickest, shortHandle):
	"""
	The length of the handle at the crest of the upper edge (at the trough of the lower edge) that makes the stroke as thick as
	the thickest at its inflection points, at right angles, with the handle at the trough (at the crest of the lower edge) as short
	as given. The thicker the stroke, the longer this handle; the length stays between a seventh of a quarter and three quarters.
	"""
	crest = (-quarter, amplitude + thinnest / 2.0)
	trough = (quarter, -amplitude + thinnest / 2.0)

	def thickness(length):
		return inflectionOffset(crest, (crest[0] + length, crest[1]), (trough[0] - shortHandle, trough[1]), trough)

	# The middle of the S-curve must not bend backwards: at t=0.5 the tangent of the curve has the slope 4A / (4q - L1 - L2) (A: the
	# amplitude, q: a quarter wave, L1 and L2: the two handles), which becomes vertical for L1 + L2 = 4q. It stays within 80 degrees:
	steepest = math.tan(math.radians(80.0))
	limit = 4.0 * quarter - shortHandle - 4.0 * amplitude / steepest
	low, high = 0.15 * quarter, max(min(3.0 * quarter, limit), 0.2 * quarter)
	for _ in range(40):
		middle = (low + high) / 2.0
		value = thickness(middle)
		if value is None or value < thickest:
			low = middle
		else:
			high = middle
	return (low + high) / 2.0


def halfTurned(nodes):
	"""The nodes turned by 180 degrees around the origin, in the same order."""
	return [(-x, -y, isOffcurve) for x, y, isOffcurve in nodes]


def halfTurnSymmetric(contour):
	"""The first half of the nodes of the tilde (its upper edge) and the same turned by 180 degrees, so that the two halves are exactly alike."""
	half = len(contour) // 2
	return list(contour[:half]) + halfTurned(contour[:half])


def tildeOutline(style, waveWidth, height, thinnest, thickest, curvatureOuter, curvatureInner, closure=0.0, longScale=1.0):
	amplitude = max((height - thinnest) / 2.0, 1.0)  # the crest reaches amplitude + thinnest/2
	quarter = waveWidth / 4.0
	# a negative closure puts the left end above, the right end below the middle; they must stay below the lower edge of the crest and
	# above the upper edge of the trough, otherwise the curves would have to bend the wrong way into them:
	closure = min(max(closure, -1.8 * max(amplitude - thinnest / 2.0, 1.0)), 1.8 * amplitude)
	# the ends are closure/2 below and above the middle. Crest, trough and the middle stay where they are, so the curves keep their
	# extremes on nodes; the steepness of the ends follows from how far they have to rise to the crest and from the trough:
	slope = 2 * math.pi * amplitude / waveWidth
	endSlope = slope * (amplitude + closure / 2.0) / amplitude
	start = TILDE_HANDLE_START * quarter
	# both ends are cut as thin as the thinnest; the middle of the wave is the thickest:
	leftUpper, leftLower = tildeEnd(style, -waveWidth / 2.0, -closure / 2.0, thinnest, endSlope)
	rightUpper, rightLower = tildeEnd(style, waveWidth / 2.0, closure / 2.0, thinnest, endSlope)

	# There is no node at the inflection points: each edge runs from the crest to the trough in one curve. Its handle on the inner side
	# of a bend is short, the one on the outer side as long as the thickest asks for (the lower edge is the upper one turned by 180
	# degrees around the center of the wave, so the long handle sits at the crest of the upper and at the trough of the lower edge):
	shortHandle = curvatureInner * 2.0 * quarter
	longHandle = tildeLongHandle(quarter, amplitude, thinnest, thickest, shortHandle) * longScale

	def edge(sign, leftEnd, rightEnd):
		"""Nodes of the upper (+1) or lower (-1) edge, left to right. The curve on the outer side of a bend is the outer one."""
		crestHandle = (curvatureOuter if sign > 0 else curvatureInner) * quarter
		troughHandle = (curvatureInner if sign > 0 else curvatureOuter) * quarter
		crest = (-quarter, amplitude + sign * thinnest / 2.0)
		trough = (quarter, -amplitude + sign * thinnest / 2.0)
		leftHandle = (leftEnd[0] + start, leftEnd[1] + endSlope * start)
		rightHandle = (rightEnd[0] - start, rightEnd[1] - endSlope * start)
		# the handles at the ends must stay below the crest and above the trough, otherwise the curve bends the wrong way into the
		# extreme (an S-bend, which no G2 position can fix). That happens when an end is close to the crest, with a large closure:
		leftRise, rightRise = leftHandle[1] - leftEnd[1], rightEnd[1] - rightHandle[1]
		leftRoom, rightRoom = 0.85 * (crest[1] - leftEnd[1]), 0.85 * (rightEnd[1] - trough[1])
		if leftRise > leftRoom > 0:
			leftHandle = (leftEnd[0] + start * leftRoom / leftRise, leftEnd[1] + leftRoom)
		if rightRise > rightRoom > 0:
			rightHandle = (rightEnd[0] - start * rightRoom / rightRise, rightEnd[1] - rightRoom)
		return [
			(leftEnd[0], leftEnd[1], False), (leftHandle[0], leftHandle[1], True),
			(crest[0] - crestHandle, crest[1], True), (crest[0], crest[1], False), (crest[0] + (longHandle if sign > 0 else shortHandle), crest[1], True),
			(trough[0] - (shortHandle if sign > 0 else longHandle), trough[1], True), (trough[0], trough[1], False), (trough[0] + troughHandle, trough[1], True),
			(rightHandle[0], rightHandle[1], True), (rightEnd[0], rightEnd[1], False),
		]

	# Only the upper edge is drawn. The lower edge is the upper one turned by 180 degrees around the center of the wave, so that its
	# three curves are exactly the same, rotated. Together they make the outline, which is not yet oriented:
	upper = edge(1, leftUpper, rightUpper)
	lower = halfTurned(upper)
	endNodes = [(round(nodes[index][0], 6), round(nodes[index][1], 6)) for nodes in (upper, lower) for index in (0, 9)]
	return upper + lower, endNodes


def correctedTildeHandles(contour, endNodes, handleAngle, handleSpread):
	"""
	The handle correction of the tilde (average angle and spread of the two handles at each end cut, see setHandlePair()). It comes
	after the balancing and the G2 harmonization, on the finished curves: each turned handle keeps its height above the tangent at
	the crest or trough, so the curvature that the curve has there is reapplied exactly (as long as the handle stays within a
	third and three times its length), and the green nodes stay on their G2 positions.
	"""
	count = len(contour)
	positions = {(round(node[0], 6), round(node[1], 6)): index for index, node in enumerate(contour) if not node[2]}
	ends = {"left": [], "right": []}
	for coordinates in endNodes:
		index = positions[coordinates]
		handleIndex = next(candidate for candidate in ((index - 1) % count, (index + 1) % count) if contour[candidate][2])
		ends["left" if coordinates[0] < 0 else "right"].append((coordinates, index, handleIndex))
	result = list(contour)
	for side, pair in ends.items():
		# top left and bottom right count as the first of their pair, so that a positive spread turns them counterclockwise:
		pair.sort(key=lambda entry: entry[0][1], reverse=(side == "left"))
		(firstEnd, _, firstIndex), (secondEnd, _, secondIndex) = pair
		first, second = setHandlePair(firstEnd, contour[firstIndex][:2], secondEnd, contour[secondIndex][:2], handleAngle, handleSpread)
		result[firstIndex] = first + (True,)
		result[secondIndex] = second + (True,)
	return harmonized(result)


def tildeContours(style, width, height, thinnest, thickest, curvatureOuter, curvatureInner, closure=0.0, handleAngle=0.0, handleSpread=0.0):
	"""
	A sine wave of one period: thickest in the center, thinnest at the crest, the trough and both ends, which are cut as the style
	says. Returns the finished contours: balanced, G2-harmonized, and, if the handle fields ask for it, with the handles corrected.
	"""
	def drawn(longScale):
		waveWidth = width
		for _ in range(6):  # the cuts at the ends change the width, so the wave is corrected until the bounding box fits
			contour, endNodes = tildeOutline(style, waveWidth, height, thinnest, thickest, curvatureOuter, curvatureInner, closure, longScale)
			minX, _, maxX, _ = bounds([contour])
			waveWidth += width - (maxX - minX)
		return halfTurnSymmetric(balancedAndHarmonized(contour, middleTangentSound)), endNodes

	# The long handle makes the stroke as thick as asked. If that bends the middle of an S-curve backwards in the end (the tangent at
	# t=0.5 steeper than 80 degrees, after the balancing and the G2 harmonization moved things), the thickest has to give way:
	for longScale in (1.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4):
		contour, endNodes = drawn(longScale)
		if middleTangentSound(contour):
			break
	if handleAngle or handleSpread:
		contour = halfTurnSymmetric(correctedTildeHandles(contour, endNodes, handleAngle, handleSpread))
	return [oriented(contour)]


def ringContours(diameter, verticalWall, horizontalWall, curvatureOuter, curvatureInner):
	"""
	Two ellipses: the outer one is a circle of this diameter. The inner one leaves walls of the given thickness on the sides
	(verticalWall) and on top and bottom (horizontalWall). Only the inner ellipse depends on them.
	"""
	radius = diameter / 2.0
	innerX = min(max(radius - verticalWall, radius * 0.1), radius - 2.0)
	innerY = min(max(radius - horizontalWall, radius * 0.1), radius - 2.0)
	return [ellipseContour(0, 0, radius, radius, curvatureOuter), ellipseContour(0, 0, innerX, innerY, curvatureInner, counterclockwise=False)]


def dotContour(centerX, size, ratio, rounded, curvature):
	"""One dot of this width (and ratio times as tall), round with the given handle length or square, centered on x and y=0."""
	if rounded:
		return ellipseContour(centerX, 0, size / 2.0, size * ratio / 2.0, curvature)
	return rectangle(centerX - size / 2.0, -size * ratio / 2.0, centerX + size / 2.0, size * ratio / 2.0)


def dieresisContours(span, size, ratio, rounded, curvature):
	distance = max(span - size, size * DOT_GAP)  # distance between the centers
	return [dotContour(-distance / 2.0, size, ratio, rounded, curvature), dotContour(distance / 2.0, size, ratio, rounded, curvature)]


def solvedHandles(start, startDirection, end, endDirection, startCurvature, endCurvature, startLength, endLength):
	"""
	The lengths of the two handles of a curve whose nodes and handle directions are given, so that it has these curvatures at its
	start and at its end. The curvature at the start is 2/3 times |cross(chord, direction) + b cross(endDirection, direction)| / a^2
	for the handle lengths a (start) and b (end), and the same the other way round at the end: two equations that are solved by
	iteration, from the given lengths.
	"""
	chord = (end[0] - start[0], end[1] - start[1])

	def cross(first, second):
		return first[0] * second[1] - first[1] * second[0]

	startTerm, endTerm = cross(chord, startDirection), cross(chord, endDirection)
	coupling = cross(endDirection, startDirection)
	a, b = startLength, endLength
	for _ in range(100):
		newA = math.sqrt(2.0 / 3.0 * abs(startTerm + b * coupling) / startCurvature) if startCurvature > 1e-9 else a
		newB = math.sqrt(2.0 / 3.0 * abs(endTerm + a * coupling) / endCurvature) if endCurvature > 1e-9 else b
		a, b = (a + newA) / 2.0, (b + newB) / 2.0
	if not (a > 0 and b > 0) or a != a or b != b:
		return startLength, endLength
	return a, b


def nudgedExtremes(contour, distance):
	"""
	Moves the extremes with vertical handles (the rightmost points of the outer and the inner curve of the cedilla) by `distance` to
	the right. The curves on both sides of each get new handle lengths so that they keep the curvature they had at both of their
	ends: the moved node and the other end. The directions of the handles stay.
	"""
	if not distance:
		return contour
	count = len(contour)
	result = list(contour)
	apexes = [
		index for index in range(count)
		if not contour[index][2] and contour[index - 1][2] and contour[(index + 1) % count][2]
		and abs(contour[index - 1][0] - contour[index][0]) < 1e-6 and abs(contour[(index + 1) % count][0] - contour[index][0]) < 1e-6
	]
	for index in apexes:
		apex = contour[index]
		moved = (apex[0] + distance, apex[1])
		for step in (1, -1):  # the next and the previous curve
			handleIndex, farHandleIndex, farIndex = (index + step) % count, (index + 2 * step) % count, (index + 3 * step) % count
			handle, farHandle, far = contour[handleIndex], contour[farHandleIndex], contour[farIndex]
			if far[2] or not farHandle[2]:
				continue
			handleLength = math.hypot(handle[0] - apex[0], handle[1] - apex[1])
			farLength = math.hypot(farHandle[0] - far[0], farHandle[1] - far[1])
			if handleLength == 0 or farLength == 0:
				continue
			directionA = ((handle[0] - apex[0]) / handleLength, (handle[1] - apex[1]) / handleLength)
			directionF = ((farHandle[0] - far[0]) / farLength, (farHandle[1] - far[1]) / farLength)
			# curvature at both ends of the curve as it is (the curve is read from the apex to the far node, whatever the direction of the contour):
			chord = (far[0] - apex[0], far[1] - apex[1])
			middle = (farHandle[0] - handle[0], farHandle[1] - handle[1])
			curvatureApex = 2.0 / 3.0 * abs(middle[0] * directionA[1] - middle[1] * directionA[0]) / handleLength ** 2
			curvatureFar = 2.0 / 3.0 * abs(middle[0] * directionF[1] - middle[1] * directionF[0]) / farLength ** 2
			newHandleLength, newFarLength = solvedHandles(moved, directionA, far, directionF, curvatureApex, curvatureFar, handleLength, farLength)
			result[handleIndex] = (moved[0] + directionA[0] * newHandleLength, moved[1] + directionA[1] * newHandleLength, True)
			result[farHandleIndex] = (far[0] + directionF[0] * newFarLength, far[1] + directionF[1] * newFarLength, True)
		result[index] = (moved[0], moved[1], False)
	return result


def cedillaContour(width, height, thin, thick, angle, overshoot, curvatureOuter, curvatureInner, miter=0.0, proportion=0.5, belly=0.0):
	"""
	One outline: a connector that starts `overshoot` above the baseline and leans by the angle, thin at the top and thick at the
	bottom, that runs into the upper stroke of a bowl (a reversed c). The bowl curves to the right and back, and ends under the
	connector. At the joint the inner edges (the right edge of the connector and the upper edge of the bowl) run on past their
	crossing into the other stroke, which makes a triangular overlap, as in the circumflex.
	The proportion is the height of the joint (the upper edge of the bowl) above the bottom, relative to the height: the larger, the
	larger the reverse c and the shorter the connector.
	The belly moves the two extremes on the right, of the outer and the inner curve, outward by that many units; the curves next to them are
	scaled individually, keeping their curvature at both ends. The miter cuts off the outermost corner of the left joint, where the connector meets the upper edge of the
	bowl: the corner point becomes two points, each on one of its two segments at that many units from the corner, which joins
	them with a diagonal (at most 90% of the shorter segment).
	"""
	def finish(nodes):
		return oriented(nudgedExtremes(nodes, belly))  # the belly: the extremes on the right move outward

	tangent = math.tan(math.radians(angle))
	top = overshoot
	radiusY = min(max(height * proportion / 2.0, thin + 10.0), (height - 20.0) / 2.0)  # the bowl is as high as the proportion says, and leaves some connector
	innerRadiusY = max(radiusY - thin, radiusY * 0.1)
	centerY = top - height + radiusY
	junctionY = centerY + innerRadiusY  # the lower edge of the upper stroke of the bowl: here the connector ends
	topCenterX = -top * tangent  # the center line of the connector is at x=0 on the baseline
	junctionCenterX = -junctionY * tangent
	left = min(topCenterX - thin / 2.0, junctionCenterX - thick / 2.0)
	radiusX = max(width - (junctionCenterX - left), thick + 20.0)
	innerRadiusX = max(radiusX - thick, radiusX * 0.1)
	topLeft, topRight = (topCenterX - thin / 2.0, top, False), (topCenterX + thin / 2.0, top, False)
	junctionLeft, junctionRight = (junctionCenterX - thick / 2.0, junctionY, False), (junctionCenterX + thick / 2.0, junctionY)
	edge = (junctionRight[0] - topRight[0], junctionRight[1] - topRight[1])  # the right edge of the connector, downward

	def outerPoint(degrees):
		return (junctionCenterX + radiusX * math.cos(math.radians(degrees)), centerY + radiusY * math.sin(math.radians(degrees)))

	def side(degrees):
		x, y = outerPoint(degrees)
		return edge[0] * (y - topRight[1]) - edge[1] * (x - topRight[0])

	# the outer arc meets the right edge of the connector here, in the inner corner of the joint:
	low, high = 0.0, 90.0
	if side(low) * side(high) < 0:
		for _ in range(40):
			middle = (low + high) / 2.0
			if side(middle) * side(low) > 0:
				low = middle
			else:
				high = middle
		meeting = (low + high) / 2.0
	else:
		meeting = 60.0
	inner = ellipseArc(junctionCenterX, centerY, innerRadiusX, innerRadiusY, 90, -90, curvatureInner)

	def outerArc(endDegrees):
		"""The outer arc from its lowest point; its rightmost point (0 degrees) is always a node, an extremum with vertical handles."""
		if endDegrees <= 1.0:
			return ellipseArc(junctionCenterX, centerY, radiusX, radiusY, -90, endDegrees, curvatureOuter)
		return ellipseArc(junctionCenterX, centerY, radiusX, radiusY, -90, 0, curvatureOuter) + ellipseArc(junctionCenterX, centerY, radiusX, radiusY, 0, endDegrees, curvatureOuter)[1:]

	outer = outerArc(meeting)

	# the knee cap: the corner of the left joint becomes two points at the same distance from it, one on each segment
	kneeLeft = [junctionLeft]
	upward = unit((topLeft[0] - junctionLeft[0], topLeft[1] - junctionLeft[1]))  # along the left edge of the connector
	along = unit((inner[0][0] - junctionLeft[0], inner[0][1] - junctionLeft[1]))  # along the upper edge of the bowl
	distance = min(max(miter, 0.0), 0.9 * min(math.hypot(topLeft[0] - junctionLeft[0], topLeft[1] - junctionLeft[1]), math.hypot(inner[0][0] - junctionLeft[0], inner[0][1] - junctionLeft[1])))
	if distance > 0:
		kneeLeft = [(junctionLeft[0] + upward[0] * distance, junctionLeft[1] + upward[1] * distance, False), (junctionLeft[0] + along[0] * distance, junctionLeft[1] + along[1] * distance, False)]
	clean = [topLeft] + kneeLeft + inner + outer + [(topRight[0], topRight[1], False)]

	# the overlap: the outer arc runs on into the connector, the right edge runs on into the bowl, and a line joins their ends.
	# Both ends must stay inside the shape, so they are shortened until they do:
	cleanPolygon = outlinePoints(clean)
	corner = outerPoint(meeting)
	direction = unit(edge)
	extra, reach = 14.0, 0.6 * thin
	for _ in range(24):
		arcEnd = outerPoint(min(meeting + extra, 90.0))
		edgeEnd = (corner[0] + direction[0] * reach, corner[1] + direction[1] * reach)
		middle = ((arcEnd[0] + edgeEnd[0]) / 2.0, (arcEnd[1] + edgeEnd[1]) / 2.0)
		if pointInPolygon(arcEnd, cleanPolygon) and pointInPolygon(edgeEnd, cleanPolygon) and pointInPolygon(middle, cleanPolygon):
			outer = outerArc(min(meeting + extra, 90.0))
			return finish([topLeft] + kneeLeft + inner + outer + [(edgeEnd[0], edgeEnd[1], False), (topRight[0], topRight[1], False)])
		extra *= 0.8
		reach *= 0.8
	return finish(clean)


def ogonekContour(width, height, thin, thick, tip=1.0, overshoot=0.0, handleAngle=0.0, handleSpread=0.0):
	"""
	One outline, shaped like a c that is open to the right: a thin top, cut horizontally and aligned right with the bounding box
	(the axis x=0 is its center), from which both edges curve down and to the left into a bowl that is as thick as the thickest
	on the left, and a tip that comes back up at the right edge of the bounding box, cut horizontally as thin as the thinnest.
	The right end of the top line is on the baseline (the _ogonek anchor is there), the left end is `overshoot` units above it, as
	in the cedilla, so that the top line slants.
	The handle fields set the two handles at the cut, the end of the outer and of the inner curve: their mean angle against the
	horizontal (0 keeps it) and the angle between them (positive turns them apart), see setHandlePair(); each keeps its height,
	so that the curvature at the lowest point stays, as in the tilde.
	"""
	width = max(width, 2.0 * thick + 10.0)  # the bowl needs room for its thick left side
	right = thin / 2.0
	left = right - width
	bottom = -height
	leftY = -0.55 * height  # the leftmost point of the bowl
	tipY = -0.42 * height  # the top of the tip
	bottomX = left + width / 2.0  # the lowest point of the bowl
	radiusX = width / 2.0
	leftRadiusY = leftY - bottom
	tipRadiusY = tipY - bottom
	# bowl and tip: quarters of ellipses; the inner ones are smaller by the strokes
	outerLeft = ellipseArc(bottomX, leftY, radiusX, leftRadiusY, 180, 270)
	outerRight = ellipseArc(bottomX, tipY, radiusX, tipRadiusY, 270, 360)
	innerRight = ellipseArc(bottomX, tipY, radiusX - thin, max(tipRadiusY - thin, tipRadiusY * 0.1), 360, 270)
	innerLeft = ellipseArc(bottomX, leftY, radiusX - thick, max(leftRadiusY - thin, leftRadiusY * 0.1), 270, 180)

	# the stem edges leave the top slanting down to the left, flatter than the chord, and reach the bowl going straight down:
	topLeft, topRight = (right - thin, overshoot), (right, 0.0)
	outerEnd, innerEnd = (left, leftY), (left + thick, leftY)
	slant = math.atan2(topLeft[1] - leftY, topLeft[0] - left) * 0.6
	outerReach = 0.4 * math.hypot(topLeft[0] - outerEnd[0], topLeft[1] - leftY)
	innerReach = 0.4 * math.hypot(topRight[0] - innerEnd[0], topRight[1] - leftY)
	nodes = [(topLeft[0], topLeft[1], False)]
	nodes += [(topLeft[0] - outerReach * math.cos(slant), topLeft[1] - outerReach * math.sin(slant), True), (left, leftY + 0.4 * (topLeft[1] - leftY), True)]
	tip = min(max(tip, 0.05), 1.0)
	outerKept = splitCubic(*[(x, y) for x, y, _ in outerRight], tip)[0]  # from the lowest point to the cut
	innerKept = splitCubic(*[(x, y) for x, y, _ in innerRight], 1.0 - tip)[1]  # from the cut to the lowest point of the inside

	def stretched(points, factor):
		return [(bottomX + (x - bottomX) * factor, y) for x, y in points]  # horizontally, away from the lowest point, which stays

	# the cut curves are stretched to the right edge of the bounding box; the inner one a bit more, to where the straight cut
	# between the two is as long as the thinnest (it gets as steep as it has to be for that):
	outerKept = stretched(outerKept, (right - bottomX) / max(outerKept[3][0] - bottomX, 1e-6))
	across = math.sqrt(max(thin ** 2 - (innerKept[0][1] - outerKept[3][1]) ** 2, 0.0))
	innerKept = stretched(innerKept, max(outerKept[3][0] - across - bottomX, 1e-6) / max(innerKept[0][0] - bottomX, 1e-6))
	# the handles at the cut: the end of the outer curve and the end of the inner curve
	outerKept[2], innerKept[1] = setHandlePair(outerKept[3], outerKept[2], innerKept[0], innerKept[1], handleAngle, handleSpread)
	nodes += outerLeft  # up to the lowest point of the bowl
	nodes += [(outerKept[1][0], outerKept[1][1], True), (outerKept[2][0], outerKept[2][1], True), (outerKept[3][0], outerKept[3][1], False)]
	nodes += [(innerKept[0][0], innerKept[0][1], False)]  # the tip is cut straight, between the two cuts (horizontal for tip = 1)
	nodes += [(innerKept[1][0], innerKept[1][1], True), (innerKept[2][0], innerKept[2][1], True), (innerKept[3][0], innerKept[3][1], False)]
	nodes += innerLeft[1:]
	nodes += [(innerEnd[0], leftY - 0.4 * leftY, True), (topRight[0] - innerReach * math.cos(slant), topRight[1] - innerReach * math.sin(slant), True)]
	nodes += [(topRight[0], topRight[1], False)]
	return [oriented(nodes)]


def markContours(markName, settings):
	"""
	Returns the contours of the mark around the axis x=0 (the y position of the marks above the letter is set later; the cedilla
	and ogonek are drawn on the baseline), and the x of the anchors.
	"""
	thinnest, thickest = settings["thinnest"], settings["thickest"]
	width, height = settings["width"], settings["height"]
	style = settings["style"]
	anchorX = 0.0
	finished = False  # the tilde does its own balancing and handle correction
	if markName in ("acute", "grave"):
		contour = wedgeContour(style, height * ACCENT_HEIGHT, settings["angle"], thinnest, thickest)
		if markName == "grave":
			contour = mirrorHorizontally(contour)
		contours = [contour]
		minX, _, maxX, _ = bounds(contours)
		share = 0.5 - settings["diagonal"] * DIAGONAL_SHARE if markName == "acute" else 0.5 + settings["diagonal"] * DIAGONAL_SHARE
		anchorX = minX + share * (maxX - minX)  # the axis is where the black is divided 1/3 : 2/3 (acute) or 2/3 : 1/3 (grave)
	elif markName == "hungarumlaut":
		contours = hungarumlautContours(style, height * ACCENT_HEIGHT, settings["angle"], thinnest, thickest, settings["hungarumlautUpright"], settings["hungarumlautRightUpright"], width * HUNGARUMLAUT_SPAN, settings["hungarumlautWidth"])
	elif markName in ("circumflex", "caron"):
		# both arms end as thin as the thinnest. The asymmetry moves the overlap node of the thick arm toward the thin arm's free end, which is the left arm of the
		# circumflex (its upstroke) and the right arm of the caron (drawn as the circumflex upside down, so the left arm is thick):
		contours = chevronContours(style, height * ACCENT_HEIGHT, 40.0, thinnest, thinnest, thickest, settings["miter"], settings["kneeCap"], width=settings["chevronWidth"] or width, slide=settings["asymmetry"], thinSide="left" if markName == "circumflex" else "right")  # the angle follows from width and height
		if markName == "caron":  # the caron is the circumflex upside down
			contours = [mirrorVertically(contour) for contour in contours]
	elif markName == "macron":
		# the height is between the thinnest (0%) and the thickest (100%), and beyond, if the compensation says so:
		barHeight = max(thinnest + (thickest - thinnest) * settings["macronThickness"] / 100.0, 2.0)
		contours = [oriented(rectangle(-width / 2.0, -barHeight / 2.0, width / 2.0, barHeight / 2.0))]
	elif markName == "breve":
		outer = settings["breveCurvature"]
		# the thickest part of the breve is the thickest stroke, corrected by a percentage of the difference between thickest and thinnest:
		bottom = max(thickest + (thickest - thinnest) * settings["breveThickness"] / 100.0, 2.0)
		contours = breveContours(width * settings["breveWidth"] / 100.0, height * BREVE_HEIGHT, thinnest, bottom, outer / 100.0, innerCurvature(outer, thinnest, thickest) / 100.0)
	elif markName == "tilde":
		outer = settings["tildeCurvature"]
		contours = tildeContours(style, width * TILDE_WIDTH, height, thinnest, thickest, outer / 100.0, innerCurvature(outer, thinnest, thickest) / 100.0, settings["tildeClosure"], settings["handleAngle"], settings["handleSpread"])
		finished = True
	elif markName == "ring":
		outer = settings["ringCurvature"]
		# the sides are as thick as the thickest at 0% contrast compensation, as thin as the thinnest at 100%; the top and bottom as
		# thin as the thinnest, plus the thickness compensation:
		verticalWall = thickest + (thinnest - thickest) * settings["ringContrast"] / 100.0
		horizontalWall = thinnest + settings["ringThickness"]
		contours = ringContours(height * RING_DIAMETER, verticalWall, horizontalWall, outer / 100.0, innerCurvature(outer, thinnest, thickest) / 100.0)
		size = settings["ringSize"] / 100.0  # the size compensation scales the whole ring around its center, walls and handles included
		contours = [mapPoints(contour, lambda x, y: (x * size, y * size)) for contour in contours]
	elif markName == "dotaccent":
		contours = [dotContour(0, settings["dotAccentSize"], settings["dotRatio"], settings["dotShape"] == 0, settings["dotCurvature"])]
	elif markName == "dieresis":
		contours = dieresisContours(width + settings["dieresisWidth"], settings["dotDieresisSize"], settings["dotRatio"], settings["dotShape"] == 0, settings["dotCurvature"])
	elif markName == "cedilla":
		outer = settings["cedillaCurvature"]
		# the size is a percentage of the depth of the descender (with its overshoot); without a descender metric it is relative to
		# the height field, where the default size gives the same cedilla as the descender would
		depth = settings.get("descenderDepth") or height * CEDILLA_HEIGHT / CEDILLA_DEFAULT_SIZE
		cedillaHeight = settings["cedillaOvershoot"] + depth * settings["cedillaSize"] / 100.0  # from the top, above the baseline, down
		contours = [cedillaContour(width * CEDILLA_WIDTH, cedillaHeight, thinnest, thickest, settings["cedillaAngle"], settings["cedillaOvershoot"], outer / 100.0, innerCurvature(outer, thinnest, thickest) / 100.0, settings["cedillaMiter"], settings["cedillaProportion"] / 100.0, settings["cedillaBelly"])]
		anchorX = settings["cedillaOffset"]  # the anchor is on the thin top of the connector, shifted by the compensation
	elif markName == "ogonek":
		ogonekWidth = max(width * OGONEK_WIDTH, 2.0 * thickest + 30.0) * settings["ogonekWidth"] / 100.0  # a percentage of the default width
		contours = ogonekContour(ogonekWidth, settings.get("descenderDepth") or height * OGONEK_HEIGHT, thinnest, thickest, settings["ogonekTip"], settings["cedillaOvershoot"], settings["handleAngle"], settings["handleSpread"])
		anchorX = thinnest / 2.0  # the _ogonek anchor is on the right end of the top line
	else:
		raise ValueError("unknown mark " + markName)
	if finished:
		return contours, anchorX
	return [balancedAndHarmonized(contour) for contour in contours], anchorX  # handles balanced, then all green nodes on their G2 positions


def placedMark(markName, settings, referenceY, distance, italicAngle, sidebearing, position):
	"""
	Places the mark: the vertical center of the marks above the letter on referenceY + distance (marks below stay on the baseline),
	slanted around the metric line, in whole units, with the left sidebearing as given. Dots can stay upright: then only their
	position follows the italic angle. Returns the contours, the width, and the anchors as (name, x, y) tuples.
	"""
	contours, anchorX = markContours(markName, settings)
	_, minY, _, maxY = bounds(contours)
	if position == "top":
		shiftY = referenceY + distance - (minY + maxY) / 2.0
		pivotY = referenceY
	else:
		shiftY = 0.0  # drawn on the baseline
		pivotY = 0.0
	tangent = math.tan(math.radians(italicAngle))
	if markName in ("dotaccent", "dieresis") and settings.get("uprightDots"):
		placed = []
		for contour in contours:
			_, dotMinY, _, dotMaxY = bounds([contour])
			shiftX = tangent * ((dotMinY + dotMaxY) / 2.0 + shiftY - pivotY)  # the dot moves along the italic axis, but is not slanted
			placed.append(mapPoints(contour, lambda x, y, shiftX=shiftX: (round(x + shiftX), round(y + shiftY))))
		contours = placed
	else:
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

def metricPosition(font, master, metricType, withOvershoot=False):
	"""Returns the position of the (unfiltered) metric of that type in the master, plus its overshoot if wanted, or None."""
	for metric in font.metrics:
		if metric.type == metricType and metric.filter is None:
			metricValue = master.metrics[metric.id]
			return metricValue.position + (metricValue.overshoot if withOvershoot else 0)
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
		"thinnest": fallbackThinnest,
		"thickest": fallbackThickest,
		"distance": 160,
		"width": 380,
		"breveWidth": 85,
		"breveThickness": -40,
		"macronThickness": 30,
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
		"dieresisWidth": 0,
		"style": 0,
		"diagonal": 100,
		"asymmetry": 0,
		"miter": 100,
		"kneeCap": 0,
		"hungarumlautUpright": 4,
		"hungarumlautRightUpright": 2,
		"hungarumlautWidth": 0,
		"cedillaAngle": -35,
		"cedillaOvershoot": 10,
		"cedillaOffset": 0,
		"cedillaProportion": 70,
		"cedillaSize": 90,
		"cedillaMiter": 20,
		"cedillaBelly": 50,
		"ogonekWidth": 100,
		"ogonekTip": 100,
		"ringCurvature": 58,
		"ringContrast": 80,
		"ringThickness": 0,
		"ringSize": 90,
		"cedillaCurvature": 58,
		"tildeCurvature": 36,
		"tildeClosure": 0,
		"handleAngle": 0,
		"handleSpread": 0,
		"breveCurvature": 58,
		"uprightDots": True,
		"sidebearing": 50,
		"italicCompensation": -1,
		"overwrite": True,
		"backup": True,
		"liveUpdate": True,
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
		self.drawnKeys = set()  # (glyph name, layer ID) of the mark layers drawn in this session: only those are updated live
		self.drawn = False  # live updates start after the first successful Draw
		self.problem = ""  # why settings() returned None
		self.liveMode = False
		font = Glyphs.font

		self.w.descriptionText = vanilla.TextBox(
			"auto",
			"Draws the combining marks for the legacy marks, centered on one line above the x-height. Macron width, tilde height and acute angle set the proportions of all other marks.",
			sizeStyle="small",
			selectable=True,
		)

		def makeLabel(name, text, tooltipText):
			label = vanilla.TextBox("auto", text, sizeStyle="small")
			label.setToolTip(tooltipText)
			setattr(self.w, name, label)

		def addField(name, labelText, value, tooltipText, decimal=False):
			"""A stepping field wide enough for three figures, with a mini label behind it. It takes any number, so that it can be typed into; settings() checks the values."""
			if labelText:
				label = vanilla.TextBox("auto", labelText, sizeStyle="small")
				label.setToolTip(tooltipText)
				setattr(self.w, name + "Label", label)
			formatter = decimalFormatter() if decimal else integerFormatter()
			field = SteppingEditText("auto", str(value), formatter=formatter, callback=self.SavePreferences, sizeStyle="small")
			field.setToolTip(tooltipText)
			setattr(self.w, name, field)
			return formatter

		tooltipText = "Thinnest and thickest stroke of the marks, in units. They are remembered and start at 20 and 80, also when nothing is stored or a field is empty; the refresh button takes the first horizontal and vertical stem of the current master. The thickest has to be at least 1 unit more than the thinnest."
		makeLabel("strokesLabel", "Strokes", tooltipText)
		addField("thinnest", "thinnest", fallbackThinnest, "Thinnest stroke in units: the height of the macron (at 0% macron thickness), the ends of the breve, the crest, trough and both ends of the tilde, the top and bottom of the ring, the bowl of the cedilla and the upstroke of circumflex and caron if they are asymmetric. Smaller than the thickest.")
		addField("thickest", "thickest", fallbackThickest, "Thickest stroke in units: acute, grave, hungarumlaut, the bottom of the breve, the middle of the tilde (measured at right angles to the stroke), the sides of the ring, the stems of cedilla and ogonek, and the downstroke of circumflex and caron if they are asymmetric. At least 1 unit more than the thinnest.")
		self.w.resetStrokes = UpdateButton("auto", callback=self.resetStrokes)
		self.w.resetStrokes.setToolTip("Resets thinnest and thickest to the first horizontal and vertical stem of the current master.")

		tooltipText = "Measurements of the marks above the letters. Distance: from the x-height to the center line, on which all of them are vertically centered. Width: of the macron (the other marks derive from it). Height: of the tilde (the others derive from it). Angle: of the acute against the italic angle (grave and hungarumlaut derive from it)."
		makeLabel("marksLabel", "Marks", tooltipText)
		addField("distance", "Distance", 160, "Distance from the x-height to the center line, in units: the vertical centers of all marks above the letter sit on this line, so the acute and grave are centered on it, and the other marks with them.")
		addField("width", "Width", 380, "Width of the macron in units; its height is between the thinnest and the thickest, see ‘macron thickness’ below. Circumflex, caron, dieresis (the bounding box of both dots) and the breve (times its width compensation) are as wide as this; tilde, hungarumlaut, cedilla and ogonek derive their width from it. The ring does not depend on it, only on the height.")
		addField("height", "Height", 160, "Height of the tilde in units, bounding box included. Breve, ring and cedilla derive their height from it (the ogonek reaches the descender), and acute, grave, hungarumlaut, circumflex and caron are all the same height, 1.4 times this. The width of circumflex and caron is independent of it: their angle follows from width and height.")
		addField("angle", "Angle", 20, "Angle of the acute in degrees, clockwise from vertical, relative to the italic angle: slanted masters slant it further. The grave is its mirror image, and the hungarumlaut has two acutes. In the Vertical style it is the angle of the left segment, in the Horizontal style the stroke leans like this, in the Rotated style the trapezoid is rotated by it.")

		tooltipText = "Compensations of the breve. Width: relative to the macron width, 100% is as wide as the macron; a breve usually looks better narrower. Thickness: corrects the thickest part of the breve, the bottom, by a percentage of the difference between the thickest and the thinnest stroke: -40% makes it thinner than the thickest stroke, positive values thicker."
		makeLabel("compensateLabel", "Breve", tooltipText)
		addField("breveWidth", "% breve width", 85, "Width of the breve relative to the macron width, in percent: 100 is as wide as the macron. A breve usually looks better a bit narrower, so the default is 85. Values above 100 make it wider than the macron.")
		addField("breveThickness", "% thickness", -40, "Correction of the thickest part of the breve, the bottom, in percent of the difference between the thickest and the thinnest stroke, added to the thickest stroke: 0 is as thick as the thickest stroke, -40 (the default) is thinner by 40% of the difference, positive values are thicker. The ends of the breve stay as thin as the thinnest stroke. The bottom is at least 2 units thick.")
		tooltipText = "Compensation of the macron. Thickness: its height, between the thinnest (0%) and the thickest (100%) stroke; negative values are thinner than the thinnest, values above 100 are thicker than the thickest."
		makeLabel("macronLabel", "Macron", tooltipText)
		addField("macronThickness", "% thickness", 30, "Height of the macron as a percentage between the thinnest stroke (0) and the thickest stroke (100). Negative values make it thinner than the thinnest, values above 100 thicker than the thickest. The macron is at least 2 units high. The breve has its own thickness correction.")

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
		addField("caseDistance", "Distance", 100, "Distance from the cap height to the center line of the .case marks, in units. Uppercase accents are usually closer to the letters.")
		addField("caseWidth", "Width", 380, "Width of the .case macron in units; the other .case marks derive their width from it.")
		addField("caseHeight", "Height", 160, "Height of the .case tilde in units; the other .case marks derive from it.")
		addField("caseAngle", "Angle", 20, "Angle of the .case acute in degrees from vertical, relative to the italic angle.")

		tooltipText = "Width of the .narrow marks. Only used if .narrow is ticked."
		makeLabel("narrowLabel", ".narrow", tooltipText)
		addField("narrowWidth", "Width", 300, "Width of the .narrow macron in units, from which the .narrow marks (dieresis, breve, caron, circumflex, tilde) derive their width. Distance, height and angle are those of the Marks row.")

		tooltipText = "Shape of the dots of dotaccent and dieresis. The ratio is their height relative to their width."
		makeLabel("dotsLabel", "Dots", tooltipText)
		self.w.dotShape = vanilla.PopUpButton("auto", dotShapeChoices, callback=self.SavePreferences, sizeStyle="small")
		self.w.dotShape.setToolTip("Round: ellipses. Square: rectangles.")
		addField("dotRatio", "% ratio", 90, "Height of the dots relative to their width, in percent: 90 makes them slightly flat, 100 is a circle or a square.")
		addField("dotCurvature", "% curvature", 58, "Length of the handles of round dots relative to their radius, in percent. 55 is a true circle, more is squarer. Only for round dots.")

		tooltipText = "Width of the dots, in units: first the dot of the dotaccent, then the dots of the dieresis. Their height is the ratio of that."
		makeLabel("dotSizesLabel", "Dot sizes", tooltipText)
		addField("dotAccentSize", "dotaccent", 100, "Width of the dot of the dotaccent, in units.")
		addField("dotDieresisSize", "dieresis", 90, "Width of each of the dots of the dieresis, in units.")
		addField("dieresisWidth", "width correction", 0, "Width correction of the dieresis, in units, added to the Width field for the bounding box of both dots: positive values move the dots further apart, negative values closer together (the dots keep a minimum gap).")

		tooltipText = "Curvature of the round shapes, in percent of the radius (55 is a true circle). It is the outer curvature of ring, cedilla and breve, and the length of the handles at the crest and trough of the tilde, relative to a quarter wave. The inner curves are 2% more, plus 1% times thickest divided by thinnest, rounded down."
		makeLabel("curvatureLabel", "Curvature", tooltipText)
		addField("ringCurvature", "ring", 58, "Outer curvature of the ring in percent. The inner curve is 2% more, plus 1% times thickest divided by thinnest, rounded down.")
		addField("cedillaCurvature", "cedilla", 58, "Outer curvature of the bowl of the cedilla in percent. The inner curve is 2% more, plus 1% times thickest divided by thinnest, rounded down.")
		addField("tildeCurvature", "tilde", 36, "Length of the handles at the crest and the trough of the tilde, in percent of a quarter wave; the outer edge of each bend gets this, the inner edge 2% more, plus 1% times thickest divided by thinnest, rounded down. The tilde has no nodes at its inflection points: from crest to trough each edge is one curve, whose handle on the inner side of the bend is that of the inner curvature in percent of half a wave, and whose handle on the outer side is as long as the thickest stroke needs, measured at right angles between the inflection points.")
		addField("breveCurvature", "breve", 58, "Outer curvature of the breve in percent. The inner curve is 2% more, plus 1% times thickest divided by thinnest, rounded down.")
		self.w.curvatureText = vanilla.TextBox("auto", "", sizeStyle="small")
		self.w.curvatureText.setToolTip("The inner curvatures that follow from the outer ones and from the thinnest and thickest stroke.")

		tooltipText = "Compensations of the ring. The first two only change the inner ellipse; the outer circle stays as the width says. Contrast compensation: the thickness of the walls on the left and right, from the thickest stroke (0%) to the thinnest stroke (100%). Thickness compensation: units added to the thinnest parts at the top and the bottom. Size compensation (the third field) is different: it scales the whole ring, outside and inside, around its center."
		makeLabel("ringLabel", "Ring", tooltipText)
		addField("ringContrast", "% contrast", 80, "Contrast compensation of the ring, in percent: the thickness of the walls on the left and on the right (the verticals), between the thickest stroke (0%) and the thinnest stroke (100%). 0 keeps the thickest, 100 makes them as thin as the thinnest, so that the ring has no contrast. Values above 100 make them thinner than the thinnest, negative values thicker than the thickest. Only the inner ellipse changes.")
		addField("ringThickness", "thickness", 0, "Thickness compensation of the ring, in units: added to the thinnest parts at the top and the bottom of the ring (the horizontals), which are as thick as the thinnest stroke otherwise. Negative values make them thinner. Only the inner ellipse changes.")
		addField("ringSize", "% size", 90, "Size compensation of the ring, in percent: scales the whole ring, the outer circle and the inner ellipse together, around its center, so that the walls get thicker or thinner in proportion. 100 is the size that follows from the height field (1.3 times it). The ring stays centered on the center line.")

		tooltipText = "Shape of acute, grave, hungarumlaut, circumflex, caron and tilde. Vertical (French, Polish): horizontal top and bottom segments, thinnest at the bottom, thickest at the top; the angle is that of the left segment of the acute (right of the grave); circumflex and caron have no angle of their own, it follows from their width and height; the tilde ends in horizontal cuts. Horizontal (Czech, Slovak): vertical left and right segments, thinnest on the left, thickest on the right (reverse in the grave); the bottom segment is as steep as the stroke leans by the angle; the tilde ends in vertical cuts. Rotated (Spanish, Mexican, Brazilian, Portuguese): a symmetric trapezoid, thinnest at the bottom, thickest at the top, rotated by the angle, to the right in the acute and to the left in the grave; the tilde ends in cuts across the stroke. The diagonal compensation shifts the anchor of acute and grave."
		makeLabel("styleLabel", "Style", tooltipText)
		self.w.style = vanilla.PopUpButton("auto", styleChoices, callback=self.SavePreferences, sizeStyle="small")
		self.w.style.setToolTip(tooltipText)
		addField("diagonal", "% diagonal compensation", 100, "Anchor placement in acute and grave, in percent. 0: the anchor is in the center of the mark’s bounding box. 100: the black of the acute is divided 1/3 left, 2/3 right of the anchor, and that of the grave 2/3 left, 1/3 right, as in the Monotype and Linotype tradition.")

		tooltipText = "Circumflex and caron. Their width and height are those of the Width and Height fields, independent of each other; the angle of the inner segments follows from them. Both arms end as thin as the thinnest. The slider goes from symmetric to asymmetric: the node in the overlap at the end of the inner edge of the thick arm moves parallel to the outer edge of the thin arm toward its free end (circumflex: the thin arm is the left one and the node the right one; caron: turned by 180 degrees), but never out of the shape. The inner edge of the thick arm turns with it, and the inner apex moves toward the thin arm's free end."
		makeLabel("contrastLabel", "Caron ^", tooltipText)
		self.w.symmetricLabel = vanilla.TextBox("auto", "symmetric", sizeStyle="small")
		self.w.symmetricLabel.setToolTip(tooltipText)
		self.w.asymmetry = vanilla.Slider("auto", minValue=0, maxValue=100, value=0, callback=self.SavePreferences, sizeStyle="small")
		self.w.asymmetry.setToolTip(tooltipText)
		self.w.asymmetricLabel = vanilla.TextBox("auto", "asymmetric", sizeStyle="small")
		self.w.asymmetricLabel.setToolTip(tooltipText)

		tooltipText = "Apex of circumflex and caron, as for < and > in Build Math Operators. Miter cuts off the pointed outer apex with a horizontal line, so that the blunt end is this percentage of the thickest stroke long (0 keeps the sharp point). Knee cap draws the inner apex this many units toward the outer apex, which lightens the joint of the arms; in the cedilla it draws the outermost corner of the left joint toward the center."
		makeLabel("apexLabel", "Apex", tooltipText)
		addField("miter", "% miter", 100, "Cuts off the pointed outer apex of circumflex and caron with a horizontal line, so that the blunt end is this percentage of the thickest stroke long. 0 keeps the sharp point; 100 is as long as the thickest stroke, which is the flat top of the Vertical style.")
		addField("kneeCap", "knee cap", 0, "Knee cap compensation. Circumflex and caron: the inner apex is drawn this many units toward the outer apex, to lighten the joint of the arms; it never gets closer than a quarter of the thickest stroke to the outer apex.")

		tooltipText = "The hungarumlaut (double acute): two acutes of the Style. Both are drawn more upright than the acute, and the right one is more upright than the left. The width correction moves the two closer together or further apart."
		makeLabel("hungarumlautLabel", "Hungarumlaut", tooltipText)
		addField("hungarumlautUpright", "° more upright", 4, "Angle compensation: both strokes of the hungarumlaut are this many degrees more upright than the acute, so that the pair does not look as if it were falling over.")
		addField("hungarumlautRightUpright", "° right more upright", 2, "Shape compensation: the right stroke of the hungarumlaut is this many degrees more upright than the left one.")
		addField("hungarumlautWidth", "width correction", 0, "Width correction of the hungarumlaut, in units, added to the distance between its two strokes (and so to its width): negative values move them closer together than the default, positive values further apart. 0 is the default distance, a fraction of the macron width.")

		tooltipText = "The ogonek: how much of the curves at its bottom right is kept. The outer curve is cut off at this fraction of its length, the inner curve at the same place (the opposing parameter). Both are stretched to the right edge of the bounding box, the inner one a bit more, so that the straight line connecting them is as long as the thinnest."
		makeLabel("ogonekLabel", "Ogonek", tooltipText)
		addField("ogonekWidth", "% width", 100, "Width of the bounding box of the ogonek, in percent of its default width. The default width is 0.4 times the macron width, but at least twice the thickest stroke plus 30 units. 100 is the default, smaller is narrower, larger is wider. It cannot get narrower than twice the thickest stroke plus 10 units, where the bowl would close up. The handle angle compensation can make the shape wider than this.")
		self.w.ogonekShortLabel = vanilla.TextBox("auto", "short tip", sizeStyle="small")
		self.w.ogonekShortLabel.setToolTip(tooltipText)
		self.w.ogonekTip = vanilla.Slider("auto", minValue=5, maxValue=100, value=100, callback=self.SavePreferences, sizeStyle="small")
		self.w.ogonekTip.setToolTip("Tip of the ogonek: the curves at its bottom right are cut off at this percentage of their length, the outer one at t, the inner one at 1 - t. Both are then stretched to the right edge of the bounding box, the inner one a bit more, so that the straight line connecting them is as long as the thinnest. 100 is the full tip, which comes back up to the top of the tip.")
		self.w.ogonekFullLabel = vanilla.TextBox("auto", "full tip", sizeStyle="small")
		self.w.ogonekFullLabel.setToolTip(tooltipText)

		tooltipText = "The tilde: how far its right end is above its left end."
		makeLabel("tildeLabel", "Tilde", tooltipText)
		addField("tildeClosure", "closure", 0, "Closure of the tilde, in units: the distance between the vertical centers of its ends. 0 puts both ends at the same height, a positive value puts the right end above the left end, a negative value below it, as far as the shape allows. Crest, trough and middle stay where they are.")

		tooltipText = "Handle angles of tilde and ogonek, with two fields. At each end cut two handles meet, one on each edge of the stroke. The first field is the mean of their angles against the horizontal, the second the compensation: the angle between them. Positive values spread them apart, negative ones turn them toward each other, 0 makes them parallel."
		makeLabel("handlesLabel", "Handles", tooltipText)
		addField("handleAngle", "° average angle", 0, "Average angle of the two handles at an end cut, in degrees against the horizontal (steeper is more). 0 keeps the angle they have anyway, the natural steepness of the wave at the ends of the tilde or of the curve at the tip of the ogonek; 1 and 2 count as 3, the flattest possible. On the tilde it applies to both ends. A handle first gets a length that keeps its height, then all handles of the curves are balanced and the green nodes G2-harmonized, so the curvature at the other end of the curve changes a little.")
		addField("handleSpread", "° compensation", 0, "Handle angle compensation, in degrees: the angle between the two handles at an end cut, around their average angle. Positive values spread them apart (on the tilde the handle of the top left and of the bottom right curve turns counterclockwise, the other one clockwise; on the ogonek the handle at the end of the outer curve turns counterclockwise, the one at the end of the inner curve clockwise), negative values turn them toward each other, 0 makes them parallel.")

		tooltipText = "The cedilla: the lean of its connector, how far it starts above the baseline, and a sideways offset of its anchor."
		makeLabel("cedillaLabel", "Cedilla", tooltipText)
		addField("cedillaAngle", "° angle", -35, "Angle of the connector of the cedilla in degrees from the vertical: its bottom moves to the right, a negative angle to the left. The connector is as thin as the thinnest at the top and as thick as the thickest at the bottom.")
		addField("cedillaOvershoot", "overshoot", 10, "How far the cedilla starts above the baseline, in units, so that it overlaps the letter. The left end of the top line of the ogonek is moved up by the same amount.")
		addField("cedillaBelly", "belly", 50, "Belly of the cedilla, in units: the two extremes on the right, of the outer and of the inner curve of the bowl, are moved this many units outward (to the right). The curves next to them are scaled individually and keep their curvature at both ends, so the bowl swells without changing its character. 0 leaves the bowl as it is; negative values pull the extremes in.")
		addField("cedillaOffset", "offset", 0, "Compensation: the _bottom anchor sits on the thin top of the connector, and is moved sideways by this many units (negative: to the left). A positive offset moves the cedilla to the left under the letter.")
		makeLabel("cedillaSecondLabel", "", "The proportion and the size of the cedilla.")
		addField("cedillaProportion", "% proportion", 70, "Proportion of the cedilla, in percent: the height of the joint, where the connector meets the reverse c, above the bottom of the cedilla, relative to its height. 70 is the default; larger values make the reverse c larger and the connector shorter, smaller values make the connector larger and the reverse c smaller. The reverse c cannot get smaller than its strokes need.")
		addField("cedillaMiter", "miter", 20, "Miter of the cedilla, in units: the outermost corner of the left joint, where the connector meets the bowl, becomes two points, each this many units from the corner on one of its two segments, so that a diagonal cuts it off. At most 90% of the shorter segment. 0 keeps the sharp corner; the default is 20.")
		addField("cedillaSize", "% size", 90, "Size of the cedilla, in percent of the depth of the descender of the master, including the overshoot of the descender if it has one: 100 reaches down to the descender. The cedilla starts above the baseline by its overshoot, so the bottom is at the percentage of the descender.")

		tooltipText = "Distance between the mark and the edge of the glyph, on each side, in units. The left one is a metric key =n, the right one is =|."
		makeLabel("sidebearingLabel", "Sidebearings", tooltipText)
		addField("sidebearing", None, 50, tooltipText)
		self.w.sidebearingText = vanilla.TextBox("auto", "units, LSB =n and RSB =|", sizeStyle="small")

		tooltipText = "Added to the italic angle of each slanted master, in degrees: a negative value slants the marks less than the font. Upright masters stay upright."
		makeLabel("italicLabel", "Italic", tooltipText)
		addField("italicCompensation", None, -1, tooltipText, decimal=True)
		self.w.italicText = vanilla.TextBox("auto", "° compensation, slanted masters only", sizeStyle="small")
		self.w.italicText.setToolTip(tooltipText)
		self.w.uprightDots = vanilla.CheckBox("auto", "Keep dots upright in italics", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.uprightDots.setToolTip("The dots of dotaccent and dieresis are not slanted in italic masters, only moved so that they sit on the italic axis. The anchors follow the italic angle.")

		self.w.overwrite = vanilla.CheckBox("auto", "Overwrite existing", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.overwrite.setToolTip("Replaces the outlines of marks that already have some. Off: layers with outlines are left alone, and only empty layers are drawn.")
		self.w.backup = vanilla.CheckBox("auto", "Backup in background", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.backup.setToolTip("Before a layer is overwritten for the first time in this session, copies its outlines into the background. Does nothing if the background already holds something.")
		self.w.liveUpdate = vanilla.CheckBox("auto", "Update drawings live", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.liveUpdate.setToolTip("After the first Draw, redraws the marks that were drawn in this session whenever a value changes. Only those layers are touched, whatever the Overwrite option says. Values that are not valid yet (a field being typed into) wait until they are.")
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
		for hint in (self.w.sidebearingText, self.w.italicText, self.w.symmetricLabel, self.w.asymmetricLabel, self.w.ogonekShortLabel, self.w.ogonekFullLabel):
			hint.getNSTextField().setTextColor_(NSColor.tertiaryLabelColor())
		# the status line shortens instead of widening the window:
		self.w.status.getNSTextField().setLineBreakMode_(NSLineBreakByTruncatingTail)
		self.w.status.getNSTextField().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		# the description wraps: it takes the width it is given instead of demanding one long line
		self.w.descriptionText.getNSTextField().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)

		# the labels end at one x-position:
		labelNames = ("strokesLabel", "marksLabel", "compensateLabel", "macronLabel", "addLabel", "caseLabel", "narrowLabel", "dotsLabel", "dotSizesLabel", "styleLabel", "contrastLabel", "sidebearingLabel", "italicLabel", "scopeLabel", "curvatureLabel", "apexLabel", "hungarumlautLabel", "ringLabel", "tildeLabel", "handlesLabel", "cedillaLabel", "cedillaSecondLabel", "ogonekLabel")
		widestLabel = "sidebearingLabel"
		for labelName in labelNames:
			nsLabel = getattr(self.w, labelName).getNSTextField()
			nsLabel.setAlignment_(NSTextAlignmentRight)
			nsLabel.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			nsLabel.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)
		miniLabelNames = (
			"thinnestLabel", "thickestLabel", "distanceLabel", "widthLabel", "heightLabel", "angleLabel", "caseDistanceLabel", "caseWidthLabel", "caseHeightLabel", "caseAngleLabel",
			"narrowWidthLabel", "breveWidthLabel", "breveThicknessLabel", "macronThicknessLabel", "dotRatioLabel", "dotCurvatureLabel", "dotAccentSizeLabel", "dotDieresisSizeLabel", "dieresisWidthLabel", "diagonalLabel", "symmetricLabel", "asymmetricLabel", "ogonekShortLabel", "ogonekFullLabel", "ogonekWidthLabel",
			"miterLabel", "kneeCapLabel", "hungarumlautUprightLabel", "hungarumlautRightUprightLabel", "hungarumlautWidthLabel", "tildeClosureLabel", "handleAngleLabel", "handleSpreadLabel", "cedillaAngleLabel", "cedillaProportionLabel", "cedillaSizeLabel", "cedillaMiterLabel", "cedillaOvershootLabel", "cedillaOffsetLabel", "cedillaBellyLabel",
			"ringCurvatureLabel", "ringContrastLabel", "ringThicknessLabel", "ringSizeLabel", "cedillaCurvatureLabel", "tildeCurvatureLabel", "breveCurvatureLabel",
		)
		for labelName in miniLabelNames:
			nsLabel = getattr(self.w, labelName).getNSTextField()
			nsLabel.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			nsLabel.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)
		# popups stretch, but not the one for the dots, which sits in a row of fields
		self.w.dotShape.getNSPopUpButton().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
		self.w.style.getNSPopUpButton().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		self.w.asymmetry.getNSSlider().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		self.w.ogonekTip.getNSSlider().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)

		# checkboxes and buttons stretch vertically by default; hugging makes the window as tall as the content
		for view in self.w.getNSWindow().contentView().subviews():
			view.setContentHuggingPriority_forOrientation_(NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationVertical)

		def aligned(viewName, otherName, attribute):
			return {"view1": getattr(self.w, viewName), "attribute1": attribute, "view2": getattr(self.w, otherName), "attribute2": attribute}

		rules = [
			"H:|-inset-[descriptionText]-inset-|",
			"H:|-inset-[strokesLabel]-gap-[thinnest(fieldWidth)]-tight-[thinnestLabel]-pair-[thickest(fieldWidth)]-tight-[thickestLabel]-gap-[resetStrokes]-(>=inset)-|",
			"H:|-inset-[marksLabel]-gap-[distance(fieldWidth)]-tight-[distanceLabel]-pair-[width(fieldWidth)]-tight-[widthLabel]-pair-[height(fieldWidth)]-tight-[heightLabel]-pair-[angle(fieldWidth)]-tight-[angleLabel]-(>=inset)-|",
			"H:|-inset-[compensateLabel]-gap-[breveWidth(fieldWidth)]-tight-[breveWidthLabel]-pair-[breveThickness(fieldWidth)]-tight-[breveThicknessLabel]-(>=inset)-|",
			"H:|-inset-[macronLabel]-gap-[macronThickness(fieldWidth)]-tight-[macronThicknessLabel]-(>=inset)-|",
			"H:|-inset-[addLabel]-gap-[addCase]-gap-[addNarrow]-gap-[addLegacy]-(>=inset)-|",
			"H:|-inset-[caseLabel]-gap-[caseDistance(fieldWidth)]-tight-[caseDistanceLabel]-pair-[caseWidth(fieldWidth)]-tight-[caseWidthLabel]-pair-[caseHeight(fieldWidth)]-tight-[caseHeightLabel]-pair-[caseAngle(fieldWidth)]-tight-[caseAngleLabel]-(>=inset)-|",
			"H:|-inset-[narrowLabel]-gap-[narrowWidth(fieldWidth)]-tight-[narrowWidthLabel]-(>=inset)-|",
			"H:|-inset-[dotsLabel]-gap-[dotShape]-gap-[dotRatio(fieldWidth)]-tight-[dotRatioLabel]-pair-[dotCurvature(fieldWidth)]-tight-[dotCurvatureLabel]-(>=inset)-|",
			"H:|-inset-[dotSizesLabel]-gap-[dotAccentSize(fieldWidth)]-tight-[dotAccentSizeLabel]-pair-[dotDieresisSize(fieldWidth)]-tight-[dotDieresisSizeLabel]-pair-[dieresisWidth(fieldWidth)]-tight-[dieresisWidthLabel]-(>=inset)-|",
			"H:|-inset-[styleLabel]-gap-[style]-gap-[diagonal(fieldWidth)]-tight-[diagonalLabel]-inset-|",
			"H:|-inset-[curvatureLabel]-gap-[ringCurvature(fieldWidth)]-tight-[ringCurvatureLabel]-pair-[cedillaCurvature(fieldWidth)]-tight-[cedillaCurvatureLabel]-pair-[tildeCurvature(fieldWidth)]-tight-[tildeCurvatureLabel]-pair-[breveCurvature(fieldWidth)]-tight-[breveCurvatureLabel]-(>=inset)-|",
			"H:[curvatureText]-(>=inset)-|",
			"H:|-inset-[ringLabel]-gap-[ringContrast(fieldWidth)]-tight-[ringContrastLabel]-pair-[ringThickness(fieldWidth)]-tight-[ringThicknessLabel]-pair-[ringSize(fieldWidth)]-tight-[ringSizeLabel]-(>=inset)-|",
			"H:|-inset-[contrastLabel]-gap-[symmetricLabel]-gap-[asymmetry(>=100)]-gap-[asymmetricLabel]-inset-|",
			"H:|-inset-[apexLabel]-gap-[miter(fieldWidth)]-tight-[miterLabel]-pair-[kneeCap(fieldWidth)]-tight-[kneeCapLabel]-(>=inset)-|",
			"H:|-inset-[hungarumlautLabel]-gap-[hungarumlautUpright(fieldWidth)]-tight-[hungarumlautUprightLabel]-pair-[hungarumlautRightUpright(fieldWidth)]-tight-[hungarumlautRightUprightLabel]-pair-[hungarumlautWidth(fieldWidth)]-tight-[hungarumlautWidthLabel]-(>=inset)-|",
			"H:|-inset-[tildeLabel]-gap-[tildeClosure(fieldWidth)]-tight-[tildeClosureLabel]-(>=inset)-|",
			"H:|-inset-[handlesLabel]-gap-[handleAngle(fieldWidth)]-tight-[handleAngleLabel]-pair-[handleSpread(fieldWidth)]-tight-[handleSpreadLabel]-(>=inset)-|",
			"H:|-inset-[cedillaSecondLabel]-gap-[cedillaProportion(fieldWidth)]-tight-[cedillaProportionLabel]-pair-[cedillaSize(fieldWidth)]-tight-[cedillaSizeLabel]-pair-[cedillaMiter(fieldWidth)]-tight-[cedillaMiterLabel]-(>=inset)-|",
			"H:|-inset-[cedillaLabel]-gap-[cedillaAngle(fieldWidth)]-tight-[cedillaAngleLabel]-pair-[cedillaOvershoot(fieldWidth)]-tight-[cedillaOvershootLabel]-pair-[cedillaOffset(fieldWidth)]-tight-[cedillaOffsetLabel]-pair-[cedillaBelly(fieldWidth)]-tight-[cedillaBellyLabel]-(>=inset)-|",
			"H:|-inset-[ogonekLabel]-gap-[ogonekWidth(fieldWidth)]-tight-[ogonekWidthLabel]-pair-[ogonekShortLabel]-gap-[ogonekTip(>=100)]-gap-[ogonekFullLabel]-inset-|",
			"H:[uprightDots]-(>=inset)-|",
			"H:|-inset-[sidebearingLabel]-gap-[sidebearing(fieldWidth)]-gap-[sidebearingText]-(>=inset)-|",
			"H:|-inset-[italicLabel]-gap-[italicCompensation(fieldWidth)]-gap-[italicText]-(>=inset)-|",
			"H:|-inset-[scopeLabel]-gap-[scope]-inset-|",
			"H:[backup]-gap-[clearBackgroundsButton]-(>=inset)-|",
			"H:[liveUpdate]-(>=inset)-|",
			"H:|-inset-[status]-inset-|",
			"H:|-inset-[tabButton]-(>=inset)-[drawButton(>=70)]-inset-|",
			(
				"V:|-inset-[descriptionText(42)]"
				# general first: strokes, measurements, style, sidebearings, italics
				"-section-[thinnest]-row-[distance]-row-[style]-row-[sidebearing]-row-[italicCompensation]"
				# the variants
				"-section-[addCase]-row-[caseDistance]-row-[narrowWidth]"
				# curvature of all the round shapes
				"-section-[ringCurvature]-checkRow-[curvatureText]"
				# dots
				"-section-[dotShape]-row-[dotAccentSize]-checkRow-[uprightDots]"
				# the single marks, specific last: circumflex and caron, double acute, breve and macron, ring, tilde, cedilla, ogonek
				"-section-[asymmetry]-row-[miter]-row-[hungarumlautUpright]-row-[breveWidth]-row-[macronThickness]-row-[ringContrast]"
				"-row-[tildeClosure]-row-[handleAngle]-row-[cedillaAngle]-row-[cedillaProportion]-row-[ogonekWidth]"
				"-section-[scope]-section-[overwrite]-checkRow-[backup]-checkRow-[liveUpdate]-section-[status]-inset-[drawButton]-inset-|"
			),
			"V:[tabButton]-inset-|",
			# the options sit under the Scope popup:
			aligned("overwrite", "scope", "leading"),
			aligned("backup", "scope", "leading"),
			aligned("liveUpdate", "scope", "leading"),
			aligned("clearBackgroundsButton", "backup", "centerY"),
			aligned("curvatureText", "ringCurvature", "leading"),
			aligned("uprightDots", "dotAccentSize", "leading"),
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
			("breveWidth", ("compensateLabel", "breveWidthLabel", "breveThickness", "breveThicknessLabel")),
			("macronThickness", ("macronLabel", "macronThicknessLabel")),
			("distance", ("marksLabel", "distanceLabel", "width", "widthLabel", "height", "heightLabel", "angle", "angleLabel")),
			("addCase", ("addLabel", "addNarrow", "addLegacy")),
			("caseDistance", ("caseLabel", "caseDistanceLabel", "caseWidth", "caseWidthLabel", "caseHeight", "caseHeightLabel", "caseAngle", "caseAngleLabel")),
			("narrowWidth", ("narrowLabel", "narrowWidthLabel")),
			("dotShape", ("dotsLabel", "dotRatio", "dotRatioLabel", "dotCurvature", "dotCurvatureLabel")),
			("dotAccentSize", ("dotSizesLabel", "dotAccentSizeLabel", "dotDieresisSize", "dotDieresisSizeLabel", "dieresisWidth", "dieresisWidthLabel")),
			("style", ("styleLabel", "diagonal", "diagonalLabel")),
			("ringContrast", ("ringLabel", "ringContrastLabel", "ringThickness", "ringThicknessLabel", "ringSize", "ringSizeLabel")),
			("ringCurvature", ("curvatureLabel", "ringCurvatureLabel", "cedillaCurvature", "cedillaCurvatureLabel", "tildeCurvature", "tildeCurvatureLabel", "breveCurvature", "breveCurvatureLabel")),
			("asymmetry", ("contrastLabel", "symmetricLabel", "asymmetricLabel")),
			("miter", ("apexLabel", "miterLabel", "kneeCap", "kneeCapLabel")),
			("hungarumlautUpright", ("hungarumlautLabel", "hungarumlautUprightLabel", "hungarumlautRightUpright", "hungarumlautRightUprightLabel", "hungarumlautWidth", "hungarumlautWidthLabel")),
			("tildeClosure", ("tildeLabel", "tildeClosureLabel")),
			("handleAngle", ("handlesLabel", "handleAngleLabel", "handleSpread", "handleSpreadLabel")),
			("ogonekWidth", ("ogonekLabel", "ogonekWidthLabel", "ogonekShortLabel", "ogonekTip", "ogonekFullLabel")),
			("cedillaProportion", ("cedillaSecondLabel", "cedillaProportionLabel", "cedillaSize", "cedillaSizeLabel", "cedillaMiter", "cedillaMiterLabel")),
			("cedillaAngle", ("cedillaLabel", "cedillaAngleLabel", "cedillaOvershoot", "cedillaOvershootLabel", "cedillaOffset", "cedillaOffsetLabel", "cedillaBelly", "cedillaBellyLabel")),
			("sidebearing", ("sidebearingLabel", "sidebearingText")),
			("italicCompensation", ("italicLabel", "italicText")),
			("scope", ("scopeLabel", )),
		)
		for fieldName, otherNames in rowFields:
			for otherName in otherNames:
				rules.append(aligned(otherName, fieldName, "centerY"))
		self.w.addAutoPosSizeRules(rules, metrics={"inset": 15, "gap": 8, "row": 8, "section": 12, "checkRow": 5, "tight": 5, "pair": 10, "fieldWidth": 35})


		# resizable horizontally; the narrowest width at which every row fits is the minimum:
		makeWindowResizable(self.w, fitWidth=True)

		self.LoadPreferences()
		self.w.open()
		self.w.makeKey()

	# ------------------------------------------------------------------ UI

	def strokeValues(self):
		"""Returns (thinnest, thickest) as integers. A field that is empty or holds no number counts as its default."""
		values = []
		for field, default in ((self.w.thinnest, fallbackThinnest), (self.w.thickest, fallbackThickest)):
			try:
				values.append(int(round(float(field.get()))))
			except (TypeError, ValueError):
				values.append(default)
		return tuple(values)

	def updateUI(self, sender=None):
		addCase = self.w.addCase.get()
		for name in ("caseDistance", "caseWidth", "caseHeight", "caseAngle"):
			getattr(self.w, name).enable(addCase)
		self.w.narrowWidth.enable(self.w.addNarrow.get())
		self.w.dotCurvature.enable(self.w.dotShape.get() == 0)
		self.w.backup.enable(self.w.overwrite.get())
		values = self.strokeValues()
		if values:
			thinnest, thickest = values
			try:
				inner = [innerCurvature(float(getattr(self.w, name + "Curvature").get()), thinnest, thickest) for name in ("ring", "cedilla", "tilde", "breve")]
				self.w.curvatureText.set("inner curvature: ring %i, cedilla %i, tilde %i, breve %i" % tuple(inner))
			except (TypeError, ValueError):
				pass

	def LoadPreferences(self):
		super().LoadPreferences()
		self.enforceStrokeDefaults()

	def enforceStrokeDefaults(self):
		"""Thinnest and thickest are never empty: a field without a number (nothing stored, or something unusable) gets its default."""
		for name, default in (("thinnest", fallbackThinnest), ("thickest", fallbackThickest)):
			field = getattr(self.w, name)
			try:
				float(field.get())
			except (TypeError, ValueError):
				field.set(str(default))
				self.setPref(name, default)

	def SavePreferences(self, sender=None):
		super().SavePreferences(sender)
		for name, value in zip(("thinnest", "thickest"), self.strokeValues()):
			self.setPref(name, value)  # what is drawn is what is stored: an emptied field counts as its default
		self.setStatus("🤖 Ready. 💬 See tooltips for help.")
		if self.drawn and self.prefBool("liveUpdate"):
			self.liveRedraw()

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
		self.SavePreferences()

	def drawButtonCallback(self, sender):
		mekkaObject.SavePreferences(self, sender)  # not self.SavePreferences(): the Draw button draws everything itself
		self.draw()

	def liveRedraw(self):
		"""Redraws the mark layers that this session drew, after a value changed. Waits quietly while the values are not valid."""
		settings = self.settings()
		if settings is None:
			self.setStatus(f"⚠️ Not updated: {self.problem}")
			return
		settings["overwrite"], settings["backup"] = True, False  # the layers hold our own outlines, and were backed up by the Draw
		self.liveMode = True
		total = 0
		try:
			for font, masterIDs in self.targets(settings["scope"]):
				count, _, problems = self.drawFont(font, masterIDs, settings, False)
				total += count
				if problems:
					self.setStatus(f"⚠️ {problems[0]}")
					return
			self.setStatus(f"✅ Updated {total} layers.")
		except Exception:
			import traceback
			Glyphs.showMacroWindow()
			print(traceback.format_exc())
			self.setStatus("❌ Stopped by an error, see the Macro Window.")
		finally:
			self.liveMode = False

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
			self.setStatus(f"⚠️ {self.problem}")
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
				"breveWidth": self.prefFloat("breveWidth"),
				"breveThickness": self.prefFloat("breveThickness"),
				"macronThickness": self.prefFloat("macronThickness"),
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
				"dieresisWidth": self.prefInt("dieresisWidth"),
				"diagonal": self.prefFloat("diagonal") / 100.0,
				"asymmetry": self.prefFloat("asymmetry") / 100.0,
				"sidebearing": self.prefInt("sidebearing"),
				"italicCompensation": self.prefFloat("italicCompensation"),
				"miter": self.prefFloat("miter"),
				"kneeCap": self.prefFloat("kneeCap"),
				"hungarumlautUpright": self.prefFloat("hungarumlautUpright"),
				"hungarumlautRightUpright": self.prefFloat("hungarumlautRightUpright"),
				"hungarumlautWidth": self.prefFloat("hungarumlautWidth"),
				"cedillaAngle": self.prefFloat("cedillaAngle"),
				"cedillaOvershoot": self.prefFloat("cedillaOvershoot"),
				"cedillaOffset": self.prefFloat("cedillaOffset"),
				"cedillaBelly": self.prefFloat("cedillaBelly"),
				"cedillaProportion": self.prefFloat("cedillaProportion"),
				"cedillaSize": self.prefFloat("cedillaSize"),
				"cedillaMiter": self.prefFloat("cedillaMiter"),
				"ogonekWidth": self.prefFloat("ogonekWidth"),
				"ogonekTip": min(max(self.prefFloat("ogonekTip") / 100.0, 0.05), 1.0),
				"ringCurvature": self.prefFloat("ringCurvature"),
				"ringContrast": self.prefFloat("ringContrast"),
				"ringThickness": self.prefFloat("ringThickness"),
				"ringSize": self.prefFloat("ringSize"),
				"cedillaCurvature": self.prefFloat("cedillaCurvature"),
				"tildeCurvature": self.prefFloat("tildeCurvature"),
				"tildeClosure": self.prefFloat("tildeClosure"),
				"handleAngle": self.prefFloat("handleAngle"),
				"handleSpread": self.prefFloat("handleSpread"),
				"breveCurvature": self.prefFloat("breveCurvature"),
				"chevronWidth": None,
			}
		except (TypeError, ValueError):
			self.problem = "a field does not hold a number."
			return None
		# Only what would break the drawing is refused; negative angles, distances and corrections are fine, and the message says which field.
		problems = []
		if settings["thinnest"] < 0:
			problems.append("the thinnest stroke must not be negative")
		if settings["thickest"] < settings["thinnest"] + 1:
			problems.append("the thickest stroke needs to be at least 1 unit more than the thinnest")
		for name in ("width", "height", "caseWidth", "caseHeight", "narrowWidth", "dotAccentSize", "dotDieresisSize", "breveWidth", "ogonekWidth", "ringSize", "cedillaSize"):
			if settings[name] < 1:
				problems.append(f"{name} needs to be at least 1")
		for name in ("dotRatio", "dotCurvature", "ringCurvature", "cedillaCurvature", "tildeCurvature", "breveCurvature"):
			if settings[name] <= 0:
				problems.append(f"{name} needs to be more than 0")
		if problems:
			self.problem = problems[0][0].upper() + problems[0][1:] + (f" (and {len(problems) - 1} more)." if len(problems) > 1 else ".")
			return None
		self.problem = ""
		settings["dotShape"] = self.prefInt("dotShape")
		settings["style"] = self.prefInt("style")
		for name in ("addCase", "addNarrow", "addLegacy", "overwrite", "uprightDots"):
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
		# the ogonek reaches down to the descender of the master (the cedilla by a percentage of it), plus the overshoot of the descender if it has one:
		descender = metricPosition(font, master, GSMetricsTypeDescender, withOvershoot=True)
		descenderDepth = -descender if descender is not None and descender < 0 else None  # without a descender, the height field decides
		return {"xHeight": xHeight, "capHeight": capHeight, "italicAngle": italicAngle, "descenderDepth": descenderDepth}, None

	def markSettings(self, settings, variant):
		"""The values of the geometry functions for the base marks, the .case marks or the .narrow marks."""
		values = dict(settings)
		if variant == ".case":
			values.update({"width": settings["caseWidth"], "height": settings["caseHeight"], "angle": settings["caseAngle"]})
		elif variant == ".narrow":
			values["width"] = settings["narrowWidth"]
			values["chevronWidth"] = settings["narrowWidth"]  # circumflex and caron: the angle follows from the width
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
		"""False if the layer has outlines and may not be overwritten. In a live update only the layers drawn before are drawn."""
		if self.liveMode:
			return (glyph.name, layer.layerId) in self.drawnKeys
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
					contours, width, anchors = placedMark(legacyName, dict(markSettings, descenderDepth=plan["descenderDepth"]), referenceY, distance, plan["italicAngle"], settings["sidebearing"], position)
					layer.shapes = None
					for contour in contours:
						layer.shapes.append(pathFromContour(contour))
					staleNames = ANCHOR_NAMES.get(legacyName, DEFAULT_ANCHOR_NAMES)
					if position == "bottom":
						staleNames += DEFAULT_ANCHOR_NAMES  # marks below carry no _top and top, also not from an earlier state of the glyph
					for anchorName in staleNames:
						if layer.anchors[anchorName]:
							del layer.anchors[anchorName]
					for anchorName, x, y in anchors:
						layer.anchors.append(newAnchorWithName(anchorName, NSPoint(x, y)))
					layer.width = width
					layer.updateMetrics()
					layer.syncMetrics()
					self.drawnKeys.add((glyphName, layer.layerId))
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
			font.currentTab.reflow()
		return count, skipped, []

	def draw(self):
		"""Draws the marks in the scope, with a report in the Macro Window."""
		settings = self.settings()
		if settings is None:
			self.setStatus(f"⚠️ {self.problem}")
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
			self.drawn = True  # from now on, changed values update the drawings
			self.setStatus(f"✅ Drew {total} layers" + (f", skipped {skipped} with outlines." if skipped else "."))
			Glyphs.showNotification("Mark Maker", "Drew %i layers. Details in Macro Window." % total)


font = Glyphs.font
if font:
	MarkMaker()
else:
	Message(title="No Font Open", message="Mark Maker needs a font. Please open one and run the script again.", OKButton=None)
