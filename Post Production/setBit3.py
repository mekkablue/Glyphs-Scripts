"""
Sets or clears bits 3 (‘integer scaling’) and 13 (‘ClearType’) of head.flags, with fontTools.

python3 setBit3.py -h                  ... help
python3 setBit3.py *.ttf               ... set both bits in all TTFs in current dir
python3 setBit3.py -b 0 -c 1 f.ttf     ... clear bit 3, set bit 13
"""

from argparse import ArgumentParser
from fontTools.ttLib import TTFont

INTEGER_SCALING_BIT = 3
CLEARTYPE_BIT = 13


def setHeadFlagBits(font, integerScaling=1, clearType=1):
	"""Sets (1) or clears (0) the two bits in head.flags."""
	head = font["head"]
	for bit, value in ((INTEGER_SCALING_BIT, integerScaling), (CLEARTYPE_BIT, clearType)):
		if value:
			head.flags |= 1 << bit
		else:
			head.flags &= ~(1 << bit)


def main():
	parser = ArgumentParser(description="Modify head.flags bits 3 and 13 in OpenType fonts.")
	parser.add_argument("fonts", nargs="+", help="Input font files.")
	parser.add_argument("-b", "--bit3", type=int, choices=[0, 1], default=1, help="Set bit 3 ‘integer scaling’ value (0 or 1, default=1).")
	parser.add_argument("-c", "--bit13", type=int, choices=[0, 1], default=1, help="Set bit 13 ‘ClearType’ value (0 or 1, default=1).")
	parser.add_argument("-o", "--output", help="Output file, for a single input font only. Default: overwrite the input file.")
	args = parser.parse_args()
	if args.output and len(args.fonts) > 1:
		parser.error("--output only works with a single input font.")

	for fontPath in args.fonts:
		font = TTFont(fontPath)
		setHeadFlagBits(font, args.bit3, args.bit13)
		outputPath = args.output or fontPath
		font.save(outputPath)
		print(f"✅ Updated bit3={args.bit3}, bit13={args.bit13} in {fontPath}" + (f" → {outputPath}" if outputPath != fontPath else ""))


if __name__ == "__main__":
	main()
