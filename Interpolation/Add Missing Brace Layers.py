# MenuTitle: Add Missing Brace Layers
__doc__ = """
Complete the rectangular setup necessary for OTVAR exports.
"""

from itertools import product
from copy import copy as copy
from GlyphsApp import Glyphs, GSLayer


def addMissingHeightWidth(g, f):
	currentSpots = []
	layerDict = {}
	for layer in g.layers:
		if layer.attributes and layer.attributes["coordinates"]:
			coords = layer.attributes["coordinates"]
			key = layer.associatedMasterId
			if key in layerDict.keys():
				layerDict[key].append(coords)
			else:
				layerDict[key] = [coords]
			if coords not in currentSpots:
				currentSpots.append(coords)
	for spot in currentSpots:
		for m in f.masters:
			mID = m.id
			if mID in layerDict.keys() and spot in layerDict[mID]:
				continue
			braceLayer = copy(g.layers[mID])
			braceLayer.attributes["coordinates"] = spot
			braceLayer.associatedMasterId = mID
			g.layers.append(braceLayer)

			print(f"🔤 {g.name}: added height={spot['hght']} width={spot['wdth']} for {m.name}")


def addMissingBraceLayers(g, f):
	currentSpots = []
	for layer in g.layers:
		if layer.isMasterLayer:
			master = layer.master
			currentSpots.append(tuple(master.axisInternalValueValueForId_(axis.axisId) for axis in f.axes))
		elif layer.isSpecialLayer and layer.attributes["coordinates"]:
			coords = dict(layer.attributes["coordinates"])
			if not any(axis.axisId in coords for axis in f.axes):
				continue  # not positioned along the font's axes (e.g. smart glyph layer)
			# an axis missing in the brace layer takes the value of its associated master:
			master = f.masters[layer.associatedMasterId]
			axisValues = tuple(
				float(coords[axis.axisId]) if axis.axisId in coords else float(master.axisInternalValueValueForId_(axis.axisId)) for axis in f.axes
			)
			currentSpots.append(axisValues)

	allCoordsPerAxis = []
	for i in range(len(f.axes)):
		axisList = []
		for spot in currentSpots:
			axisList.append(spot[i])
		allCoordsPerAxis.append(set(axisList))

	missingSpots = [layer for layer in product(*allCoordsPerAxis) if layer not in currentSpots]
	for missingSpot in missingSpots:
		braceLayer = GSLayer()
		g.layers.append(braceLayer)
		axisIDs = [axis.axisId for axis in f.axes]
		braceLayer.attributes["coordinates"] = {}
		for axisID, axisValue in zip(axisIDs, missingSpot):
			braceLayer.attributes["coordinates"][axisID] = axisValue
		braceLayer.reinterpolate()
		print(f"🔤 {g.name}: added brace layer at {', '.join([str(int(s)) for s in missingSpot])}")


thisFont = Glyphs.font  # frontmost font
Glyphs.clearLog()  # clears log in Macro window

if thisFont is None:
	print("⚠️ No font open.")
else:
	selectedLayers = thisFont.selectedLayers  # active layers of selected glyphs

	print("Adding missing brace layers...")
	for i, axis in enumerate(thisFont.axes):
		print(f"Axis {i + 1}: {axis.axisTag}, {axis.name}")
	print()

	thisFont.disableUpdateInterface()  # suppresses UI updates in Font View
	try:
		for thisLayer in selectedLayers:
			thisGlyph = thisLayer.parent
			# beginUndo() raises an AttributeError if the glyph has no undo manager:
			hasUndoManager = thisGlyph.undoManager() is not None
			if hasUndoManager:
				thisGlyph.beginUndo()  # begin undo grouping
			try:
				if thisGlyph.category == "Corner":
					addMissingHeightWidth(thisGlyph, thisFont)
				else:
					addMissingBraceLayers(thisGlyph, thisFont)
				print()
			finally:
				if hasUndoManager:
					thisGlyph.endUndo()  # end undo grouping
	except Exception as e:
		Glyphs.showMacroWindow()
		print("\n⚠️ Error in script: Add Missing Brace Layers\n")
		import traceback
		print(traceback.format_exc())
		print()
		raise e
	finally:
		print("Done.")
		thisFont.enableUpdateInterface()  # re-enables UI updates in Font View
		if thisFont.currentTab:  # update the Edit view, which draws the changed content live
			thisFont.currentTab.redraw()
			thisFont.currentTab.reflow()
