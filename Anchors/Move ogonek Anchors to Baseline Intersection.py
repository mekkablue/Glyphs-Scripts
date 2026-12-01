# MenuTitle: Move ogonek Anchors to Baseline Intersection
# -*- coding: utf-8 -*-
from __future__ import division, print_function, unicode_literals
__doc__ = """
In selected glyphs, moves all ogonek and _ogonek anchors to the rightmost intersection of the outline with the baseline. Verbose report in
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


def intersectionOnBaseline(thisLayer):
	"""Returns the NSPoint of the rightmost intersection with the baseline."""
	goodMeasure = 1

	originX = thisLayer.bounds.origin.x - goodMeasure
	originPoint = NSPoint(originX, 0.0)
	targetX = originX + thisLayer.bounds.size.width + goodMeasure
	targetPoint = NSPoint(targetX, 0.0)

	intersections = sliceIntersections(thisLayer, originPoint, targetPoint)

	# print("intersectionOnBaseline:", intersections, originPoint, targetPoint)
	if len(intersections) > 2:
		# intersections are NSValues in Glyphs 3 and NSPoints in Glyphs 4, but .x/.y work in both:
		rightmostIntersection = NSPoint(intersections[-2].x, intersections[-2].y)
		return rightmostIntersection
	else:
		return None


def process(thisLayer):
	ogonekAnchor = thisLayer.anchors["ogonek"]
	if not ogonekAnchor:
		ogonekAnchor = thisLayer.anchors["_ogonek"]

	if ogonekAnchor:
		baselineOutlineIntersection = intersectionOnBaseline(thisLayer)
		if baselineOutlineIntersection:
			ogonekAnchor.position = baselineOutlineIntersection
			print("✅ Layer %s: ogonek anchor moved to %.1f, %.1f." % (thisLayer.name, ogonekAnchor.x, ogonekAnchor.y))

			# selects anchor on thisLayer:
			itemsToBeSelected = NSMutableArray.arrayWithObject_(ogonekAnchor)
			thisLayer.setSelection_(itemsToBeSelected)
		else:
			# put it on the baseline, at least:
			ogonekAnchor.y = 0
			print("⚠️ Layer %s: ogonek moved to baseline, but there is no outline intersection." % thisLayer.name)
	else:
		print("❓ Layer %s: No anchor ogonek or _ogonek found." % thisLayer.name)


if thisFont:
	thisFont.disableUpdateInterface()  # suppresses UI updates in Font View
	try:
		Glyphs.clearLog()  # clears macro window log
		print("Move ogonek anchors to baseline intersection:\n")

		for thisGlyph in [layer.parent for layer in selectedLayers]:
			print("Processing: %s" % thisGlyph.name)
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
