"""
Fixes for exported fonts, with fontTools. Run it from the terminal, or import the fixes (Fix OTVAR Export and
Fix Static Export do). Each fix takes an open fontTools TTFont, changes it in memory, and returns True if it
changed anything. The caller saves the file.

python3 exportFixes.py -h                         ... help
python3 exportFixes.py --wws --gdef *.ttf         ... apply the chosen fixes to all TTFs in current dir
python3 exportFixes.py --italic-names --elidable --normal-names normal MyFontVF.ttf
"""

from argparse import ArgumentParser
from fontTools import ttLib
from stylelink import setStyleBits
from statFixes import fixStyleLinking, setNormalNames, makeNormalValuesElidable, removeFormat1Duplicates, upgradeToRanges

# the spacing, non-combining marks that Glyphs 3.2 wrongly exports as marks in GDEF:
legacyMarks = (
	"dieresis",
	"dotaccent",
	"grave",
	"acute",
	"hungarumlaut",
	"circumflex",
	"caron",
	"breve",
	"ring",
	"tilde",
	"macron",
	"cedilla",
	"ogonek",
	"uni02BB",
)


def isTrueTypeFile(fontPath):
	"""DSIG and the empty fvar hack only apply to desktop .ttf files."""
	return fontPath.lower().endswith(".ttf")


def addEmptyDSIG(font):
	"""Adds an empty DSIG table, a hack for older versions of Windows and for passing the MyFonts tests. Returns True if changed."""
	if "DSIG" in font:
		print("\t\t🤷🏻‍♀️ Already has a DSIG table.")
		return False
	dsig = ttLib.newTable("DSIG")
	dsig.ulVersion = 1
	dsig.usFlag = 0
	dsig.usNumSigs = 0
	dsig.signatureRecords = []
	font["DSIG"] = dsig
	print("\t\t✍️ Added empty DSIG table.")
	return True


def addEmptyFvar(font, force=False):
	"""Adds an empty fvar table (no axes, no instances) to a static font. With force, replaces an existing fvar. Returns True if changed."""
	if "fvar" in font and not force:
		print("\t\t⚠️ Already has an fvar table. Skipping.")
		return False
	if "gvar" in font or "CFF2" in font:
		print("\t\t⚠️ Has a gvar or CFF2 table, hence is not static. Skipping.")
		return False
	fvar = ttLib.newTable("fvar")
	fvar.axes = []
	fvar.instances = []
	font["fvar"] = fvar
	print("\t\t🧱 Added empty fvar table.")
	return True


def fixGDEFLegacyMarks(font):
	"""Moves the legacy marks to GDEF class 1 (base glyph) and out of the mark glyph sets. Returns True if changed."""
	if "GDEF" not in font:
		print("\t\t⚠️ No GDEF table. Skipping.")
		return False

	gdef = font["GDEF"].table
	changesMade = False

	if not getattr(gdef, "MarkGlyphSetsDef", None):
		print("\t\t⚠️ No MarkGlyphSetsDef in GDEF table.")
	else:
		for coverage in gdef.MarkGlyphSetsDef.Coverage:
			for index in range(len(coverage.glyphs) - 1, -1, -1):
				glyphName = coverage.glyphs[index]
				if glyphName in legacyMarks:
					coverage.glyphs.pop(index)
					print(f"\t\t🚫 Removed {glyphName} from GDEF.MarkGlyphSetsDef")
					changesMade = True

	if not gdef.GlyphClassDef:
		print("\t\t⚠️ No GlyphClassDef in GDEF table.")
	else:
		for legacyMark in legacyMarks:
			if legacyMark in gdef.GlyphClassDef.classDefs:
				classType = gdef.GlyphClassDef.classDefs[legacyMark]
				if classType != 1:
					gdef.GlyphClassDef.classDefs[legacyMark] = 1
					print(f"\t\t👨🏻‍🔧 Switched {legacyMark} from GDEF class {classType} to 1")
					changesMade = True

	if not changesMade:
		print("\t\t🤷🏻‍♀️ GDEF needs no fix.")
	return changesMade


def fixItalicPSNames(font):
	"""Fixes double ‘Italic’ in name table entries of a variable font. Returns True if changed."""
	changesMade = False
	for nameRecord in font["name"].names:
		nameID = nameRecord.nameID
		nameValue = nameRecord.toUnicode()
		originalName = nameValue
		if nameID in (4, 6, 17):
			for oldParticle in ("Regular Italic", "RegularItalic"):
				if oldParticle in nameValue:
					nameValue = nameValue.replace(oldParticle, "Italic")
		if nameID in (3, 6) or nameID > 255:
			if "Italic-" in nameValue and nameValue.count("Italic") > 1:
				particles = nameValue.split("-")
				for index in range(1, len(particles)):
					particles[index] = particles[index].replace("Italic", "").strip()
					if len(particles[index]) == 0:
						particles[index] = "Regular"
				nameValue = "-".join(particles)
		if nameValue != originalName:
			nameRecord.string = nameValue
			changesMade = True
			print(f"\t\t📛 Changed name ID {nameID}: {originalName} → {nameValue}")
	if not changesMade:
		print("\t\t🤷🏻‍♀️ No double Italic in names.")
	return changesMade


def nameOf(font, nameID):
	"""Windows English name preferred, else the Mac one, else any record with that nameID."""
	nameTable = font["name"]
	record = nameTable.getName(nameID, 3, 1, 0x409) or nameTable.getName(nameID, 1, 0, 0)
	if record is None:
		records = [nameRecord for nameRecord in nameTable.names if nameRecord.nameID == nameID]
		record = records[0] if records else None
	return record.toUnicode().strip() if record is not None else None


def verifyStyleLinking(font):
	"""
	Derives the style-linked styles from the typographic subfamily (name ID 17, or 2 if there is no 17):
	‘Bold’ is bold, ‘Italic’ is italic, the other particles go into the style-linked family name.
	Verifies name IDs 1 and 2 (Bold Italic of ‘Foo’ → 1 ‘Foo’, 2 ‘Bold Italic’; Semibold Italic of ‘Foo’ → 1 ‘Foo Semibold’, 2 ‘Italic’),
	head.macStyle and the bold, italic and regular bits of OS/2.fsSelection, and corrects them. Returns True if changed.
	"""
	typoFamily = nameOf(font, 16)
	typoSubfamily = nameOf(font, 17)
	if not typoSubfamily:
		typoFamily = None
		typoSubfamily = nameOf(font, 2)
	if not typoSubfamily:
		print("\t\t⚠️ No name ID 17 or 2. Skipping.")
		return False

	particles = typoSubfamily.split()
	lowercaseParticles = [particle.lower() for particle in particles]
	isBold = "bold" in lowercaseParticles
	isItalic = "italic" in lowercaseParticles
	otherParticles = [particle for particle, lowercase in zip(particles, lowercaseParticles) if lowercase not in ("bold", "italic", "regular")]
	styleLinkedSubfamily = " ".join(["Bold"] * isBold + ["Italic"] * isItalic) or "Regular"
	print(f"\t\t👾 ‘{typoSubfamily}’: bold={isBold}, italic={isItalic}")

	changesMade = False

	# name IDs 1 and 2 (Windows English and Mac English records):
	expectedNames = {2: styleLinkedSubfamily}
	if typoFamily:
		expectedNames[1] = " ".join([typoFamily] + otherParticles)
	for nameRecord in font["name"].names:
		isEnglish = (nameRecord.platformID, nameRecord.platEncID, nameRecord.langID) in ((3, 1, 0x409), (1, 0, 0))
		if nameRecord.nameID in expectedNames and isEnglish and nameRecord.toUnicode() != expectedNames[nameRecord.nameID]:
			print(f"\t\t📛 Name ID {nameRecord.nameID}: ‘{nameRecord.toUnicode()}’ → ‘{expectedNames[nameRecord.nameID]}’")
			nameRecord.string = expectedNames[nameRecord.nameID]
			changesMade = True

	if setStyleBits(font, bold=isBold, italic=isItalic):
		print(f"\t\t🏛️ head.macStyle and OS/2.fsSelection style bits corrected: bold={isBold}, italic={isItalic}.")
		changesMade = True

	if not changesMade:
		print("\t\t🤷🏻‍♀️ Style linking is correct.")
	return changesMade


# WWS bit: OS/2.fsSelection bit 8
wwsBit = 1 << 8
wwsAxes = ("wght", "wdth", "slnt", "ital")

# Style particles a WWS-compliant nameID 17 may consist of, lowercased.
# Weight, width and slope names are Adobe Technote #5088, appendix A (‘Font Name Style
# Abbreviations’), see https://glyphsapp.com/learn/naming — plus the ones in use here.
# Technote weights ‘Display’ and ‘Poster’ are left out on purpose: they are optical sizes,
# and an optical size makes a font exactly not WWS compliant.
wwsWeights = (
	"black", "bold", "book", "demi", "hair", "hairline", "heavy", "laser", "lazer", "light",
	"medium", "nord", "regular", "super", "thin",
)
wwsWidths = ("compact", "compressed", "condensed", "expanded", "extended", "narrow", "normal", "wide")
wwsSlopes = ("backslant", "inclined", "italic", "kursiv", "oblique", "roman", "slanted", "sloped", "upright")
# Technote appendix A, ‘Miscellaneous (usually used to modify other styles)’. May precede another
# particle, with or without a space, e.g. Semi Condensed, Extrabold, Ultra Expanded, Demi Bold.
# ‘Demi’ is a weight as well as a modifier, so it is in both tuples (technote, appendix A, note 1).
wwsPrefixes = ("demi", "extra", "semi", "ultra")
# longest first, so that e.g. ‘hairline’ is preferred over ‘hair’ + ‘line’:
wwsParticles = tuple(sorted(wwsWeights + wwsWidths + wwsSlopes, key=len, reverse=True))


def isVariableFont(font):
	"""OTVAR: fvar and STAT, plus variable outlines (gvar for TrueType, CFF2 for CFF)."""
	return "fvar" in font and "STAT" in font and ("gvar" in font or "CFF2" in font)


def splitIntoParticles(styleName):
	"""
	Splits a spaceless, lowercased style name into WWS particles.
	Returns the list of particles, or None if the name contains anything else.
	"""
	if not styleName:
		return []
	for prefix in wwsPrefixes:
		if styleName.startswith(prefix):
			remainder = splitIntoParticles(styleName[len(prefix):])
			if remainder:  # a prefix must be followed by at least one particle, so not [] and not None
				return [prefix + remainder[0]] + remainder[1:]
	for particle in wwsParticles:
		if styleName.startswith(particle):
			remainder = splitIntoParticles(styleName[len(particle):])
			if remainder is not None:
				return [particle] + remainder
	return None


def wwsParticlesOf(styleName):
	"""The WWS particles of a style name, ignoring spaces and capitalization, or None if it is not WWS compliant."""
	if not styleName:
		return None
	return splitIntoParticles("".join(styleName.lower().split()))


def wwsBlocker(font):
	"""Returns the reason why the WWS bit must not be set in this font, or None if the font is WWS compliant."""
	if isVariableFont(font):
		axisTags = [axis.axisTag for axis in font["fvar"].axes]
		print(f"\t\t👾 Axes: {', '.join(axisTags)}")
		otherAxes = [tag for tag in axisTags if tag not in wwsAxes]
		return f"Axes beyond wght/wdth/slnt/ital: {', '.join(otherAxes)}." if otherAxes else None

	# static font: nameIDs 16/17 fall back to 1/2 if they are absent:
	typoFamily = nameOf(font, 16) or nameOf(font, 1)
	typoSubfamily = nameOf(font, 17) or nameOf(font, 2)
	wwsFamily = nameOf(font, 21)
	wwsSubfamily = nameOf(font, 22)
	print(f"\t\t👾 Typographic name: ‘{typoFamily}’ / ‘{typoSubfamily}’")
	deviatingNames = []
	if wwsFamily is not None and wwsFamily != typoFamily:
		deviatingNames.append(f"nameID 21 ‘{wwsFamily}’ ≠ nameID 16 ‘{typoFamily}’")
	if wwsSubfamily is not None and wwsSubfamily != typoSubfamily:
		deviatingNames.append(f"nameID 22 ‘{wwsSubfamily}’ ≠ nameID 17 ‘{typoSubfamily}’")
	if deviatingNames:
		return f"Separate WWS names: {'; '.join(deviatingNames)}."
	particles = wwsParticlesOf(typoSubfamily)
	if particles is None:
		return f"Subfamily ‘{typoSubfamily}’ is not made of weight/width/slope particles only."
	print(f"\t\t👍 Subfamily particles: {', '.join(particles) if particles else '(none)'}")
	if wwsFamily is not None or wwsSubfamily is not None:
		print("\t\t⚠️ nameID 21/22 are the same as 16/17. They are redundant and should be removed.")
	return None


def fixWWSBit(font):
	"""
	Sets the WWS bit (OS/2.fsSelection bit 8) wherever it belongs. In variable fonts (fvar, STAT and gvar/CFF2 present), the bit
	is set if all axes are among wght, wdth, slnt and ital. In static fonts, it is set if nameID 17 (nameID 2 if there is no 17)
	consists of weight, width and slope particles only, and no nameID 21/22 differs from nameID 16/17.
	Fonts that do not qualify are left unchanged, with a warning if the bit is set anyway. Returns True if changed.
	"""
	os2 = font["OS/2"]
	isSet = bool(os2.fsSelection & wwsBit)
	blocker = wwsBlocker(font)
	if blocker:
		print(f"\t\t🚫 {blocker} WWS bit must not be set.")
		if isSet:
			print("\t\t⚠️ WWS bit is set, though. Please check manually.")
		return False
	if isSet:
		print("\t\t🏛️ WWS bit already set.")
		return False
	os2.fsSelection |= wwsBit
	print(f"\t\t🏛️ OS/2.fsSelection WWS bit set (now {os2.fsSelection:#06x}).")
	return True


# the order in which the fixes are applied (style linking first, so that the elidable step also covers an ital entry it adds):
# (command line option, title, function taking the font and the namesMode, .ttf only)
FIXES = (
	("style_linking", "Style linking", lambda font, args: fixStyleLinking(font, setElidable=False), False),
	("normal_names", "Set names of normal axis values", lambda font, args: setNormalNames(font, ("regular", "roman", "normal").index(args.normal_names)), False),
	("elidable", "Make normal values elidable", lambda font, args: makeNormalValuesElidable(font), False),
	("remove_duplicates", "Remove Format 1 duplicates", lambda font, args: removeFormat1Duplicates(font), False),
	("ranges", "Upgrade discrete to ranges", lambda font, args: upgradeToRanges(font), False),
	("verify_style_linking", "Verify style linking (name, head, OS/2)", lambda font, args: verifyStyleLinking(font), False),
	("wws", "Fix WWS bit (OS/2.fsSelection)", lambda font, args: fixWWSBit(font), False),
	("italic_names", "Fix Italic PS names", lambda font, args: fixItalicPSNames(font), False),
	("dsig", "Add empty DSIG table", lambda font, args: addEmptyDSIG(font), True),
	("fvar", "Add empty fvar table", lambda font, args: addEmptyFvar(font, force=args.force_fvar), True),
	("gdef", "Fix GDEF class definition of legacy marks", lambda font, args: fixGDEFLegacyMarks(font), False),
)


def main():
	parser = ArgumentParser(description="Fixes exported fonts. Choose at least one fix; the files are saved only if something changed.")
	parser.add_argument("fonts", nargs="+", metavar="font", help="Any number of TTF, OTF, WOFF or WOFF2 files.")
	parser.add_argument("--style-linking", action="store_true", help="STAT: turn wght=400, ital=0 (or slnt=0) into elidable Format 3 style linking entries linking to wght=700, ital=1, slnt=min.")
	parser.add_argument("--normal-names", choices=("regular", "roman", "normal"), help="STAT: name the normal axis values (wght=400, wdth=100, all others 0). regular: Regular; roman: Roman for ital=0, Regular for the rest; normal: also Normal for wdth=100.")
	parser.add_argument("--elidable", action="store_true", help="STAT: make the normal axis values elidable (Flags=2).")
	parser.add_argument("--remove-duplicates", action="store_true", help="STAT: delete Format 1 axis values if an equivalent Format 3 exists.")
	parser.add_argument("--ranges", action="store_true", help="STAT: upgrade discrete axis values (Format 1) to ranges (Format 2) for axes with more than one value.")
	parser.add_argument("--verify-style-linking", action="store_true", help="Verify and correct name IDs 1 and 2, head.macStyle and the bold, italic and regular bits of OS/2.fsSelection, based on name IDs 16/17.")
	parser.add_argument("--wws", action="store_true", help="Set the WWS bit (OS/2.fsSelection bit 8) wherever it belongs: if a variable font has only wght, wdth, slnt and ital axes, or if the style name of a static font consists of weight, width and slope particles only. Never clears the bit; warns if it is set wrongly.")
	parser.add_argument("--italic-names", action="store_true", help="Fix double ‘Italic’ in name table entries, e.g. MyfontItalic-SemiboldItalic becomes MyfontItalic-Semibold.")
	parser.add_argument("--dsig", action="store_true", help="Add an empty DSIG table (.ttf only). A hack for older versions of Windows, and for passing the MyFonts tests; not needed otherwise.")
	parser.add_argument("--fvar", action="store_true", help="Add an empty fvar table to static fonts (.ttf only), a hack that enables OpenType features in Windows apps like PowerPoint and Word.")
	parser.add_argument("--force-fvar", action="store_true", help="With --fvar: replace an existing fvar table.")
	parser.add_argument("--gdef", action="store_true", help="Switch the legacy marks (dieresis, acute, …) to GDEF class 1 (base glyph), a fix for an export error in Glyphs 3.2.")
	args = parser.parse_args()

	activeFixes = [(title, function, ttfOnly) for option, title, function, ttfOnly in FIXES if getattr(args, option)]
	if not activeFixes:
		parser.error("choose at least one fix, see -h")

	changedCount = 0
	for index, fontPath in enumerate(args.fonts):
		print(f"\n📄 {index + 1}. {fontPath}")
		font = ttLib.TTFont(fontPath)
		changesMade = False
		for title, function, ttfOnly in activeFixes:
			if ttfOnly and not isTrueTypeFile(fontPath):
				print(f"\t⚠️ Not a .ttf file. Skipping: {title}")
				continue
			print(f"\t👾 {title}:")
			if function(font, args):
				changesMade = True
		if changesMade:
			font.save(fontPath, reorderTables=False)
			changedCount += 1
			print("\t💾 Saved.")
		else:
			print("\t🤷🏻‍♀️ No changes made. File left unchanged.")
	print(f"\n✅ Done. Changed {changedCount} of {len(args.fonts)} files.\n")


if __name__ == "__main__":
	main()
