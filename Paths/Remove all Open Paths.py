# MenuTitle: Remove All Open Paths
__doc__ = """
Deletes all open paths in visible layers of selected glyphs.
"""

from GlyphsApp import Glyphs

Font = Glyphs.font
selectedLayers = Font.selectedLayers if Font else []


def process(thisLayer):
	count = 0

	# thisLayer.parent.beginUndo()  # undo grouping causes crashes
	for i in range(len(thisLayer.paths))[::-1]:
		if not thisLayer.paths[i].closed:
			thisPath = thisLayer.paths[i]
			if Glyphs.versionNumber >= 3:
				index = thisLayer.shapes.index(thisPath)
				del thisLayer.shapes[index]
			else:
				del thisLayer.paths[i]
			count += 1
	# thisLayer.parent.endUndo()  # undo grouping causes crashes

	return count


if Font:
	Font.disableUpdateInterface()
	try:
		for thisLayer in selectedLayers:
			print("Removing %i open paths in %s." % (process(thisLayer), thisLayer.parent.name))
	except Exception as e:
		Glyphs.showMacroWindow()
		print("\n⚠️ Script Error:\n")
		import traceback
		print(traceback.format_exc())
		print()
		raise e
	finally:
		Font.enableUpdateInterface()  # re-enables UI updates in Font View
		if Font.currentTab:  # update the Edit view, which draws the changed content live
			Font.currentTab.redraw()
			Font.currentTab.reflow()
