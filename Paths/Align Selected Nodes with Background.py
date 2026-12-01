# MenuTitle: Align Selected Nodes with Background
__doc__ = """
Align selected nodes with the nearest background node unless it is already taken by a previously moved node.
"""

from GlyphsApp import Glyphs


def alignNodeWithNodeInOtherLayer(thisNode, otherLayer, tolerance=5, maxTolerance=80, alreadyTaken=()):
	while tolerance < maxTolerance:
		if Glyphs.versionNumber >= 3:
			nearestNode = otherLayer.nodeAtPoint_excludeNodes_traverseComponents_ignoreLocked_tolerance_(thisNode.position, None, False, True, tolerance)
		else:
			nearestNode = otherLayer.nodeAtPoint_excludeNodes_traversComponents_tollerance_(thisNode.position, None, False, tolerance)

		if nearestNode and (thisNode.type == nearestNode.type) and (nearestNode.position not in alreadyTaken):
			thisNode.position = nearestNode.position
			return True
		# else:
		# 	print tolerance
		# 	if nearestNode:
		# 		print "Type:", thisNode.type, nearestNode.type
		# 		print "Pos:", thisNode.position, nearestNode.position
		# 	else:
		# 		print "no Node", otherLayer.paths[0].nodes
		tolerance += 5
	return False


def anchorWithNameFromAnchorList(anchorName, referenceAnchors):
	for thisAnchor in referenceAnchors:
		if thisAnchor.name == anchorName:
			return thisAnchor
	return None


def syncAnchorPositionWithBackground(theseAnchorNames, thisLayer):
	# collect background anchors
	otherAnchorDict = {}
	for otherAnchor in thisLayer.background.anchorsTraversingComponents():
		otherAnchorDict[otherAnchor.name] = otherAnchor.position

	# move anchors in foreground
	if not otherAnchorDict:
		print("Anchors: could not find any anchors in components.")
		return 0
	else:
		count = 0
		for thisAnchorName in theseAnchorNames:
			otherAnchorPosition = otherAnchorDict.get(thisAnchorName)
			if otherAnchorPosition is not None:
				thisAnchor = thisLayer.anchors[thisAnchorName]
				thisAnchor.position = otherAnchorPosition
				count += 1
		return count


def process(thisLayer):
	backgroundBackup = thisLayer.background.copy()
	for backgroundComponent in list(thisLayer.background.components):
		thisLayer.background.decomposeComponent_doAnchors_doHints_(backgroundComponent, False, False)

	alignedNodeCount = 0
	selectedNodeCount = 0
	appliedPositions = []

	for thisPath in thisLayer.paths:
		for thisNode in thisPath.nodes:
			if thisNode.selected:
				selectedNodeCount += 1
				if alignNodeWithNodeInOtherLayer(thisNode, thisLayer.background, alreadyTaken=appliedPositions):
					alignedNodeCount += 1
					appliedPositions.append(thisNode.position)

	thisLayer.background = backgroundBackup

	anchorsToAlign = []
	numberOfAnchorsMoved = 0
	for thisAnchor in thisLayer.anchors:
		if thisAnchor.selected:
			anchorsToAlign.append(thisAnchor.name)
	if anchorsToAlign:
		numberOfAnchorsMoved = syncAnchorPositionWithBackground(anchorsToAlign, thisLayer)

	return selectedNodeCount, alignedNodeCount, numberOfAnchorsMoved


thisFont = Glyphs.font  # frontmost font
Glyphs.clearLog()  # clears log in Macro window

if thisFont is None:
	print("⚠️ No font open.")
else:
	selectedLayers = thisFont.selectedLayers  # active layers of selected glyphs

	thisFont.disableUpdateInterface()  # suppresses UI updates in Font View
	try:
		for thisLayer in selectedLayers:
			thisGlyph = thisLayer.parent
			# thisGlyph.beginUndo()  # undo grouping causes crashes
			selected, aligned, numberOfAnchorsMoved = process(thisLayer)
			print("%s: aligned %i of %i selected nodes" % (thisGlyph.name, aligned, selected))
			print("%s: aligned %i of %i anchors." % (thisGlyph.name, numberOfAnchorsMoved, len(thisLayer.anchors)))
			# thisGlyph.endUndo()  # undo grouping causes crashes
	except Exception as e:
		Glyphs.showMacroWindow()
		print("\n⚠️ Script Error:\n")
		import traceback
		print(traceback.format_exc())
		print()
		raise e
	finally:
		thisFont.enableUpdateInterface()  # re-enables UI updates in Font View
		if thisFont.currentTab:  # update the Edit view, which draws the changed content live
			thisFont.currentTab.redraw()
			thisFont.currentTab.reflow()
