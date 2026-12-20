
from typing import Any
import objc
from AppKit import NSUserDefaults, NSFont, NSImage, NSImageLeading, NSPasteboard, NSStringPboardType, NSLineBreakByClipping, NSWindowStyleMaskResizable, NSLineBreakByTruncatingTail
from Foundation import NSPoint, NSClassFromString, NSMutableSet, NSHeight, NSNumberFormatter
from GlyphsApp import Glyphs, GSAnchor, GSFeature, GSClass, GSControlLayer, GSGlyph, GSHint
from vanilla import Button, EditText

if Glyphs.versionNumber >= 3:
	from GlyphsApp import GSUppercase, GSLowercase, GSSmallcaps, GSMinor, GSNoCase
	caseDict = {
		"Lower": GSLowercase,
		"lower": GSLowercase,
		"Lowercase": GSLowercase,
		"lowercase": GSLowercase,
		"Minor": GSMinor,
		"minor": GSMinor,
		"NoCase": GSNoCase,
		"nocase": GSNoCase,
		"SC": GSSmallcaps,
		"sc": GSSmallcaps,
		"Small": GSSmallcaps,
		"small": GSSmallcaps,
		"Smallcaps": GSSmallcaps,
		"smallcaps": GSSmallcaps,
		"Upper": GSUppercase,
		"upper": GSUppercase,
		"Uppercase": GSUppercase,
		"uppercase": GSUppercase,
	}
else:
	caseDict = {}


def getClipboard(verbose=False):
	"""
	Gets the plain text contents of the clipboard.
	Returns the string if successful, or None if no text is available.
	"""
	try:
		myClipboard = NSPasteboard.generalPasteboard()
		content = myClipboard.stringForType_(NSStringPboardType)
		return content
	except Exception as e:
		print("Error: could read clipboard contents as plain text.")
		print(e)
		return None


def setClipboard(myText, verbose=False):
	"""
	Sets the contents of the clipboard to myText.
	Returns True if successful, False if unsuccessful.
	"""
	try:
		myClipboard = NSPasteboard.generalPasteboard()
		myClipboard.declareTypes_owner_([NSStringPboardType], None)
		myClipboard.setString_forType_(myText, NSStringPboardType)
		return True
	except Exception as e:
		if verbose:
			print("Error: could set clipboard contents.")
			print(e)
		return False


def match(first, second):
	# https://www.geeksforgeeks.org/wildcard-character-matching/

	# If we reach at the end of both strings, we are done
	if len(first) == 0 and len(second) == 0:
		return True

	# Make sure that the characters after '*' are present
	# in second string. This function assumes that the first
	# string will not contain two consecutive '*'
	if len(first) > 1 and first[0] == '*' and len(second) == 0:
		return False

	# If the first string contains '?', or current characters
	# of both strings match
	if (len(first) != 0 and len(second) != 0 and first[0] == '?') or (len(first) != 0 and len(second) != 0 and first[0] == second[0]):
		return match(first[1:], second[1:])

	# If there is *, then there are two possibilities
	# a) We consider current character of second string
	# b) We ignore current character of second string.
	if len(first) != 0 and first[0] == '*':
		return match(first[1:], second) or match(first, second[1:])

	return False


def camelCaseSplit(string: str) -> list[str]:
	if not string:
		return []
	words = [[string[0]]]
	for c in string[1:]:
		if words[-1][-1].islower() and c.isupper():
			words.append(list(c))
		else:
			words[-1].append(c)
	return [''.join(word) for word in words]



def reportTimeInNaturalLanguage(seconds):
	if seconds > 60.0:
		timereport = "%i:%02i minutes" % (seconds // 60, seconds % 60)
	elif seconds < 1.0:
		timereport = "%.2f seconds" % seconds
	elif seconds < 20.0:
		timereport = "%.1f seconds" % seconds
	else:
		timereport = "%i seconds" % seconds
	return timereport


def fontFileName(font, fullPath=False) -> str:
	"""
	Returns the file name of a GSFont for use in reports, or its full path if fullPath is True.
	A font that has not been saved has no file name, so it is named by its family name:
	'<familyName> (unsaved)'.
	"""
	filePath = font.filepath
	if not filePath:
		return f"{font.familyName} (unsaved)"
	return str(filePath) if fullPath else filePath.lastPathComponent()


def reportFontName(font) -> str:
	"""
	Returns a display name for a font for use in log output.
	If the font file is saved, returns '<filename>\n📄 <path>'.
	If not saved, returns '<familyName> (unsaved)', see fontFileName().
	"""
	if font.filepath:
		return f"{fontFileName(font)}\n📄 {font.filepath}"
	return fontFileName(font)


def scopeChoices(withMasters=False, warn=()):
	"""
	Returns the entries of a scope popup as a tuple of strings.
	Without masters: selected glyphs, all glyphs in the frontmost font, all glyphs in all open fonts.
	With masters: current master or all masters of selected glyphs, current master or all masters of
	all glyphs in the frontmost font, and all masters of all glyphs in all open fonts.
	'All open fonts' always means all masters, because the current master differs per font.
	warn is a tuple of entry indexes that get a ⚠️ prefix, for scopes that are wider than the usual work.
	"""
	if withMasters:
		choices = (
			"Current master of selected glyphs",
			"All masters of selected glyphs",
			"Current master of all glyphs in frontmost font",
			"All masters of all glyphs in frontmost font",
			"All masters of all glyphs in all open fonts",
		)
	else:
		choices = (
			"Selected glyphs",
			"All glyphs in frontmost font",
			"All glyphs in all open fonts",
		)
	return tuple(f"⚠️ {choice}" if index in warn else choice for index, choice in enumerate(choices))


def scopeFlags(scopeIndex, withMasters=False):
	"""
	Translates the index of a scope popup built with scopeChoices() into
	a tuple (allFonts, allGlyphs, allMasters), all booleans:
	allFonts: all open fonts, otherwise the frontmost font only.
	allGlyphs: all glyphs of the font, otherwise the selected glyphs only.
	allMasters: all masters, otherwise the current master only. Always True without masters.
	"""
	scopeIndex = int(scopeIndex)
	if withMasters:
		flags = (
			(False, False, False),
			(False, False, True),
			(False, True, False),
			(False, True, True),
			(True, True, True),
		)
	else:
		flags = (
			(False, False, True),
			(False, True, True),
			(True, True, True),
		)
	return flags[min(max(scopeIndex, 0), len(flags) - 1)]


def fontsInScope(allFonts):
	"""Returns a list of the fonts in the scope: all open fonts, or the frontmost font only (empty list if none is open)."""
	if allFonts:
		return list(Glyphs.fonts)
	return [Glyphs.font] if Glyphs.font else []


def glyphsInScope(font, allGlyphs):
	"""Returns a list of the glyphs of the font in the scope: all glyphs, or the selected glyphs only, each only once."""
	if allGlyphs:
		return list(font.glyphs)
	glyphs = []
	glyphNames = set()
	for layer in font.selectedLayers:
		glyph = layer.parent
		if glyph is not None and glyph.name is not None and glyph.name not in glyphNames:
			glyphNames.add(glyph.name)
			glyphs.append(glyph)
	return glyphs


def resolvedAttribute(obj, attributeNames, default=None):
	"""
	Returns the value of the first of attributeNames that the object has.
	Depending on the Glyphs version, the same information is exposed either as a
	pyobjc method or as a plain python property, so both are resolved here.
	attributeNames can be a single name or a tuple of names to try in order.
	"""
	if isinstance(attributeNames, str):
		attributeNames = (attributeNames, )
	for attributeName in attributeNames:
		value = getattr(obj, attributeName, None)
		if value is None:
			continue
		if callable(value):
			try:
				value = value()
			except TypeError:
				pass
		if value is not None:
			return value
	return default


def nameParticlesOfInstance(instance):
	"""
	Returns the name particles of a Glyphs 4 particle instance (a mapping of
	axisId → list of GSNameParticle), or None if the instance has none.
	Depending on the Glyphs version, instance.nameParticles is either a pyobjc
	method or a (dict-like) proxy object, so both are resolved here.
	"""
	nameParticles = getattr(instance, "nameParticles", None)
	if callable(nameParticles):
		try:
			return nameParticles()
		except TypeError:
			pass
	return nameParticles


def nameParticleAxisIDs(instance):
	"""
	Returns a list of the axisIds for which the instance carries name particles.
	Empty list if there are none.
	"""
	nameParticles = nameParticlesOfInstance(instance)
	if not nameParticles:
		return []
	for accessor in ("allKeys", "keys"):
		method = getattr(nameParticles, accessor, None)
		if callable(method):
			try:
				return list(method())
			except TypeError:
				pass
	try:
		return list(nameParticles)
	except TypeError:
		return []


def newLineControlLayer():
	"""
	Returns a GSControlLayer representing a newline, for inserting line breaks
	into tab.layers.
	Temporary workaround: in some Glyphs versions, GSControlLayer.newline() raises
	'TypeError: GSControlLayer() does not accept positional arguments', because it
	internally calls GSControlLayer(10). In that case, we fall back to the ObjC
	initializer.
	"""
	try:
		return GSControlLayer.newline()
	except TypeError:
		return GSControlLayer.alloc().initWithChar_(10)


def newGlyphWithName(glyphName):
	"""
	Returns a new GSGlyph carrying the supplied name.
	Temporary workaround: in some Glyphs versions, GSGlyph("name") raises
	'TypeError: GSGlyph() does not accept positional arguments'. In that case,
	we create the glyph without arguments and set its name afterwards.
	"""
	try:
		return GSGlyph(glyphName)
	except TypeError:
		glyph = GSGlyph()
		glyph.name = glyphName
		return glyph


def newAnchorWithName(anchorName, position=None):
	"""
	Returns a new GSAnchor carrying the supplied name and position.
	Temporary workaround: in Glyphs 4, GSAnchor("name", position) raises
	'TypeError: GSAnchor() does not accept positional arguments', so we use the
	ObjC initializer there. In Glyphs 3 and earlier, that ObjC initializer does
	not exist ('GSAnchor' object has no attribute 'initWithName_position_'), so
	we keep the positional arguments.
	"""
	if position is None:
		position = NSPoint(0, 0)
	return GSAnchor(anchorName, position)


def guidesOf(layerOrMaster):
	"""
	Returns the guides of a GSLayer or a GSFontMaster.
	Temporary workaround: Glyphs 4 has dropped the deprecated guideLines property
	('GSLayer' object has no attribute 'guideLines'), while Glyphs 2 does not know
	the guides property yet, so we use whichever the object actually has.
	"""
	if hasattr(layerOrMaster, "guideLines"):
		return layerOrMaster.guideLines
	return layerOrMaster.guides


def clearGuides(layerOrMaster):
	"""
	Deletes all guides of a GSLayer or a GSFontMaster.
	See guidesOf() for why we need to distinguish between guideLines and guides.
	"""
	if hasattr(layerOrMaster, "guideLines"):
		layerOrMaster.guideLines = None
	else:
		layerOrMaster.guides = []


def setGuides(layerOrMaster, guides):
	"""
	Sets the guides of a GSLayer or a GSFontMaster to the given list, e.g. to remove single guides.
	See guidesOf() for why we need to distinguish between guideLines and guides.
	"""
	if hasattr(layerOrMaster, "guideLines"):
		layerOrMaster.guideLines = list(guides)
	else:
		layerOrMaster.guides = list(guides)


def layerGroupsOf(glyph):
	"""
	Returns the groups of interpolation-compatible layer IDs of a GSGlyph,
	each group as a tuple of layer IDs.
	Prefer this over determining the compatibility runs from the instances with
	layerGroups_masters_error_(): in Glyphs 3 and 4, the layers are not grouped
	by instance anymore, and glyph.layerGroups() takes the relevant parameters
	(Enforce Compatibility Check etc.) into account. In Glyphs 3.1, layerGroups()
	does not exist yet, so we fall back to the ObjC method it wraps.
	"""
	if hasattr(glyph, "layerGroups"):
		layerGroups = glyph.layerGroups()
	else:
		layerGroups = glyph.forcedLayerGroupIdsSeenLayers_(NSMutableSet())
	if not layerGroups:
		return ()
	return tuple(tuple(layerGroup) for layerGroup in layerGroups)


def colorCountOfFirstPalette(fontOrMaster):
	"""
	Returns the number of colors in the first palette of the ‘Color Palettes’
	parameter of a GSFont or GSFontMaster, or 0 if there is no palette.
	In Glyphs 2/3, the parameter value is a list of palettes, each a list of colors.
	In Glyphs 4, it is a GSPalettes object, which has no len() and cannot be indexed.
	"""
	palettes = fontOrMaster.customParameters["Color Palettes"]
	if not palettes:
		return 0
	if Glyphs.versionNumber >= 4:
		if palettes.countOfPalettes() < 1:
			return 0
		return palettes.countOfColors()
	else:
		return len(palettes[0])


def previewPanel():
	"""
	Returns the Preview Panel plugin instance (Window > Preview Panel), or None if
	it is not available.
	Temporary workaround: in Glyphs 4, the app delegate is not KVC compliant for
	pluginInstances anymore ('this class is not key value coding-compliant for the
	key pluginInstances'), so we ask the delegate for the plugin by class name, and
	only fall back to scanning the plugin instances if that method is missing.
	"""
	if Glyphs.versionNumber >= 4:
		GSPluginHandler = NSClassFromString("GSPluginHandler")
		pluginHandler = GSPluginHandler.sharedHandler()
	else:
		pluginHandler = Glyphs.delegate()
	if pluginHandler is None:
		return None
	return pluginHandler.pluginForClassName_("GlyphsPreviewPanel")


def macroPanelController():
	"""
	Returns the controller of the Macro Panel (Window > Macro Panel), or None if it
	is not available.
	"""
	delegate = Glyphs.delegate()
	if delegate is None:
		return None
	if Glyphs.versionNumber >= 4:
		return delegate.scriptingWindowController()
	else:
		return delegate.macroPanelController()


def macroConsoleSplitView():
	"""
	Returns the split view of the Macro Panel, which separates the code entry field
	from the log below it, or None if it is not accessible
	"""
	controller = macroPanelController()
	if controller is None:
		return None
	if Glyphs.versionNumber >= 4:
		# consoleSplitViewController() returns None while the Macro Panel is not set up (Glyphs 4.0)
		splitViewController = controller.consoleSplitViewController()
		if splitViewController is None:
			return None
		return splitViewController.splitView()
	else:
		return controller.consoleSplitView()


def macroDividerPosition():
	"""
	Returns the current position of the Macro Panel divider, as a fraction of the panel
	height, e.g. 0.1 if the code entry field takes up 10% of the height. Returns None if
	the Macro Panel is not accessible.
	"""
	splitview = macroConsoleSplitView()
	if splitview is None:
		return None
	try:
		height = NSHeight(splitview.frame())
		if not height:
			return None
		return splitview.positionOfDividerAtIndex_(0) / height
	except Exception:
		return None


def setMacroDivider(position=0.1):
	"""
	Moves the divider of the Macro Panel to the given relative position, e.g. 0.1 for
	leaving 10% of the height to the code entry field on top, and 90% to the log below.
	Returns True if the divider could be moved, and False if the Macro Panel is not
	accessible
	"""
	splitview = macroConsoleSplitView()
	if splitview is None:
		return False
	try:
		height = NSHeight(splitview.frame())
		splitview.setPosition_ofDividerAtIndex_(height * position, 0)
	except Exception:
		return False
	return True


def getLegibleFont(size=None):
	if size is None:
		size = NSFont.systemFontSize()
	try:
		legibleFont = NSFont.legibleFontOfSize_(size)
	except:
		legibleFont = NSFont.legibileFontOfSize_(size)  # Glyphs 3.1 compatibilty
	return legibleFont


def UpdateButton(posSize, callback, title=""):
	button = Button(posSize, title, callback=callback)
	button.getNSButton().setImage_(NSImage.imageNamed_("NSRefreshTemplate"))
	if len(title) > 0:
		button.getNSButton().setImagePosition_(NSImageLeading)
	button.getNSButton().setBordered_(False)
	return button


def enableRadioGroup(radioGroup, onOff=True):
	"""
	Enables or disables all buttons of a vanilla VerticalRadioGroup or HorizontalRadioGroup.
	WORKAROUND (Glyphs 4.0): radioGroup.enable() raises 'AttributeError: VNSStackView object has no attribute
	setEnabled_' in the vanilla bundled with Glyphs, see https://github.com/robotools/vanilla/issues/208 (closed
	upstream). Remove this wrapper, and call radioGroup.enable() again, once the bundled vanilla has the fix.
	"""
	for button in radioGroup._buttons:
		button.enable(onOff)


def updatedCode(oldCode, beginSig, endSig, newCode):
	"""Replaces text in oldCode with newCode, but only between beginSig and endSig."""
	beginOffset = oldCode.find(beginSig)
	endOffset = oldCode.find(endSig) + len(endSig)
	newCode = oldCode[:beginOffset] + beginSig + newCode + "\n" + endSig + oldCode[endOffset:]
	return newCode


def createOTFeature(
	featureName="calt",
	featureCode="# empty feature code",
	targetFont=None,
	codeSig="DEFAULT-CODE-SIGNATURE",
	createSeparateEntry=False,
	prefix="",
	appendCode=True,
	ignoreAutomatic=False,
	compileFeatures=True,
):
	"""
	Creates or updates an OpenType feature in the font.
	Returns a status message in form of a string.
	featureName: name of the feature (str),
	featureCode: the AFDKO feature code (str),
	targetFont: the GSFont object receiving the feature (defaults to Glyphs.font),
	codeSig: the code signature (str) used as # BEGIN/# END delimiters for easy updating,
	createSeparateEntry: if True, adds a separate feature entry rather than reusing an existing one,
	prefix: a line (e.g., a comment) that the feature code must start with; added if missing,
	appendCode: if False, new code goes to the beginning of an existing feature rather than the end,
	ignoreAutomatic: if True, automatic features of that name are left alone (their code is regenerated by Glyphs),
	compileFeatures: if True, runs font.compileFeatures() after adding or updating the feature. Pass False when adding
	several features in a row, and compile once afterwards.
	"""
	if targetFont is None:
		targetFont = Glyphs.font
	if targetFont is None:
		return "🛑 ERROR: Could not create OT feature %s. No font detected." % featureName

	beginSig = "# BEGIN " + codeSig + "\n"
	endSig = "# END " + codeSig + "\n"
	signedCode = beginSig + featureCode + "\n" + endSig

	def ensurePrefix(feature):
		if prefix and not feature.code.strip().startswith(prefix.strip()):
			feature.code = prefix + "\n\n" + feature.code

	featuresWithTag = [f for f in targetFont.features if f.name == featureName and f.name and not (ignoreAutomatic and f.automatic)]
	featureExists = len(featuresWithTag) > 0
	featuresWithSig = [f for f in targetFont.features if beginSig in f.code and endSig in f.code and f.active]
	sigExists = len(featuresWithSig) > 0

	if sigExists:
		for targetFeature in featuresWithSig:
			# replace old code with new code:
			targetFeature.code = updatedCode(targetFeature.code, beginSig, endSig, featureCode)
			ensurePrefix(targetFeature)
		message = "✅ Updated %i existing OT feature%s ‘%s’." % (
			len(featuresWithSig),
			"" if len(featuresWithSig) == 1 else "s",
			featureName,
		)
	elif featureExists and not createSeparateEntry:
		# feature already exists:
		targetFeature = featuresWithTag[0]  # take the first available one
		if appendCode:
			targetFeature.code += "\n" + signedCode
		else:
			targetFeature.code = signedCode + "\n" + targetFeature.code
		ensurePrefix(targetFeature)
		message = "✅ Added code to first available OT feature ‘%s’." % featureName
	else:
		# create feature with new code:
		newFeature = GSFeature()
		newFeature.name = featureName
		newFeature.code = signedCode
		ensurePrefix(newFeature)
		targetFont.features.append(newFeature)
		message = "🌟 Created new OT feature entry ‘%s’" % featureName

	if compileFeatures:
		targetFont.compileFeatures()
	return message


def createOTClass(className="@default", classGlyphNames=None, targetFont=None, automate=False):
	"""
	Creates or updates an OpenType class in the font.
	Returns a status message in form of a string.
	className: name of the OT class, with or without a leading at sign,
	classGlyphNames: list of glyph names (defaults to the current selection),
	targetFont: the GSFont that receives the OT class (defaults to Glyphs.font),
	automate: if True, marks the class as automatically generated when possible.
	"""
	if targetFont is None:
		targetFont = Glyphs.font
	if classGlyphNames is None and targetFont is not None:
		classGlyphNames = [layer.parent.name for layer in targetFont.selectedLayers]

	if targetFont is None or not (classGlyphNames or automate):
		return "🛑 ERROR: Could not create OT class %s. Missing either font or glyph names, or both." % className

	className = className.lstrip("@")  # strip '@' from beginning
	classCode = " ".join(classGlyphNames)
	otClass = None

	# build or update class:
	if className in [c.name for c in targetFont.classes]:
		otClass = targetFont.classes[className]
		otClass.code = classCode
		returnText = "✅ Updated existing OT class ‘%s’." % className
	else:
		otClass = GSClass()
		otClass.name = className
		otClass.code = classCode
		targetFont.classes.append(otClass)
		returnText = "🌟 Created new OT class: ‘%s’" % className

	# automate the class:
	if automate and otClass is not None:
		if Glyphs.versionNumber >= 3:
			if otClass.canBeAutomated():
				otClass.automatic = True
		else:
			otClass.automatic = True
		returnText = returnText.rstrip(".") + " (automated)."

	return returnText


def makeWindowResizable(window, vertical=False, minSize=None, maxSize=(2000, 2000), horizontal=True, fitWidth=False):
	"""
	Makes a vanilla window resizable, with limits in content sizes, as Auto Layout windows need.
	Use this instead of the minSize/maxSize arguments of vanilla.Window, which are frame sizes,
	count the title bar twice and would make the window open shorter than declared.
	Call it after the controls and rules are set, and before LoadPreferences() and open().
	window: the vanilla window,
	vertical: if False, the height stays what the content needs (fittingSize),
	          if True, the height is resizable too (for windows with a List or TextEditor),
	minSize: (width, height) of the smallest content size, defaults to the size the window is created with
	         or to what the content needs, whichever is larger,
	maxSize: (width, height) of the largest content size; the height is ignored if vertical is False,
	horizontal: if False, the width is fixed at its minimum (for a window that is only resizable vertically),
	fitWidth: if True, the minimum width is the narrowest width at which every row still fits,
	          and the window grows to it if it was created narrower.
	"""
	nsWindow = window.getNSWindow()
	nsWindow.setStyleMask_(nsWindow.styleMask() | NSWindowStyleMaskResizable)
	currentSize = nsWindow.contentRectForFrameRect_(nsWindow.frame()).size
	minWidth, minHeight = minSize if minSize else (currentSize.width, currentSize.height)
	maxWidth, maxHeight = maxSize
	fittingSize = nsWindow.contentView().fittingSize()
	if fitWidth and fittingSize.width > minWidth:
		minWidth = fittingSize.width
	if fitWidth and currentSize.width < minWidth:
		nsWindow.setContentSize_((minWidth, currentSize.height))
	if not horizontal:
		maxWidth = minWidth
	if not vertical:
		minHeight = maxHeight = fittingSize.height
	elif not minSize:
		minHeight = max(minHeight, fittingSize.height)  # windows created 1 pt high grow to what the content needs
	nsWindow.setContentMinSize_((minWidth, minHeight))
	nsWindow.setContentMaxSize_((maxWidth, maxHeight))


def numberFormatter(minimum=None, maximum=None, integersOnly=False, fractionDigits=None):
	"""
	Returns an NSNumberFormatter for numeric fields, optionally limited to a range.
	integersOnly: if True, the field only accepts whole numbers,
	fractionDigits: maximum number of digits after the decimal point.
	The formatter enforces the range, including while stepping a SteppingEditText.
	"""
	formatter = NSNumberFormatter.alloc().init()
	if integersOnly:
		formatter.setAllowsFloats_(False)
	if fractionDigits is not None:
		formatter.setMaximumFractionDigits_(fractionDigits)
	if minimum is not None:
		formatter.setMinimum_(minimum)
	if maximum is not None:
		formatter.setMaximum_(maximum)
	return formatter


def integerFormatter(minimum=None, maximum=None):
	"""Number formatter that only accepts integers, optionally within a range."""
	return numberFormatter(minimum, maximum, integersOnly=True)


def decimalFormatter(minimum=None, maximum=None, fractionDigits=None):
	"""Number formatter that accepts decimals, optionally within a range and with a limit of fraction digits."""
	return numberFormatter(minimum, maximum, fractionDigits=fractionDigits)


class StatusQuo:
	"""
	Records glyphs and layers the first time a script is about to change them, so that Cancel can recreate the state from before.
	Call glyphNamed() instead of looking up or appending glyphs, and layer() before a layer is changed; both do nothing the second time,
	so the record is always the state before the script's first change. restore() brings everything back and returns the number of glyphs
	and layers it restored.
	What is recorded of a layer: outlines and components, anchors, hints (type, name and the nodes they are attached to), width and
	background. Of a glyph: whether it existed at all, and its metrics keys. A glyph the script created is deleted again.
	"""

	def __init__(self):
		self.glyphRecords = {}  # (id of the font, glyph name) → record
		self.layerRecords = {}  # (id of the font, glyph name, layer ID) → record

	@staticmethod
	def _fontKey(font):
		return id(font)

	def glyphNamed(self, font, glyphName):
		"""Returns the glyph, creating it if the font has none. Records whether it existed, before anything is changed."""
		key = (self._fontKey(font), glyphName)
		glyph = font.glyphs[glyphName]
		if key not in self.glyphRecords:
			record = {"font": font, "name": glyphName, "existed": glyph is not None}
			if glyph is not None:
				record["keys"] = (glyph.leftMetricsKey, glyph.rightMetricsKey, glyph.widthMetricsKey)
			self.glyphRecords[key] = record
		if glyph is None:
			font.glyphs.append(newGlyphWithName(glyphName))
			glyph = font.glyphs[glyphName]
		return glyph

	def layer(self, font, glyph, layer):
		"""Records the layer, once. Call it before the first change."""
		key = (self._fontKey(font), glyph.name, layer.layerId)
		if key in self.layerRecords:
			return
		paths = list(layer.paths)

		def nodeAddress(node):
			"""Where a node is in the layer: (index of its path, index of the node), or None."""
			if node is None:
				return None
			for pathIndex, path in enumerate(paths):
				for nodeIndex, pathNode in enumerate(path.nodes):
					if pathNode == node:
						return (pathIndex, nodeIndex)
			return None

		self.layerRecords[key] = {
			"font": font,
			"glyphName": glyph.name,
			"layerId": layer.layerId,
			"shapes": [shape.copy() for shape in layer.shapes],
			"anchors": [anchor.copy() for anchor in layer.anchors],
			"hints": [(hint.type, hint.name, nodeAddress(hint.originNode), nodeAddress(hint.targetNode)) for hint in layer.hints],
			"width": layer.width,
			"background": [shape.copy() for shape in layer.background.shapes],
		}

	def restore(self):
		"""Recreates the recorded state. Returns (number of layers restored, number of created glyphs deleted)."""
		restoredLayers, deletedGlyphs = 0, 0
		openFonts = list(Glyphs.fonts)
		for record in self.layerRecords.values():
			font = record["font"]
			if font not in openFonts:
				continue
			glyph = font.glyphs[record["glyphName"]]
			if glyph is None or self.glyphRecords.get((self._fontKey(font), record["glyphName"]), {}).get("existed", True) is False:
				continue  # created by the script: the glyph is deleted below
			layer = glyph.layers[record["layerId"]]
			if layer is None:
				continue
			layer.shapes = None
			for shape in record["shapes"]:
				layer.shapes.append(shape.copy())
			for anchorName in [anchor.name for anchor in layer.anchors]:
				del layer.anchors[anchorName]
			for anchor in record["anchors"]:
				layer.anchors.append(anchor.copy())
			for index in reversed(range(len(layer.hints))):
				del layer.hints[index]
			paths = list(layer.paths)

			def nodeAt(address):
				return paths[address[0]].nodes[address[1]] if address else None

			for hintType, hintName, originAddress, targetAddress in record["hints"]:
				hint = GSHint()
				hint.type = hintType
				if hintName:
					hint.name = hintName
				if originAddress:
					hint.originNode = nodeAt(originAddress)
				if targetAddress:
					hint.targetNode = nodeAt(targetAddress)
				layer.hints.append(hint)
			layer.width = record["width"]
			layer.background.clear()
			for shape in record["background"]:
				layer.background.shapes.append(shape.copy())
			restoredLayers += 1
		for record in self.glyphRecords.values():
			font = record["font"]
			if font not in openFonts:
				continue
			glyph = font.glyphs[record["name"]]
			if glyph is None:
				continue
			if record["existed"]:
				glyph.leftMetricsKey, glyph.rightMetricsKey, glyph.widthMetricsKey = record["keys"]
			else:
				del font.glyphs[record["name"]]
				deletedGlyphs += 1
		for font in openFonts:
			if font.currentTab:
				font.currentTab.redraw()
		return restoredLayers, deletedGlyphs


class _SteppingTextFieldClass:
	"""Looks up Glyphs’ GSSteppingTextField when the field is created, so importing mekkablue does not depend on it."""

	def __get__(self, instance, owner=None):
		return objc.lookUpClass("GSSteppingTextField")


class SteppingEditText(EditText):
	"""
	EditText with arrow-key stepping (Shift and Option modify the step), as in Glyphs’ own numeric fields.
	Limit the input with a formatter, e.g. SteppingEditText("auto", "30", formatter=integerFormatter(0, 100)).
	With a formatter, get() and the stored pref are numbers, not strings: read them with prefInt() or prefFloat().
	"""
	nsTextFieldClass = _SteppingTextFieldClass()


class mekkaObject:
	prefDict = None
	w = None

	def domain(self, prefName: str) -> str:
		prefName = prefName.strip().strip(".")
		return "com.mekkablue." + self.__class__.__name__ + "." + prefName.strip()

	def pref(self, prefName: str) -> Any:
		prefDomain = self.domain(prefName)
		# print(prefName, "-> getting domain", prefDomain, "<<<")  # DEBUG
		prefValue = Glyphs.defaults[prefDomain]
		if prefValue is not None:  # can be 0, False, an empty collection or an empty string too
			return prefValue
		return self.prefDict.get(prefName, None)

	def prefBool(self, prefName: str) -> bool:
		prefDomain = self.domain(prefName)
		return NSUserDefaults.standardUserDefaults().boolForKey_(prefDomain)

	def prefInt(self, prefName: str) -> int:
		prefDomain = self.domain(prefName)
		return NSUserDefaults.standardUserDefaults().integerForKey_(prefDomain)

	def prefFloat(self, prefName: str) -> float:
		prefDomain = self.domain(prefName)
		return NSUserDefaults.standardUserDefaults().doubleForKey_(prefDomain)

	def setPref(self, prefName: str, value: Any):
		prefDomain = self.domain(prefName)
		Glyphs.defaults[prefDomain] = value

	def uiElement(self, prefName: str) -> Any:
		particles = prefName.split(".")
		latestObject = self.w
		for particle in particles:
			latestObject = getattr(latestObject, particle)
		return latestObject

	def LoadPreferences(self):
		try:
			for prefName in self.prefDict.keys():
				# register defaults:
				Glyphs.registerDefault(self.domain(prefName), self.prefDict[prefName])
				# load previously written prefs:
				element = self.uiElement(prefName)
				element.set(self.pref(prefName))
				# configure text fields: clip mid-character (don't hide whole words),
				# and suppress macOS autofill popups
				if hasattr(element, "getNSTextField"):
					nsField = element.getNSTextField()
					nsField.cell().setScrollable_(True)
					nsField.cell().setLineBreakMode_(NSLineBreakByClipping)
					if hasattr(nsField, "setContentType_"):
						nsField.setContentType_(None)
			# the status line never wraps into a second line: a text that is too long for the row is cut off at its end
			for statusName in ("status", "statusText"):
				if self.w is not None and hasattr(self.w, statusName) and hasattr(getattr(self.w, statusName), "getNSTextField"):
					getattr(self.w, statusName).getNSTextField().cell().setLineBreakMode_(NSLineBreakByTruncatingTail)
			if hasattr(self, "updateUI"):
				self.updateUI()
			if self.w is not None:
				# AppKit restores the autosaved frame only when open() is called, not at
				# window creation. Wrap open() so the clamp fires after the frame is restored.
				# Guard against double-wrapping if LoadPreferences() is called more than once.
				if not getattr(self.w, '_clampOnOpenInstalled', False):
					_originalOpen = self.w.open
					_self = self

					def _openAndClamp():
						_originalOpen()
						_self.resizeWindowToMinimum()

					self.w.open = _openAndClamp
					self.w._clampOnOpenInstalled = True
			return True
		except:
			import traceback
			print(traceback.format_exc())
			print(f"⚠️ ‘{self.__class__.__name__}’ could not load preferences. Will resort to defaults.")
			return False

	def setStatus(self, text):
		"""
		Sets the status line of the window (self.w.status, or self.w.statusText) and redraws it right away,
		so it shows while the script is busy, and the last item stays visible if the script crashes.
		"""
		statusLine = self.w.status if hasattr(self.w, "status") else self.w.statusText
		statusLine.set(text)
		statusLine.getNSTextField().displayIfNeeded()

	def resizeWindowToMinimum(self):
		"""
		Clamps the window size to its min/max constraints, per axis independently.
		Uses contentMinSize()/contentMaxSize() so the comparison is in content coordinates,
		matching getPosSize() — no manual title-bar offset needed.
		"""
		win = self.w._window
		minSize = win.contentMinSize()
		maxSize = win.contentMaxSize()
		currentWidth, currentHeight = self.w.getPosSize()[2], self.w.getPosSize()[3]
		clampedWidth = max(minSize.width, min(currentWidth, maxSize.width))
		clampedHeight = max(minSize.height, min(currentHeight, maxSize.height))
		if clampedWidth != currentWidth or clampedHeight != currentHeight:
			self.w.resize(clampedWidth, clampedHeight, animate=False)

	def SavePreferences(self, sender=None):
		try:
			# write current settings into prefs:
			for prefName in self.prefDict.keys():
				Glyphs.defaults[self.domain(prefName)] = self.uiElement(prefName).get()
			if hasattr(self, "updateUI"):
				self.updateUI()
			return True
		except:
			import traceback
			print(traceback.format_exc())
			print(f"⚠️ ‘{self.__class__.__name__}’ could not write preferences.")
			return False
