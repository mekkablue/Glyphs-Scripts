"""
Adds an fvar table to static fonts, with fontTools. For an fvar without axes, use exportFixes.py --fvar.

python3 addfvar.py -h                                 ... help
python3 addfvar.py *.ttf                              ... axes wdth, wght and ital, values detected from the font
python3 addfvar.py -a wght=700 -a 'wdth=*' f.ttf       ... explicit and detected values
python3 addfvar.py -a wght=300,400,900 -o out.ttf f.ttf ... axis range min,default,max, saved as a different file
"""

from argparse import ArgumentParser
from fontTools.fontBuilder import FontBuilder
from fontTools.ttLib import TTFont

AXIS_NAMES = {
	"wght": "Weight",
	"wdth": "Width",
	"ital": "Italic",
	"slnt": "Slant",
	"opsz": "Optical Size",
}

# OS/2.usWidthClass to wdth percentage:
WIDTH_VALUES = {1: 50.0, 2: 62.5, 3: 75.0, 4: 87.5, 5: 100.0, 6: 112.5, 7: 125.0, 8: 150.0, 9: 200.0}


def nameByID(font, nameID):
	"""Windows English name table entry, or None."""
	nameRecord = font["name"].getName(nameID, 3, 1, 0x409)
	return nameRecord.toUnicode() if nameRecord else None


def detectAxisValue(font, axisTag):
	"""Reads the value of the axis from the font’s OS/2, post or size table."""
	if axisTag in ("wght", "wdth", "ital") and "OS/2" not in font:
		raise ValueError(f"No OS/2 table, cannot detect {axisTag} value.")
	if axisTag == "wght":
		return float(font["OS/2"].usWeightClass)
	if axisTag == "wdth":
		return WIDTH_VALUES.get(font["OS/2"].usWidthClass, 100.0)
	if axisTag == "ital":
		isItalic = font["OS/2"].fsSelection & 1 or ("post" in font and font["post"].italicAngle != 0)
		return 1.0 if isItalic else 0.0
	if axisTag == "slnt":
		return float(font["post"].italicAngle) if "post" in font else 0.0
	if axisTag == "opsz" and "size" in font:
		return float(font["size"].subfamilyIdentifier)
	raise ValueError(f"Cannot detect {axisTag} value.")


def parseAxes(axisStrings):
	"""Turns ['wght=*', 'wdth=75', 'opsz=8,12,20'] into {'wght': None, 'wdth': (75.0, 75.0, 75.0), 'opsz': (8.0, 12.0, 20.0)}. None means detect."""
	axes = {}
	for axisString in axisStrings:
		axisTag, _, valueString = axisString.partition("=")
		axisTag = axisTag.strip()
		if len(axisTag) != 4:
			raise ValueError(f"Axis tag must have 4 characters: ‘{axisString}’")
		if valueString.strip() == "*":
			axes[axisTag] = None
			continue
		values = [float(value) for value in valueString.split(",")]
		if len(values) == 1:
			values *= 3
		if len(values) != 3 or not values[0] <= values[1] <= values[2]:
			raise ValueError(f"Axis values must be one value, or min,default,max in ascending order: ‘{axisString}’")
		axes[axisTag] = tuple(values)
	return axes


def addFvar(font, axes, styleName=None, force=False):
	"""Adds an fvar table to a static font, with one named instance. axes: see parseAxes(). Returns True if changed."""
	if "gvar" in font or "CFF2" in font:
		raise ValueError("Font has a gvar or CFF2 table, hence is not static.")
	if "fvar" in font and not force:
		raise ValueError("Font already has an fvar table. Use --force to replace it.")
	styleName = styleName or nameByID(font, 17) or nameByID(font, 2)
	if not styleName:
		raise ValueError("No style name given, and none in name IDs 17 or 2.")

	axisTuples = []
	location = {}
	for axisTag, values in axes.items():
		if values is None:
			values = (detectAxisValue(font, axisTag),) * 3
		axisTuples.append((axisTag, *values, AXIS_NAMES.get(axisTag, axisTag)))
		location[axisTag] = values[1]

	instance = {"location": location, "stylename": styleName}
	postScriptName = nameByID(font, 6)
	if postScriptName:
		instance["postscriptfontname"] = postScriptName
	FontBuilder(font=font).setupFvar(axisTuples, [instance])
	return True


def main():
	parser = ArgumentParser(description="Adds an fvar table with one named instance to static fonts.")
	parser.add_argument("fonts", nargs="+", metavar="font", help="Any number of TTF, OTF, WOFF or WOFF2 files.")
	parser.add_argument("-a", "--axis", action="append", metavar="AXIS", help="tag=value, tag=min,default,max, or tag=* to detect the value from OS/2 (wght, wdth, ital), post (slnt, ital) or size (opsz). Repeat for more axes. Default: wdth=*, wght=*, ital=*.")
	parser.add_argument("-s", "--style", help="Style name of the instance. Default: name ID 17 or 2.")
	parser.add_argument("-o", "--output", help="Output file, for a single input font only. Default: overwrite the input file.")
	parser.add_argument("-f", "--force", action="store_true", help="Replace an existing fvar table.")
	args = parser.parse_args()
	if args.output and len(args.fonts) > 1:
		parser.error("--output only works with a single input font.")

	try:
		axes = parseAxes(args.axis or ["wdth=*", "wght=*", "ital=*"])
	except ValueError as error:
		parser.error(str(error))

	changedCount = 0
	for fontPath in args.fonts:
		print(f"📄 {fontPath}")
		font = TTFont(fontPath)
		try:
			addFvar(font, axes, args.style, args.force)
		except ValueError as error:
			print(f"\t⚠️ {error} Skipping.")
			continue
		outputPath = args.output or fontPath
		font.save(outputPath, reorderTables=False)
		changedCount += 1
		print(f"\t💾 Saved {outputPath}")
	print(f"\n✅ Done. Added fvar to {changedCount} of {len(args.fonts)} files.\n")


if __name__ == "__main__":
	main()
