

import math
from math import degrees, atan2
from Foundation import NSClassFromString, NSPoint
from AppKit import NSAffineTransform


def transform(shiftX=0.0, shiftY=0.0, rotate=0.0, skew=0.0, scale=1.0):
	"""
	Returns an NSAffineTransform object for transforming layers.
	Apply an NSAffineTransform t object like this:
		Layer.transform_checkForSelection_doComponents_(t,False,True)
	Access its transformation matrix like this:
		tMatrix = t.transformStruct()  # returns the 6-float tuple
	Apply the matrix tuple like this:
		Layer.applyTransform(tMatrix)
		Component.applyTransform(tMatrix)
		Path.applyTransform(tMatrix)
	Chain multiple NSAffineTransform objects t1, t2 like this:
		t1.appendTransform_(t2)
	"""
	myTransform = NSAffineTransform.transform()
	if rotate:
		myTransform.rotateByDegrees_(rotate)
	if scale != 1.0:
		myTransform.scaleBy_(scale)
	if not (shiftX == 0.0 and shiftY == 0.0):
		myTransform.translateXBy_yBy_(shiftX, shiftY)
	if skew:
		myTransform.shearXBy_(math.tan(math.radians(skew)))
	return myTransform


def italicize(thisPoint, italicAngle=0.0, pivotalY=0.0):
	"""
	Returns the italicized position of an NSPoint 'thisPoint'
	for a given angle 'italicAngle' and the pivotal height 'pivotalY',
	around which the italic slanting is executed, usually half x-height.
	Usage: myPoint = italicize(myPoint,10,xHeight*0.5)
	"""
	x = thisPoint.x
	yOffset = thisPoint.y - pivotalY  # calculate vertical offset
	italicAngle = math.radians(italicAngle)  # convert to radians
	tangens = math.tan(italicAngle)  # math.tan needs radians
	horizontalDeviance = tangens * yOffset  # vertical distance from pivotal point
	x += horizontalDeviance  # x of point that is yOffset from pivotal point
	return NSPoint(x, thisPoint.y)


def intersectionLineLinePoints(pointA, pointB, pointC, pointD, includeMidBcp=False):
	"""
	Returns an NSPoint of the intersection AB with CD.
	Or None if there is no intersection
	"""
	try:
		x1, y1 = pointA.x, pointA.y
		x2, y2 = pointB.x, pointB.y
		x3, y3 = pointC.x, pointC.y
		x4, y4 = pointD.x, pointD.y

		try:
			slope12 = (float(y2) - float(y1)) / (float(x2) - float(x1))
		except:
			# division by zero if vertical
			slope12 = None

		try:
			slope34 = (float(y4) - float(y3)) / (float(x4) - float(x3))
		except:
			# division by zero if vertical
			slope34 = None

		if slope12 == slope34:
			# parallel, no intersection
			return None
		elif slope12 is None:
			# first line is vertical
			x = x1
			y = slope34 * (x - x3) + y3
		elif slope34 is None:
			# second line is vertical
			x = x3
			y = slope12 * (x - x1) + y1
		else:
			# both lines have an angle
			x = (slope12 * x1 - y1 - slope34 * x3 + y3) / (slope12 - slope34)
			y = slope12 * (x - x1) + y1

		intersectionPoint = NSPoint(x, y)
		if bothPointsAreOnSameSideOfOrigin(intersectionPoint, pointB, pointA) and bothPointsAreOnSameSideOfOrigin(intersectionPoint, pointC, pointD):
			if not includeMidBcp:
				if pointIsBetweenOtherPoints(intersectionPoint, pointB, pointA) or pointIsBetweenOtherPoints(intersectionPoint, pointC, pointD):
					return None
			return intersectionPoint
		else:
			return None

	except Exception as e:
		print(e)
		import traceback
		print(traceback.format_exc())
		return None


def bezierWithPoints(A, B, C, D, t):
	x, y = bezier(A.x, A.y, B.x, B.y, C.x, C.y, D.x, D.y, t)
	return NSPoint(x, y)


def bezier(x1, y1, x2, y2, x3, y3, x4, y4, t):
	"""
	Returns coordinates for t (=0.0...1.0) on curve segment.
	x1,y1 and x4,y4: coordinates of on-curve nodes
	x2,y2 and x3,y3: coordinates of BCPs
	"""
	x = x1 * (1 - t)**3 + x2 * 3 * t * (1 - t)**2 + x3 * 3 * t**2 * (1 - t) + x4 * t**3
	y = y1 * (1 - t)**3 + y2 * 3 * t * (1 - t)**2 + y3 * 3 * t**2 * (1 - t) + y4 * t**3

	return x, y


def fitInflection(points, offsetT=0.2, keepDirection=True):
	"""
	Fits a single curve segment (on off off on) to a double curve segment (on off off on off off on), whatever the deviation.

	points: 7 points (NSPoint or (x, y) tuples) of the double segment.
	offsetT: the single segment is fitted to the points of the double segment at t = 0.5 - offsetT, 0.5, 0.5 + offsetT.
		The double segment counts as one curve, whose t runs from 0.0 to 1.0, with the middle oncurve at 0.5, i.e., each
		half takes 2*t % 1. The new segment passes near these points, but it is not parametrized like the double
		segment, so it reaches them at whatever t fits best.
	keepDirection: if True, the new handles stay on the lines of the first (points[0], points[1]) and last
		(points[6], points[5]) on-off pairs of the input, and only their lengths are fitted. Returns None if
		the fit would need a handle pointing in the opposite direction.

	Returns (newPoints, deviation): a list of 4 points (same type as the input; first and last oncurve unchanged) and the
	distance in units from each of the three points to the nearest point on the new segment, at worst, i.e., the tolerance needed.
	Returns None if there is no such segment at all.
	"""
	if len(points) != 7:
		return None
	usesNSPoint = hasattr(points[0], "x")
	coordinates = [(point.x, point.y) if usesNSPoint else (point[0], point[1]) for point in points]

	def pointOnDoubleSegment(t):
		if t <= 0.5:
			start = 0
			localT = t * 2
		else:
			start = 3
			localT = t * 2 - 1
		return bezier(*[value for coordinate in coordinates[start:start + 4] for value in coordinate], localT)

	ts = (0.5 - offsetT, 0.5, 0.5 + offsetT)
	targets = [pointOnDoubleSegment(t) for t in ts]
	start, end = coordinates[0], coordinates[6]
	direction1 = (coordinates[1][0] - start[0], coordinates[1][1] - start[1])
	direction2 = (coordinates[5][0] - end[0], coordinates[5][1] - end[1])

	def solveHandles(params):
		"""Least squares: the new curve passes through the targets at the parameters params."""
		weights = [(3 * t * (1 - t)**2, 3 * t**2 * (1 - t)) for t in params]
		if keepDirection:
			# handle1 = start + a * direction1, handle2 = end + b * direction2: two unknowns for all six equations
			columns = ([], [])  # per unknown: its influence on every axis of every fitted point
			residuals = []
			for t, (w1, w2), target in zip(params, weights, targets):
				for axis in (0, 1):
					columns[0].append(w1 * direction1[axis])
					columns[1].append(w2 * direction2[axis])
					base = start[axis] * ((1 - t)**3 + w1) + end[axis] * (w2 + t**3)
					residuals.append(target[axis] - base)
			a11 = sum(v * v for v in columns[0])
			a12 = sum(v * w for v, w in zip(*columns))
			a22 = sum(w * w for w in columns[1])
			r1 = sum(v * r for v, r in zip(columns[0], residuals))
			r2 = sum(w * r for w, r in zip(columns[1], residuals))
			if a11 < 1e-12 and a22 < 1e-12:  # both handles have no length, so no direction
				factor1, factor2 = 0.0, 0.0
			elif a11 < 1e-12:
				factor1, factor2 = 0.0, r2 / a22
			elif a22 < 1e-12:
				factor1, factor2 = r1 / a11, 0.0
			else:
				determinant = a11 * a22 - a12 * a12
				if abs(determinant) < 1e-12:
					return None
				factor1 = (r1 * a22 - r2 * a12) / determinant
				factor2 = (a11 * r2 - a12 * r1) / determinant
			if factor1 < 0 or factor2 < 0:
				return None
			return (
				(start[0] + factor1 * direction1[0], start[1] + factor1 * direction1[1]),
				(end[0] + factor2 * direction2[0], end[1] + factor2 * direction2[1]),
			)
		# B(t) = start*a + c1*b + c2*c + end*d, with unknown c1, c2: three equations, two unknowns per axis.
		a11 = sum(b * b for b, c in weights)
		a12 = sum(b * c for b, c in weights)
		a22 = sum(c * c for b, c in weights)
		determinant = a11 * a22 - a12 * a12
		if abs(determinant) < 1e-12:
			return None
		solved = []
		for axis in (0, 1):
			rightSides = [target[axis] - start[axis] * (1 - t)**3 - end[axis] * t**3 for t, target in zip(params, targets)]
			r1 = sum(w[0] * r for w, r in zip(weights, rightSides))
			r2 = sum(w[1] * r for w, r in zip(weights, rightSides))
			solved.append(((r1 * a22 - r2 * a12) / determinant, (a11 * r2 - a12 * r1) / determinant))
		return (solved[0][0], solved[1][0]), (solved[0][1], solved[1][1])

	def nearestOnCurve(controls, target):
		"""Returns (t, distance) of the point on the new curve that is nearest to target."""
		def distanceAt(t):
			x, y = bezier(start[0], start[1], controls[0][0], controls[0][1], controls[1][0], controls[1][1], end[0], end[1], t)
			return math.hypot(x - target[0], y - target[1])

		steps = 64
		bestStep = min(range(steps + 1), key=lambda step: distanceAt(step / steps))
		low, high = max(0.0, (bestStep - 1) / steps), min(1.0, (bestStep + 1) / steps)
		for _ in range(40):  # ternary search
			third = (high - low) / 3
			if distanceAt(low + third) < distanceAt(high - third):
				high -= third
			else:
				low += third
		t = (low + high) / 2
		return t, distanceAt(t)

	# The new curve is not parametrized like the double segment, so the targets are matched by position, not by t:
	# fit at the given t, then move every target to its nearest parameter on the new curve and fit again.
	params = list(ts)
	best = None
	for _ in range(60):
		controls = solveHandles(params)
		if controls is None:
			break
		nearest = [nearestOnCurve(controls, target) for target in targets]
		deviation = max(distance for t, distance in nearest)
		if best is None or deviation < best[1]:
			best = (controls, deviation)
		newParams = [min(1.0, max(0.0, t)) for t, distance in nearest]
		if max(abs(new - old) for new, old in zip(newParams, params)) < 1e-7:
			break
		params = newParams
	if best is None:
		return None
	(control1, control2), deviation = best

	result = [start, control1, control2, end]
	if usesNSPoint:
		return [NSPoint(x, y) for x, y in result], deviation
	return result, deviation


def removeInflection(points, offsetT=0.2, tolerance=1.4, keepDirection=True):
	"""
	Tries to replace a double curve segment (on off off on off off on) with a single one (on off off on),
	see fitInflection() for the arguments. tolerance is the maximum distance in units between each of the three
	fitted points and the double segment.

	Returns a list of 4 points, or None if there is no such segment within the tolerance.
	"""
	fit = fitInflection(points, offsetT, keepDirection)
	if fit is None or fit[1] > tolerance:
		return None
	return fit[0]


def bothPointsAreOnSameSideOfOrigin(pointA, pointB, pointOrigin):
	returnValue = True
	xDiff = (pointA.x - pointOrigin.x) * (pointB.x - pointOrigin.x)
	yDiff = (pointA.y - pointOrigin.y) * (pointB.y - pointOrigin.y)
	if xDiff <= 0.0 and yDiff <= 0.0:
		returnValue = False
	return returnValue


def pointIsBetweenOtherPoints(thisPoint, otherPointA, otherPointB):
	returnValue = False

	xDiffAB = otherPointB.x - otherPointA.x
	yDiffAB = otherPointB.y - otherPointA.y
	xDiffAP = thisPoint.x - otherPointA.x
	yDiffAP = thisPoint.y - otherPointA.y
	xDiffFactor = divideAndTolerateZero(xDiffAP, xDiffAB)
	yDiffFactor = divideAndTolerateZero(yDiffAP, yDiffAB)

	if xDiffFactor is not None:
		if 0.0 <= xDiffFactor <= 1.0:
			returnValue = True

	if yDiffFactor is not None:
		if 0.0 <= yDiffFactor <= 1.0:
			returnValue = True

	return returnValue


def divideAndTolerateZero(dividend, divisor):
	if float(divisor) == 0.0:
		return None
	else:
		return dividend / divisor


def angle(firstPoint, secondPoint):
	"""
	Returns the angle (in degrees) of the straight line between firstPoint and secondPoint,
	0 degrees being the second point to the right of first point.
	firstPoint, secondPoint: must be NSPoint or GSNode
	"""
	xDiff = secondPoint.x - firstPoint.x
	yDiff = secondPoint.y - firstPoint.y
	return degrees(atan2(yDiff, xDiff))


def centerOfRect(rect):
	"""
	Returns the center of NSRect rect as an NSPoint.
	"""
	center = NSPoint(rect.origin.x + rect.size.width / 2, rect.origin.y + rect.size.height / 2)
	return center


def normalizedCoordinate(x, y, layer, angle=0):
	"""
	Returns (nx, ny) in 0.0–1.0, 0.0–1.0 relative to the layer's bounding box,
	where (0, 0) is the bottom-left corner and (1, 1) is the top-right corner.
	angle: italic slant in degrees (positive = forward/rightward lean).
	At angle=0 the reference frame is an upright rectangle; at angle≠0 it is a
	parallelogram whose left and right edges lean by that angle, so a point on
	a slanted stem keeps the same nx across all heights.
	"""
	bbox = layer.bounds
	w = bbox.size.width
	h = bbox.size.height
	if w == 0 or h == 0:
		return (0.0, 0.0)
	dy = y - bbox.origin.y
	ny = dy / h
	slantOffset = dy * math.tan(math.radians(angle))
	nx = (x - bbox.origin.x - slantOffset) / w
	return (nx, ny)


def normalizedMove(glyph, pathIndex, nodeIndex, layerID1, layerID2):
	"""
	Returns (dnx, dny) — the move of a node from layerID1 to layerID2 in
	normalized bbox space (0.0–1.0 per axis), corrected for each layer's
	italic angle.  Positive values mean the node moved right / up.
	Returns None if either layer is missing, empty, or the path/node index
	is out of range.
	"""
	layer1 = glyph.layers[layerID1]
	layer2 = glyph.layers[layerID2]
	if layer1 is None or layer2 is None:
		return None
	try:
		node1 = layer1.paths[pathIndex].nodes[nodeIndex]
		node2 = layer2.paths[pathIndex].nodes[nodeIndex]
	except (IndexError, AttributeError):
		return None
	for layer in (layer1, layer2):
		b = layer.bounds
		if b.size.width == 0 or b.size.height == 0:
			return None
	nx1, ny1 = normalizedCoordinate(node1.x, node1.y, layer1, angle=layer1.italicAngle)
	nx2, ny2 = normalizedCoordinate(node2.x, node2.y, layer2, angle=layer2.italicAngle)
	return (nx2 - nx1, ny2 - ny1)


def offsetLayer(thisLayer, offset, makeStroke=False, position=0.5, autoStroke=False):
	offsetFilter = NSClassFromString("GlyphsFilterOffsetCurve")
	try:
		# GLYPHS 3:
		offsetFilter.offsetLayer_offsetX_offsetY_makeStroke_autoStroke_position_metrics_error_shadow_capStyleStart_capStyleEnd_keepCompatibleOutlines_(
			thisLayer,
			offset,
			offset,  # horizontal and vertical offset
			makeStroke,  # if True, creates a stroke
			autoStroke,  # if True, distorts resulting shape to vertical metrics
			position,  # stroke distribution to the left and right, 0.5 = middle
			None,
			None,
			None,
			0,
			0,
			True
		)
	except:
		# GLYPHS 2:
		offsetFilter.offsetLayer_offsetX_offsetY_makeStroke_autoStroke_position_metrics_error_shadow_capStyle_keepCompatibleOutlines_(
			thisLayer,
			offset,
			offset,  # horizontal and vertical offset
			makeStroke,  # if True, creates a stroke
			autoStroke,  # if True, distorts resulting shape to vertical metrics
			position,  # stroke distribution to the left and right, 0.5 = middle
			thisLayer.glyphMetrics(),  # metrics (G3)
			None,
			None,  # error, shadow
			0,  # NSButtLineCapStyle,  # cap style
			True,  # keep compatible
		)
