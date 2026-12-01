"""
Sets the overlap bits in the glyf table of TrueType variable fonts, with fontTools: OVERLAP_SIMPLE in the first flag of
simple glyphs, and OVERLAP_COMPOUND in the first component of composite glyphs. They tell rasterizers that contours or
components may overlap, which they need to know to render the overlaps of variable fonts correctly (e.g., in Windows and macOS). Only for TT OTVARs (.ttf, .woff, .woff2): the fonts must have glyf and gvar tables.

python3 setOverlap.py -h        ... help
python3 setOverlap.py *.ttf     ... set both bits in all TTFs in current dir
python3 setOverlap.py --simple *.ttf    ... only OVERLAP_SIMPLE
python3 setOverlap.py --compound *.ttf  ... only OVERLAP_COMPOUND
"""

from argparse import ArgumentParser
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import flagOverlapSimple, OVERLAP_COMPOUND


def missingTables(font):
	"""Returns the tables a TrueType variable font needs, but this font does not have."""
	return [tag for tag in ("glyf", "gvar") if tag not in font]


def setOverlapBits(font, simple=True, compound=True):
	"""
	With simple, sets OVERLAP_SIMPLE in the first flag of every simple glyph. With compound, sets OVERLAP_COMPOUND in the first component of every composite glyph.
	Returns the numbers of simple and composite glyphs changed. Raises ValueError if glyf or gvar are missing.
	"""
	missing = missingTables(font)
	if missing:
		raise ValueError(f"Not a TrueType variable font, no {' or '.join(missing)} table.")
	glyphTable = font["glyf"]
	simpleCount = 0
	compoundCount = 0
	for glyphName in font.getGlyphOrder():
		glyph = glyphTable[glyphName]
		if simple and glyph.numberOfContours > 0 and not glyph.flags[0] & flagOverlapSimple:
			glyph.flags[0] |= flagOverlapSimple
			simpleCount += 1
		elif compound and glyph.isComposite() and not glyph.components[0].flags & OVERLAP_COMPOUND:
			glyph.components[0].flags |= OVERLAP_COMPOUND
			compoundCount += 1
	return simpleCount, compoundCount


def main():
	parser = ArgumentParser(description="Sets OVERLAP_SIMPLE (simple glyphs) and OVERLAP_COMPOUND (composite glyphs) in the glyf table. Only for TT OTVARs (.ttf, .woff, .woff2) with glyf and gvar tables; exits with an error if a font has none of them, before changing any file.")
	parser.add_argument("fonts", nargs="+", metavar="font", help="Any number of TTF, WOFF or WOFF2 variable fonts.")
	parser.add_argument("--simple", action="store_true", help="Set only OVERLAP_SIMPLE, the first flag of simple glyphs. Default without --simple and --compound: both bits.")
	parser.add_argument("--compound", action="store_true", help="Set only OVERLAP_COMPOUND, the flag of the first component of composite glyphs. Default without --simple and --compound: both bits.")
	args = parser.parse_args()
	simple = args.simple or not args.compound  # no flag: both
	compound = args.compound or not args.simple

	fonts = {}
	for fontPath in args.fonts:
		font = TTFont(fontPath)
		missing = missingTables(font)
		if missing:
			parser.exit(1, f"❌ {fontPath}: no {' or '.join(missing)} table. This is only for TrueType variable fonts (.ttf, .woff, .woff2). No file changed.\n")
		fonts[fontPath] = font

	changedCount = 0
	for index, (fontPath, font) in enumerate(fonts.items()):
		print(f"\n📄 {index + 1}. {fontPath}")
		simpleCount, compoundCount = setOverlapBits(font, simple, compound)
		if simpleCount or compoundCount:
			font.save(fontPath, reorderTables=False)
			changedCount += 1
			print(f"\t💾 Set OVERLAP_SIMPLE in {simpleCount} simple and OVERLAP_COMPOUND in {compoundCount} composite glyphs. Saved.")
		else:
			print("\t🤷🏻‍♀️ Overlap bits already set. File left unchanged.")
	print(f"\n✅ Done. Changed {changedCount} of {len(fonts)} files.\n")


if __name__ == "__main__":
	main()
