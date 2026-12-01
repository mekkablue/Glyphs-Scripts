# encoding: utf-8

###########################################################################################################
#
#
# General Plugin
#
# Post-processes statically exported fonts (OTF, TTF, WOFF, WOFF2) and rebuilds
# name IDs 1 and 2 (RIBBI) from name IDs 16 and 17.
#
# Read the docs:
# https://github.com/schriftgestalt/GlyphsSDK/tree/master/Python%20Templates/General%20Plugin
#
#
###########################################################################################################

import objc
import os
from fontTools import ttLib
from GlyphsApp import Glyphs, DOCUMENTEXPORTED, FILE_MENU, INSTANCETYPESINGLE
from GlyphsApp.plugins import GeneralPlugin
from AppKit import NSMenuItem, NSImage

fontExtensions = (".otf", ".ttf", ".woff", ".woff2")

# name IDs
familyNameID = 1
styleNameID = 2
fullNameID = 4
typographicFamilyNameID = 16
typographicStyleNameID = 17

# words in name ID 17 that make a style Italic in RIBBI terms
italicWords = ("italic", "oblique")

# words that, in front of ‘Bold’, make a different weight (Semibold, Extra Bold, …)
boldModifiers = ("semi", "demi", "extra", "ultra", "super")

# bits in OS/2.fsSelection and head.macStyle
fsSelectionItalic = 1 << 0
fsSelectionBold = 1 << 5
fsSelectionRegular = 1 << 6
macStyleBold = 1 << 0
macStyleItalic = 1 << 1


def ribbiNames(typographicFamily, typographicStyle):
	"""
	Derives name IDs 1 and 2 from name IDs 16 and 17. Returns (familyName, styleName, isBold, isItalic).

	Name ID 2 is one of Regular, Italic, Bold, Bold Italic. Everything else in the typographic
	style name is moved into name ID 1, after the typographic family name:
		Family + Regular → Family, Regular
		Family + Italic → Family, Italic
		Family + Bold Italic → Family, Bold Italic
		Family + Medium Italic → Family Medium, Italic
		Family + Condensed Bold → Family Condensed, Bold
		Family + Semibold → Family Semibold, Regular
	"""
	words = typographicStyle.split()

	isItalic = any(word.lower() in italicWords for word in words)
	words = [word for word in words if word.lower() not in italicWords]

	isBold = False
	for index, word in enumerate(words):
		if word.lower() != "bold":
			continue
		if index > 0 and words[index - 1].lower() in boldModifiers:
			continue  # Semi Bold, Extra Bold, …
		isBold = True
		del words[index]
		break

	# Regular carries no information next to other words, and alone it is the default
	words = [word for word in words if word.lower() != "regular"]

	familyName = " ".join([typographicFamily] + words).strip()
	if isBold and isItalic:
		styleName = "Bold Italic"
	elif isBold:
		styleName = "Bold"
	elif isItalic:
		styleName = "Italic"
	else:
		styleName = "Regular"
	return familyName, styleName, isBold, isItalic


def namesByPlatform(nameTable):
	"""
	Returns {(platformID, platEncID, langID): {nameID: string}} for the name IDs we care about,
	so that every platform and language is handled on its own.
	"""
	relevantIDs = (familyNameID, styleNameID, fullNameID, typographicFamilyNameID, typographicStyleNameID)
	platforms = {}
	for nameRecord in nameTable.names:
		if nameRecord.nameID not in relevantIDs:
			continue
		key = (nameRecord.platformID, nameRecord.platEncID, nameRecord.langID)
		platforms.setdefault(key, {})[nameRecord.nameID] = nameRecord.toUnicode()
	return platforms


def styleBitWarnings(font, styleName, isBold, isItalic):
	"""Compares OS/2.fsSelection and head.macStyle with the RIBBI style and returns a list of warnings."""
	warnings = []
	expectations = []
	if "OS/2" in font:
		fsSelection = font["OS/2"].fsSelection
		expectations += [
			("OS/2 fsSelection italic", bool(fsSelection & fsSelectionItalic), isItalic),
			("OS/2 fsSelection bold", bool(fsSelection & fsSelectionBold), isBold),
			("OS/2 fsSelection regular", bool(fsSelection & fsSelectionRegular), not isBold and not isItalic),
		]
	if "head" in font:
		macStyle = font["head"].macStyle
		expectations += [
			("head macStyle italic", bool(macStyle & macStyleItalic), isItalic),
			("head macStyle bold", bool(macStyle & macStyleBold), isBold),
		]
	for bitName, isSet, shouldBeSet in expectations:
		if isSet != shouldBeSet:
			warnings.append("%s bit is %s, but ‘%s’ says it should be %s." % (
				bitName, "on" if isSet else "off", styleName, "on" if shouldBeSet else "off"
			))
	return warnings


def fixRIBBINames(font):
	"""
	Rewrites name IDs 1 and 2 of every platform/language, from name IDs 16 and 17 if the platform has them,
	otherwise from the full name (ID 4).
	Returns (changes, warnings). changes is a list of (nameID, oldString, newString) tuples,
	warnings a list of strings. Nothing is saved.
	"""
	changes = []
	warnings = []
	checkedStyleBits = False

	nameTable = font["name"]
	platforms = namesByPlatform(nameTable)
	# Windows names first, so the style bits are checked against the English name
	for platformKey, names in sorted(platforms.items(), key=lambda item: (item[0][0] != 3, item[0])):
		typographicFamily = names.get(typographicFamilyNameID)
		typographicStyle = names.get(typographicStyleNameID)
		if typographicFamily is None and typographicStyle is None:
			# no typographic names: the full name (ID 4) is all there is to derive IDs 1 and 2 from
			fullName = names.get(fullNameID)
			if not fullName:
				continue
			familyName, styleName, isBold, isItalic = ribbiNames("", fullName)
		elif not typographicFamily or not typographicStyle:
			warnings.append("platform %s has only one of name IDs 16 and 17, skipped." % (platformKey, ))
			continue
		else:
			familyName, styleName, isBold, isItalic = ribbiNames(typographicFamily, typographicStyle)

		for nameID, newString in ((familyNameID, familyName), (styleNameID, styleName)):
			oldString = names.get(nameID)
			if oldString != newString:
				nameTable.setName(newString, nameID, *platformKey)
				changes.append((nameID, oldString, newString))

		# style linking bits should agree with the new name ID 2; the bits exist only once per font
		if not checkedStyleBits:
			warnings.extend(styleBitWarnings(font, styleName, isBold, isItalic))
			checkedStyleBits = True

	return changes, warnings


def postProcessFont(fontPath):
	"""Opens an exported font, fixes name IDs 1 and 2, saves it if anything changed, and reports in the Macro Window."""
	fileName = os.path.basename(fontPath)
	font = ttLib.TTFont(fontPath)
	if "name" not in font:
		print("⚠️ Better Static Export: no name table in %s, skipped." % fileName)
		return

	changes, warnings = fixRIBBINames(font)
	if changes:
		font.save(fontPath, reorderTables=False)
		print("✅ Better Static Export: fixed %s" % fileName)
		for nameID, oldString, newString in changes:
			print("\t↔️ name ID %i: ‘%s’ → ‘%s’" % (nameID, oldString if oldString is not None else "", newString))
	else:
		print("☑️ Better Static Export: name IDs 1 and 2 of %s are fine" % fileName)
	for warning in warnings:
		print("\t⚠️ %s" % warning)
	font.close()


class BetterStaticExport(GeneralPlugin):

	@objc.python_method
	def settings(self):
		self.name = Glyphs.localize({
			'en': 'Better Static Export',
			'de': 'Besserer statischer Export',
			'fr': 'Meilleure exportation statique',
			'es': 'Mejor exportación estática',
			'pt': 'Melhor exportação estática',
		})

	@objc.python_method
	def start(self):
		# callback
		Glyphs.addCallback(self.fontsExported_, DOCUMENTEXPORTED)

		# menu item
		newMenuItem = NSMenuItem.new()
		newMenuItem.setTitle_(self.name)

		try:
			image = NSImage.imageWithSystemSymbolName_accessibilityDescription_("checkmark", "checkmark")
			newMenuItem.setImage_(image)
		except Exception:
			newMenuItem.setState_(True)
		Glyphs.menu[FILE_MENU].append(newMenuItem)

	def fontsExported_(self, info):
		exportInfo = info.object()
		instance = exportInfo["instance"]
		if instance.type != INSTANCETYPESINGLE:
			return False, None

		for fontPath in exportInfo["fontFilePaths"]:
			if not fontPath.lower().endswith(fontExtensions):
				continue
			try:
				postProcessFont(fontPath)
			except Exception:
				# report which file it was, then keep going with the other files
				import traceback
				print("❌ Better Static Export: could not process %s" % os.path.basename(fontPath))
				print(traceback.format_exc())
				Glyphs.showMacroWindow()

		return True, "Static fonts post-processed."

	@objc.python_method
	def __del__(self):
		Glyphs.removeCallback(self.fontsExported_, DOCUMENTEXPORTED)

	@objc.python_method
	def __file__(self):
		"""Please leave this method unchanged"""
		return __file__
