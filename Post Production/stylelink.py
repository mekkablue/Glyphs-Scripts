"""
Sets or clears the bold and italic style bits in head.macStyle and OS/2.fsSelection of TrueType or OpenType fonts, with fontTools.
With --auto, the bits are derived from the subfamily name (name ID 2): ‘Regular’, ‘Bold’, ‘Italic’ or ‘Bold Italic’.

python3 stylelink.py -h                     ... help
python3 stylelink.py -b -i f-bolditalic.ttf ... set bold and italic bits
python3 stylelink.py --auto *.ttf           ... derive the bits from name ID 2 in all TTFs in current dir
"""

from argparse import ArgumentParser
from fontTools.ttLib import TTFont

MAC_BOLD = 1 << 0  # head.macStyle bit 0
MAC_ITALIC = 1 << 1  # head.macStyle bit 1
OS2_ITALIC = 1 << 0  # OS/2.fsSelection bit 0
OS2_BOLD = 1 << 5  # OS/2.fsSelection bit 5
OS2_REGULAR = 1 << 6  # OS/2.fsSelection bit 6


def stylesFromName(font):
	"""Returns (bold, italic) as derived from name ID 2, ‘Regular’ if it is none of the four style-linked names."""
	nameRecord = font["name"].getName(2, 3, 1, 0x409) or font["name"].getName(2, 1, 0, 0)
	styleName = nameRecord.toUnicode().strip().lower() if nameRecord else font["name"].getDebugName(2).strip().lower()
	return styleName in ("bold", "bold italic"), styleName in ("italic", "bold italic")


def setStyleBits(font, bold=False, italic=False):
	"""Sets head.macStyle and the bold, italic and regular bits of OS/2.fsSelection. Returns True if anything changed."""
	macStyle = (MAC_BOLD if bold else 0) | (MAC_ITALIC if italic else 0)
	oldFsSelection = fsSelection = font["OS/2"].fsSelection
	for mask, isSet in ((OS2_BOLD, bold), (OS2_ITALIC, italic), (OS2_REGULAR, not bold and not italic)):
		fsSelection = fsSelection | mask if isSet else fsSelection & ~mask
	changed = font["head"].macStyle != macStyle or fsSelection != oldFsSelection
	font["head"].macStyle = macStyle
	font["OS/2"].fsSelection = fsSelection
	return changed


def main():
	parser = ArgumentParser(description="Set Bold/Italic/Regular style bits in font files.")
	parser.add_argument("-b", "--bold", action="store_true", help="Set bold bits.")
	parser.add_argument("-i", "--italic", action="store_true", help="Set italic bits.")
	parser.add_argument("--auto", action="store_true", help="Derive bold/italic from name ID 2.")
	parser.add_argument("fonts", nargs="+", help="Input TTF or OTF font files.")
	args = parser.parse_args()

	for fontPath in args.fonts:
		font = TTFont(fontPath)
		bold, italic = stylesFromName(font) if args.auto else (args.bold, args.italic)
		setStyleBits(font, bold=bold, italic=italic)
		font.save(fontPath)
		print(f"✅ {fontPath}: bold={bold}, italic={italic}")


if __name__ == "__main__":
	main()
