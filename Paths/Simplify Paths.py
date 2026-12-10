# MenuTitle: Simplify Paths
__doc__ = """
Reduces the number of nodes in paths, within a tolerance. Two independent methods:
Removes inflections between orthogonals (double curve segments between two extremes become one segment), and removes diagonal nodes between extremes, replacing them with as few curve segments as the tolerance allows.
Corners and extremes are never removed, and handles at extremes keep their direction. Beware: masters may end up with different node counts, so check compatibility afterwards.
"""

import math
import vanilla
from mekkablue import mekkaObject, makeWindowResizable, scopeChoices, scopeFlags, fontsInScope, glyphsInScope, fontFileName
from mekkablue.geometry import bezier, fitInflection
from GlyphsApp import Glyphs, GSNode, GSLINE, GSCURVE, GSOFFCURVE, Message
from AppKit import (
	NSColor,
	NSLayoutConstraintOrientationHorizontal,
	NSLayoutConstraintOrientationVertical,
	NSLayoutPriorityDefaultHigh,
	NSLayoutPriorityDefaultLow,
	NSLayoutPriorityRequired,
	NSLayoutPriorityWindowSizeStayPut,
	NSTextAlignmentLeft,
	NSTextAlignmentRight,
)
from Foundation import NSPoint

AXIS_TOLERANCE = 0.01  # units: a handle direction this close to horizontal or vertical counts as axis-aligned
CURVE_SAMPLES = 8  # samples per original curve segment for measuring the deviation
FIT_SAMPLES = 24  # samples of the fitted curve for measuring the deviation
MAX_SPAN = 12  # a fitted segment replaces at most this many original segments


def pointDistance(pointA, pointB):
	return math.hypot(pointA[0] - pointB[0], pointA[1] - pointB[1])


def distanceToSegment(point, start, end):
	dx, dy = end[0] - start[0], end[1] - start[1]
	lengthSquared = dx * dx + dy * dy
	if lengthSquared == 0:
		return pointDistance(point, start)
	t = ((point[0] - start[0]) * dx + (point[1] - start[1]) * dy) / lengthSquared
	t = max(0.0, min(1.0, t))
	return pointDistance(point, (start[0] + t * dx, start[1] + t * dy))


def distanceToPolyline(point, polyline):
	return min(distanceToSegment(point, polyline[index], polyline[index + 1]) for index in range(len(polyline) - 1))


def unitVector(vector):
	if vector is None:
		return None
	length = math.hypot(*vector)
	if length == 0:
		return None
	return (vector[0] / length, vector[1] / length)


def isAxisAligned(vector):
	return vector is not None and (abs(vector[0]) < AXIS_TOLERANCE or abs(vector[1]) < AXIS_TOLERANCE)


def roundedHandle(control, anchor, direction):
	"""Rounds a handle to whole units, but keeps a horizontal or vertical handle exactly on its oncurve node."""
	x, y = control
	if direction is not None and abs(direction[0]) < AXIS_TOLERANCE:
		x = anchor[0]
	else:
		x = round(x)
	if direction is not None and abs(direction[1]) < AXIS_TOLERANCE:
		y = anchor[1]
	else:
		y = round(y)
	return (x, y)


def bendSide(start, control1, control2, end):
	"""Returns +1 or -1 for the side to which a curve segment bends, or 0 if it is straight."""
	chord = (end[0] - start[0], end[1] - start[1])
	total = 0.0
	for control in (control1, control2):
		total += chord[0] * (control[1] - start[1]) - chord[1] * (control[0] - start[0])
	if abs(total) < 1e-6:
		return 0
	return 1 if total > 0 else -1


class PathModel:
	"""
	A path reduced to its oncurve nodes (points) and the segment to the next oncurve node:
	None for a line, (handle1, handle2) for a curve. Closed paths are cyclic.
	"""

	def __init__(self, path, cornerAngle=8.0):
		self.cornerAngle = cornerAngle  # degrees: a bigger kink between incoming and outgoing direction makes a node a corner
		self.path = path
		self.closed = bool(path.closed)
		self.nodes = []
		self.points = []
		self.segments = []
		self.beyondTolerance = []  # tolerances needed by inflections that were beyond the threshold
		self.origin = []  # original rank of every oncurve node, to keep the start node
		self.valid = self.parse()

	def parse(self):
		nodes = list(self.path.nodes)
		if len(nodes) < 3:
			return False
		if self.closed:
			start = next((index for index, node in enumerate(nodes) if node.type != GSOFFCURVE), None)
			if start is None:
				return False
			nodes = nodes[start:] + nodes[:start]
		elif nodes[0].type == GSOFFCURVE or nodes[-1].type == GSOFFCURVE:
			return False
		onIndexes = [index for index, node in enumerate(nodes) if node.type != GSOFFCURVE]
		if len(onIndexes) < (3 if self.closed else 2):
			return False
		boundaries = onIndexes + [len(nodes)] if self.closed else onIndexes
		for begin, end in zip(boundaries, boundaries[1:]):
			handles = nodes[begin + 1:end]
			endNode = nodes[end] if end < len(nodes) else nodes[0]
			if len(handles) == 0 and endNode.type == GSLINE:
				self.segments.append(None)
			elif len(handles) == 2 and endNode.type == GSCURVE:
				self.segments.append(tuple((handle.position.x, handle.position.y) for handle in handles))
			else:  # quadratic, spiral, or anything else that this script does not simplify
				return False
		self.nodes = [nodes[index] for index in onIndexes]
		self.points = [(node.position.x, node.position.y) for node in self.nodes]
		self.origin = list(range(len(self.nodes)))
		return True

	def tangentOut(self, index):
		count = len(self.points)
		if not self.closed and index >= count - 1:
			return None
		index %= count
		segment = self.segments[index]
		origin = self.points[index]
		candidates = list(segment) if segment else []
		candidates.append(self.points[(index + 1) % count])
		for candidate in candidates:
			vector = (candidate[0] - origin[0], candidate[1] - origin[1])
			if abs(vector[0]) > 1e-9 or abs(vector[1]) > 1e-9:
				return vector
		return None

	def tangentIn(self, index):
		count = len(self.points)
		if not self.closed and index <= 0:
			return None
		index %= count
		segment = self.segments[(index - 1) % count]
		origin = self.points[index]
		candidates = [segment[1], segment[0]] if segment else []
		candidates.append(self.points[(index - 1) % count])
		for candidate in candidates:
			vector = (origin[0] - candidate[0], origin[1] - candidate[1])
			if abs(vector[0]) > 1e-9 or abs(vector[1]) > 1e-9:
				return vector
		return None

	def isCorner(self, index):
		directionIn, directionOut = self.tangentIn(index), self.tangentOut(index)
		if directionIn is None or directionOut is None:
			return False
		cross = directionIn[0] * directionOut[1] - directionIn[1] * directionOut[0]
		dot = directionIn[0] * directionOut[0] + directionIn[1] * directionOut[1]
		return abs(math.degrees(math.atan2(cross, dot))) > self.cornerAngle

	def isOrthogonal(self, index):
		"""True for nodes with a horizontal or vertical tangent, e.g. extremes."""
		return isAxisAligned(self.tangentIn(index)) or isAxisAligned(self.tangentOut(index))

	def isOpenEnd(self, index):
		return not self.closed and index in (0, len(self.points) - 1)

	def isDelimiter(self, index):
		"""Nodes that stay: ends of open paths, corners and orthogonals (extremes)."""
		return self.isOpenEnd(index) or self.isCorner(index) or self.isOrthogonal(index)

	def rotate(self, shift):
		for name in ("nodes", "points", "segments", "origin"):
			values = getattr(self, name)
			setattr(self, name, values[shift:] + values[:shift])

	def processRuns(self, isDelimiter, processRun):
		"""
		Calls processRun(a, b) for every run between two consecutive delimiter nodes a and b (b == len(points) for
		the run that wraps around in a closed path). processRun returns a list of pieces (from, to, segment) that
		replaces the segments of the run, or None to keep them. Returns the number of removed nodes.
		"""
		count = len(self.points)
		if self.closed:
			firstDelimiter = next((index for index in range(count) if isDelimiter(index)), None)
			if firstDelimiter is None:
				return 0
			self.rotate(firstDelimiter)
		delimiters = [index for index in range(count) if isDelimiter(index)]
		boundaries = set(delimiters)
		if not self.closed:
			boundaries.update((0, count - 1))
		boundaries = sorted(boundaries)
		if self.closed:
			boundaries.append(count)
		pieces = []
		for begin, end in zip(boundaries, boundaries[1:]):
			replacement = None
			if end - begin >= 2 and begin in delimiters and (end in delimiters or end == count):
				replacement = processRun(begin, end)
			if replacement is None:
				replacement = [(index, index + 1, self.segments[index % count]) for index in range(begin, end)]
			pieces.extend(replacement)
		keptIndexes = [piece[0] for piece in pieces]
		if not self.closed:
			keptIndexes.append(count - 1)
		if len(keptIndexes) == count:
			return 0
		self.nodes = [self.nodes[index] for index in keptIndexes]
		self.points = [self.points[index] for index in keptIndexes]
		self.origin = [self.origin[index] for index in keptIndexes]
		self.segments = [piece[2] for piece in pieces]
		return count - len(keptIndexes)

	def removeInflections(self, offsetT, tolerance):
		def processRun(begin, end):
			count = len(self.points)
			if end - begin != 2:
				return None
			first, second = self.segments[begin], self.segments[(begin + 1) % count]
			if first is None or second is None:
				return None
			middle = begin + 1
			if self.isOrthogonal(middle) or self.isCorner(middle):
				return None
			start, middlePoint, last = self.points[begin], self.points[middle], self.points[end % count]
			sideFirst = bendSide(start, first[0], first[1], middlePoint)
			sideSecond = bendSide(middlePoint, second[0], second[1], last)
			if sideFirst * sideSecond >= 0:  # not an S-shape, so no inflection
				return None
			fit = fitInflection([start, first[0], first[1], middlePoint, second[0], second[1], last], offsetT, True)
			if fit is None:
				return None
			result, deviation = fit
			if deviation > tolerance:
				self.beyondTolerance.append(deviation)  # the tolerance this inflection would need
				return None
			handle1 = roundedHandle(result[1], start, self.tangentOut(begin))
			handle2 = roundedHandle(result[2], last, self.tangentIn(end))
			return [(begin, end, (handle1, handle2))]

		return self.processRuns(self.isOrthogonal, processRun)

	def simplifyDiagonals(self, tolerance):
		def processRun(begin, end):
			return self.fewestSegments(begin, end, tolerance)

		return self.processRuns(self.isDelimiter, processRun)

	def fewestSegments(self, begin, end, tolerance):
		"""Finds the fewest curve segments that stay within the tolerance of the run, only using the nodes of the run."""
		count = len(self.points)
		polyline = []
		sampleStarts = []
		for index in range(begin, end):
			sampleStarts.append(len(polyline))
			start, segment, last = self.points[index % count], self.segments[index % count], self.points[(index + 1) % count]
			steps = CURVE_SAMPLES if segment else 2
			for step in range(steps):
				t = step / steps
				if segment:
					polyline.append(bezier(start[0], start[1], segment[0][0], segment[0][1], segment[1][0], segment[1][1], last[0], last[1], t))
				else:
					polyline.append((start[0] + t * (last[0] - start[0]), start[1] + t * (last[1] - start[1])))
		sampleStarts.append(len(polyline))
		polyline.append(self.points[end % count])

		best = {begin: (0, 0.0, None, None)}  # node index: (segment count, total deviation, previous node, new segment)
		for last in range(begin + 1, end + 1):
			candidates = []
			for first in range(max(begin, last - MAX_SPAN), last):
				if first not in best:
					continue
				previousCount, previousDeviation = best[first][0], best[first][1]
				if last == first + 1:
					candidates.append((previousCount + 1, previousDeviation, first, self.segments[first % count]))
				else:
					fit = self.fitSegment(first, last, polyline[sampleStarts[first - begin]:sampleStarts[last - begin] + 1], tolerance)
					if fit is not None:
						candidates.append((previousCount + 1, previousDeviation + fit[1], first, fit[0]))
			if candidates:
				best[last] = min(candidates, key=lambda candidate: (candidate[0], candidate[1]))
		if best[end][0] >= end - begin:  # no segment saved
			return None
		pieces = []
		node = end
		while node != begin:
			_, _, previous, segment = best[node]
			pieces.append((previous, node, segment))
			node = previous
		pieces.reverse()
		return pieces

	def fitSegment(self, first, last, samples, tolerance):
		"""Fits one curve from node first to node last to the samples, keeping the directions of the original handles."""
		count = len(self.points)
		start, end = self.points[first % count], self.points[last % count]
		chord = pointDistance(start, end)
		if chord < 1e-6:
			return None
		directionOut = unitVector(self.tangentOut(first))
		directionBack = self.tangentIn(last)
		directionBack = unitVector((-directionBack[0], -directionBack[1])) if directionBack else None
		if directionOut is None or directionBack is None:
			return None

		lengths = [0.0]
		for index in range(1, len(samples)):
			lengths.append(lengths[-1] + pointDistance(samples[index], samples[index - 1]))
		if lengths[-1] == 0:
			return None
		params = [length / lengths[-1] for length in lengths]

		controls = None
		for _ in range(4):
			controls = self.leastSquaresHandles(samples, params, start, end, directionOut, directionBack, chord)
			params = [self.nearestParameter(sample, param, start, controls, end) for sample, param in zip(samples, params)]
		controls = self.leastSquaresHandles(samples, params, start, end, directionOut, directionBack, chord)
		handle1 = roundedHandle(controls[0], start, directionOut)
		handle2 = roundedHandle(controls[1], end, directionBack)

		fitted = [bezier(start[0], start[1], handle1[0], handle1[1], handle2[0], handle2[1], end[0], end[1], index / FIT_SAMPLES) for index in range(FIT_SAMPLES + 1)]
		deviation = 0.0
		for sample in samples:
			deviation = max(deviation, distanceToPolyline(sample, fitted))
			if deviation > tolerance:
				return None
		for point in fitted:
			deviation = max(deviation, distanceToPolyline(point, samples))
			if deviation > tolerance:
				return None
		return (handle1, handle2), deviation

	@staticmethod
	def leastSquaresHandles(samples, params, start, end, directionOut, directionBack, chord):
		c11 = c12 = c22 = x1 = x2 = 0.0
		for sample, u in zip(samples, params):
			b0, b1, b2, b3 = (1 - u)**3, 3 * u * (1 - u)**2, 3 * u * u * (1 - u), u**3
			a1 = (directionOut[0] * b1, directionOut[1] * b1)
			a2 = (directionBack[0] * b2, directionBack[1] * b2)
			c11 += a1[0] * a1[0] + a1[1] * a1[1]
			c12 += a1[0] * a2[0] + a1[1] * a2[1]
			c22 += a2[0] * a2[0] + a2[1] * a2[1]
			rest = (
				sample[0] - (start[0] * (b0 + b1) + end[0] * (b2 + b3)),
				sample[1] - (start[1] * (b0 + b1) + end[1] * (b2 + b3)),
			)
			x1 += a1[0] * rest[0] + a1[1] * rest[1]
			x2 += a2[0] * rest[0] + a2[1] * rest[1]
		determinant = c11 * c22 - c12 * c12
		alpha = beta = chord / 3
		if abs(determinant) > 1e-9:
			solvedAlpha = (x1 * c22 - x2 * c12) / determinant
			solvedBeta = (c11 * x2 - c12 * x1) / determinant
			if solvedAlpha > 0 and solvedBeta > 0:
				alpha, beta = solvedAlpha, solvedBeta
		return (
			(start[0] + directionOut[0] * alpha, start[1] + directionOut[1] * alpha),
			(end[0] + directionBack[0] * beta, end[1] + directionBack[1] * beta),
		)

	@staticmethod
	def nearestParameter(sample, u, start, controls, end):
		"""One Newton step towards the parameter on the curve that is nearest to the sample."""
		p = [start, controls[0], controls[1], end]
		point = [sum(coefficient * p[i][axis] for i, coefficient in enumerate(((1 - u)**3, 3 * u * (1 - u)**2, 3 * u * u * (1 - u), u**3))) for axis in (0, 1)]
		first = [3 * sum(coefficient * (p[i + 1][axis] - p[i][axis]) for i, coefficient in enumerate(((1 - u)**2, 2 * u * (1 - u), u * u))) for axis in (0, 1)]
		second = [6 * ((1 - u) * (p[2][axis] - 2 * p[1][axis] + p[0][axis]) + u * (p[3][axis] - 2 * p[2][axis] + p[1][axis])) for axis in (0, 1)]
		difference = (point[0] - sample[0], point[1] - sample[1])
		numerator = difference[0] * first[0] + difference[1] * first[1]
		denominator = first[0] * first[0] + first[1] * first[1] + difference[0] * second[0] + difference[1] * second[1]
		if abs(denominator) < 1e-12:
			return u
		return max(0.0, min(1.0, u - numerator / denominator))

	def apply(self):
		"""Writes the simplified model back into the path, starting where the original path started."""
		if self.closed:
			self.rotate(self.origin.index(min(self.origin)))
		count = len(self.points)
		newNodes = []
		for index in range(count):
			node = self.nodes[index].copy()
			if index > 0 or self.closed:
				segment = self.segments[(index - 1) % count]
				node.type = GSCURVE if segment else GSLINE
			if index > 0:
				segmentBefore = self.segments[index - 1]
				if segmentBefore:
					newNodes.extend(GSNode(NSPoint(*handle), GSOFFCURVE) for handle in segmentBefore)
			newNodes.append(node)
		if self.closed and self.segments[count - 1]:
			newNodes.extend(GSNode(NSPoint(*handle), GSOFFCURVE) for handle in self.segments[count - 1])
		self.path.nodes = newNodes


def simplifyLayer(layer, removeInflections, offsetT, inflectionTolerance, removeDiagonals, diagonalTolerance, cornerAngle, onlySelectedPaths=False):
	"""
	Returns the number of nodes removed from the layer, and the list of tolerances that the inflections beyond the
	threshold would need. With onlySelectedPaths, only paths with selected nodes are simplified.
	"""
	removed = 0
	beyondTolerance = []
	for path in list(layer.paths):
		if onlySelectedPaths and not any(node.selected for node in path.nodes):
			continue
		model = PathModel(path, cornerAngle)
		if not model.valid:
			continue
		originalCount = len(model.points)
		if removeInflections:
			model.removeInflections(offsetT, inflectionTolerance)
			beyondTolerance.extend(model.beyondTolerance)
		if removeDiagonals:
			model.simplifyDiagonals(diagonalTolerance)
		if len(model.points) != originalCount:
			model.apply()
			removed += originalCount - len(model.points)
	return removed, beyondTolerance


class SimplifyPaths(mekkaObject):
	prefDict = {
		"removeInflections": True,
		"fidelity": 0.2,
		"inflectionTolerance": 3,
		"removeDiagonals": True,
		"diagonalTolerance": 5,
		"cornerAngle": 8,
		"scope": 1,
		"backupInBackground": False,
		"overwriteBackground": False,
		"openTab": True,
		"reuseTab": False,
	}

	def __init__(self):
		windowWidth = 440
		windowHeight = 1  # Auto Layout grows the window to the height the content needs
		self.w = vanilla.FloatingWindow(
			(windowWidth, windowHeight),
			"Simplify Paths",
			autosaveName=self.domain("mainwindow"),  # stores last window position and width
		)

		inset = 15

		self.w.descriptionText = vanilla.TextBox("auto", "Reduce nodes in paths within a tolerance:", sizeStyle="small", selectable=True)

		# inflections
		self.w.removeInflections = vanilla.CheckBox("auto", "Remove inflections between orthogonals", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.removeInflections.setToolTip("Replaces two curve segments with an S-shape between two orthogonal nodes (e.g., extremes) with a single curve segment, if the result stays within the tolerance.")

		tooltip = "Where on the original double curve the single curve is fitted: Central (0.1) fits close to the inflection point in the middle, Peripheral (0.4) puts more weight on the parts near the extremes."
		self.w.fidelityText = vanilla.TextBox("auto", "Fidelity", sizeStyle="small", selectable=True)
		self.w.fidelityMin = vanilla.TextBox("auto", "Central", sizeStyle="small")
		self.w.fidelity = vanilla.Slider("auto", minValue=0.1, maxValue=0.4, value=0.2, callback=self.SavePreferences, sizeStyle="small")
		self.w.fidelityMax = vanilla.TextBox("auto", "Peripheral", sizeStyle="small")
		self.w.fidelityValue = vanilla.TextBox("auto", "0.20", sizeStyle="small")
		self.w.fidelityText.setToolTip(tooltip)
		self.w.fidelity.setToolTip(tooltip)

		tooltip = "Maximum deviation in units of the simplified inflection from the original path."
		self.w.inflectionToleranceText = vanilla.TextBox("auto", "Tolerance", sizeStyle="small", selectable=True)
		self.w.inflectionToleranceMin = vanilla.TextBox("auto", "1", sizeStyle="small")
		self.w.inflectionTolerance = vanilla.Slider("auto", minValue=1, maxValue=20, value=3, tickMarkCount=20, stopOnTickMarks=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.inflectionToleranceMax = vanilla.TextBox("auto", "20", sizeStyle="small")
		self.w.inflectionToleranceValue = vanilla.TextBox("auto", "3 u", sizeStyle="small")
		self.w.inflectionToleranceText.setToolTip(tooltip)
		self.w.inflectionTolerance.setToolTip(tooltip)

		# diagonals
		self.w.removeDiagonals = vanilla.CheckBox("auto", "Remove diagonals between extremes", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.removeDiagonals.setToolTip("Removes diagonal nodes and handles between two extremes (or corners), and replaces them with as few curve segments as the tolerance allows. Corners are kept.")

		tooltip = "Maximum deviation in units of the simplified diagonals from the original path."
		self.w.diagonalToleranceText = vanilla.TextBox("auto", "Tolerance", sizeStyle="small", selectable=True)
		self.w.diagonalToleranceMin = vanilla.TextBox("auto", "1", sizeStyle="small")
		self.w.diagonalTolerance = vanilla.Slider("auto", minValue=1, maxValue=20, value=5, tickMarkCount=20, stopOnTickMarks=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.diagonalToleranceMax = vanilla.TextBox("auto", "20", sizeStyle="small")
		self.w.diagonalToleranceValue = vanilla.TextBox("auto", "5 u", sizeStyle="small")
		self.w.diagonalToleranceText.setToolTip(tooltip)
		self.w.diagonalTolerance.setToolTip(tooltip)

		# corners
		tooltip = "Corner threshold: a node whose incoming and outgoing directions differ by more than this angle counts as a corner and is never removed. Smaller values protect more nodes, bigger values also simplify gentle kinks. Applies to both methods."
		self.w.cornerText = vanilla.TextBox("auto", "Corner", sizeStyle="small", selectable=True)
		self.w.cornerMin = vanilla.TextBox("auto", "1°", sizeStyle="small")
		self.w.cornerAngle = vanilla.Slider("auto", minValue=1, maxValue=45, value=8, tickMarkCount=45, stopOnTickMarks=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.cornerMax = vanilla.TextBox("auto", "45°", sizeStyle="small")
		self.w.cornerValue = vanilla.TextBox("auto", "8°", sizeStyle="small")
		self.w.cornerText.setToolTip(tooltip)
		self.w.cornerAngle.setToolTip(tooltip)

		# scope
		tooltip = "Which paths or layers are simplified. Selected paths means the paths with selected nodes in the selected layers. Hint: simplifying one master only may make it incompatible with the other masters."
		self.w.scopeText = vanilla.TextBox("auto", "Scope", sizeStyle="small", selectable=True)
		self.w.scope = vanilla.PopUpButton("auto", ("Selected paths", "Selected layers") + scopeChoices(withMasters=True, warn=(4, )), callback=self.SavePreferences, sizeStyle="small")
		self.w.scopeText.setToolTip(tooltip)
		self.w.scope.setToolTip(tooltip)

		# tab
		self.w.backupInBackground = vanilla.CheckBox("auto", "Backup in background", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.backupInBackground.setToolTip("Copies each layer into its own background before simplifying it, so you can compare or go back.")
		self.w.overwriteBackground = vanilla.CheckBox("auto", "Overwrite existing background", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.overwriteBackground.setToolTip("Replaces a background that already has content. If off, layers with an existing background are simplified without a backup.")
		self.w.openTab = vanilla.CheckBox("auto", "Open tab with simplified layers", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.openTab.setToolTip("Opens an Edit tab with the layers that were simplified.")
		self.w.reuseTab = vanilla.CheckBox("auto", "Reuse tab", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.reuseTab.setToolTip("Puts the layers in the current tab instead of opening a new one. Opens a new tab only if there is none.")

		# status line and button
		self.w.status = vanilla.TextBox("auto", "🤖 Ready. 💬 See tooltips for help.", sizeStyle="small")
		self.w.status.getNSTextField().setTextColor_(NSColor.tertiaryLabelColor())
		self.w.status.setToolTip("Shows the progress and the result of the last run.")
		self.w.simplifyButton = vanilla.Button("auto", "Simplify", callback=self.SimplifyPathsMain)
		self.w.simplifyButton.setToolTip("Simplifies the paths in the chosen scope, with the chosen methods.")
		self.w.setDefaultButton(self.w.simplifyButton)

		# the status line takes the leftover width, the button stays as wide as its title needs:
		statusField = self.w.status.getNSTextField()
		statusField.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		statusField.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		button = self.w.simplifyButton.getNSButton()
		button.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
		button.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)

		# slider rows: texts around the slider hug, the slider stretches
		sliderRows = (
			("fidelityText", "fidelityMin", "fidelity", "fidelityMax", "fidelityValue"),
			("inflectionToleranceText", "inflectionToleranceMin", "inflectionTolerance", "inflectionToleranceMax", "inflectionToleranceValue"),
			("diagonalToleranceText", "diagonalToleranceMin", "diagonalTolerance", "diagonalToleranceMax", "diagonalToleranceValue"),
			("cornerText", "cornerMin", "cornerAngle", "cornerMax", "cornerValue"),
		)
		for labelName, minName, sliderName, maxName, valueName in sliderRows:
			alignments = ((labelName, NSTextAlignmentRight), (minName, NSTextAlignmentRight), (maxName, NSTextAlignmentLeft), (valueName, NSTextAlignmentLeft))
			for name, alignment in alignments:
				nsText = getattr(self.w, name).getNSTextField()
				nsText.setAlignment_(alignment)
				nsText.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
				nsText.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)
			getattr(self.w, sliderName).getNSSlider().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		for name in ("scopeText", ):
			nsText = getattr(self.w, name).getNSTextField()
			nsText.setAlignment_(NSTextAlignmentRight)
			nsText.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			nsText.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)
		self.w.scope.getNSPopUpButton().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)

		# checkboxes stretch vertically by default; hug so the window is as tall as its content
		for view in self.w.getNSWindow().contentView().subviews():
			view.setContentHuggingPriority_forOrientation_(NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationVertical)

		equalWidths = []
		for column in (0, 1, 3):
			names = [row[column] for row in sliderRows]
			equalWidths.extend({"view1": getattr(self.w, name), "attribute1": "width", "view2": getattr(self.w, names[0]), "attribute2": "width"} for name in names[1:])
		centerRules = []
		for row in sliderRows:
			sliderName = row[2]
			centerRules.extend({"view1": getattr(self.w, name), "attribute1": "centerY", "view2": getattr(self.w, sliderName), "attribute2": "centerY"} for name in row if name != sliderName)
		centerRules.append({"view1": self.w.scopeText, "attribute1": "centerY", "view2": self.w.scope, "attribute2": "centerY"})
		centerRules.append({"view1": self.w.overwriteBackground, "attribute1": "centerY", "view2": self.w.backupInBackground, "attribute2": "centerY"})
		centerRules.append({"view1": self.w.reuseTab, "attribute1": "centerY", "view2": self.w.openTab, "attribute2": "centerY"})
		centerRules.append({"view1": self.w.status, "attribute1": "centerY", "view2": self.w.simplifyButton, "attribute2": "centerY"})

		rows = []
		for labelName, minName, sliderName, maxName, valueName in sliderRows:
			rows.append(f"H:|-indent-[{labelName}]-gap-[{minName}]-gap-[{sliderName}(>=100)]-gap-[{maxName}]-gap-[{valueName}(40)]-inset-|")

		self.w.addAutoPosSizeRules(
			[
				"H:|-inset-[descriptionText]-inset-|",
				"H:|-inset-[removeInflections]-(>=inset)-|",
				"H:|-inset-[removeDiagonals]-(>=inset)-|",
				"H:|-inset-[scopeText]-gap-[scope]-inset-|",
				"H:|-inset-[backupInBackground]-gap-[overwriteBackground]-(>=inset)-|",
				"H:|-inset-[openTab]-gap-[reuseTab]-(>=inset)-|",
				"H:|-inset-[status]-gap-[simplifyButton(>=100)]-inset-|",
				"V:|-gap-[descriptionText]-row-[removeInflections]-row-[fidelity]-row-[inflectionTolerance]-section-[removeDiagonals]-row-[diagonalTolerance]-section-[cornerAngle]-section-[scope]-section-[backupInBackground]-row-[openTab]-inset-[simplifyButton]-inset-|",
			] + rows + equalWidths + centerRules,
			metrics={"inset": inset, "indent": inset + 18, "gap": 8, "row": 6, "section": 12},
		)

		makeWindowResizable(self.w)  # resizable horizontally only, the height stays what the content needs

		self.LoadPreferences()
		self.w.open()
		self.w.makeKey()

	def updateUI(self, sender=None):
		self.w.fidelityValue.set(f"{self.w.fidelity.get():.2f}")
		self.w.inflectionToleranceValue.set(f"{round(self.w.inflectionTolerance.get())} u")
		self.w.diagonalToleranceValue.set(f"{round(self.w.diagonalTolerance.get())} u")
		self.w.cornerValue.set(f"{round(self.w.cornerAngle.get())}°")
		inflections = bool(self.w.removeInflections.get())
		for name in ("fidelityText", "fidelityMin", "fidelity", "fidelityMax", "fidelityValue", "inflectionToleranceText", "inflectionToleranceMin", "inflectionTolerance", "inflectionToleranceMax", "inflectionToleranceValue"):
			getattr(self.w, name).enable(inflections)
		diagonals = bool(self.w.removeDiagonals.get())
		for name in ("diagonalToleranceText", "diagonalToleranceMin", "diagonalTolerance", "diagonalToleranceMax", "diagonalToleranceValue"):
			getattr(self.w, name).enable(diagonals)
		self.w.overwriteBackground.enable(bool(self.w.backupInBackground.get()))
		tabPossible = self.w.scope.get() > 1  # no tab for selected paths or selected layers: they are open in a tab already
		self.w.openTab.enable(tabPossible)
		self.w.reuseTab.enable(tabPossible and bool(self.w.openTab.get()))
		for name in ("cornerText", "cornerMin", "cornerAngle", "cornerMax", "cornerValue"):
			getattr(self.w, name).enable(inflections or diagonals)
		self.w.simplifyButton.enable(inflections or diagonals)

	def SavePreferences(self, sender=None):
		super().SavePreferences(sender)

	def layersInScope(self):
		"""Returns a list of (font, layers) for the chosen scope."""
		scopeIndex = self.prefInt("scope")
		if scopeIndex <= 1:
			font = Glyphs.font
			return [(font, list(font.selectedLayers))] if font else []
		allFonts, allGlyphs, allMasters = scopeFlags(scopeIndex - 2, withMasters=True)
		result = []
		for font in fontsInScope(allFonts):
			layers = []
			for glyph in glyphsInScope(font, allGlyphs):
				if allMasters:
					layers.extend(layer for layer in glyph.layers if layer.isMasterLayer or layer.isSpecialLayer)
				else:
					layer = glyph.layers[font.selectedFontMaster.id]
					if layer is not None:
						layers.append(layer)
			result.append((font, layers))
		return result

	def SimplifyPathsMain(self, sender=None):
		fontsDisabled = []
		try:
			Glyphs.clearLog()
			self.SavePreferences()
			if not Glyphs.font:
				self.setStatus("❌ No font open.")
				Message(title="No Font Open", message="The script requires a font. Open a font and run the script again.", OKButton=None)
				return

			removeInflections = self.prefBool("removeInflections")
			offsetT = self.prefFloat("fidelity")
			inflectionTolerance = round(self.prefFloat("inflectionTolerance"))
			removeDiagonals = self.prefBool("removeDiagonals")
			diagonalTolerance = round(self.prefFloat("diagonalTolerance"))
			cornerAngle = self.prefFloat("cornerAngle")
			backupInBackground = self.prefBool("backupInBackground")
			overwriteBackground = self.prefBool("overwriteBackground")
			onlySelectedPaths = self.prefInt("scope") == 0
			openTab = self.prefBool("openTab") and self.prefInt("scope") > 1
			reuseTab = self.prefBool("reuseTab")

			print("Simplify Paths Report\n")
			self.setStatus("🛠️ Collecting layers…")
			scoped = [(font, layers) for font, layers in self.layersInScope() if layers]
			layerCount = sum(len(layers) for font, layers in scoped)
			if layerCount == 0:
				self.setStatus("⚠️ No layers in scope. Select glyphs or change the scope.")
				return

			totalRemoved = 0
			changedLayerCount = 0
			beyondTolerance = []
			glyphNames = set()
			for font, layers in scoped:
				print(f"📄 {fontFileName(font)}")
				font.disableUpdateInterface()
				fontsDisabled.append(font)
				changedLayers = []
				for layer in layers:
					glyphName = layer.parent.name if layer.parent else "?"
					self.setStatus(f"🔠 {glyphName} ({layer.name})")
					if not layer.paths:
						continue
					backup = layer.copy() if backupInBackground else None
					layer.beginChanges()
					try:
						removed, beyond = simplifyLayer(layer, removeInflections, offsetT, inflectionTolerance, removeDiagonals, diagonalTolerance, cornerAngle, onlySelectedPaths)
					finally:
						layer.endChanges()
					glyphNames.add((font, glyphName))
					beyondTolerance.extend(beyond)
					if removed and backup is not None:
						background = layer.background
						if overwriteBackground or not (background.paths or background.components):
							layer.background = backup
					if removed:
						print(f"\t✅ {glyphName} ({layer.name}): removed {removed} node{'' if removed == 1 else 's'}")
						totalRemoved += removed
						changedLayers.append(layer)
				changedLayerCount += len(changedLayers)
				font.enableUpdateInterface()
				fontsDisabled.remove(font)
				if changedLayers and openTab:
					tab = font.currentTab if reuseTab and font.currentTab else font.newTab()
					tab.layers = changedLayers
				print()

			if totalRemoved:
				summary = f"Removed {totalRemoved} node{'' if totalRemoved == 1 else 's'} in {changedLayerCount} layer{'' if changedLayerCount == 1 else 's'}."
				self.setStatus(f"✅ {summary}")
			elif beyondTolerance and len(glyphNames) == 1:
				neededTolerance = math.ceil(max(beyondTolerance))
				summary = f"Inflection{'' if len(beyondTolerance) == 1 else 's'} beyond threshold. Threshold needed: {neededTolerance}."
				self.setStatus(f"⚠️ {summary}")
			elif beyondTolerance:
				summary = f"{len(beyondTolerance)} inflection{'' if len(beyondTolerance) == 1 else 's'} beyond threshold."
				self.setStatus(f"⚠️ {summary}")
			else:
				summary = f"Nothing to simplify in {layerCount} layer{'' if layerCount == 1 else 's'}."
				self.setStatus(f"✅ {summary}")
			print(summary)
			Glyphs.showNotification("Simplify Paths", f"{summary} Details in Macro Window.")

		except Exception as error:
			self.setStatus("❌ Error. See Macro Window.")
			Glyphs.showMacroWindow()
			print(f"Simplify Paths Error: {error}")
			import traceback
			print(traceback.format_exc())
		finally:
			for font in fontsDisabled:
				font.enableUpdateInterface()


SimplifyPaths()
