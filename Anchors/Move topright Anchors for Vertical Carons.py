# MenuTitle: Move Vertical Caron Anchors to x-Height Intersection
# -*- coding: utf-8 -*-
from __future__ import division, print_function, unicode_literals
__doc__ = """
On all layers of selected glyphs, moves all topright and _topright anchors to the rightmost intersection of the outline with the x-height. Verbose report in Macro Window.
"""

from Foundation import NSPoint, NSMutableArray
from GlyphsApp import Glyphs

thisFont = Glyphs.font  # frontmost font
selectedLayers = thisFont.selectedLayers if thisFont else ()  # active layers of selected glyphs


def sliceIntersections(thisLayer, startPoint, endPoint):
	# the wrapper method rather than the calculateIntersectionsStartPoint_endPoint_ selector:
	# the selector takes a different number of arguments in different Glyphs versions,
	# the wrapper method passes the right ones in Glyphs 2, 3 and 4 alike
	return thisLayer.intersectionsBetweenPoints(startPoint, endPoint)


def intersectionOnXHeight(thisLayer):
	"""Returns the NSPoint of the rightmost intersection with the x-height."""
	goodMeasure = 0
	xHeight = thisLayer.master.xHeight
	if not xHeight:
		xHeight = 500  # fallback value

	originX = thisLayer.bounds.origin.x - goodMeasure
	originPoint = NSPoint(originX, xHeight)
	targetX = originX + thisLayer.bounds.size.width + goodMeasure
	targetPoint = NSPoint(targetX, xHeight)

	listOfIntersections = sliceIntersections(thisLayer, originPoint, targetPoint)

	# print("intersectionOnXHeight:", listOfIntersections, originPoint, targetPoint)  # DEBUG
	if len(listOfIntersections) > 2:  # the first and last entries are the start and end points of the slice
		# intersections are NSValues in Glyphs 3 and NSPoints in Glyphs 4, but .x/.y work in both:
		rightmostIntersection = NSPoint(listOfIntersections[-2].x, listOfIntersections[-2].y)
		return rightmostIntersection
	else:
		return None


def process(thisLayer):
	toprightAnchor = thisLayer.anchors["topright"]
	isAccent = False
	if not toprightAnchor:
		toprightAnchor = thisLayer.anchors["_topright"]
		isAccent = True

	# xHeight = thisLayer.master.xHeight

	if toprightAnchor:
		xHeightOutlineIntersection = intersectionOnXHeight(thisLayer)
		if xHeightOutlineIntersection:
			if isAccent:
				xHeightOutlineIntersection.x = 0.0
			toprightAnchor.position = xHeightOutlineIntersection
			print("  ✅ %s: moved %s to %.1f, %.1f." % (thisLayer.name, toprightAnchor.name, toprightAnchor.x, toprightAnchor.y))

			# selects anchor on thisLayer:
			itemsToBeSelected = NSMutableArray.arrayWithObject_(toprightAnchor)
			thisLayer.setSelection_(itemsToBeSelected)
		else:
			# put it on the x-height, at least:
			xHeight = thisLayer.master.xHeight or 500
			toprightAnchor.y = xHeight
			print("  ⚠️ %s: moved %s to xHeight. No outline intersection on x-height." % (thisLayer.name, toprightAnchor.name))
	else:
		print("  ❓ %s: no anchor topright or _topright found." % thisLayer.name)


if thisFont:
	try:
		thisFont.disableUpdateInterface()  # suppresses UI updates in Font View

		Glyphs.clearLog()  # clears macro window log
		print("Move vertical caron anchors to x-height intersection:")

		for thisGlyph in [layer.parent for layer in selectedLayers]:
			print("\n🔠 Glyph: %s" % thisGlyph.name)
			# thisGlyph.beginUndo()  # undo grouping causes crashes
			for thisLayer in thisGlyph.layers:
				if thisLayer.isMasterLayer or thisLayer.isSpecialLayer:
					process(thisLayer)
			# thisGlyph.endUndo()  # undo grouping causes crashes

		print("\nDone.")

	except Exception as e:
		Glyphs.showMacroWindow()
		print("\n⚠️ Script Error:\n")
		print(e)
		print()
		import traceback
		print(traceback.format_exc())
	finally:
		thisFont.enableUpdateInterface()  # re-enables UI updates in Font View
		if thisFont.currentTab:  # update the Edit view, which draws the changed content live
			thisFont.currentTab.redraw()
			thisFont.currentTab.reflow()
