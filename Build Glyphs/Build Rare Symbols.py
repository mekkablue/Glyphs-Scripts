# MenuTitle: Build Rare Symbols
__doc__ = """
Builds white and black, small and large, circles, diamonds, triangles, arrowheads and squares, plus the propeller (Cmd), option and shift key symbols, the viewdata square, servicemark, telephone, careof and cadauna.
"""

import vanilla
import traceback
from GlyphsApp import Glyphs, GSLayer, GSComponent, Message
from mekkablue import mekkaObject, newGlyphWithName, SteppingEditText, integerFormatter, makeWindowResizable
from mekkablue.geometry import transform, offsetLayer
from Foundation import NSPoint
from AppKit import NSColor, NSLayoutConstraintOrientationHorizontal, NSLayoutPriorityDefaultLow, NSLayoutPriorityDefaultHigh, NSLayoutPriorityRequired, NSLayoutConstraintOrientationVertical, NSLayoutPriorityWindowSizeStayPut


def roundLayerCoordinates(thisLayer):
	"""
	Rounds all coordinates of the layer to integer values.
	Uses layer.roundCoordinates() where available, and falls back to rounding
	node, anchor and width values one by one, because roundCoordinates() throws
	an NSInvalidArgumentException on some layer types in some app versions.
	"""
	try:
		thisLayer.roundCoordinates()
		return
	except Exception:
		pass

	for thisPath in thisLayer.paths:
		for thisNode in thisPath.nodes:
			thisNode.position = NSPoint(round(thisNode.position.x), round(thisNode.position.y))
	for thisAnchor in thisLayer.anchors:
		try:
			thisAnchor.position = NSPoint(round(thisAnchor.position.x), round(thisAnchor.position.y))
		except Exception:
			pass
	try:
		thisLayer.width = round(thisLayer.width)
	except Exception:
		pass


def createGlyph(
	thisFont, glyphName, pathData, scaleFactor=1.0, rotation=0, overwrite=False, fill=True, stroke=50, sidebearing=50, closePath=True, belowBase=0.1, setMetricsKeys=True, statusLine=None
):
	if statusLine:
		statusLine(f"🔠 {glyphName}")
	glyph = None
	if thisFont.glyphs[glyphName]:
		if overwrite:
			print(f"🔣 {glyphName}: exists. Overwriting.")
			glyph = thisFont.glyphs[glyphName]
	else:
		print(f"🔣 {glyphName} created.")
		glyph = newGlyphWithName(glyphName)
		thisFont.glyphs.append(glyph)
		glyph.updateGlyphInfo()

	if glyph:
		originalLayer = GSLayer()
		drawPenDataInLayer(originalLayer, pathData, closePath=closePath)
		originalHeight = originalLayer.fastBounds().size.height  # FIX 3.2

		# scale:
		if fill:
			scaleCorrection = 0
		else:
			scaleCorrection = stroke
		scaleToHeight = originalHeight * scaleFactor - scaleCorrection
		currentHeight = originalLayer.fastBounds().size.height  # TEMP FIX 3.2
		if not currentHeight:
			print(f"❌ ERROR: No content (height=0) for {glyphName}.")
			return
		else:
			scaleFactor = scaleToHeight / currentHeight
			if scaleFactor != 1.0:
				matrix = transform(scale=scaleFactor).transformStruct()
				originalLayer.applyTransform(matrix)

		# rotate if necessary:
		if rotation:
			matrix = transform(rotate=rotation).transformStruct()
			originalLayer.applyTransform(matrix)

		# shift vertically:
		whereBottomShouldBe = -belowBase * originalHeight + (originalHeight - originalHeight * scaleFactor) / 2  # full height 10% below baseline, but respect scaleFactor
		whereItCurrentlyIs = originalLayer.fastBounds().origin.y  # FIX 3.2
		verticalShift = whereBottomShouldBe - whereItCurrentlyIs
		if verticalShift:
			matrix = transform(shiftY=verticalShift).transformStruct()
			originalLayer.applyTransform(matrix)

		# stroke if necessary:
		if stroke > 1 and not fill:
			offset = stroke / 2
			offsetLayer(originalLayer, offset, makeStroke=True, position=0.5, autoStroke=False)

		# remove a node in 3D arrows:
		specialTreatmentOf3DArrows(originalLayer, glyphName)

		# set metrics keys:
		if setMetricsKeys:
			glyph.leftMetricsKey = "=%i" % sidebearing
			glyph.rightMetricsKey = "=|"
		else:
			glyph.leftMetricsKey = None
			glyph.rightMetricsKey = None

		# go through all layers:
		for thisLayer in glyph.layers:
			if thisLayer.isMasterLayer or thisLayer.isSpecialLayer:
				# make sure it's empty:
				thisLayer.clear()
				# put paths onto the actual layer:
				for originalPath in originalLayer.paths:
					thisLayer.shapes.append(originalPath.copy())
				# update metrics:
				roundLayerCoordinates(thisLayer)
				if not setMetricsKeys:
					if thisLayer.italicAngle == 0.0:
						thisLayer.leftMetricsKey = "==%i" % sidebearing
						thisLayer.rightMetricsKey = "==|"
					else:
						# set LSB:
						shiftX = sidebearing - thisLayer.bounds.origin.x
						layerShiftForLSB = transform(shiftX=shiftX).transformStruct()
						thisLayer.applyTransform(layerShiftForLSB)
						# set width/RSB:
						rightEdge = thisLayer.bounds.origin.x + thisLayer.bounds.size.width
						thisLayer.width = rightEdge + sidebearing
				# update metrics keys:
				if setMetricsKeys or thisLayer.italicAngle == 0.0:
					thisLayer.updateMetrics()
					thisLayer.syncMetrics()

				print(f"\t✅ Layer: {thisLayer.name}")
		return True
	else:
		print(f"⚠️ {glyphName}: already exists. Skipping.")
		return False


def specialTreatmentOf3DArrows(thisLayer, glyphName):
	if "threeD" in glyphName and len(thisLayer.paths) == 2:
		smallestPath = sorted(thisLayer.paths, key=lambda thisPath: thisPath.area())[0]
		if "RightLightedUp" in glyphName:
			nodeIndex = sorted(smallestPath.nodes, key=lambda node: node.x)[0].index
			del smallestPath.nodes[nodeIndex]
		elif "LeftLightedDown" in glyphName:
			nodeIndex = sorted(smallestPath.nodes, key=lambda node: -node.x)[0].index
			del smallestPath.nodes[nodeIndex]
		elif "TopLighted" in glyphName:
			nodeIndex = sorted(smallestPath.nodes, key=lambda node: node.y)[0].index
			del smallestPath.nodes[nodeIndex]


def measureCareofLayerAtHeight(thisLayer, height, leftSide=True, transformStruct=None):
	thisLayer = thisLayer.copyDecomposedLayer()
	if transformStruct is not None:
		thisLayer.applyTransform(transformStruct)
	if thisLayer.bounds is None:  # empty layer
		return None
	leftX = thisLayer.bounds.origin.x
	rightX = leftX + thisLayer.bounds.size.width
	returnIndex = 1 if leftSide else -2
	measurements = thisLayer.intersectionsBetweenPoints(NSPoint(leftX, height), NSPoint(rightX, height))
	if len(measurements) > 2:
		measurement = measurements[returnIndex].x
		if leftSide:
			return measurement - leftX
		return rightX - measurement
	return None


def minDistanceBetweenCareofLayers(comp1, comp2, interval=5.0, transformStruct1=None, transformStruct2=None):
	if transformStruct1:
		comp1 = comp1.copyDecomposedLayer()
		comp1.applyTransform(transformStruct1)
	if transformStruct2:
		comp2 = comp2.copyDecomposedLayer()
		comp2.applyTransform(transformStruct2)
	topY = min(comp1.bounds.origin.y + comp1.bounds.size.height, comp2.bounds.origin.y + comp2.bounds.size.height)
	bottomY = max(comp1.bounds.origin.y, comp2.bounds.origin.y)
	distance = topY - bottomY
	minDist = None
	for i in range(int(distance / interval)):
		height = bottomY + i * interval
		left = measureCareofLayerAtHeight(comp1, height, leftSide=False, transformStruct=None)
		right = measureCareofLayerAtHeight(comp2, height, leftSide=True, transformStruct=None)
		if left is None or right is None:  # avoid gaps like in i or j
			continue
		total = left + right
		if minDist is None or minDist > total:
			minDist = total
	return minDist


def placeCareofComponentsAtDistance(thisLayer, comp1, comp2, interval=5.0, distance=10.0):
	thisMaster = thisLayer.associatedFontMaster()
	masterID = thisMaster.id
	original1 = comp1.component.layers[masterID]
	original2 = comp2.component.layers[masterID]
	minDist = minDistanceBetweenCareofLayers(original1, original2, interval=interval, transformStruct1=comp1.transformStruct(), transformStruct2=comp2.transformStruct())
	if minDist is not None:
		comp2shift = distance - minDist
		comp2.x = comp1.bounds.origin.x + comp1.bounds.size.width + comp2shift - (comp2.bounds.origin.x - comp2.x)


def getDenominatorZeroGlyph(thisFont):
	"""The zero used for measuring the height of c, o and u: zero.dnom or zero.subs."""
	zeroGlyph = thisFont.glyphs["zero.dnom"]
	if not zeroGlyph:
		zeroGlyph = thisFont.glyphs["zero.subs"]
	return zeroGlyph


def buildCareofCadauna(thisFont, overwrite=False, distanceBetweenComponents=80):
	"""Builds cadauna and careof from c, u or o, and fraction. Returns the names of the glyphs it built."""
	newGlyphs = {
		"cadauna": ("c", "u"),
		"careof": ("c", "o"),
	}

	missingGlyphNames = [name for name in ("c", "u", "o", "fraction", "zero.numr") if not thisFont.glyphs[name]]
	if not getDenominatorZeroGlyph(thisFont):
		missingGlyphNames.append("zero.dnom or zero.subs")
	if missingGlyphNames:
		print(f"⚠️ careof/cadauna: requires these glyphs in the font: {', '.join(missingGlyphNames)}")
		return []

	builtGlyphNames = []
	for newGlyphName, (firstCompName, lastCompName) in newGlyphs.items():
		thisGlyph = thisFont.glyphs[newGlyphName]
		if thisGlyph and not overwrite:
			print(f"⚠️ {newGlyphName}: already exists. Skipping.")
			continue
		if not thisGlyph:
			thisGlyph = newGlyphWithName(newGlyphName)
			thisFont.glyphs.append(thisGlyph)
			thisGlyph.updateGlyphInfo()
			print(f"🔣 {newGlyphName} created.")
		else:
			print(f"🔣 {newGlyphName}: exists. Overwriting.")

		for thisLayer in thisGlyph.layers:
			thisLayer.clear()
		for i, compName in enumerate((firstCompName, "fraction", lastCompName)):
			for thisMaster in thisFont.masters:
				thisLayer = thisGlyph.layers[thisMaster.id]
				newComponent = GSComponent(compName)
				thisLayer.shapes.append(newComponent)
				newComponent.disableAlignment = True

				if i in (0, 2):
					zero = getDenominatorZeroGlyph(thisFont).layers[thisMaster.id]
					scale = zero.bounds.size.height / newComponent.bounds.size.height
					newComponent.applyTransform(transform(scale=scale).transformStruct())
				if i == 0:
					zero = thisFont.glyphs["zero.numr"].layers[thisMaster.id]
					zeroTop = zero.bounds.origin.y + zero.bounds.size.height
					compTop = newComponent.bounds.origin.y + newComponent.bounds.size.height
					newComponent.applyTransform(transform(shiftY=(zeroTop - compTop)).transformStruct())
				if i > 0:
					previousComponent = thisLayer.shapes[i - 1]
					placeCareofComponentsAtDistance(thisLayer, previousComponent, newComponent, interval=3.0, distance=distanceBetweenComponents)

				if i == 2:
					thisLayer.LSB = thisLayer.shapes[0].component.layers[thisMaster.id].LSB
					thisLayer.RSB = thisLayer.shapes[2].component.layers[thisMaster.id].RSB
		builtGlyphNames.append(newGlyphName)
	return builtGlyphNames


def hashtagCoordsForHeight(s):
	"""
	Hashtag
	origin = 0,0
	"""
	coords = (
		(  # path
			(s / 3, 0),
			(s / 3, s),
		),
		(  # path
			(2 * s / 3, 0),
			(2 * s / 3, s),
		),
		(  # path
			(0, s / 3),
			(s, s / 3),
		),
		(  # path
			(0, 2 * s / 3),
			(s, 2 * s / 3),
		),
	)
	return coords


def triangleCoordsForSide(s):
	"""
	Upwards pointing equilateral triangle with equal sides s
	origin = 0,0
	"""
	factor = 3**0.5 / 2
	coords = (
		(  # path
			(0, 0),
			(s, 0),
			(s / 2, factor * s),
		),
	)
	return coords


def arrowheadCoordsForSide(s):
	"""
	Upwards pointing equilateral triangle with equal sides s
	origin = 0,0
	"""
	factor = 3**0.5 / 2
	coords = (
		(  # path
			(0, 0),
			(s / 2, factor * s / 4),
			(s, 0),
			(s / 2, factor * s),
		),
	)
	return coords


def arrowhead3DCoordsForSide(s):
	"""
	Upwards pointing equilateral triangle with equal sides s
	origin = 0,0
	"""
	factor = 3**0.5 / 2
	coords = (
		(  # path
			(0, 0),
			(s / 2, factor * s / 4),
			(s, 0),
			(s / 2, factor * s),
		),
	)
	return coords


def squareCoordsForSide(s):
	"""
	Square with side s
	origin = 0,0
	"""
	coords = (
		(  # path
			(0, 0),
			(s, 0),
			(s, s),
			(0, s),
		),
	)
	return coords


def diamondCoordsForHeight(s):
	"""
	Diamond with height s
	origin = 0,0
	"""
	coords = (
		(  # path
			(s / 2, 0),
			(s, s / 2),
			(s / 2, s),
			(0, s / 2),
		),
	)
	return coords


def optionCoordsForHeight(s):
	"""
	Option with height s
	origin = 0,0
	"""
	coords = (
		(  # path
			(0, s),
			(s / 3, s),
			(s * 7 / 9, 0),
			(s * 13 / 10, 0),
		),
		(  # path
			(s * 2 / 3, s),
			(s * 13 / 10, s),
		),
	)
	return coords


def shiftCoordsForHeight(s):
	"""
	Shift with height s
	origin = 0,0
	"""
	coords = (
		(  # path
			(s / 2, s),
			(0, s * 4 / 9),
			(s * 4 / 15, s * 4 / 9),
			(s * 4 / 15, 0),
			(s * 11 / 15, 0),
			(s * 11 / 15, s * 4 / 9),
			(s, s * 4 / 9),
		),
	)
	return coords


def propellorCoordsForHeight(s):
	"""
	Propellor with height s
	origin = 0,0
	"""
	coords = (
		(  # path
			(s * 0.652, s * 0.239),
			((s * 0.652, s * 0.077), (s * 0.716, s * 0.000), (s * 0.831, s * 0.000)),
			((s * 0.936, s * 0.000), (s * 1.000, s * 0.064), (s * 1.000, s * 0.169)),
			((s * 1.000, s * 0.284), (s * 0.923, s * 0.348), (s * 0.761, s * 0.348)),
			(s * 0.239, s * 0.348),
			((s * 0.077, s * 0.348), (s * 0.000, s * 0.284), (s * 0.000, s * 0.169)),
			((s * 0.000, s * 0.064), (s * 0.064, s * 0.000), (s * 0.169, s * 0.000)),
			((s * 0.284, s * 0.000), (s * 0.348, s * 0.077), (s * 0.348, s * 0.239)),
			(s * 0.348, s * 0.761),
			((s * 0.348, s * 0.923), (s * 0.284, s * 1.000), (s * 0.169, s * 1.000)),
			((s * 0.064, s * 1.000), (s * 0.000, s * 0.936), (s * 0.000, s * 0.831)),
			((s * 0.000, s * 0.716), (s * 0.077, s * 0.652), (s * 0.239, s * 0.652)),
			(s * 0.761, s * 0.652),
			((s * 0.923, s * 0.652), (s * 1.000, s * 0.716), (s * 1.000, s * 0.831)),
			((s * 1.000, s * 0.936), (s * 0.936, s * 1.000), (s * 0.831, s * 1.000)),
			((s * 0.716, s * 1.000), (s * 0.652, s * 0.923), (s * 0.652, s * 0.761)),
		),
	)
	return coords


def circleCoordsForHeight(s):
	radius = s / 2
	x = s / 2
	y = s / 2
	bcp = 4.0 * (2.0**0.5 - 1.0) / 3.0
	handle = radius * bcp
	coords = (
		(  # path
			(x, y - radius),
			((x + handle, y - radius), (x + radius, y - handle), (x + radius, y)),
			((x + radius, y + handle), (x + handle, y + radius), (x, y + radius)),
			((x - handle, y + radius), (x - radius, y + handle), (x - radius, y)),
			((x - radius, y - handle), (x - handle, y - radius), (x, y - radius)),
		),
	)
	return coords


def drawPenDataInLayer(thisLayer, penData, closePath=True):
	for thisPath in penData:
		pen = thisLayer.getPen()
		pen.moveTo(thisPath[0])
		for thisSegment in thisPath[1:]:
			if len(thisSegment) == 2:  # lineto (2 coordinates: x,y)
				pen.lineTo(thisSegment)
			elif len(thisSegment) == 3:  # curveto (3 x/y tuples)
				pen.curveTo(thisSegment[0], thisSegment[1], thisSegment[2])
			else:
				print(f"Path drawing error. Could not process this segment: {thisSegment}\n")
		if closePath:
			pen.closePath()
		pen.endPath()

	# clean up:
	thisLayer.cleanUpPaths()
	return thisLayer


class BuildCirclesSquaresTriangles(mekkaObject):
	prefDict = {
		"whiteTriangles": 0,
		"blackTriangles": 0,
		"black3DArrowheads": 0,
		"blackArrowheads": 0,
		"whiteShapes": 0,
		"blackShapes": 0,
		"whiteLargeSquare": 0,
		"blackLargeSquare": 0,
		"propellor": 0,
		"viewdataSquare": 0,
		"servicemarkTel": 0,
		"careofCadauna": 0,

		"stroke": 50,
		"height": 700,
		"belowBase": 10,
		"sidebearing": 50,
		"disrespectItalicAngle": 0,
		"overwriteExistingGlyphs": 0,
		"openTab": 1,
		"reuseTab": 1,
	}

	def __init__(self):
		# Window 'self.w':
		windowWidth = 355
		windowHeight = 1  # Auto Layout grows the window to the required size
		self.w = vanilla.FloatingWindow(
			(windowWidth, windowHeight),  # default window size
			"Build Rare Symbols",  # window title
			autosaveName=self.domain("mainwindow")  # stores last window position and width
		)

		# UI elements:
		inset = 15

		self.w.descriptionText = vanilla.TextBox("auto", "Build the following glyphs, see tooltips for details:", sizeStyle='small', selectable=True)

		self.w.whiteTriangles = vanilla.CheckBox("auto", "White Triangles \u25b3\u25b7\u25bd\u25c1", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.whiteTriangles.setToolTip("Will create upWhiteTriangle, rightWhiteTriangle, downWhiteTriangle, leftWhiteTriangle.")
		self.w.blackTriangles = vanilla.CheckBox("auto", "Black Triangles \u25b2\u25b6\u25bc\u25c0", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.blackTriangles.setToolTip("Will create upBlackTriangle, rightBlackTriangle, downBlackTriangle, leftBlackTriangle.")

		self.w.blackArrowheads = vanilla.CheckBox("auto", "Black Arrowheads", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.blackArrowheads.setToolTip("Will create blackUpEquilateralArrowhead, blackRightEquilateralArrowhead, blackDownEquilateralArrowhead, blackLeftEquilateralArrowhead.")
		self.w.black3DArrowheads = vanilla.CheckBox("auto", "Black 3D Arrowheads", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.black3DArrowheads.setToolTip("Will create threeDRightLightedUpEquilateralArrowhead, threeDTopLightedRightEquilateralArrowhead, threeDLeftLightedDownEquilateralArrowhead, threeDTopLightedLeftEquilateralArrowhead.")

		self.w.whiteShapes = vanilla.CheckBox("auto", "White Shapes \u25cb\u25c7\u25a1", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.whiteShapes.setToolTip("Will create whiteCircle, whiteDiamond, whiteSquare.")
		self.w.blackShapes = vanilla.CheckBox("auto", "Black Shapes \u25cf\u25c6\u25a0", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.blackShapes.setToolTip("Will create blackCircle, blackDiamond, blackSquare.")

		self.w.whiteLargeSquare = vanilla.CheckBox("auto", "White Large Square \u2b1c", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.whiteLargeSquare.setToolTip("Will create whiteLargeSquare.")
		self.w.blackLargeSquare = vanilla.CheckBox("auto", "Black Large Square \u2b1b", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.blackLargeSquare.setToolTip("Will create blackLargeSquare.")

		self.w.propellor = vanilla.CheckBox("auto", "Cmd Opt Shift \u2318\u2325\u21e7", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.propellor.setToolTip("Will create propellor, optionKey, upWhiteArrow.")
		self.w.viewdataSquare = vanilla.CheckBox("auto", "Viewdata Square \u2317", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.viewdataSquare.setToolTip("Will create viewdataSquare.")

		self.w.servicemarkTel = vanilla.CheckBox("auto", "SM and TEL \u2120\u2121", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.servicemarkTel.setToolTip("Will create servicemark, telephone. Requires M and trademark glyphs in the font.")

		self.w.careofCadauna = vanilla.CheckBox("auto", "careof and cadauna \u2105\u2106", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.careofCadauna.setToolTip("Will create careof and cadauna from c, o, u and fraction. Requires zero.numr and zero.dnom (or zero.subs) in the font.")

		self.w.line = vanilla.HorizontalLine("auto")

		self.w.strokeText = vanilla.TextBox("auto", "Stroke width:", sizeStyle='small', selectable=True)
		self.w.stroke = SteppingEditText("auto", "50", formatter=integerFormatter(1), callback=self.SavePreferences, sizeStyle='small')
		tooltip = "Uniform stroke width for icons. Does not apply to filled (\u2018black\u2019) shapes."
		self.w.strokeText.setToolTip(tooltip)
		self.w.stroke.setToolTip(tooltip)
		self.w.heightText = vanilla.TextBox("auto", "Symbol size:", sizeStyle='small', selectable=True)
		self.w.height = SteppingEditText("auto", "700", formatter=integerFormatter(1), callback=self.SavePreferences, sizeStyle='small')
		tooltip = "Reference height for symbols. Each symbol has an individual scale factor. This reference height times the symbol\u2019s scale factor will yield the actual size of each symbol."
		self.w.heightText.setToolTip(tooltip)
		self.w.height.setToolTip(tooltip)

		self.w.sidebearingText = vanilla.TextBox("auto", "Sidebearings:", sizeStyle='small', selectable=True)
		self.w.sidebearing = SteppingEditText("auto", "50", formatter=integerFormatter(), callback=self.SavePreferences, sizeStyle='small')
		tooltip = "Will be used for both LSB and RSB, effectively centering the shape in its width. Unless the Disrespect Italic Angle option is used, will insert it as metrics keys (e.g., LSB \u201860\u2019, RSB \u2018=|\u2019) for the glyph."
		self.w.sidebearingText.setToolTip(tooltip)
		self.w.sidebearing.setToolTip(tooltip)
		self.w.belowBaseText = vanilla.TextBox("auto", "% below base:", sizeStyle='small', selectable=True)
		self.w.belowBase = SteppingEditText("auto", "10", formatter=integerFormatter(0, 100), callback=self.SavePreferences, sizeStyle='small')
		tooltip = "Determines the vertical position. This percentage of the symbol size will be below, the rest above the baseline."
		self.w.belowBaseText.setToolTip(tooltip)
		self.w.belowBase.setToolTip(tooltip)

		self.w.disrespectItalicAngle = vanilla.CheckBox("auto", "Sidebearings disrespect italic angle (useful for italics)", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.disrespectItalicAngle.setToolTip("If activated, will not set sidebearing metrics keys if there is an italic angle other than zero. If the italic angle is zero, will set (and update) layer-specific metrics keys (with double equals sign ==). Highly recommended if you want the symbols to have the same widths in upright and italic.")

		self.w.overwriteExistingGlyphs = vanilla.CheckBox("auto", "\u26a0\ufe0f Overwrite existing glyphs", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.overwriteExistingGlyphs.setToolTip("If set, will simply replace the symbol glyphs that already exist. Careful with this option if you made any manual changes you want to keep.")

		self.w.openTab = vanilla.CheckBox("auto", "Open tab with new glyphs", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.openTab.setToolTip("If set, will open a new Edit tab containing all the glyphs for which a checkbox is set further above.")
		self.w.reuseTab = vanilla.CheckBox("auto", "Reuse current tab", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.reuseTab.setToolTip("If set, will reuse the frontmost Edit tab, rather than open a new one. Only opens a new tab if no Edit tab is active.")

		self.w.status = vanilla.TextBox("auto", "\U0001f916 Ready. \U0001f4ac See tooltips for help.", sizeStyle='small')
		self.w.status.getNSTextField().setTextColor_(NSColor.tertiaryLabelColor())
		self.w.status.setToolTip("Shows the glyph being built, and how the last build ended.")
		self.w.status.getNSTextField().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		self.w.status.getNSTextField().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)

		# Run Button:
		self.w.runButton = vanilla.Button("auto", "Build", callback=self.BuildCirclesSquaresTrianglesMain)
		self.w.runButton.setToolTip("Builds the checked glyphs in the frontmost font.")
		self.w.setDefaultButton(self.w.runButton)

		# (un)check all checkboxes:
		self.w.checkAllButton = vanilla.Button("auto", "Check All", callback=self.checkOrUncheckAll)
		self.w.checkAllButton.setToolTip("Activates all checkboxes above the separator line.")
		self.w.uncheckAllButton = vanilla.Button("auto", "Uncheck All", callback=self.checkOrUncheckAll)
		self.w.uncheckAllButton.setToolTip("Deactivates all checkboxes above the separator line.")

		# the field labels hug their text, so the fields get the leftover width:
		for label in (self.w.strokeText, self.w.heightText, self.w.sidebearingText, self.w.belowBaseText):
			nsLabel = label.getNSTextField()
			nsLabel.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			nsLabel.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)

		# one shared width per column, so the two columns line up throughout the window:
		gridCheckBoxes = (
			self.w.whiteTriangles, self.w.blackArrowheads, self.w.whiteShapes, self.w.whiteLargeSquare, self.w.propellor, self.w.servicemarkTel, self.w.openTab,
			self.w.blackTriangles, self.w.black3DArrowheads, self.w.blackShapes, self.w.blackLargeSquare, self.w.viewdataSquare, self.w.careofCadauna, self.w.reuseTab,
		)
		labelColumn = (self.w.strokeText, self.w.sidebearingText)
		rightLabelColumn = (self.w.heightText, self.w.belowBaseText)
		# all four number fields share one width, so neither column swallows the slack:
		fieldColumn = (self.w.stroke, self.w.sidebearing, self.w.height, self.w.belowBase)
		columnRules = [
			{"view1": cell, "attribute1": "width", "view2": gridCheckBoxes[0], "attribute2": "width"}
			for cell in gridCheckBoxes[1:]
		] + [
			{"view1": cell, "attribute1": "width", "view2": column[0], "attribute2": "width"}
			for column in (labelColumn, rightLabelColumn, fieldColumn)
			for cell in column[1:]
		]

		# checkboxes and square buttons do not resist vertical stretching by default; with
		# every control hugging vertically and no flexible gap in the chain, the window ends
		# up exactly as tall as Auto Layout needs. NSLayoutPriorityWindowSizeStayPut (500) is
		# the level at which a constraint starts outranking "keep the window size".
		for view in self.w.getNSWindow().contentView().subviews():
			view.setContentHuggingPriority_forOrientation_(NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationVertical)

		self.w.addAutoPosSizeRules(
			[
				"H:|-inset-[descriptionText]-inset-|",
				"H:|-inset-[whiteTriangles]-gap-[blackTriangles]-(>=inset)-|",
				"H:|-inset-[blackArrowheads]-gap-[black3DArrowheads]-(>=inset)-|",
				"H:|-inset-[whiteShapes]-gap-[blackShapes]-(>=inset)-|",
				"H:|-inset-[whiteLargeSquare]-gap-[blackLargeSquare]-(>=inset)-|",
				"H:|-inset-[propellor]-gap-[viewdataSquare]-(>=inset)-|",
				"H:|-inset-[servicemarkTel]-gap-[careofCadauna]-(>=inset)-|",
				"H:|-inset-[line]-inset-|",
				"H:|-inset-[status]-inset-|",
				"H:|-inset-[strokeText]-gap-[stroke]-gap-[heightText]-gap-[height]-inset-|",
				"H:|-inset-[sidebearingText]-gap-[sidebearing]-gap-[belowBaseText]-gap-[belowBase]-inset-|",
				"H:|-inset-[disrespectItalicAngle]-(>=inset)-|",
				"H:|-inset-[overwriteExistingGlyphs]-(>=inset)-|",
				"H:|-inset-[openTab]-gap-[reuseTab]-(>=inset)-|",
				"H:|-inset-[uncheckAllButton(>=70)]-gap-[checkAllButton(>=70)]-(>=gap)-[runButton(>=70)]-inset-|",
				# one vertical chain per column; equal row heights keep the rows aligned
				"V:|-gap-[descriptionText]-row-[whiteTriangles]-row-[blackArrowheads]-row-[whiteShapes]-row-[whiteLargeSquare]-row-[propellor]-row-[servicemarkTel]-gap-[line(1)]-gap-[stroke]-row-[sidebearing]-row-[disrespectItalicAngle]-row-[overwriteExistingGlyphs]-row-[openTab]-inset-[status]-row-[runButton]-inset-|",
				"V:[descriptionText]-row-[blackTriangles]-row-[black3DArrowheads]-row-[blackShapes]-row-[blackLargeSquare]-row-[viewdataSquare]-row-[careofCadauna]",
				"V:[uncheckAllButton]-inset-|",
				"V:[checkAllButton]-inset-|",
				{"view1": self.w.height, "attribute1": "centerY", "view2": self.w.stroke, "attribute2": "centerY"},
				{"view1": self.w.belowBase, "attribute1": "centerY", "view2": self.w.sidebearing, "attribute2": "centerY"},
				{"view1": self.w.strokeText, "attribute1": "centerY", "view2": self.w.stroke, "attribute2": "centerY"},
				{"view1": self.w.heightText, "attribute1": "centerY", "view2": self.w.stroke, "attribute2": "centerY"},
				{"view1": self.w.sidebearingText, "attribute1": "centerY", "view2": self.w.sidebearing, "attribute2": "centerY"},
				{"view1": self.w.belowBaseText, "attribute1": "centerY", "view2": self.w.sidebearing, "attribute2": "centerY"},
				{"view1": self.w.reuseTab, "attribute1": "centerY", "view2": self.w.openTab, "attribute2": "centerY"},
			] + columnRules,
			metrics={"inset": inset, "gap": 8, "row": 8},
		)

		makeWindowResizable(self.w)  # resizable horizontally only

		# Load Settings:
		self.LoadPreferences()

		# Open window and focus on it:
		self.w.open()
		self.w.makeKey()

	def checkOrUncheckAll(self, sender=None):
		toggle = sender == self.w.checkAllButton
		self.w.whiteTriangles.set(toggle)
		self.w.blackTriangles.set(toggle)
		self.w.black3DArrowheads.set(toggle)
		self.w.blackArrowheads.set(toggle)
		self.w.whiteShapes.set(toggle)
		self.w.blackShapes.set(toggle)
		self.w.whiteLargeSquare.set(toggle)
		self.w.blackLargeSquare.set(toggle)
		self.w.propellor.set(toggle)
		self.w.viewdataSquare.set(toggle)
		self.w.servicemarkTel.set(toggle)
		self.w.careofCadauna.set(toggle)
		self.SavePreferences()

	def updateUI(self, sender=None):
		toggle = (
			self.w.whiteTriangles.get() or self.w.blackTriangles.get() or self.w.black3DArrowheads.get() or self.w.blackArrowheads.get() or self.w.whiteShapes.get()
			or self.w.blackShapes.get() or self.w.whiteLargeSquare.get() or self.w.blackLargeSquare.get() or self.w.propellor.get() or self.w.viewdataSquare.get()
			or self.w.servicemarkTel.get() or self.w.careofCadauna.get()
		)
		self.w.runButton.enable(toggle)
		self.w.reuseTab.enable(self.w.openTab.get())

	def BuildCirclesSquaresTrianglesMain(self, sender=None):
		try:
			# clear macro window log:
			Glyphs.clearLog()

			# update settings to the latest user input:
			self.SavePreferences()

			thisFont = Glyphs.font  # frontmost font
			if thisFont is None:
				self.setStatus("\u26a0\ufe0f No font open.")
				Message(title="No Font Open", message="The script requires a font. Open a font and run the script again.", OKButton=None)
			else:
				self.setStatus("\U0001f6e0\ufe0f Building symbols\u2026")
				print(f"Build Rare Symbols Report for {thisFont.familyName}")
				if thisFont.filepath:
					print(thisFont.filepath)
				else:
					print("⚠️ The font file has not been saved yet.")
				print()

				whiteTriangles = self.pref("whiteTriangles")
				blackTriangles = self.pref("blackTriangles")
				black3DArrowheads = self.pref("black3DArrowheads")
				blackArrowheads = self.pref("blackArrowheads")
				whiteShapes = self.pref("whiteShapes")
				blackShapes = self.pref("blackShapes")
				whiteLargeSquare = self.pref("whiteLargeSquare")
				blackLargeSquare = self.pref("blackLargeSquare")
				propellor = self.pref("propellor")
				viewdataSquare = self.pref("viewdataSquare")
				servicemarkTel = self.pref("servicemarkTel")
				careofCadauna = self.pref("careofCadauna")

				stroke = self.prefInt("stroke")
				height = self.prefInt("height")
				belowBase = self.prefInt("belowBase") / 100.0
				sidebearing = self.prefInt("sidebearing")

				disrespectItalicAngle = self.pref("disrespectItalicAngle")
				overwriteExistingGlyphs = self.pref("overwriteExistingGlyphs")
				openTab = self.pref("openTab")
				reuseTab = self.pref("reuseTab")

				trianglePath = triangleCoordsForSide(height)
				propellorPath = propellorCoordsForHeight(height)
				optionPath = optionCoordsForHeight(height)
				shiftPath = shiftCoordsForHeight(height)
				diamondPath = diamondCoordsForHeight(height)
				squarePath = squareCoordsForSide(height)
				viewdataSquarePath = hashtagCoordsForHeight(height)
				circlePath = circleCoordsForHeight(height)
				arrowheadPath = arrowheadCoordsForSide(height)
				arrowhead3DPath = arrowhead3DCoordsForSide(height)

				processedGlyphs = []

				if whiteTriangles:
					triangleInfo = (
						{
							"name": "upWhiteTriangle",
							"rotation": 0
						},
						{
							"name": "rightWhiteTriangle",
							"rotation": -90
						},
						{
							"name": "downWhiteTriangle",
							"rotation": 180
						},
						{
							"name": "leftWhiteTriangle",
							"rotation": 90
						},
					)
					for shape in triangleInfo:
						glyphName = shape["name"]
						rotation = shape["rotation"]
						if createGlyph(
							thisFont,
							glyphName,
							trianglePath,
							statusLine=self.setStatus,
							scaleFactor=0.95,
							rotation=rotation,
							overwrite=overwriteExistingGlyphs,
							fill=False,
							stroke=stroke,
							belowBase=belowBase,
							sidebearing=sidebearing,
							setMetricsKeys=(not disrespectItalicAngle)
						):
							processedGlyphs.append(glyphName)

				if blackTriangles:
					triangleInfo = (
						{
							"name": "upBlackTriangle",
							"rotation": 0
						},
						{
							"name": "rightBlackTriangle",
							"rotation": -90
						},
						{
							"name": "downBlackTriangle",
							"rotation": 180
						},
						{
							"name": "leftBlackTriangle",
							"rotation": 90
						},
					)
					for shape in triangleInfo:
						glyphName = shape["name"]
						rotation = shape["rotation"]
						if createGlyph(
							thisFont,
							glyphName,
							trianglePath,
							statusLine=self.setStatus,
							scaleFactor=0.95,
							rotation=rotation,
							overwrite=overwriteExistingGlyphs,
							fill=True,
							belowBase=belowBase,
							sidebearing=sidebearing,
							setMetricsKeys=(not disrespectItalicAngle)
						):
							processedGlyphs.append(glyphName)

				if blackArrowheads:
					triangleInfo = (
						{
							"name": "blackUpEquilateralArrowhead",
							"rotation": 0
						},
						{
							"name": "blackRightEquilateralArrowhead",
							"rotation": -90
						},
						{
							"name": "blackDownEquilateralArrowhead",
							"rotation": 180
						},
						{
							"name": "blackLeftEquilateralArrowhead",
							"rotation": 90
						},
					)
					for shape in triangleInfo:
						glyphName = shape["name"]
						rotation = shape["rotation"]
						if createGlyph(
							thisFont,
							glyphName,
							arrowheadPath,
							statusLine=self.setStatus,
							scaleFactor=0.95,
							rotation=rotation,
							overwrite=overwriteExistingGlyphs,
							fill=True,
							belowBase=belowBase,
							sidebearing=sidebearing,
							setMetricsKeys=(not disrespectItalicAngle)
						):
							processedGlyphs.append(glyphName)

				if black3DArrowheads:
					triangleInfo = (
						{
							"name": "threeDRightLightedUpEquilateralArrowhead",
							"rotation": 0
						},
						{
							"name": "threeDTopLightedRightEquilateralArrowhead",
							"rotation": -90
						},
						{
							"name": "threeDLeftLightedDownEquilateralArrowhead",
							"rotation": 180
						},
						{
							"name": "threeDTopLightedLeftEquilateralArrowhead",
							"rotation": 90
						},
					)
					for shape in triangleInfo:
						glyphName = shape["name"]
						rotation = shape["rotation"]
						if createGlyph(
							thisFont,
							glyphName,
							arrowhead3DPath,
							statusLine=self.setStatus,
							scaleFactor=0.95,
							rotation=rotation,
							overwrite=overwriteExistingGlyphs,
							fill=False,
							belowBase=belowBase,
							sidebearing=sidebearing,
							setMetricsKeys=(not disrespectItalicAngle)
						):
							processedGlyphs.append(glyphName)

				if whiteShapes:
					for glyphName, shapePath, shapeScale in (
						("whiteSquare", squarePath, 0.78),
						("whiteDiamond", diamondPath, 0.93),
						("whiteCircle", circlePath, 0.87),
					):
						if createGlyph(
							thisFont,
							glyphName,
							shapePath,
							statusLine=self.setStatus,
							scaleFactor=shapeScale,
							overwrite=overwriteExistingGlyphs,
							fill=False,
							stroke=stroke,
							belowBase=belowBase,
							sidebearing=sidebearing,
							setMetricsKeys=(not disrespectItalicAngle)
						):
							processedGlyphs.append(glyphName)

				if blackShapes:
					for glyphName, shapePath, shapeScale in (
						("blackSquare", squarePath, 0.78),
						("blackDiamond", diamondPath, 0.93),
						("blackCircle", circlePath, 0.87),
					):
						if createGlyph(
							thisFont,
							glyphName,
							shapePath,
							statusLine=self.setStatus,
							scaleFactor=shapeScale,
							overwrite=overwriteExistingGlyphs,
							fill=True,
							belowBase=belowBase,
							sidebearing=sidebearing,
							setMetricsKeys=(not disrespectItalicAngle)
						):
							processedGlyphs.append(glyphName)

				if whiteLargeSquare:
					glyphName = "whiteLargeSquare"
					if createGlyph(
						thisFont,
						glyphName,
						squarePath,
						statusLine=self.setStatus,
						scaleFactor=1.2,
						overwrite=overwriteExistingGlyphs,
						fill=False,
						stroke=stroke,
						belowBase=belowBase,
						sidebearing=sidebearing,
						setMetricsKeys=(not disrespectItalicAngle)
					):
						processedGlyphs.append(glyphName)

				if blackLargeSquare:
					glyphName = "blackLargeSquare"
					if createGlyph(
						thisFont,
						glyphName,
						squarePath,
						statusLine=self.setStatus,
						scaleFactor=1.2,
						overwrite=overwriteExistingGlyphs,
						fill=True,
						belowBase=belowBase,
						sidebearing=sidebearing,
						setMetricsKeys=(not disrespectItalicAngle)
					):
						processedGlyphs.append(glyphName)

				if propellor:
					propellorInfo = (
						{
							"name": "propellor",
							"path": propellorPath,
							"scale": 0.98,
							"close": True
						},
						{
							"name": "optionKey",
							"path": optionPath,
							"scale": 0.84,
							"close": False
						},
						{
							"name": "upWhiteArrow",
							"path": shiftPath,
							"scale": 1.02,
							"close": True
						},
					)
					for shape in propellorInfo:
						glyphName = shape["name"]
						path = shape["path"]
						scale = shape["scale"]
						close = shape["close"]
						if createGlyph(
							thisFont,
							glyphName,
							path,
							statusLine=self.setStatus,
							scaleFactor=scale,
							overwrite=overwriteExistingGlyphs,
							fill=False,
							stroke=stroke,
							closePath=close,
							belowBase=belowBase,
							sidebearing=sidebearing,
							setMetricsKeys=(not disrespectItalicAngle)
						):
							processedGlyphs.append(glyphName)

				if viewdataSquare:
					glyphName = "viewdataSquare"
					if createGlyph(
						thisFont,
						glyphName,
						viewdataSquarePath,
						statusLine=self.setStatus,
						scaleFactor=1.0,
						overwrite=overwriteExistingGlyphs,
						fill=False,
						stroke=stroke,
						closePath=False,
						belowBase=belowBase,
						sidebearing=sidebearing,
						setMetricsKeys=(not disrespectItalicAngle)
					):
						processedGlyphs.append(glyphName)

				if servicemarkTel:
					smtelGlyphs = {
						"servicemark": "SM",
						"telephone": "TEL",
					}
					referenceGlyph = thisFont.glyphs["M"]
					trademarkGlyph = thisFont.glyphs["trademark"]
					if not referenceGlyph or not trademarkGlyph:
						print("⚠️ SM/TEL: requires M and trademark glyphs in the font.")
					else:
						expansion = 5
						glyphsToBuild = {}
						for newGlyphName, letters in smtelGlyphs.items():
							if thisFont.glyphs[newGlyphName] and not overwriteExistingGlyphs:
								print(f"⚠️ {newGlyphName}: already exists. Skipping.")
							else:
								glyphsToBuild[newGlyphName] = letters
						if glyphsToBuild:
							thisFont.disableUpdateInterface()
							try:
								for newGlyphName, letters in glyphsToBuild.items():
									self.setStatus(f"\U0001f520 {newGlyphName}")
									newGlyph = thisFont.glyphs[newGlyphName]
									if not newGlyph:
										newGlyph = newGlyphWithName(newGlyphName)
										thisFont.glyphs.append(newGlyph)
										print(f"🔣 {newGlyphName} created.")
									else:
										print(f"🔣 {newGlyphName}: exists. Overwriting.")
									newGlyph.leftKerningGroup = trademarkGlyph.leftKerningGroup
									newGlyph.rightKerningGroup = trademarkGlyph.rightKerningGroup
									processedGlyphs.append(newGlyphName)
								for thisMaster in thisFont.masters:
									tmLayer = trademarkGlyph.layers[thisMaster.id]
									smallscale = tmLayer.bounds.size.height - 2 * expansion
									largescale = referenceGlyph.layers[thisMaster.id].bounds.size.height
									scale = smallscale / largescale
									upshift = tmLayer.bounds.origin.y + expansion
									measureLayer = tmLayer.copyDecomposedLayer()
									measureLayer.removeOverlap()
									distance = measureLayer.paths[1].bounds.origin.x - (measureLayer.paths[0].bounds.origin.x + measureLayer.paths[0].bounds.size.width)
									for newGlyphName, letters in glyphsToBuild.items():
										newGlyph = thisFont.glyphs[newGlyphName]
										newLayer = newGlyph.layers[thisMaster.id]
										newLayer.clear()
										for i, letter in enumerate(letters):
											letterComp = GSComponent(letter)
											newLayer.shapes.append(letterComp)
											letterComp.disableAlignment = True
											scaleDown = transform(scale=scale).transformStruct()
											letterComp.applyTransform(scaleDown)
											if i > 0:
												prevComp = newLayer.components[i - 1]
												newOrigin = prevComp.bounds.origin.x + prevComp.bounds.size.width + distance + 2 * expansion
												currentOrigin = letterComp.bounds.origin.x
												shiftRight = transform(shiftX=(newOrigin - currentOrigin)).transformStruct()
												letterComp.applyTransform(shiftRight)
										newLayer.decomposeComponents()
										newLayer.anchors = None
										shiftUp = transform(shiftY=upshift).transformStruct()
										newLayer.applyTransform(shiftUp)
										offsetLayer(newLayer, expansion)
										newLayer.LSB = tmLayer.LSB
										newLayer.RSB = tmLayer.RSB
										print(f"\t✅ Layer: {thisMaster.name}")
							finally:
								thisFont.enableUpdateInterface()

				if careofCadauna:
					self.setStatus("\U0001f520 careof, cadauna")
					thisFont.disableUpdateInterface()
					try:
						processedGlyphs.extend(buildCareofCadauna(thisFont, overwrite=overwriteExistingGlyphs))
					finally:
						thisFont.enableUpdateInterface()
						if thisFont.currentTab:  # update the Edit view, which draws the changed content live
							thisFont.currentTab.redraw()
							thisFont.currentTab.reflow()

				# Final report:
				Glyphs.showNotification(
					f"{thisFont.familyName}: Done",
					f"Build Rare Symbols: (re)created {len(processedGlyphs)} glyph{'' if len(processedGlyphs) == 1 else 's'}. Details in Macro Window.",
				)
				print("\nDone.")
				self.setStatus(f"\u2705 (Re)created {len(processedGlyphs)} glyph{'' if len(processedGlyphs) == 1 else 's'}.")

				if openTab and processedGlyphs:
					tabText = "/" + "/".join(processedGlyphs)
					tab = thisFont.currentTab
					if not reuseTab or not tab:
						tab = thisFont.newTab(tabText)
					else:
						tab.text = tabText

		except Exception as e:
			# brings macro window to front and reports error:
			self.setStatus("\u274c Error. See Macro Window.")
			Glyphs.showMacroWindow()
			print(f"Build Rare Symbols Error: {e}")
			print(traceback.format_exc())


BuildCirclesSquaresTriangles()
