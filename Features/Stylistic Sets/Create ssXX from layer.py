# MenuTitle: Create .ssXX Glyph from Current Layer
__doc__ = """
Takes the currently opened layers and creates new glyphs with the first available .ssXX ending. It marks the new glyph blue, and (in a multiple-master file) all other, unprocessed master layers orange.
"""

from GlyphsApp import Glyphs
from mekkablue import newGlyphWithName

thisFont = Glyphs.font
allGlyphNames = [x.name for x in thisFont.glyphs] if thisFont else []
selectedLayers = thisFont.selectedLayers if thisFont else []


def findSuffix(glyphName):
	nameIsFree = False
	ssNumber = 0

	while nameIsFree is False:
		ssNumber += 1
		targetSuffix = ".ss%.2d" % ssNumber
		targetGlyphName = glyphName + targetSuffix
		if allGlyphNames.count(targetGlyphName) == 0:
			nameIsFree = True

	return targetSuffix


def process(sourceLayer):
	# find suffix
	sourceGlyph = sourceLayer.parent
	sourceGlyphName = sourceGlyph.name
	targetSuffix = findSuffix(sourceGlyphName)

	# append suffix, create glyph:
	targetGlyphName = sourceGlyphName + targetSuffix
	targetGlyph = newGlyphWithName(targetGlyphName)
	thisFont.glyphs.append(targetGlyph)
	targetGlyph.setColorIndex_(6)

	# copy original layer into respective master of new glyph:
	sourceMasterID = sourceLayer.associatedMasterId
	layerCopy = sourceLayer.copy()
	targetGlyph.layers[sourceMasterID] = layerCopy

	# copy other master layers into target layers:
	for thisMasterID in [m.id for m in thisFont.masters if m.id != sourceMasterID]:
		targetGlyph.layers[thisMasterID] = sourceGlyph.layers[thisMasterID].copy()
		targetGlyph.layers[thisMasterID].setColorIndex_(1)

	try:
		# add new glyph to tab:
		if thisFont.currentText:
			thisFont.currentText = "%s/%s" % (thisFont.currentText, targetGlyphName)
	except Exception as e:
		print(e)
		import traceback
		print(traceback.format_exc())

	print("Created %s" % targetGlyphName)


if not thisFont:
	print("Please open a font first.")
for thisLayer in selectedLayers:
	process(thisLayer)

if thisFont and thisFont.currentTab:  # update the Edit view, which draws the changed content live
	thisFont.currentTab.redraw()
	thisFont.currentTab.reflow()
