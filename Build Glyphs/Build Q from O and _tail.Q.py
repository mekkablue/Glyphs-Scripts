# MenuTitle: Build Q from O and _tail.Q
__doc__ = """
Run this script AFTER doing Component from Selection on the Q tail and naming it _tail.Q.
"""

from copy import copy
from GlyphsApp import Glyphs, GSComponent, Message
from mekkablue import newAnchorWithName

thisFont = Glyphs.font  # frontmost font
Oglyph = thisFont.glyphs["O"] if thisFont else None
Qglyph = thisFont.glyphs["Q"] if thisFont else None
tailGlyph = thisFont.glyphs["_tail.Q"] if thisFont else None
anchorName = "bottom"
newAnchorName = "_" + anchorName

if thisFont is None:
	Message(title="No Font Open", message="The script requires a font. Open a font and run the script again.", OKButton=None)
elif not Oglyph or not Qglyph or not tailGlyph:
	Message(title="Missing glyphs", message="For this script, you need ‘O’, ‘Q’ and ‘_tail.Q’ in your font.", OKButton=None)
else:
	# del thisFont.glyphs["Q"]
	# thisFont.newGlyphWithName_("O+_tail.Q=Q")
	for thisLayer in tailGlyph.layers:
		thisMaster = thisLayer.associatedFontMaster()
		masterID = thisMaster.id

		# if necessary, add anchors to _tail.Q
		if not thisLayer.anchors[newAnchorName]:
			oAnchor = Oglyph.layers[masterID].anchors[anchorName]
			if not oAnchor:
				print(f"⚠️ O has no ‘{anchorName}’ anchor on the layer of master ‘{thisMaster.name}’, skipping _tail.Q layer ‘{thisLayer.name}’.")
				continue
			defaultPosition = oAnchor.position
			newAnchor = newAnchorWithName(newAnchorName, defaultPosition)
			thisLayer.anchors.append(newAnchor)

		# rebuild Q from O:
		targetLayer = Qglyph.layers[masterID]
		targetLayer.clear()
		for componentName in (Oglyph.name, tailGlyph.name):
			newComponent = GSComponent(componentName)
			newComponent.automaticAlignment = True
			targetLayer.shapes.append(newComponent)

	# add special layers to _tail.Q:
	for layerIndex in range(len(Qglyph.layers) - 1, -1, -1):
		thisLayer = Qglyph.layers[layerIndex]
		if not thisLayer.isMasterLayer and thisLayer.isSpecialLayer:
			tailLayer = copy(thisLayer)

			# remove (O) components:
			for i in range(len(tailLayer.shapes) - 1, -1, -1):
				if isinstance(tailLayer.shapes[i], GSComponent):
					del tailLayer.shapes[i]

			# add anchor:
			newAnchor = newAnchorWithName(newAnchorName, Oglyph.layers[thisLayer.associatedMasterId].anchors[anchorName].position)
			tailLayer.anchors.append(newAnchor)

			# add layer to _tail.Q:
			tailGlyph.layers.append(tailLayer)

			# remove layer from Q:
			del Qglyph.layers[layerIndex]
if thisFont and thisFont.currentTab:  # update the Edit view, which draws the changed content live
	thisFont.currentTab.redraw()
	thisFont.currentTab.reflow()
