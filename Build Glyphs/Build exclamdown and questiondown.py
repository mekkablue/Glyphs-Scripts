# MenuTitle: Build exclamdown and questiondown
__doc__ = """
Builds inverted Spanish punctuation ¡¿ for mixed and upper case. Hold down COMMAND and SHIFT for all open fonts.
"""

from AppKit import NSEvent, NSEventModifierFlagShift, NSEventModifierFlagCommand
from GlyphsApp import Glyphs, GSComponent, Message
from mekkablue import newGlyphWithName, fontFileName

invertedGlyphNames = (
	"exclamdown",
	"questiondown",
	"exclamdown.case",
	"questiondown.case",
	"exclamdown.c2sc",
	"questiondown.c2sc",
	"exclamdown.c2pc",
	"questiondown.c2pc",
	"exclamdown.sc",
	"questiondown.sc",
	"exclamdown.pc",
	"questiondown.pc",
)


keysPressed = NSEvent.modifierFlags()
shiftKeyPressed = keysPressed & NSEventModifierFlagShift == NSEventModifierFlagShift
commandKeyPressed = keysPressed & NSEventModifierFlagCommand == NSEventModifierFlagCommand

verbose = False

Glyphs.clearLog()  # clears log in Macro window
print("Building Spanish inverted punctuation:\n")

if commandKeyPressed and shiftKeyPressed:
	theseFonts = Glyphs.fonts
else:
	theseFonts = [Glyphs.font]

if None in theseFonts:
	Message(title="No Font Open", message="This script requires a font. Open a font source and try again.", OKButton=None)
	raise SystemExit

for thisFont in theseFonts:
	print(f"📄 {fontFileName(thisFont)}")
	print()

	thisFont.disableUpdateInterface()  # suppresses UI updates in Font View
	try:
		tabText = ""

		for invertedName in invertedGlyphNames:
			# determine original glyph for component:
			uprightName = invertedName[:invertedName.find("down")]
			if "." in invertedName:
				invertedParticles = invertedName.split(".")
				# adds suffix if necessary:
				if "case" not in invertedParticles[1:]:
					uprightName = ".".join([uprightName] + invertedParticles[1:])

			# if upright exists, build inverted mark:
			uprightGlyph = thisFont.glyphs[uprightName]
			if not uprightGlyph:
				if verbose:
					print(f"   🚫 {invertedName} not built, missing {uprightName} in font.")
			else:
				tabText += f"/{invertedName}"
				invertedGlyph = thisFont.glyphs[invertedName]
				if not invertedGlyph:
					print(f"   ⚙️ Creating glyph {invertedName} (did not exist)")
					invertedGlyph = newGlyphWithName(invertedName)
					thisFont.glyphs.append(invertedGlyph)

				for thisMaster in thisFont.masters:
					print(f"Ⓜ️ {thisMaster.name}")
					mID = thisMaster.id

					print(f"   Backing up {invertedName} in background...")
					invertedLayer = invertedGlyph.layers[mID]
					invertedLayer.swapForegroundWithBackground()
					invertedLayer.background.decomposeComponents()
					invertedLayer.shapes = None

					print(f"   Adding component {uprightName}...")
					invertedComponent = GSComponent(uprightName)
					invertedLayer.shapes.append(invertedComponent)
					# flip:
					print(f"   Flipping component {uprightName}...")
					t = list(invertedComponent.transform)
					t[0] = -1
					t[3] = -1
					t[5] = thisMaster.topHeightForLayer_(invertedLayer)
					t = tuple(t)
					invertedComponent.applyTransform(t)
					invertedComponent.automaticAlignment = True
					invertedLayer.updateMetrics()

		if tabText:
			thisFont.newTab(tabText)
	except Exception as e:
		Glyphs.showMacroWindow()
		print("\n⚠️ Error in script: Build exclamdown and questiondown\n")
		import traceback
		print(traceback.format_exc())
		print()
		raise e
	finally:
		thisFont.enableUpdateInterface()  # re-enables UI updates in Font View
		if thisFont.currentTab:  # update the Edit view, which draws the changed content live
			thisFont.currentTab.redraw()
			thisFont.currentTab.reflow()
		print()
