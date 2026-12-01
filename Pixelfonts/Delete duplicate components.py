# MenuTitle: Delete Duplicate Components
__doc__ = """
Delete components of the same base glyph and in the same position. Useful for accidental double placements.
"""

from GlyphsApp import Glyphs, GSComponent, Message

def process(thisLayer):
	for i in range(len(thisLayer.shapes)-1, 0, -1):
		shape = thisLayer.shapes[i]
		if not isinstance(shape, GSComponent):
			continue
		for j in range(i-1, -1, -1):
			otherShape = thisLayer.shapes[j]
			if not isinstance(otherShape, GSComponent):
				continue
			areSameComponent = shape.componentName == otherShape.componentName
			areInSameSpot = shape.position == otherShape.position
			if areInSameSpot and areSameComponent:
				del thisLayer.shapes[i]
				break


Glyphs.clearLog()  # clears log in Macro window
thisFont = Glyphs.font  # frontmost font
if thisFont:
	selectedLayers = thisFont.selectedLayers  # active layers of selected glyphs

	print(f"Deleting duplicate components in {thisFont.familyName}...\n")
	thisFont.disableUpdateInterface()  # suppresses UI updates in Font View
	try:
		for thisLayer in set(selectedLayers):
			thisGlyph = thisLayer.parent
			print(f"🔠 {thisGlyph.name}, layer ‘{thisLayer.name}’")
			thisGlyph.beginUndo()  # begin undo grouping
			try:
				process(thisLayer)
			finally:
				thisGlyph.endUndo()  # end undo grouping
		print("\n✅ Done.")
	except Exception as e:
		Glyphs.showMacroWindow()
		print("\n⚠️ Error in script: Delete Duplicate Components\n")
		import traceback
		print(traceback.format_exc())
		print()
		raise e
	finally:
		thisFont.enableUpdateInterface()  # re-enables UI updates in Font View
		if thisFont.currentTab:  # update the Edit view, which draws the changed content live
			thisFont.currentTab.redraw()
			thisFont.currentTab.reflow()
else:
	Message(title="No Font Open", message="The script requires a font. Open a font and run the script again.", OKButton=None)
