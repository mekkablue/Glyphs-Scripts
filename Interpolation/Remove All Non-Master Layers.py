# MenuTitle: Remove All Non-Master Layers
# -*- coding: utf-8 -*-
from __future__ import division, print_function, unicode_literals
__doc__ = """
Goes through selected glyphs and deletes all glyph layers which are not a Master, Bracket or Brace layer.
"""

from GlyphsApp import Glyphs

Font = Glyphs.font


def process(thisGlyph):
	count = 0
	numberOfLayers = len(thisGlyph.layers)
	for i in range(numberOfLayers)[::-1]:
		thisLayer = thisGlyph.layers[i]
		if not thisLayer.isMasterLayer and not thisLayer.isSpecialLayer:
			thisLayerShouldBeRemoved = True
			if thisLayerShouldBeRemoved:
				count += 1
				del thisGlyph.layers[i]
	return count


if Font is None:
	print("⚠️ No font open.")
else:
	selectedLayers = Font.selectedLayers
	Glyphs.clearLog()  # clears macro window log

	excludedGlyphNameBeginnings = ("_smart", "_part")
	for thisLayer in selectedLayers:
		thisGlyph = thisLayer.parent
		thisGlyphName = thisGlyph.name

		nameIsAnException = False
		for prefix in excludedGlyphNameBeginnings:
			if thisGlyphName.startswith(prefix):
				nameIsAnException = True

		if not nameIsAnException:
			# thisGlyph.beginUndo()  # undo grouping causes crashes
			count = process(thisGlyph)
			if count > 0:
				print("%s layers deleted in %s." % (count, thisGlyphName))
			# thisGlyph.endUndo()  # undo grouping causes crashes
		else:
			print("Smart layers kept in %s." % (thisGlyphName))

	if Font.currentTab:  # update the Edit view, which draws the changed content live
		Font.currentTab.redraw()
		Font.currentTab.reflow()
