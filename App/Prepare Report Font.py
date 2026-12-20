# MenuTitle: Prepare Report Font
__doc__ = """
Opens a lean copy of the frontmost font for bug reports: only the selected glyphs plus everything they depend on (nested components, smart components, hint-based components like _corner or _brush), with reduced features and kerning.
"""

from GlyphsApp import Glyphs

if Glyphs.versionNumber < 4.0:
	# Glyphs 3 only had the old names, renamed in Glyphs 4:
	from GlyphsApp import LTR as GSLTR, RTL as GSRTL
else:
	from GlyphsApp import GSLTR, GSRTL


def dependenciesOfGlyph(glyph):
	"""Names of all glyphs that the layers of the glyph use as components or as hint-based components."""
	names = set()
	for layer in glyph.layers:
		for component in layer.components:
			names.add(component.componentName)
		for hint in layer.hints:
			if hint.name:
				names.add(hint.name)
		background = layer.background
		if background:
			for component in background.components:
				names.add(component.componentName)
	return names


font = Glyphs.font
if font is None:
	print("⚠️ No font open.")
elif not font.selectedLayers:
	print("⚠️ No glyphs selected.")
else:
	Glyphs.clearLog()
	print("Report for Prepare Report Font\n")

	# collect the selected glyphs and, iteratively, everything they depend on (components can be nested):
	selectedNames = {layer.parent.name for layer in font.selectedLayers if layer.parent}
	keepNames = set(selectedNames)
	todo = list(selectedNames)
	while todo:
		glyphName = todo.pop()
		glyph = font.glyphs[glyphName]
		if glyph is None:
			continue
		for name in dependenciesOfGlyph(glyph):
			if name not in keepNames and font.glyphs[name] is not None:
				keepNames.add(name)
				todo.append(name)
	print(f"🔠 {len(selectedNames)} selected glyphs, {len(keepNames) - len(selectedNames)} more as dependencies.")

	# reduce a copy of the font to those glyphs:
	reportFont = font.copy()
	for index in range(len(reportFont.glyphs) - 1, -1, -1):
		if reportFont.glyphs[index].name not in keepNames:
			del reportFont.glyphs[index]

	# reduce features: regenerate automatic ones, drop manual ones that no longer compile
	reportFont.updateFeatures()
	removedFeatures = []
	for index in range(len(reportFont.features) - 1, -1, -1):
		feature = reportFont.features[index]
		if not feature.automatic and feature.hasError():
			removedFeatures.append(feature.name)
			del reportFont.features[index]
	if removedFeatures:
		print(f"🚫 Removed features with errors: {', '.join(reversed(removedFeatures))}")

	# reduce kerning to what is left:
	reportFont.cleanUpKerningForDirection_(GSLTR)
	reportFont.cleanUpKerningForDirection_(GSRTL)

	Glyphs.fonts.append(reportFont)
	print(f"✅ Report font with {len(reportFont.glyphs)} glyphs.")
	Glyphs.showNotification("Prepare Report Font", f"Opened a report font with {len(reportFont.glyphs)} glyphs.")
