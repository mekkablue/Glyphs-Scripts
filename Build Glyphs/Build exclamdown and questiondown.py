# MenuTitle: Build exclamdown and questiondown
__doc__ = """
Builds inverted punctuation ¡¿ (and ⸘ if the font has an interrobang), also for case, small cap and petite cap variants. Hold down COMMAND and SHIFT for all open fonts.
"""

from itertools import product

from AppKit import NSEvent, NSEventModifierFlagShift, NSEventModifierFlagCommand
from Foundation import NSPoint
from GlyphsApp import Glyphs, GSComponent, GSLowercase, GSNoCase, Message
from mekkablue import newGlyphWithName, fontFileName

# inverted glyph name: upright glyph name
baseNames = {
	"exclamdown": "exclam",
	"questiondown": "question",
	"invertedinterrobang": "interrobang",
}
petiteCapSuffixes = (".pc", ".c2pc", ".pcap")
suffixes = ("", ".case", ".c2sc", ".smcp", ".sc") + petiteCapSuffixes


def petiteCapHeight(font, master, layer):
	"""
	Returns the position of the highest metric at the top of the layer's bounding box,
	or up to 4% below it (overshoot). Returns None if there is no such metric.
	"""
	bounds = layer.bounds
	top = bounds.origin.y + bounds.size.height
	candidates = []
	for metric in font.metrics:
		metricValue = master.metrics[metric.id]
		if metricValue and top * 0.96 <= metricValue.position <= top + 0.5:
			candidates.append(metricValue.position)
	return max(candidates, default=None)


def alignFlippedComponent(component, layer, uprightLayer, height):
	"""
	Activates auto-alignment. If that does not put the component at the requested height
	(e.g., Glyphs does not know the Petite Cap height), places it manually instead.
	"""
	component.automaticAlignment = True
	layer.updateMetrics()
	if abs(component.position.y - height) > 0.5:
		component.automaticAlignment = False
		component.position = NSPoint(uprightLayer.width, height)
		layer.width = uprightLayer.width


def flippingHeight(font, master, suffix, uprightGlyph, invertedLayer):
	"""
	Returns the height at which the component needs to be placed after flipping.
	"""
	if suffix in petiteCapSuffixes:
		# measure on the exclamation mark, because it usually has no overshoot:
		referenceGlyph = font.glyphs[f"exclam{suffix}"] or uprightGlyph
		referenceLayer = referenceGlyph.layers[master.id]
		height = petiteCapHeight(font, master, referenceLayer)
		if height is None:
			bounds = referenceLayer.bounds
			height = bounds.origin.y + bounds.size.height
			print(f"   ⚠️ No metric for Petite Cap height, using top of {referenceGlyph.name}: {height}")
		return height

	# take the height of exclamdown, so ⸘ lines up with ¡:
	exclamdown = font.glyphs[f"exclamdown{suffix}"]
	if exclamdown:
		return master.topHeightForLayer_(exclamdown.layers[master.id])
	return master.topHeightForLayer_(invertedLayer)


keysPressed = NSEvent.modifierFlags()
shiftKeyPressed = keysPressed & NSEventModifierFlagShift == NSEventModifierFlagShift
commandKeyPressed = keysPressed & NSEventModifierFlagCommand == NSEventModifierFlagCommand

verbose = False

Glyphs.clearLog()  # clears log in Macro window
print("Building inverted punctuation:\n")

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

		for suffix, (invertedBaseName, uprightBaseName) in product(suffixes, baseNames.items()):
			# determine original glyph for component (.case uses the unsuffixed glyph):
			invertedName = f"{invertedBaseName}{suffix}"
			uprightName = uprightBaseName if suffix == ".case" else f"{uprightBaseName}{suffix}"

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

				# Glyphs does not know the case of ⸘, and without a case, auto-alignment fails:
				if invertedBaseName == "invertedinterrobang" and invertedGlyph.case == GSNoCase:
					exclamdown = thisFont.glyphs[f"exclamdown{suffix}"]
					invertedGlyph.case = exclamdown.case if exclamdown else GSLowercase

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
					height = flippingHeight(thisFont, thisMaster, suffix, uprightGlyph, invertedLayer)
					t[5] = height
					t = tuple(t)
					invertedComponent.applyTransform(t)
					alignFlippedComponent(invertedComponent, invertedLayer, uprightGlyph.layers[mID], height)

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
