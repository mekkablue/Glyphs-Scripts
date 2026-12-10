# MenuTitle: Variable Font Test HTML
__doc__ = """
Create a Test HTML for the current font in the current Variation Font Export folder. If the export setting has an Export Folder, the HTML is written next to that folder and links into it with a <base> element, so that moving the HTML into the folder only takes deleting that line. Hold down OPTION and SHIFT while running the script in order to create respective Samsa files in addition to the Test HTML.
"""

from os import system, path
from itertools import product
import json
import re
from Cocoa import NSEvent, NSAlternateKeyMask, NSShiftKeyMask
import codecs
from html import escape
from GlyphsApp import Glyphs, GSFont, INSTANCETYPEVARIABLE, Message


def langMenu(thisFont, indent=4):
	otTag2Lang = {
		'ABK': ('ab', 'Abkhazian'),
		'AFK': ('af', 'Afrikaans'),
		'AFR': ('aa', 'Afar'),
		'AKA': ('ak', 'Akan'),
		'AMH': ('am', 'Amharic'),
		'ARA': ('ar', 'Arabic'),
		'ARG': ('an', 'Aragonese'),
		'ASM': ('as', 'Assamese'),
		'AVR': ('av', 'Avar'),
		'AYM': ('ay', 'Aymara'),
		'AZE': ('az', 'Azerbaijani'),
		'BEL': ('be', 'Belarussian'),
		'BEN': ('bn', 'Bengali'),
		'BGR': ('bg', 'Bulgarian'),
		'BIS': ('bi', 'Bislama'),
		'BMB': ('bm', 'Bambara (Bamanankan)'),
		'BOS': ('bs', 'Bosnian'),
		'BRE': ('br', 'Breton'),
		'BRM': ('my', 'Burmese'),
		'BSH': ('ba', 'Bashkir'),
		'CAT': ('ca', 'Catalan'),
		'CHA': ('ch', 'Chamorro'),
		'CHE': ('ce', 'Chechen'),
		'CHI': ('ny', 'Chichewa (Chewa, Nyanja)'),
		'CHU': ('cv', 'Chuvash'),
		'COR': ('kw', 'Cornish'),
		'COS': ('co', 'Corsican'),
		'CRE': ('cr', 'Cree'),
		'CSL': ('cu', 'Church Slavonic'),
		'CSY': ('cs', 'Czech'),
		'DAN': ('da', 'Danish'),
		'DEU': ('de', 'German'),
		'DIV': ('dv', 'Divehi (Dhivehi, Maldivian)'),
		'DZN': ('dz', 'Dzongkha'),
		'ELL': ('el', 'Greek'),
		'ENG': ('en', 'English'),
		'ESP': ('es', 'Spanish'),
		'ETI': ('et', 'Estonian'),
		'EUQ': ('eu', 'Basque'),
		'EWE': ('ee', 'Ewe'),
		'FAR': ('fa', 'Persian'),
		'FIN': ('fi', 'Finnish'),
		'FJI': ('fj', 'Fijian'),
		'FOS': ('fo', 'Faroese'),
		'FRA': ('fr', 'French'),
		'FRI': ('fy', 'Frisian'),
		'FUL': ('ff', 'Fulah'),
		'GAE': ('gd', 'Scottish Gaelic (Gaelic)'),
		'GAL': ('gl', 'Galician'),
		'GRN': ('kl', 'Greenlandic'),
		'GUA': ('gn', 'Guarani'),
		'GUJ': ('gu', 'Gujarati'),
		'HAI': ('ht', 'Haitian (Haitian Creole)'),
		'HAU': ('ha', 'Hausa'),
		'HER': ('hz', 'Herero'),
		'HIN': ('hi', 'Hindi'),
		'HMO': ('ho', 'Hiri Motu'),
		'HRV': ('hr', 'Croatian'),
		'HUN': ('hu', 'Hungarian'),
		'HYE0': ('hy', 'Armenian East'),
		'IBO': ('ig', 'Igbo'),
		'IDO': ('io', 'Ido'),
		'ILE': ('ie', 'Interlingue'),
		'INA': ('ia', 'Interlingua'),
		'IND': ('id', 'Indonesian'),
		'INU': ('iu', 'Inuktitut'),
		'IPK': ('ik', 'Inupiat'),
		'IRI': ('ga', 'Irish'),
		'IRT': ('ga', 'Irish Traditional'),
		'ISL': ('is', 'Icelandic'),
		'ITA': ('it', 'Italian'),
		'IWR': ('he', 'Hebrew'),
		'JAN': ('ja', 'Japanese'),
		'JAV': ('jv', 'Javanese'),
		'JII': ('yi', 'Yiddish'),
		'KAN': ('kn', 'Kannada'),
		'KAT': ('ka', 'Georgian'),
		'KAZ': ('kk', 'Kazakh'),
		'KGE': ('ka', 'Khutsuri Georgian'),
		'KHM': ('km', 'Khmer'),
		'KIK': ('ki', 'Kikuyu (Gikuyu)'),
		'KIR': ('ky', 'Kirghiz (Kyrgyz)'),
		'KNR': ('kr', 'Kanuri'),
		'KOM': ('kv', 'Komi'),
		'KON0': ('kg', 'Kongo'),
		'KOR': ('ko', 'Korean'),
		'KSH': ('ks', 'Kashmiri'),
		'KUA': ('kj', 'Kuanyama'),
		'KUR': ('ku', 'Kurdish'),
		'LAO': ('lo', 'Lao'),
		'LAT': ('la', 'Latin'),
		'LIM': ('li', 'Limburgish'),
		'LIN': ('ln', 'Lingala'),
		'LTH': ('lt', 'Lithuanian'),
		'LTZ': ('lb', 'Luxembourgish'),
		'LUB': ('lu', 'Luba-Katanga'),
		'LUG': ('lg', 'Ganda'),
		'LVI': ('lv', 'Latvian'),
		'MAH': ('mh', 'Marshallese'),
		'MAL': ('ml', 'Malayalam'),
		'MAR': ('mr', 'Marathi'),
		'MKD': ('mk', 'Macedonian'),
		'MLG': ('mg', 'Malagasy'),
		'MLR': ('ml', 'Malayalam Reformed'),
		'MLY': ('ms', 'Malay'),
		'MNG': ('mn', 'Mongolian'),
		'MNX': ('gv', 'Manx'),
		'MOL': ('mo', 'Moldavian'),
		'MRI': ('mi', 'Maori'),
		'MTS': ('mt', 'Maltese'),
		'NAU': ('na', 'Nauruan'),
		'NAV': ('nv', 'Navajo'),
		'NDG': ('ng', 'Ndonga'),
		'NEP': ('ne', 'Nepali'),
		'NLD': ('nl', 'Dutch'),
		'NOR': ('nb', 'Norwegian'),
		'NSM': ('se', 'Northern Sami'),
		'NTO': ('eo', 'Esperanto'),
		'NYN': ('nn', 'Norwegian Nynorsk (Nynorsk, Norwegian)'),
		'OCI': ('oc', 'Occitan'),
		'OJB': ('oj', 'Ojibway'),
		'ORI': ('or', 'Odia (formerly Oriya)'),
		'ORO': ('om', 'Oromo'),
		'OSS': ('os', 'Ossetian'),
		'PAL': ('pi', 'Pali'),
		'PAN': ('pa', 'Punjabi'),
		'PAS': ('ps', 'Pashto'),
		'PGR': ('el', 'Polytonic Greek'),
		'PLK': ('pl', 'Polish'),
		'PTG': ('pt', 'Portuguese'),
		'RMS': ('rm', 'Romansh'),
		'ROM': ('ro', 'Romanian'),
		'RUA': ('rw', 'Kinyarwanda'),
		'RUN': ('rn', 'Rundi'),
		'RUS': ('ru', 'Russian'),
		'SAN': ('sa', 'Sanskrit'),
		'SGO': ('sg', 'Sango'),
		'SKY': ('sk', 'Slovak'),
		'SLV': ('sl', 'Slovenian'),
		'SML': ('so', 'Somali'),
		'SMO': ('sm', 'Samoan'),
		'SNA0': ('sn', 'Shona'),
		'SND': ('sd', 'Sindhi'),
		'SNH': ('si', 'Sinhala (Sinhalese)'),
		'SOT': ('st', 'Sotho, Southern'),
		'SQI': ('sq', 'Albanian'),
		'SRB': ('sr', 'Serbian'),
		'SRD': ('sc', 'Sardinian'),
		'SUN': ('su', 'Sundanese'),
		'SVE': ('sv', 'Swedish'),
		'SWK': ('sw', 'Swahili'),
		'SWZ': ('ss', 'Swati'),
		'TAJ': ('tg', 'Tajiki'),
		'TAM': ('ta', 'Tamil'),
		'TAT': ('tt', 'Tatar'),
		'TEL': ('te', 'Telugu'),
		'TGL': ('tl', 'Tagalog'),
		'TGN': ('to', 'Tongan'),
		'TGY': ('ti', 'Tigrinya'),
		'THA': ('th', 'Thai'),
		'THT': ('ty', 'Tahitian'),
		'TIB': ('bo', 'Tibetan'),
		'TKM': ('tk', 'Turkmen'),
		'TNA': ('tn', 'Tswana'),
		'TRK': ('tr', 'Turkish'),
		'TSG': ('ts', 'Tsonga'),
		'TWI': ('ak', 'Twi'),
		'UKR': ('uk', 'Ukrainian'),
		'URD': ('ur', 'Urdu'),
		'UYG': ('ug', 'Uyghur'),
		'UZB': ('uz', 'Uzbek'),
		'VEN': ('ve', 'Venda'),
		'VIT': ('vi', 'Vietnamese'),
		'VOL': ('vo', 'Volapük'),
		'WEL': ('cy', 'Welsh'),
		'WLF': ('wo', 'Wolof'),
		'WLN': ('wa', 'Walloon'),
		'XHS': ('xh', 'Xhosa'),
		'YBA': ('yo', 'Yoruba'),
		'YCR': ('cr', 'Y-Cree'),
		'YIM': ('ii', 'Yi Modern'),
		'ZHA': ('za', 'Zhuang'),
		'ZHH': ('zh', 'Chinese, Hong Kong SAR'),
		'ZHP': ('zh', 'Chinese Phonetic'),
		'ZHS': ('zh', 'Chinese Simplified'),
		'ZHT': ('zh', 'Chinese Traditional'),
		'ZUL': ('zu', 'Zulu'),
	}
	htmlCode = ""
	findWord = "language"
	for thisFeatureCollection in (thisFont.features, thisFont.featurePrefixes):
		for thisFeature in thisFeatureCollection:
			if thisFeature.active:
				for thisLine in thisFeature.code.splitlines():
					if findWord.lower() in thisLine.lower():
						wordsOnLine = thisLine.lower().strip().split()
						try:
							langIndex = wordsOnLine.index(findWord) + 1
							otTag = wordsOnLine[langIndex].strip().replace(";", "").upper()
							if otTag in otTag2Lang.keys():
								isoTag = otTag2Lang[otTag][0]
								naturalName = otTag2Lang[otTag][1]
								newLine = f"\t<option value='{isoTag}'>{naturalName} ({otTag}, {isoTag})</option>\n"
								if newLine not in htmlCode:  # avoid duplicates
									htmlCode += newLine
						except:
							pass
	if htmlCode:
		htmlCode = "\t<option value=''>No Language</option>\n" + htmlCode
		htmlCode = "<select id='lang' name='languages' onchange='setLanguage(this.value);'>\n%s</select>" % htmlCode
		# indent:
		tabs = "\n" + "\t" * indent
		htmlCode = tabs + tabs.join(htmlCode.splitlines())
		return htmlCode
	else:
		return htmlCode


def saveFileInLocation(content="", fileName="test.txt", filePath="~/Desktop"):
	saveFileLocation = f"{filePath}/{fileName}"
	saveFileLocation = saveFileLocation.replace("//", "/")
	with codecs.open(saveFileLocation, "w", "utf-8-sig") as thisFile:
		print(f"Exporting to: {thisFile.name}")
		thisFile.write(content)
		thisFile.close()
	return True


def currentOTVarExportPath():
	if Glyphs.versionNumber >= 4:
		# Glyphs 4: if the Export Path of the Save dialog was not used, the most recent path is the manual one
		if Glyphs.defaults["GSVariableUseExportPath"]:
			return Glyphs.defaults["GSVariableExportPath"]
		return Glyphs.defaults["GSVariableExportPathManual"]
	elif Glyphs.versionNumber >= 3:
		useExportPath = Glyphs.defaults["GXExportUseExportPath"]
		manualKey, pathKey = "GXExportPathManual", "GXExportPath"
	else:
		useExportPath = Glyphs.defaults["GXPluginUseExportPath"]
		manualKey, pathKey = "GXExportPathManual", "GXExportPath"
	return Glyphs.defaults[pathKey] if useExportPath else Glyphs.defaults[manualKey]


def resolveFamilyNamesPlaceholder(name, thisFont):
	# {{{familyNames}}} is auto-replaced by font.familyName on export
	if name and "{{{familyNames}}}" in name:
		return name.replace("{{{familyNames}}}", thisFont.familyName)
	return name


def otVarFamilyName(thisFont):
	if thisFont.customParameters["Variable Font Family Name"]:
		return resolveFamilyNamesPlaceholder(thisFont.customParameters["Variable Font Family Name"], thisFont)
	else:
		return thisFont.familyName


def otVarFullName(thisFont):
	familyName = otVarFamilyName(thisFont)
	styleName = thisFont.customParameters["variableStyleName"]
	if styleName:
		fullName = f"{familyName} {styleName}"
		fullName = fullName.replace("Italic Italic", "Italic")
		fullName = fullName.replace("Roman Roman", "Roman")
		return fullName
	else:
		return familyName


def otVarPlainSuffix():
	if Glyphs.versionNumber and Glyphs.versionNumber >= 4:
		outlineFormat = Glyphs.defaults["GSVariableExportOutlineFormat"]
		return "otf" if outlineFormat == 4 else "ttf"
	return "ttf"


def otVarSuffix():
	if Glyphs.versionNumber and Glyphs.versionNumber >= 4:
		exportWOFF2 = Glyphs.defaults["GSVariableExportWOFF2"]
		exportWOFF = Glyphs.defaults["GSVariableExportWOFF"]
		if exportWOFF2 == 1:
			return "woff2"
		if exportWOFF == 1:
			return "woff"
		return otVarPlainSuffix()
	else:
		suffix = "ttf"
		for webSuffix in ("woff", "woff2"):
			preference = Glyphs.defaults["GXExport%s" % webSuffix.upper()]
			if preference:
				suffix = webSuffix
		return suffix


def otVarFileName(thisFont, thisInstance=None):
	suffix = otVarSuffix()
	if thisInstance is not None:
		try:
			fileName = thisInstance.fileName()
		except TypeError:
			# Glyphs 4: fileName() now requires a format argument
			fileName = thisInstance.fileName(suffix)
		# circumvent bug in Glyphs 3.0.5
		if fileName.endswith(".otf"):
			fileName = fileName[:-4]
		if "{{{familyNames}}}" in fileName:
			# The file name Glyphs reports still contains the unresolved placeholder and cannot be patched
			# reliably (resolving it in place doubled "Corner": FlintstoneCornerCornerVF). Build the name
			# from the resolved family name of the instance instead, like the exported file
			# (e.g. "Wei_sraum Pro VF" > Wei_sraumProVF.otf). A family name set in the VF setting is used as is;
			# Glyphs only adds the "VF" suffix on its own if the VF setting has no family name (then there is
			# no placeholder in the file name Glyphs reports, and this branch is not reached).
			# That does not hold for a family name like "{{{familyNames}}} Alternate": Glyphs still appends "VF"
			# (MijneerstepixelfontAlternateVF.otf), so keep a trailing VF/GX of the reported name:
			reportedFileName = fileName
			fileName = familyNameOfInstance(thisInstance).replace(" ", "")
			for variableSuffix in ("VF", "GX"):
				if reportedFileName.endswith(variableSuffix) and not fileName.endswith(variableSuffix):
					fileName += variableSuffix
					break
		if not fileName:
			fileName = thisInstance.customParameters["fileName"]
			if not fileName:
				familyName = familyNameOfInstance(thisInstance)
				fileName = f"{familyName}-{thisInstance.name}".replace(" ", "")
		fileName = resolveFamilyNamesPlaceholder(fileName, thisFont)
		return f"{fileName}.{suffix}"
	elif thisFont.customParameters["Variable Font File Name"] or thisFont.customParameters["variableFileName"]:
		fileName = thisFont.customParameters["Variable Font File Name"]
		if not fileName:
			fileName = thisFont.customParameters["variableFileName"]
		fileName = resolveFamilyNamesPlaceholder(fileName, thisFont)
		return f"{fileName}.{suffix}"
	else:
		familyName = otVarFamilyName(thisFont)
		if Glyphs.versionString >= "3.0.3":
			fileName = f"{familyName}VF.{suffix}"
		else:
			fileName = f"{familyName}GX.{suffix}"
		return fileName.replace(" ", "")


def replaceSet(text, setOfReplacements):
	for thisReplacement in setOfReplacements:
		searchFor = thisReplacement[0]
		replaceWith = thisReplacement[1]
		if searchFor != replaceWith:
			text = text.replace(searchFor, replaceWith)
	return text


def isGlyphs4OrHigher():
	return bool(Glyphs.versionNumber) and Glyphs.versionNumber >= 4


def axesValuesOfMasterOrInstance(masterOrInstance, external=True):
	"""
	Glyphs 4: GSFontMaster and single GSInstance (type 0) carry their axis
	coordinates in .internalAxesValues (design space) and .externalAxesValues
	(user space), each a tuple of floats in the order of GSFont.axes. The Axis
	Location parameter is not in use anymore for appVersion >= 4.0.
	Returns such a tuple (entries may be None if an axis has no value), or None
	if the object does not carry these values (Glyphs 2 and 3, or an instance
	that is not a single instance).
	"""
	if not isGlyphs4OrHigher():
		return None
	try:
		if external:
			values = masterOrInstance.externalAxesValues
		else:
			values = masterOrInstance.internalAxesValues
	except:
		return None
	if values is None:
		return None
	axesValues = []
	for value in values:
		try:
			axesValues.append(float(value))
		except:
			axesValues.append(None)
	if not axesValues:
		return None
	return tuple(axesValues)


def axisDictWithVirtualMastersForFont(thisFont, axisDict):
	# go through *all* virtual masters:
	virtualMasters = [cp for cp in thisFont.customParameters if cp.name == "Virtual Master" and cp.active]
	for virtualMaster in virtualMasters:
		for axis in virtualMaster.value:
			name = axis["Axis"]
			location = int(axis["Location"])
			if name not in axisDict.keys():
				axisDict[name] = {
					"min": location,
					"max": location
				}
				continue
			if location < axisDict[name]["min"]:
				axisDict[name]["min"] = location
			if location > axisDict[name]["max"]:
				axisDict[name]["max"] = location
	return axisDict


def particleInstancesOfFont(thisFont):
	# Glyphs 4: a particle set is a GSInstance of type 4; its name particles
	# are the STAT entries from which the exported style names are constructed
	if not Glyphs.versionNumber or Glyphs.versionNumber < 4:
		return []
	particleInstances = []
	for thisInstance in thisFont.instances:
		try:
			if thisInstance.type == 4 and instanceIsActive(thisInstance):
				particleInstances.append(thisInstance)
		except:
			pass
	return particleInstances


def particleStylesOfInstance(thisFont, particleInstance):
	"""
	Multiplies the name particles of all axes with each other, in the order of
	the font's axes, and returns a list of (styleName, axisValues) tuples,
	axisValues being a dict {axisTag: axisValue}. Elidable particles disappear
	when combined with others; if a style consists of elidable particles only,
	the instance name is the fallback.
	"""
	axisTags = []
	particlesPerAxis = []
	# GSInstance.nameParticles is a list of axis groups (one list of particles per axis), parallel to the font's axes:
	for axisGroup, axis in zip(particleInstance.nameParticles, thisFont.axes):
		if not axisGroup:
			continue
		axisTags.append(axis.axisTag)
		particlesPerAxis.append(list(axisGroup))
	if not particlesPerAxis:
		return []

	styles = []
	for particleCombination in product(*particlesPerAxis):
		nameParts = [particle.name for particle in particleCombination if not particle.isElidable()]
		styleName = " ".join(nameParts) if nameParts else particleInstance.name
		axisValues = {}
		for axisTag, particle in zip(axisTags, particleCombination):
			# the sliders work in user space, so use external coordinates (internal as fallback):
			axisValue = particle.external
			if axisValue is None:
				axisValue = particle.internal
			if axisValue is None:
				continue
			axisValues[axisTag] = axisValue
		styles.append((styleName, axisValues))
	return styles


def generateAxisDict(thisFont: GSFont):

	axisDict = axisDictWithVirtualMastersForFont(thisFont, {})
	for m in thisFont.allMasters():
		coords = axisLocationOfMasterOrInstance(thisFont, m)
		for axis in thisFont.axes:
			axisName = axis.name
			axisPos = float(coords.get(axis.axisTag, None))
			if axisName not in axisDict:
				axisDict[axisName] = {
					"min": axisPos,
					"max": axisPos,
					"tag": axis.axisTag,
				}
			if axisPos < axisDict[axisName]["min"]:
				axisDict[axisName]["min"] = axisPos
			if axisPos > axisDict[axisName]["max"]:
				axisDict[axisName]["max"] = axisPos
			if "tag" not in axisDict[axisName]:
				axisDict[axisName]["tag"] = axis.axisTag

	# Glyphs 4: for axes covered by name particles (GSInstance type 4),
	# the sliders use the particle values (external, internal as fallback):
	for particleInstance in particleInstancesOfFont(thisFont):
		for axis in thisFont.axes:
			particles = particleInstance.nameParticles[axis.axisId]
			if not particles:
				continue
			particleValues = [particle.external if particle.external is not None else particle.internal for particle in particles]
			particleValues = [value for value in particleValues if value is not None]
			if not particleValues:
				continue
			axisDict[axis.name] = {
				"min": min(particleValues),
				"max": max(particleValues),
				"tag": axis.axisTag,
			}

	return axisDict


def allUnicodeEscapesOfFont(thisFont):
	allUnicodes = [f"&#x{g.unicode};" for g in thisFont.allGlyphs() if g.unicode and g.export and g.layers[0].shapes]
	return " ".join(allUnicodes)


# features that cannot be triggered one by one through CSS font-feature-settings, or are not part of aalt:
NON_ALTERNATE_FEATURES = ("aalt", "locl", "ccmp", "rvrn", "rlig", "calt", "rclt")


def glyphNamesOfFeatureItem(text, classes):
	"""Resolves a glyph, a @class or a [glyph @class ...] to a list of glyph names; None if it is a sequence."""
	text = text.strip()
	if text.startswith("[") and text.endswith("]") and text.count("[") == 1:
		tokens = text[1:-1].split()
	elif len(text.split()) == 1:
		tokens = [text]
	else:
		return None
	names = []
	for token in tokens:
		if token.startswith("@"):
			names.extend(classes.get(token[1:], []))
		else:
			names.append(token)
	return names


def alternateEntriesOfFont(thisFont):
	"""
	One-to-one substitutions (single and alternate substitutions, as listed in aalt) from the font's feature code,
	as a list of dicts for the grid view: a base character plus the feature that turns it into the alternate.
	"""
	featureCodes = {}
	featureOrder = []
	for feature in thisFont.features:
		if not getattr(feature, "active", True):
			continue
		featureCodes[feature.name] = re.sub(r"#[^\n]*", "", feature.code or "")
		featureOrder.append(feature.name)

	# a manual aalt dictates the order: feature xxxx;
	aaltTags = re.findall(r"\bfeature\s+(\w{4})\s*;", featureCodes.get("aalt", ""))
	tags = [tag for tag in aaltTags if tag in featureCodes] or [tag for tag in featureOrder if tag not in NON_ALTERNATE_FEATURES]

	# glyph classes from the font, the prefixes and the feature code:
	classes = {}
	classSources = [f"@{c.name} = [{c.code}];" for c in thisFont.classes]
	classSources += [(prefix.code or "") for prefix in thisFont.featurePrefixes]
	classSources += list(featureCodes.values())
	for source in classSources:
		for className, members in re.findall(r"@([\w.]+)\s*=\s*\[([^\]]*)\]\s*;", re.sub(r"#[^\n]*", "", source)):
			classes[className] = glyphNamesOfFeatureItem(f"[{members}]", classes) or []

	entries = []
	seen = set()
	colorIndex = 0
	rulePattern = re.compile(r"\bsub(?:stitute)?\s+([^;]+?)\s+(by|from)\s+([^;]+?)\s*;")
	for tag in tags:
		featureEntries = []
		for sourceText, keyword, targetText in rulePattern.findall(featureCodes[tag]):
			if "'" in sourceText:
				continue  # contextual
			sources = glyphNamesOfFeatureItem(sourceText, classes)
			targets = glyphNamesOfFeatureItem(targetText, classes)
			if not sources or not targets:
				continue
			pairs = []
			if keyword == "from":
				if len(sources) == 1:
					pairs = [(sources[0], target, index + 1) for index, target in enumerate(targets)]
			elif len(targets) == 1:
				pairs = [(source, targets[0], 1) for source in sources]
			elif len(targets) == len(sources):
				pairs = [(source, target, 1) for source, target in zip(sources, targets)]
			for sourceName, targetName, index in pairs:
				key = (tag, sourceName, targetName)
				sourceGlyph = thisFont.glyphs[sourceName]
				targetGlyph = thisFont.glyphs[targetName]
				if key in seen or sourceName == targetName or not sourceGlyph or not targetGlyph:
					continue
				if not sourceGlyph.unicode:
					continue  # can only show alternates of encoded glyphs
				seen.add(key)
				entry = {
					"c": int(sourceGlyph.unicode, 16),
					"u": sourceGlyph.unicode,
					"n": targetName,
					"b": sourceName,
					"f": tag,
					"i": index,
					"k": colorIndex,
				}
				if targetGlyph.category:
					entry["cat"] = targetGlyph.category
				if targetGlyph.subCategory:
					entry["sub"] = targetGlyph.subCategory
				featureEntries.append(entry)
		if featureEntries:
			entries.extend(featureEntries)
			colorIndex += 1
	return entries


def allGlyphInfosOfFont(thisFont):
	# Collect per-glyph info for the grid view (code point + metadata for tooltips).
	glyphInfos = []
	for g in thisFont.allGlyphs():
		if not (g.unicode and g.export and g.layers[0].shapes):
			continue
		entry = {"c": int(g.unicode, 16)}
		entry["u"] = g.unicode
		entry["n"] = g.name
		try:
			glyphInfo = g.glyphInfo
		except:
			glyphInfo = None
		if glyphInfo is not None and glyphInfo.desc:
			entry["d"] = glyphInfo.desc
		if g.category:
			entry["cat"] = g.category
		if g.subCategory:
			entry["sub"] = g.subCategory
		glyphInfos.append(entry)
	glyphInfos.extend(alternateEntriesOfFont(thisFont))
	return json.dumps(glyphInfos, ensure_ascii=False)


featureDescriptions = {
	"aalt": "Access All Alternates",
	"afrc": "Alternative Fractions",
	"c2sc": "Small Capitals From Capitals",
	"calt": "Contextual Alternates",
	"case": "Case-Sensitive Forms",
	"cpsp": "Capital Spacing",
	"cswh": "Contextual Swash",
	"dlig": "Discretionary Ligatures",
	"dnom": "Denominators",
	"expt": "Expert Forms",
	"frac": "Fractions",
	"hist": "Historical Forms",
	"hlig": "Historical Ligatures",
	"kern": "Kerning",
	"liga": "Standard Ligatures",
	"lnum": "Lining Figures",
	"locl": "Localized Forms",
	"numr": "Numerators",
	"onum": "Oldstyle Figures",
	"ordn": "Ordinals",
	"ornm": "Ornaments",
	"pcap": "Petite Capitals",
	"pnum": "Proportional Figures",
	"salt": "Stylistic Alternates",
	"sinf": "Scientific Inferiors",
	"smcp": "Small Capitals",
	"subs": "Subscript",
	"sups": "Superscript",
	"swsh": "Swash",
	"titl": "Titling",
	"tnum": "Tabular Figures",
	"unic": "Unicase",
	"zero": "Slashed Zero",
}


def featureTitle(featureTag):
	description = featureDescriptions.get(featureTag)
	if featureTag.startswith("ss") and featureTag not in featureDescriptions:
		description = "Stylistic Set %s" % featureTag[2:]
	elif featureTag.startswith("cv") and featureTag not in featureDescriptions:
		description = "Character Variant %s" % featureTag[2:]
	if description:
		return "%s (%s)" % (description, featureTag)
	return featureTag


def featureFullName(thisFeature):
	# Prefer the human-readable name Glyphs provides, fall back to our own map.
	try:
		fullName = thisFeature.fullName()
		if fullName:
			return fullName
	except:
		pass
	return featureTitle(thisFeature.name)


def featureListForFont(thisFont):
	returnString = ""
	featureList = [(f.name, f.notes, featureFullName(f)) for f in thisFont.features if f.name not in ("ccmp", "aalt", "locl", "kern", "calt", "liga", "clig", "rlig", "rclt", "rvrn") and not f.disabled()]
	for (f, n, fullName) in featureList:
		# <input type="checkbox" name="kern" id="kern" value="kern" class="otFeature" onchange="updateFeatures()" checked><label for="kern" class="otFeatureLabel">kern</label>
		if f.startswith("ss") and n and n.startswith("Name:"):
			# stylistic set name:
			setName = n.splitlines()[0][5:].strip()
			featureItem = '\t\t\t\t<input type="checkbox" name="%s" id="%s" value="%s" class="otFeature" onchange="updateFeatures()"><label for="%s" class="otFeatureLabel" title="%s">%s<span class="tooltip">%s</span></label>\n' % (
				f, f, f, f, fullName, f, setName
			)
		else:
			# non-ssXX features
			featureItem = '\t\t\t\t<input type="checkbox" name="%s" id="%s" value="%s" class="otFeature" onchange="updateFeatures()"><label for="%s" class="otFeatureLabel" title="%s">%s</label>\n' % (
				f, f, f, f, fullName, f
			)
		if featureItem not in returnString:
			returnString += featureItem
	return returnString.rstrip()


def allOTVarSliders(thisFont, variableFontSetting=None):
	axisDict = generateAxisDict(thisFont)

	minValues, maxValues = {}, {}
	for axis in axisDict.keys():
		tag = axisDict[axis]["tag"]
		minValues[tag] = axisDict[axis]["min"]
		maxValues[tag] = axisDict[axis]["max"]

	html = ""
	for axis in thisFont.axes:
		try:
			# Glyphs 2:
			axisName = unicode(axis["Name"])  # noqa: F821
		except:
			# Glyphs 3:
			axisName = axis.name
		minValue = axisDict[axisName]["min"]
		maxValue = axisDict[axisName]["max"]
		axisTag = axisDict[axisName]["tag"]

		startValue = originValueForAxisName(axisName, thisFont, minValue, maxValue, variableFontSetting=variableFontSetting)

		html += "\t\t\t<div class='labeldiv'><label class='sliderlabel' id='label_%s' name='%s'>%s</label><div class='sliderRow'><input type='range' min='%i' max='%i' value='%i' class='slider' id='%s' oninput='updateSlider();'><button class='playBtn' id='play_%s' onclick='toggleAnimation(\"%s\")'>&#9654;</button></div></div>\n" % (
			axisTag, axisName, axisName, minValue, maxValue, startValue, axisTag, axisTag, axisTag
		)

	return html


def originMasterForSetting(thisFont, variableFontSetting=None):
	if variableFontSetting:
		return originMasterOfInstance(variableFontSetting)
	return originMasterOfFont(thisFont)


def originValueForAxisName(axisName, thisFont, minValue, maxValue, variableFontSetting=None):
	originMaster = originMasterForSetting(thisFont, variableFontSetting=variableFontSetting)
	if not originMaster:
		return minValue

	# user space location of the origin master (Glyphs 4: .externalAxesValues,
	# Glyphs 2 and 3: Axis Location parameter, design space as fallback):
	coords = axisLocationOfMasterOrInstance(thisFont, originMaster)
	for axis in thisFont.axes:
		if axis.name != axisName:
			continue
		axisValue = coords.get(axis.axisTag, None)
		if axisValue is None:
			break
		# keep the slider start value inside the slider range:
		return max(minValue, min(maxValue, float(axisValue)))

	return minValue


def defaultVariationCSS(thisFont, variableFontSetting=None):
	# font-variation-settings are in user space, so use the same values
	# the sliders are built with, and start out at the origin master:
	originMaster = originMasterForSetting(thisFont, variableFontSetting=variableFontSetting)
	if not originMaster:
		originMaster = thisFont.masters[0]
	coords = axisLocationOfMasterOrInstance(thisFont, originMaster)

	defaultValues = []
	for axis in thisFont.axes:
		try:
			# Glyphs 3:
			tag = axis.axisTag
		except:
			# Glyphs 2:
			tag = axis["Tag"]
		value = coords.get(tag, None)
		if value is None:
			continue
		cssValue = f'"{tag}" {float(value)}'
		defaultValues.append(cssValue)

	return ", ".join(defaultValues)


def buildHTML(fullName, fileName, unicodeEscapes, otVarSliders, variationCSS, featureList, styleMenu, fontLangMenu, shouldCreateSamsa=False, defaultSize=None, glyphInfos="[]", plainSuffix="ttf", exportFolder=None):
	samsaPlaceholder = "<!-- placeholder for external links, hold down OPTION and SHIFT while running the script -->"
	htmlContent = """<html>
	<meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate" />
	<meta http-equiv="Content-type" content="text/html; charset=utf-8" />
	<meta http-equiv="X-UA-Compatible" content="IE=9" />
	<head>
		###baseElement###
		<title>OTVar Test: ###fontFamilyNameWithSpaces###</title>
		<style id="font-declaration">
			@font-face {
				font-family: "###fontFamilyName###";
				src: url("###fontFileName###");
			}
		</style>
		<style>
			body {
				padding: 0;
				margin: auto;
				overflow-x: hidden;
			}
			#flexbox {
				position: relative;
				display: flex;
				flex-flow: column;
				height: 100%%;
			}
			#controls {
				/* overlays the text area (which pads itself by the controls' height), so the font shows through while scrolling */
				position: absolute;
				top: 0;
				left: 0;
				z-index: 10;
				background-color: rgba(255, 255, 255, 0.4);
				margin: 2px 0 0 0;
				padding: 0;
				width: 100%%;
				border: 0px solid transparent;
				height: auto;
				user-select: none;
				-moz-user-select: none;
				-webkit-user-select: none;
			}

/* OTVar Sliders: */
			.labeldiv {
				width: 49.2%%;
				padding: 0 0 0 0.2%%;
				margin: auto;
				display: inline-block;
			}
			label {
				z-index: 2;
				position: absolute;
				pointer-events: none;
				height: 2em;
				margin: 0;
				padding: 0.5em 1em;
				vertical-align: text-top;
				font: x-small sans-serif;
				color: black;
				opacity: 0.5;
			}
			.slider {
				z-index: 1;
				position: relative;
				-webkit-appearance: none;
				-moz-appearance: none;
				appearance: none;
				width: 100%%;
				height: 2em;
				border-radius: 5px;
				background: #eee;
				padding: auto;
				margin: auto;
			}
			.slider::-webkit-slider-thumb {
				z-index: 3;
				position: relative;
				-webkit-appearance: none;
				-moz-appearance: none;
				appearance: none;
				width: 16px;
				height: 2em;
				border-radius: 5px;
				background: #777;
				cursor: auto;
			}

/* Slider play button: */
			.sliderRow {
				display: flex;
				align-items: stretch;
			}
			.sliderRow .slider {
				flex: 1;
				min-width: 0;
			}
			.playBtn {
				flex: 0 0 auto;
				background: #eee;
				border: none;
				cursor: pointer;
				width: 2em;
				font-size: 0.85em;
				border-radius: 0 5px 5px 0;
				color: #555;
				padding: 0;
				user-select: none;
				-webkit-user-select: none;
			}
			.playBtn:hover { background: #ccc; }

/* Feature Buttons: */
			#featureControls {
				font-size: x-small;
				font-family: sans-serif;
				padding: 0 0.2%%;
			}
			#featureControls .emojiButton {
				vertical-align: -50%%;
				font-size: small;
			}
			.emojiButton {
				cursor: pointer;
				text-decoration: none;
				display: inline-block;
				margin: 0 .04em;
			}
			.otFeatureLabel, .otFeature {
				font-size: small;
				position: relative;
				opacity: 1;
				pointer-events: auto;
				white-space: nowrap;
			}
			.otFeatureLabel, select {
				padding: 0.2em 0.5em 0.3em 0.5em;
				margin: 0 .04em;
				line-height: 2em;
				color: #666;
				background-color: #ddd;
				border-radius: 0.3em;
				border: 0;
				text-align: center;
				z-index: 6;
			}
			select {
				position: relative;
				margin: 0.25em 0.15em;
				height: 2.1em;
				font: x-small sans-serif;
				vertical-align: top;
			}
			.otFeature {
				visibility: collapse;
				margin: 0 -1em 0 0;
			}
			input[type=checkbox]:checked + label {
				visibility: visible;
				color: #eee;
				background-color: #555;
				position: relative;
			}
			.otFeatureLabel .tooltip {
				visibility: hidden;
				background-color: #333;
				color: white;
				text-align: center;
				padding: 0px 5px;
				top: -2em;
				left: 0;
				position: absolute;
				z-index: 8;
			}
			.otFeatureLabel:hover .tooltip {
				visibility: visible;
			}

/* Sample Text Area: */
			#textarea {
				flex: 1 1 auto;
				border: 0 solid transparent;
				margin: auto;
				padding: var(--controls-height, 0px) 0 0.6em 0; /* room for the overlaying controls */
				line-height: 1em;
				width: 100%%;
				color: black;
				font: ###defaultSize###px "###fontFamilyName###";
				font-feature-settings: "kern" on, "liga" on, "calt" on, "locl" on;
				-moz-font-feature-settings: "kern" on, "liga" on, "calt" on, "locl" on;
				-webkit-font-feature-settings: "kern" on, "liga" on, "calt" on, "locl" on;
				-ms-font-feature-settings: "kern" on, "liga" on, "calt" on, "locl" on;
				-o-font-feature-settings: "kern" on, "liga" on, "calt" on, "locl" on;
				font-variation-settings: ###variationSettings###;
				overflow-x: hidden;
				overflow-y: scroll;
				word-wrap: break-word;
			}
			/* vertical metrics: a band as high as the font's content area (ascender to descender),
			   --metrics-band-height and --metrics-band-top are measured in computeMetricsBand() */
			:root {
				--metrics-color: rgba(160, 160, 160, 0.1);
			}
			body[data-metrics] #textarea {
				background-image: linear-gradient(var(--metrics-color), var(--metrics-color));
				background-repeat: no-repeat;
				background-attachment: local;
				background-size: 100%% var(--metrics-band-height, 1em);
				background-position: 0 calc(var(--metrics-band-top, 0px) + var(--controls-height, 0px));
			}
			body[data-metrics] .gridCell {
				background-image: linear-gradient(var(--metrics-color), var(--metrics-color));
				background-repeat: no-repeat;
				background-size: 100%% var(--metrics-band-height, 1em);
				background-position: 0 50%%;
			}
			.○ {
				-webkit-text-stroke: 1px black;
				-webkit-text-fill-color: #FFF0;
			}
			div:focus {
				outline: 0px solid transparent;
			}

/* Grid View: */
			#gridview {
				flex: 1 1 auto;
				flex-wrap: wrap;
				align-content: flex-start;
				overflow-y: scroll;
				padding: calc(var(--controls-height, 0px) + 0.2em) 0.2em 0.2em 0.2em; /* start below the overlaying controls */
				font-family: "###fontFamilyName###";
				font-feature-settings: "kern" on, "liga" on, "calt" on, "locl" on;
				-moz-font-feature-settings: "kern" on, "liga" on, "calt" on, "locl" on;
				-webkit-font-feature-settings: "kern" on, "liga" on, "calt" on, "locl" on;
				font-size: ###defaultSize###px;
				font-variation-settings: ###variationSettings###;
				color: black;
			}
			.gridCell {
				display: inline-flex;
				justify-content: center;
				align-items: center;
				box-sizing: border-box;
				flex: 0 0 auto;
				width: var(--grid-cell-size, 56px);
				height: var(--grid-cell-size, 56px);
				position: relative;
				border: 1px solid #eee;
				line-height: 1;
				cursor: default;
			}
			.gridCell:hover {
				background-color: #eef;
			}
			/* alternates (one-to-one substitutions), alternating colors per OT feature: */
			:root {
				--featA-bg: #e8f6e8; --featA-border: #8fcf8f; --featA-text: #165a1c;
				--featB-bg: #e8f0fb; --featB-border: #8db4e6; --featB-text: #17407a;
			}
			.gridCell.featA { background-color: var(--featA-bg); border-color: var(--featA-border); --tag-text: var(--featA-text); }
			.gridCell.featB { background-color: var(--featB-bg); border-color: var(--featB-border); --tag-text: var(--featB-text); }
			.gridCell.featA:hover, .gridCell.featB:hover { box-shadow: inset 0 0 0 999px rgba(128, 128, 128, 0.15); }
			/* base glyphs that an active OT feature button substitutes: yellow backdrop, alternates stay blue/green */
			.gridCell.featHit { background-color: rgba(255, 215, 0, 0.3); }
			.featTag {
				display: none;
				position: absolute;
				left: 0;
				bottom: -16px;
				width: 100%%;
				height: 16px;
				font: 11px/16px sans-serif;
				font-variation-settings: normal;
				font-feature-settings: normal;
				text-align: center;
				color: var(--tag-text);
				-webkit-text-stroke: 0;
				-webkit-text-fill-color: var(--tag-text);
				overflow: hidden;
			}
			#gridview[data-tags] .gridCell.featA, #gridview[data-tags] .gridCell.featB { border-bottom-width: 16px; }
			#gridview[data-tags] .featTag { display: block; }
			#gridTooltip {
				display: none;
				position: fixed;
				z-index: 30;
				background: #f6f6f6;
				color: #222;
				border: 1px solid #ccc;
				padding: 0.4em 0.7em;
				border-radius: 0.3em;
				pointer-events: none;
				font: 12px sans-serif;
				line-height: 1.4;
				text-align: center;
				box-shadow: 0 2px 8px rgba(0,0,0,0.3);
			}
			#gridTooltip .refGlyph {
				font-family: "Noto Sans", "Noto Serif", -apple-system, BlinkMacSystemFont, system-ui, sans-serif;
				font-size: 2.5em;
				line-height: 1.1;
				font-variation-settings: normal;
			}
			#gridTooltip .tooltipFeature {
				color: #e07b00;
				font-weight: bold;
			}
			#gridTooltip .cellMeta {
				font: 12px sans-serif;
			}

/* Footer paragraph: */
			#helptext {
				position: fixed;
				background: transparent;
				bottom: 0;
				width: 100%%;
				color: #888;
				font: x-small sans-serif;
			}
			a {
				color: #333;
			}

/* Print: */
			@media print {
				#helptext, #helptext *,
				#controls, #controls *,
				#featureControls,
				#styleMenu, #styleMenu *,
				.otFeature,
				#gridview, #gridview * {
					display: none !important;
				}
			}

/* Dark Mode: */
			@media (prefers-color-scheme: dark) {
				body { background: #000; }
				p { color: #eee; }
				#textInput{
					color: #eee;
					background-color: #222;
					background: #222;
				}
				label { color: #fff; }
				.otFeatureLabel {
					color: #999;
					background-color: #333;
				}
				input[type=checkbox]:checked + label {
					color: #111;
					background-color: #888;
				}

				.slider { background: #333; }
				.slider::-webkit-slider-thumb { background: #888; }
				a { color: #ccc; }
				.playBtn { background: #333; color: #aaa; }
				.playBtn:hover { background: #555; }

				#controls {
					background-color: rgba(0, 0, 0, 0.4);
				}
				#textarea {
					color: white;
					background-color: black;
				}
				#gridview {
					color: white;
					background-color: black;
				}
				.gridCell { border-color: #333; }
				.gridCell:hover { background-color: #223; }
				:root {
					--featA-bg: #0e2a12; --featA-border: #2d7a35; --featA-text: #a9e3af;
					--featB-bg: #0d1c33; --featB-border: #2a5fa8; --featB-text: #a8c8f5;
				}
				#gridTooltip { background: #333; color: white; border-color: #333; }
				:root { --metrics-color: rgba(128, 128, 128, 0.3); }
				.○ {
					-webkit-text-stroke: 1px white;
					-webkit-text-fill-color: #0000;
				}
			}

		</style>
		<script>
			document.addEventListener('keyup', keyAnalysis);
			document.addEventListener('keyup', sliderPrecision);
			document.addEventListener('keydown', sliderPrecision);

			const sliders = document.getElementsByClassName('slider');
			const glyphInfos = ###glyphInfos###;
			const glyphNameForCodePoint = {};
			for (const info of glyphInfos) {
				if (!info.f && info.n && !(info.c in glyphNameForCodePoint)) {
					glyphNameForCodePoint[info.c] = info.n;
				}
			}
			const plainFormat = {label: "###plainLabel###", suffix: "###plainSuffix###"};

			const animStates = {};
			const animFreq = [0, 1/2.1, 1/1.3, 1/0.8]; // cycles/second for speeds 0-3
			let animLoopMode = false; // false: back and forth with ease (cosine), true: linear min->max, then restart at min
			function setAxisSpeed(axisTag, newSpeed) {
				if (!animStates[axisTag]) {
					animStates[axisTag] = {speed: 0, animId: null, startTime: 0, phaseOffset: 0};
				}
				const state = animStates[axisTag];
				const now = performance.now();
				let currentPhase;
				if (state.speed > 0 && animLoopMode) {
					const t = (now - state.startTime) / 1000;
					currentPhase = (state.phaseOffset + animFreq[state.speed] * t) %% 1;
				} else if (state.speed > 0) {
					const t = (now - state.startTime) / 1000;
					currentPhase = 2 * Math.PI * animFreq[state.speed] * t + state.phaseOffset;
				} else {
					const slider = document.getElementById(axisTag);
					const minV = parseFloat(slider.min), maxV = parseFloat(slider.max);
					if (animLoopMode) {
						currentPhase = maxV > minV ? (parseFloat(slider.value) - minV) / (maxV - minV) : 0;
					} else {
						const center = (minV + maxV) / 2, amplitude = (maxV - minV) / 2;
						const ratio = amplitude > 0 ? (parseFloat(slider.value) - center) / amplitude : 0;
						currentPhase = Math.acos(Math.max(-1, Math.min(1, ratio)));
					}
				}
				if (state.animId) { cancelAnimationFrame(state.animId); state.animId = null; }
				state.speed = newSpeed;
				const btn = document.getElementById('play_' + axisTag);
				const symbols = ['▶', '①', '②', '③'];
				if (btn) btn.textContent = symbols[state.speed];
				if (state.speed === 0) { updatePlayAllButton(); return; }
				state.startTime = now;
				state.phaseOffset = currentPhase;
				// axes spanning 0 to 1 (e.g. ital) would snap to their coarse step, so animate them continuously:
				const animSlider = document.getElementById(axisTag);
				if (animSlider && parseFloat(animSlider.max) - parseFloat(animSlider.min) <= 1) {
					animSlider.step = 0.005;
				}
				function animFrame(time) {
					const s = animStates[axisTag];
					if (!s || s.speed === 0) return;
					const slider = document.getElementById(axisTag);
					const minV = parseFloat(slider.min), maxV = parseFloat(slider.max);
					const center = (minV + maxV) / 2, amplitude = (maxV - minV) / 2;
					const t = (time - s.startTime) / 1000;
					if (animLoopMode) {
						slider.value = minV + (maxV - minV) * ((s.phaseOffset + animFreq[s.speed] * t) %% 1);
					} else {
						slider.value = center + amplitude * Math.cos(s.phaseOffset + 2 * Math.PI * animFreq[s.speed] * t);
					}
					updateSlider();
					s.animId = requestAnimationFrame(animFrame);
				}
				state.animId = requestAnimationFrame(animFrame);
				updatePlayAllButton();
			}
			function toggleLoopMode() {
				// restart running animations from their current slider positions in the new mode
				const running = [];
				for (const axisTag in animStates) {
					const state = animStates[axisTag];
					if (state.speed > 0) {
						running.push([axisTag, state.speed]);
						if (state.animId) { cancelAnimationFrame(state.animId); state.animId = null; }
						state.speed = 0;
					}
				}
				animLoopMode = !animLoopMode;
				const btn = document.getElementById('loopMode');
				if (btn) {
					btn.textContent = animLoopMode ? '🔂' : '🔁';
					btn.title = animLoopMode ? 'Play mode: continuous loop from min to max (click for back and forth with ease)' : 'Play mode: back and forth with ease (click for continuous loop from min to max)';
				}
				for (const [axisTag, speed] of running) setAxisSpeed(axisTag, speed);
			}
			function toggleAnimation(axisTag) {
				const current = animStates[axisTag] ? animStates[axisTag].speed : 0;
				setAxisSpeed(axisTag, (current + 1) %% 4);
			}
			function pauseAllAnimations() {
				for (const axisTag in animStates) {
					const state = animStates[axisTag];
					if (state.speed > 0) {
						if (state.animId) { cancelAnimationFrame(state.animId); state.animId = null; }
						state.speed = 0;
						const btn = document.getElementById('play_' + axisTag);
						if (btn) btn.textContent = '▶';
					}
				}
				updatePlayAllButton();
			}
			function anyAxisAnimating() {
				for (const axisTag in animStates) {
					if (animStates[axisTag].speed > 0) return true;
				}
				return false;
			}
			function updatePlayAllButton() {
				const btn = document.getElementById('playAll');
				if (btn) btn.textContent = anyAxisAnimating() ? '⏸️' : '▶️';
			}
			function playAllAxes() {
				// speeds cycle 1,2,3,1,2,3,… so multiple axes cover more of the design space
				const btns = document.getElementsByClassName('playBtn');
				for (let i = 0; i < btns.length; i++) {
					const axisTag = btns[i].id.substring(5); // strip "play_"
					setAxisSpeed(axisTag, (i %% 3) + 1);
				}
			}
			function togglePlayAll() {
				if (anyAxisAnimating()) {
					pauseAllAnimations();
				} else {
					playAllAxes();
				}
			}
			let gridTooltip = null;
			function ensureGridTooltip() {
				if (!gridTooltip) {
					gridTooltip = document.createElement('div');
					gridTooltip.id = 'gridTooltip';
					document.body.appendChild(gridTooltip);
				}
				return gridTooltip;
			}
			let gridTooltipsEnabled = true;
			function activeFeaturesAffecting(codePoint) {
				// tags of the active feature buttons that substitute this character (in aalt order, without duplicates)
				const activeFeatures = new Set();
				for (const checkbox of document.getElementsByClassName("otFeature")) {
					if (checkbox.checked) activeFeatures.add(checkbox.name);
				}
				const tags = [];
				for (const info of glyphInfos) {
					if (info.f && info.c === codePoint && activeFeatures.has(info.f) && !tags.includes(info.f)) tags.push(info.f);
				}
				return tags;
			}
			function updateGridHighlights() {
				// yellow backdrop for base glyphs that an active feature button substitutes (one-to-one substitutions
				// known from the alternates); the alternate cells themselves keep their blue/green
				const activeFeatures = new Set();
				for (const checkbox of document.getElementsByClassName("otFeature")) {
					if (checkbox.checked) activeFeatures.add(checkbox.name);
				}
				const affected = new Set();
				for (const info of glyphInfos) {
					if (info.f && activeFeatures.has(info.f)) affected.add(String(info.c));
				}
				for (const cell of document.getElementById('gridview').getElementsByClassName('gridCell')) {
					const isBaseCell = !cell.classList.contains('featA') && !cell.classList.contains('featB');
					cell.classList.toggle('featHit', isBaseCell && affected.has(cell.dataset.cp));
				}
			}
			function buildGridView() {
				const grid = document.getElementById('gridview');
				grid.innerHTML = '';
				const tooltip = ensureGridTooltip();
				for (const info of glyphInfos) {
					const ch = String.fromCodePoint(info.c);
					const cell = document.createElement('div');
					cell.className = 'gridCell';
					cell.textContent = ch;
					cell.dataset.cp = info.c;
					if (info.f) {
						// alternate: show the substitution of this feature only, independent of the feature buttons
						cell.classList.add(info.k %% 2 == 0 ? 'featA' : 'featB');
						cell.style.setProperty('font-feature-settings', '"' + info.f + '" ' + info.i);
						const tag = document.createElement('span');
						tag.className = 'featTag';
						tag.textContent = info.f;
						cell.appendChild(tag);
					}
					function showTooltip() {
						tooltip.innerHTML = '';
						const refGlyph = document.createElement('div');
						refGlyph.className = 'refGlyph';
						refGlyph.textContent = ch;
						tooltip.appendChild(refGlyph);
						const metaLines = [];
						if (info.f) {
							metaLines.push('Feature: ' + info.f + (info.i > 1 ? ' (alternate ' + info.i + ')' : ''));
							metaLines.push('/' + info.n);
							metaLines.push('Alternate of /' + info.b + ' (U+' + info.u + ')');
						} else if (info.u) {
							metaLines.push('U+' + info.u);
						}
						if (!info.f) {
							const accessTags = activeFeaturesAffecting(info.c);
							if (accessTags.length > 0) metaLines.push({substitutedBy: accessTags});
						}
						if (info.d) metaLines.push(info.d);
						if (info.cat) metaLines.push(info.cat);
						if (info.sub) metaLines.push(info.sub);
						for (const line of metaLines) {
							const l = document.createElement('div');
							l.className = 'cellMeta';
							if (typeof line === 'string') {
								l.textContent = line;
							} else {
								l.appendChild(document.createTextNode('Substituted by '));
								line.substitutedBy.forEach(function(tag, index) {
									if (index > 0) l.appendChild(document.createTextNode(', '));
									const tagSpan = document.createElement('span');
									tagSpan.className = 'tooltipFeature';
									tagSpan.textContent = tag;
									l.appendChild(tagSpan);
								});
							}
							tooltip.appendChild(l);
						}
						tooltip.style.display = 'block';
					}
					cell.addEventListener('mouseenter', function() {
						if (gridTooltipsEnabled) showTooltip();
					});
					cell.addEventListener('click', function(e) {
						// a click toggles the tooltips (on by default)
						gridTooltipsEnabled = !gridTooltipsEnabled;
						if (gridTooltipsEnabled) {
							showTooltip();
							tooltip.style.left = (e.clientX + 14) + 'px';
							tooltip.style.top = (e.clientY + 14) + 'px';
						} else {
							tooltip.style.display = 'none';
						}
					});
					cell.addEventListener('mousemove', function(e) {
						tooltip.style.left = (e.clientX + 14) + 'px';
						tooltip.style.top = (e.clientY + 14) + 'px';
					});
					cell.addEventListener('mouseleave', function() {
						tooltip.style.display = 'none';
					});
					cell.addEventListener('dblclick', function() {
						openTextInGlyphs(info.n ? '/' + info.n : ch);
					});
					grid.appendChild(cell);
				}
				updateGridHighlights();
			}
			function toggleGridView() {
				const textarea = document.getElementById('textarea');
				const gridview = document.getElementById('gridview');
				const gridToggle = document.getElementById('gridToggle');
				if (gridview.style.display === 'flex') {
					gridview.style.display = 'none';
					if (gridTooltip) gridTooltip.style.display = 'none';
					textarea.style.display = '';
					textarea.focus();
					if (gridToggle) gridToggle.textContent = '🔡';
				} else {
					buildGridView();
					updateSlider();
					gridview.style.display = 'flex';
					textarea.style.display = 'none';
					if (gridToggle) gridToggle.textContent = '🔤';
				}
			}

			function sliderPrecision(event) {
				if (event.shiftKey) {
					for (i = 0; i < sliders.length; i++) {
						sliders[i].step = 0.005;
					}
				} else {
					for (i = 0; i < sliders.length; i++) {
						if (animStates[sliders[i].id] && animStates[sliders[i].id].speed > 0) {
							continue; // keep animated sliders continuous
						}
						if (sliders[i].id == "ital") {
							sliders[i].step = 0.05;
						} else {
							sliders[i].step = 1;
						}
					}
				}
			}
			function version() {
				let version = new Date().getTime();
				return version;
			}
			function currentSuffix() {
				const link = document.getElementById("type");
				if (link.textContent == "W1") return "woff";
				if (link.textContent == "W2") return "woff2";
				return plainFormat.suffix;
			}
			function reloadFontFace() {
				let fontFace = new FontFace("###fontFamilyName###", `url('###fontFileNameWithoutSuffix###.${currentSuffix()}?v=${version()}')`);
				fontFace.load().then(function(loadedFontFace) {
					document.fonts.add(loadedFontFace);
					document.fonts.ready.then(computeMetricsBand); // vertical metrics may have changed
					console.log('Font reloaded');
				}).catch(function(error) {
					console.error('Failed to reload font:', error);
				});
			}
			function keyAnalysis(event) {
				const sizeSlider = document.getElementById("fontsize");
				const lineheightSlider = document.getElementById("lineheight");
				const styleMenu = document.getElementById("styleMenu");
				const styleMenuLength = styleMenu.options.length;

				if (event.metaKey && event.altKey && event.shiftKey && event.code == 'KeyE') {
					openSelectionInGlyphs();
				} else if (event.ctrlKey) {
					if (event.code == 'KeyR') {
						resetParagraph();
					} else if (event.code == 'KeyU') {
						reloadFontFace();
					} else if (event.code == 'KeyL') {
						setLat1();
					} else if (event.code == 'KeyJ') {
						toggleLeftRight();
					} else if (event.code == 'KeyX') {
						toggleInverse();
					} else if (event.code == 'KeyC') {
						toggleCenter();
					} else if (event.code == 'KeyM') {
						toggleMenu();
					} else if (event.code == 'KeyG') {
						toggleGridView();
					} else if (event.code == 'KeyP') {
						togglePlayAll();
					} else if (event.code == 'Period') {
						styleMenu.selectedIndex = (styleMenu.selectedIndex + 1) %% styleMenuLength;
						setStyle(styleMenu.value);
					} else if (event.code == 'Comma') {
						var newIndex = styleMenu.selectedIndex - 1;
						if (newIndex<0) {
							newIndex = styleMenuLength - 1;
						}
						styleMenu.selectedIndex = newIndex;
						setStyle(styleMenu.value);
					} else if (event.key == '+') {
						sizeSlider.value = Math.round(sizeSlider.value*1.25);
						if (sizeSlider.value > parseInt(sizeSlider.max)) {
							sizeSlider.value = sizeSlider.max;
						}
						updateSlider();
					} else if (event.key == '-') {
						sizeSlider.value = Math.round(sizeSlider.value*0.8);
						if (sizeSlider.value < parseInt(sizeSlider.min)) {
							sizeSlider.value = sizeSlider.min;
						}
						updateSlider();
					} else if (event.key == '1') {
						lineheightSlider.value = Math.round(parseInt(lineheightSlider.value)-20);
						if (lineheightSlider.value < parseInt(lineheightSlider.min)) {
							lineheightSlider.value = lineheightSlider.min;
						}
						updateSlider();
					} else if (event.key == '2') {
						lineheightSlider.value = Math.round(parseInt(lineheightSlider.value)+20);
						if (lineheightSlider.value > parseInt(lineheightSlider.max)) {
							lineheightSlider.value = lineheightSlider.max;
						}
						updateSlider();
					}
				}
			}
			function glyphNamesForText(text) {
				// a token is either /glyphname or a single character; characters without a glyph in the font are left out
				const names = [];
				const characters = Array.from(text);
				let i = 0;
				while (i < characters.length) {
					let name = '';
					if (characters[i] === '/') {
						let j = i + 1;
						while (j < characters.length && characters[j] !== '/' && characters[j].trim() !== '') {
							name += characters[j];
							j++;
						}
						if (name) i = j;
					}
					if (!name) {
						name = glyphNameForCodePoint[characters[i].codePointAt(0)];
						i++;
					}
					if (name) names.push(name);
				}
				return names;
			}
			function openTextInGlyphs(text) {
				// opens a new tab with these glyphs in Glyphs, see https://handbook.glyphsapp.com/en/single-page/#url-scheme
				if (!text) return;
				const glyphNames = glyphNamesForText(text);
				if (!glyphNames.length) {
					console.warn('Cannot open in Glyphs: found no glyphs for', text);
					return;
				}
				window.location.href = 'glyphsapp://show/?' + glyphNames.map(function(name) {
					return 'glyph=' + encodeURIComponent(name);
				}).join('&');
			}
			function openSelectionInGlyphs() {
				openTextInGlyphs(window.getSelection().toString());
			}
			function setLanguage(lang) {
				document.body.setAttribute('lang',lang);
			}
			function updateFeatures() {
				// update features based on user input:
				var testtext = getTestText();
				var codeLine = "";
				var checkboxes = document.getElementsByClassName("otFeature")
				for (i = 0; i < checkboxes.length; i++) {
					var checkbox = checkboxes[i];
					if (i != 0) { codeLine += ", " };
					codeLine += '"'+checkbox.name+'" ';
					codeLine += checkbox.checked ? '1' : '0';
					if (checkbox.name=="kern") {
						testtext.style.setProperty("font-kerning", checkbox.checked ? 'normal' : 'none');
					} else if (checkbox.name=="liga") {
						testtext.style.setProperty("font-variant-ligatures", checkbox.checked ? 'common-ligatures contextual' : 'no-common-ligatures no-contextual');
					} else if (checkbox.name=="dlig") {
						testtext.style.setProperty("font-variant-ligatures", checkbox.checked ? 'discretionary-ligatures' : 'no-discretionary-ligatures');
					} else if (checkbox.name=="hlig") {
						testtext.style.setProperty("font-variant-ligatures", checkbox.checked ? 'historical-ligatures' : 'no-historical-ligatures');
					} else if (checkbox.name=="case") {
						testtext.style.textTransform = checkbox.checked ? "uppercase" : "none";
					}
				}
				testtext.style.setProperty("font-feature-settings", codeLine);
				document.getElementById("gridview").style.setProperty("font-feature-settings", codeLine);
				updateGridHighlights();
			}
			function resetParagraph() {
				const defaulttext = "The Quick Brown Fox Jumps Over the Lazy Dog.";
				const testtext = getTestText();
				testtext.innerHTML = defaulttext;
			}
			function setLat1() {
				const lat1 = "ABCDEFGHIJKLMNOPQRSTUVWXYZ abcdefghijklmnopqrstuvwxyz &Agrave;&Aacute;&Acirc;&Atilde;&Auml;&Aring;&AElig;&Ccedil;&Egrave;&Eacute;&Ecirc;&Euml;&Igrave;&Iacute;&Icirc;&Iuml;&ETH;&Ntilde;&Ograve;&Oacute;&Ocirc;&Otilde;&Ouml;&Oslash;&OElig;&THORN;&Ugrave;&Uacute;&Ucirc;&Uuml;&Yacute;&Yuml; &agrave;&aacute;&acirc;&atilde;&auml;&aring;&aelig;&ccedil;&egrave;&eacute;&ecirc;&euml;&igrave;&iacute;&icirc;&iuml;&eth;&ntilde;&ograve;&oacute;&ocirc;&otilde;&ouml;&oslash;&oelig;&thorn;&szlig;&ugrave;&uacute;&ucirc;&uuml;&yacute;&yuml; .,:;&middot;&hellip;&iquest;?&iexcl;!&laquo;&raquo;&lsaquo;&rsaquo; /|&brvbar;\\()[]{}_-&ndash;&mdash;&sbquo;&bdquo;&lsquo;&rsquo;&ldquo;&rdquo;&quot;&#x27; #&amp;&sect;@&bull;&shy;*&dagger;&Dagger;&para; +&times;&divide;&plusmn;=&lt;&gt;&not;&mu; ^~&acute;`&circ;&macr;&tilde;&uml;&cedil; &yen;&euro;&pound;$&cent;&curren;&fnof; &trade;&reg;&copy; 1234567890 &ordf;&ordm;&deg;%%&permil; &sup1;&sup2;&sup3;&frac14;&frac12;&frac34;";
				const testtext = getTestText();
				testtext.innerHTML = lat1;
			}
			function getTestText() {
				return document.getElementById("textarea");
			}
			function updateSlider() {
				var body = getTestText();
				var gridview = document.getElementById("gridview");
				var sliders = document.getElementsByClassName("slider");
				var settingtext = "";
				for (var i = 0; i < sliders.length; i++) {
					var sliderID = sliders[i].id;
					var sliderValue = sliders[i].value;
					var label = document.getElementById("label_"+sliderID);
					var labelName = label.getAttribute("name");

					// decimals shown depend on the span of the slider: up to 1 → 2, up to 20 → 1, beyond → none
					const sliderSpan = Math.abs(parseFloat(sliders[i].max) - parseFloat(sliders[i].min));
					const decimals = (sliderID == "fontsize" || sliderID == "lineheight") ? 0 : (sliderSpan <= 1 ? 2 : (sliderSpan <= 20 ? 1 : 0));
					label.textContent = ""+labelName+": "+parseFloat(sliderValue).toFixed(decimals);

					if (sliderID == "fontsize") {
						// Text Size Slider
						body.style.setProperty("font-size", ""+sliderValue+"px");
						gridview.style.setProperty("font-size", ""+sliderValue+"px");
						document.documentElement.style.setProperty('--grid-cell-size', Math.round(parseFloat(sliderValue) * 1.4) + 'px');
						// from 60px on, alternates carry the name of their feature in a thicker bottom border:
						if (parseFloat(sliderValue) >= 60) {
							gridview.setAttribute('data-tags', '');
						} else {
							gridview.removeAttribute('data-tags');
						}
						label.textContent += "px";
					} else if (sliderID == "lineheight") {
						// Line Height Slider
						body.style.setProperty("line-height", ""+sliderValue/100.0+"em");
						label.textContent += "%%";
					} else {
						// OTVar Slider: collect settings
						if (settingtext != "") { settingtext += ", " };
						settingtext += '"' + sliderID + '" ' + sliderValue;
					}
				}
				// apply OTVar slider settings:
				body.style.setProperty("font-variation-settings", settingtext);
				gridview.style.setProperty("font-variation-settings", settingtext);
				computeMetricsBand();
			}
			function vanish(item) {
				item.style.setProperty("display", "none");
			}
			function toggleLeftRight() {
				const waterfall = document.getElementById("textarea");
				if (waterfall.dir != "rtl") {
					waterfall.dir = "rtl";
					waterfall.align = "right";
				} else {
					waterfall.dir = "";
					waterfall.align = "";
				}
			}
			function toggleCenter() {
				const waterfall = document.getElementById("textarea");
				if (waterfall.align != "center") {
					waterfall.align = "center";
				} else {
					if (waterfall.dir == "rtl") {
						waterfall.align = "right";
					} else {
						waterfall.align = "left";
					}
				}
			}
			function toggleMetrics() {
				document.body.toggleAttribute("data-metrics");
				computeMetricsBand();
			}
			function computeMetricsBand() {
				// the content area of an inline box is what the font's vertical metrics make of it;
				// measure it with an invisible probe that has the same font settings as the test text
				if (!document.body.hasAttribute("data-metrics")) return;
				const testText = getTestText();
				const style = getComputedStyle(testText);
				let probe = document.getElementById("metricsProbe");
				if (!probe) {
					probe = document.createElement("div");
					probe.id = "metricsProbe";
					probe.style.cssText = "position:absolute;visibility:hidden;pointer-events:none;white-space:nowrap;line-height:normal;";
					probe.appendChild(document.createElement("span")).textContent = "Hxg";
					document.body.appendChild(probe);
				}
				probe.style.fontFamily = style.fontFamily;
				probe.style.fontSize = style.fontSize;
				probe.style.fontVariationSettings = style.fontVariationSettings;
				const bandHeight = probe.firstChild.getBoundingClientRect().height;
				let lineHeight = parseFloat(style.lineHeight);
				if (isNaN(lineHeight)) lineHeight = bandHeight; // line-height: normal
				const root = document.documentElement.style;
				root.setProperty("--metrics-band-height", bandHeight + "px");
				root.setProperty("--metrics-band-top", ((lineHeight - bandHeight) / 2) + "px");
			}
			function toggleInverse() {
				const testText = document.getElementById("textarea");
				const gridview = document.getElementById("gridview");
				if (testText) {
					const link = document.getElementById("invert");
					if (testText.className == "●") {
						testText.className = "○";
						if (gridview) gridview.className = "○";
						link.textContent = "🔳";
					} else {
						testText.className = "●";
						if (gridview) gridview.className = "●";
						link.textContent = "🔲";
					}
				}
			}
			function syncControlsHeight() {
				// the controls overlay the text area, which pads itself by their height
				const controls = document.getElementById("controls");
				document.documentElement.style.setProperty("--controls-height", controls.offsetHeight + "px");
			}
			window.addEventListener("DOMContentLoaded", () => {
				new ResizeObserver(syncControlsHeight).observe(document.getElementById("controls"));
				syncControlsHeight();
			});
			function toggleMenu() {
				const menu = document.getElementById("featureControls");
				menu.hidden = !menu.hidden;
			}
			function setFontTypeTo(suffix) {
				const styleId = "font-declaration";
				var fontStyleSheet = document.getElementById(styleId);
				var newFontStyleSheet = document.createElement("style");
				newFontStyleSheet.id = styleId;
				newFontStyleSheet.textContent = `
				@font-face {
					font-family: "###fontFamilyName###";
					src: url("###fontFileNameWithoutSuffix###.${suffix}");
				}`;
				fontStyleSheet.replaceWith(newFontStyleSheet);
			}
			function toggleType() {
				const link = document.getElementById("type");
				if (link.textContent == plainFormat.label) {
					link.textContent = "W1";
					setFontTypeTo("woff");
				} else if (link.textContent == "W1") {
					link.textContent = "W2";
					setFontTypeTo("woff2");
				} else {
					link.textContent = plainFormat.label;
					setFontTypeTo(plainFormat.suffix);
				}
			}
			function setStyle(styleString) {
				pauseAllAnimations();
				const axisStrings = styleString.split(",");
				for (var i = axisStrings.length - 1; i >= 0; i--) {
					const axisSetting = axisStrings[i].split(":");
					const axisTag = axisSetting[0];
					const axisValue = parseFloat(axisSetting[1]);
					const axisSlider = document.getElementById(axisTag);
					if (!Number.isInteger(axisValue)) {
						axisSlider.step = 0.005; // keep fractional values (e.g. ital 0.5) from snapping
					}
					axisSlider.value = axisValue;
					updateSlider();
				}
			}
		</script>
	</head>
	<body onload="updateSlider();resetParagraph();document.getElementById('textarea').focus()">
	<div id="flexbox">
		<div id="controls">
			<!-- OTVar sliders -->
			<div class="labeldiv"><label class="sliderlabel" id="label_fontsize" name="Font Size">Font Size</label><input type="range" min="10" max="1000" value="###defaultSize###" class="slider" id="fontsize" oninput="updateSlider();"></div>
			<div class="labeldiv"><label class="sliderlabel" id="label_lineheight" name="Line Height">Line Height</label><input type="range" min="30" max="300" value="120" class="slider" id="lineheight" oninput="updateSlider();"></div>
###sliders###
			<div id="featureControls">
			<!-- style menu -->
###styleMenu###

			<!-- file type -->
				<a onclick="toggleType();" id="type" class="emojiButton" title="Switch font format (TTF/OTF, WOFF, WOFF2)">###TTW1W2###</a>
				<a onclick="reloadFontFace();" id="reload" class="emojiButton" title="Reload the font from disk (Ctrl-U)">🔄</a>
				<a onclick="toggleGridView();" id="gridToggle" class="emojiButton" title="Toggle grid view of all glyphs (Ctrl-G)">🔡</a>
				<a onclick="togglePlayAll();" id="playAll" class="emojiButton" title="Animate all axes / pause (Ctrl-P)">▶️</a>
				<a onclick="toggleLoopMode();" id="loopMode" class="emojiButton" title="Play mode: back and forth with ease (click for continuous loop from min to max)">🔁</a>

			<!-- Samsa -->
				%s

			<!-- display type (x-ray vs. filled) -->
				<a onclick="toggleInverse();" id="invert" class="emojiButton" title="Toggle x-ray (outline) display (Ctrl-X)">🔲</a>

			<!-- vertical metrics -->
				<a onclick="toggleMetrics();" id="metricsToggle" class="emojiButton" title="Show vertical metrics">↕️</a>

			<!-- OT features -->
				<input type="checkbox" name="kern" id="kern" value="kern" class="otFeature" onchange="updateFeatures()" checked><label for="kern" class="otFeatureLabel" title="Kerning (kern)">kern</label>
				<input type="checkbox" name="liga" id="liga" value="liga" class="otFeature" onchange="updateFeatures()" checked><label for="liga" class="otFeatureLabel" title="Standard Ligatures (liga)">liga</label>
				<input type="checkbox" name="calt" id="calt" value="calt" class="otFeature" onchange="updateFeatures()" checked><label for="calt" class="otFeatureLabel" title="Contextual Alternates (calt)">calt</label>
###featureList###
###languageSelection###
			</div>
		</div>

		<!-- Test Text -->
		<div contenteditable="true" spellcheck="false" autocomplete="true" id="textarea" class="●">
		</div>

		<!-- Grid View -->
		<div id="gridview" style="display:none;">
		</div>
	</div>

	<!-- Disclaimer -->
	<p id="helptext" onmouseleave="vanish(this);">
		<strong>Ctrl-period/comma</strong> step through styles <strong>Ctrl-R</strong> reset charset <strong>Ctrl-U</strong> update font <strong>Ctrl-L</strong> Lat-1 <strong>Ctrl-J</strong> LTR/RTL <strong>Ctrl-C</strong> center <strong>Ctrl-G</strong> grid view <strong>Ctrl-P</strong> play/pause all <strong>Cmd-Opt-Shift-E</strong> selection in Glyphs <strong>2×click</strong> grid glyph in Glyphs <strong>Ctrl-M</strong> toggle menu <strong>Ctrl-X</strong> x-ray <strong>Ctrl +/−</strong> size <strong>Ctrl-1/2</strong> linegap <strong>Shift</strong> high slider precision <em>Not working? Try newer macOS or <a href="https://www.google.com/chrome/">latest Chrome</a>. Hover mouse above this note to make it disappear.</em>
	</p>
	</body>
</html>
""" % (samsaPlaceholder)

	if shouldCreateSamsa:
		samsaReplaceWith = "<a href='samsa-gui.html' class='emojiButton' style='color:rgb(255, 165, 0);' title='Open in Samsa font inspector'>🪲</a>"
	else:
		samsaReplaceWith = samsaPlaceholder

	if exportFolder:
		# the HTML sits next to the export folder, so every relative link points into it;
		# move the HTML into the folder and delete the base element, and the links still work:
		baseElement = '<base href="%s/"> <!-- delete this line if you move this HTML into the folder “%s” -->' % (
			escape(exportFolder, quote=True),
			escape(exportFolder, quote=True),
		)
	else:
		baseElement = '<!--<base href="..">--> <!-- uncomment for keeping the HTML in a subfolder -->'

	typeAppreviations = {
		"otf": "OT",
		"ttf": "TT",
		"woff": "W1",
		"woff2": "W2",
	}
	fileTypeAbbreviation = typeAppreviations[fileName.split(".")[-1]]
	# the plain (non-web) format keeps its own label, otherwise the toggle
	# gets stuck cycling W1/W2 when the export file itself is a woff/woff2:
	plainLabel = typeAppreviations.get(plainSuffix, "TT")

	if not defaultSize:
		defaultSize = "40"
		textLength = len(unicodeEscapes) / 7
		if textLength < 10:
			defaultSize = "400"
		elif textLength < 30:
			defaultSize = "350"
		elif textLength < 50:
			defaultSize = "300"
		elif textLength < 100:
			defaultSize = "200"
		elif textLength < 200:
			defaultSize = "100"

	replacements = (
		("###baseElement###", baseElement),
		("###fontFamilyNameWithSpaces###", fullName),
		("###fontFamilyName###", fullName),
		("The Quick Brown Fox Jumps Over the Lazy Dog.", unicodeEscapes),
		("###sliders###", otVarSliders),
		("###styleMenu###", styleMenu),
		("###variationSettings###", variationCSS),
		("###fontFileName###", fileName),
		("###fontFileNameWithoutSuffix###", ".".join(fileName.split(".")[:-1])),
		("###TTW1W2###", fileTypeAbbreviation),
		("###featureList###", featureList),
		("###languageSelection###", fontLangMenu),
		(samsaPlaceholder, samsaReplaceWith),
		("###defaultSize###", defaultSize),
		("###glyphInfos###", glyphInfos),
		("###plainSuffix###", plainSuffix),
		("###plainLabel###", plainLabel),
	)
	htmlContent = replaceSet(htmlContent, replacements)
	return htmlContent


def originMasterOfFont(thisFont):
	originMaster = thisFont.masters[0]
	originParameter = thisFont.customParameters["Variable Font Origin"]
	if originParameter and thisFont.masters[originParameter]:
		originMaster = thisFont.masters[originParameter]
	return originMaster


def originMasterOfInstance(thisVariableFontSetting):
	thisFont = thisVariableFontSetting.font
	originMaster = thisFont.masters[0]
	originParameter = thisVariableFontSetting.customParameters["Variable Font Origin"]
	if originParameter and thisFont.masters[originParameter]:
		originMaster = thisFont.masters[originParameter]
	return originMaster


def axisLocationOfMasterOrInstance(thisFont, masterOrInstance):
	"""
	Returns dict of axisTag:locationValue in user space, e.g.: {'wght':400,'wdth':100}
	"""
	locDict = {}

	# Glyphs 4: user space coordinates live in .externalAxesValues, with
	# .internalAxesValues (design space) as fallback; the Axis Location
	# parameter is only consulted in Glyphs 2 and 3:
	externalAxesValues = axesValuesOfMasterOrInstance(masterOrInstance, external=True)
	internalAxesValues = axesValuesOfMasterOrInstance(masterOrInstance, external=False)
	if externalAxesValues is None and internalAxesValues is None:
		axisLocationParameter = masterOrInstance.customParameters["Axis Location"]
	else:
		axisLocationParameter = None

	for axisIndex, thisAxis in enumerate(thisFont.axes):
		axisTag = thisAxis.axisTag
		axisValue = None
		for axesValues in (externalAxesValues, internalAxesValues):
			if axesValues and axisIndex < len(axesValues):
				axisValue = axesValues[axisIndex]
				if axisValue is not None:
					break
		if axisValue is None and axisLocationParameter:
			axisName = thisAxis.name
			for axisRecord in axisLocationParameter:
				if axisRecord["Axis"] == axisName:
					axisValue = axisRecord["Location"]
		if axisValue is None:
			axisValue = masterOrInstance.axes[axisIndex]

		assert axisValue is not None, f"No axis value found for axis: {axisTag} in master: {masterOrInstance.name}"

		locDict[axisTag] = axisValue

	return locDict


def instanceIsActive(instance):
	if Glyphs.buildNumber > 3198:
		return instance.exports
	else:
		return instance.active


def listOfAllStyles(thisFont):
	tabbing = "\t" * 3
	htmlSnippet = f"{tabbing}<select id='styleMenu' name='styleMenu' onchange='setStyle(this.value);'>"

	# add origin value
	styleMenuEntries = [originMasterOfFont(thisFont)] + [i for i in thisFont.instances if instanceIsActive(i) and i.type == 0]

	existingStyleNames = []
	for idx, masterOrInstance in enumerate(styleMenuEntries):
		# determine name of menu entry:
		if idx == 0:
			styleName = "Origin"
		else:
			styleName = masterOrInstance.name
			if hasattr(masterOrInstance, "variableStyleName") and masterOrInstance.variableStyleName is not None:
				styleName = masterOrInstance.variableStyleName
			elif masterOrInstance.preferredSubfamilyName:
				styleName = masterOrInstance.preferredSubfamilyName
		existingStyleNames.append(styleName)

		# determine location:
		coords = axisLocationOfMasterOrInstance(thisFont, masterOrInstance)
		styleValues = []
		for axis in thisFont.axes:
			axisTag = axis.axisTag
			axisValue = coords[axisTag]
			styleValues.append(f"{str(axisTag)}: {float(axisValue)}")

		# add HTML line:
		htmlSnippet += "\n%s\t<option value='%s'>%s</option>" % (
			tabbing,
			",".join(styleValues),
			styleName,
		)

	# Glyphs 4: add styles constructed from name particles (GSInstance type 4);
	# single instances (type 0) above override styles of the same name:
	for particleInstance in particleInstancesOfFont(thisFont):
		for styleName, axisValues in particleStylesOfInstance(thisFont, particleInstance):
			if styleName in existingStyleNames:
				continue
			existingStyleNames.append(styleName)
			styleValues = [f"{str(axisTag)}: {axisValue}" for axisTag, axisValue in axisValues.items()]
			htmlSnippet += "\n%s\t<option value='%s'>%s</option>" % (
				tabbing,
				",".join(styleValues),
				styleName,
			)

	htmlSnippet += f"\n{tabbing}</select>"
	return htmlSnippet


def familyNameOfInstance(thisInstance):
	familyNameProperty = thisInstance.propertyForName_languageTag_("familyNames", "dflt")
	if familyNameProperty:
		return resolveFamilyNamesPlaceholder(familyNameProperty.value, thisInstance.font)
	else:
		return thisInstance.font.familyName


def otVarInfoForFont(thisFont, variableFontSetting=None):
	fullName = otVarFullName(thisFont)
	fileName = otVarFileName(thisFont)
	unicodeEscapes = allUnicodeEscapesOfFont(thisFont)
	glyphInfos = allGlyphInfosOfFont(thisFont)
	plainSuffix = otVarPlainSuffix()
	otVarSliders = allOTVarSliders(thisFont, variableFontSetting=variableFontSetting)
	variationCSS = defaultVariationCSS(thisFont, variableFontSetting=variableFontSetting)
	featureList = featureListForFont(thisFont)
	styleMenu = listOfAllStyles(thisFont)
	fontLangMenu = langMenu(thisFont)

	# check if there is an export folder set up:
	exportFolder = None
	if variableFontSetting:
		exportFolderParameter = variableFontSetting.customParameterActiveForKey_("Export Folder")
		exportFolderParameterFontWide = thisFont.customParameterActiveForKey_("Export Folder")
		for parameter in (exportFolderParameter, exportFolderParameterFontWide):
			if parameter:
				exportFolder = parameter.value
				break

	return fullName, fileName, unicodeEscapes, otVarSliders, variationCSS, featureList, styleMenu, fontLangMenu, exportFolder, glyphInfos, plainSuffix


def otVarInfoForInstance(thisInstance):
	thisFont = thisInstance.font
	familyName = familyNameOfInstance(thisInstance)
	fullName, fileName, unicodeEscapes, otVarSliders, variationCSS, featureList, styleMenu, fontLangMenu, exportFolder, glyphInfos, plainSuffix = otVarInfoForFont(thisFont, variableFontSetting=thisInstance)  # fallback

	# instance-specific overrides:
	fullName = f"{familyName} {thisInstance.name}"
	fileName = otVarFileName(thisFont, thisInstance)

	# TODO breakdown to OTVar Export (consider parameters etc.):
	# unicodeEscapes
	# otVarSliders
	# variationCSS
	# featureList
	# fontLangMenu

	return fullName, fileName, unicodeEscapes, otVarSliders, variationCSS, featureList, styleMenu, fontLangMenu, exportFolder, glyphInfos, plainSuffix


# clears macro window log:
Glyphs.clearLog()

# Query app version:
GLYPHSAPPVERSION = Glyphs.versionString
appVersionHighEnough = not GLYPHSAPPVERSION.startswith("1.")

# Create Samsa if shift and option are held down
shouldCreateSamsa = False
keysPressed = NSEvent.modifierFlags()
optionKeyPressed = keysPressed & NSAlternateKeyMask == NSAlternateKeyMask
shiftKeyPressed = keysPressed & NSShiftKeyMask == NSShiftKeyMask
if optionKeyPressed and shiftKeyPressed:
	shouldCreateSamsa = True

if not appVersionHighEnough:
	Message(title="App Version Error", message="This script requires Glyphs 2.5 or later. Sorry.", OKButton=None)
elif not Glyphs.font:
	Message(title="No Font Open", message="The script requires a font. Open a font and run the script again.", OKButton=None)
else:
	thisFont = Glyphs.font  # frontmost font
	exportPath = currentOTVarExportPath()

	# In Font info > Exports, there can be more than one OTVar export:
	variableFontInfos = []
	for thisInstance in thisFont.instances:
		try:
			if thisInstance.type == INSTANCETYPEVARIABLE and instanceIsActive(thisInstance):
				variableFontInfo = otVarInfoForInstance(thisInstance)
				variableFontInfos.append(variableFontInfo)
		except Exception as e:
			print(e)

	# fallback if there are not OTVar exports set up at all:
	if not variableFontInfos:
		variableFontInfos.append(otVarInfoForFont(thisFont))

	writtenHTMLFileNames = []
	for variableFontInfo in variableFontInfos:
		fullName, fileName, unicodeEscapes, otVarSliders, variationCSS, featureList, styleMenu, fontLangMenu, exportFolder, glyphInfos, plainSuffix = variableFontInfo

		# safety net: no {{{familyNames}}} residue in names or file names
		fullName = resolveFamilyNamesPlaceholder(fullName, thisFont)
		fileName = resolveFamilyNamesPlaceholder(fileName, thisFont)

		print("\nPreparing Test HTML for: %s%s" % (
			fullName,
			f" ({fileName})" if fileName else "",
		))
		print("👷🏼‍ Building HTML code...")
		htmlContent = buildHTML(fullName, fileName, unicodeEscapes, otVarSliders, variationCSS, featureList, styleMenu, fontLangMenu, shouldCreateSamsa, glyphInfos=glyphInfos, plainSuffix=plainSuffix, exportFolder=exportFolder)
		htmlContent = resolveFamilyNamesPlaceholder(htmlContent, thisFont)  # catches residue anywhere else, e.g. in style or axis names

		# Write file to disk:
		print("💾 Writing files to disk...")
		if exportPath:
			# the fonts (and the Samsa files) are in the export folder, the HTML is next to it,
			# linking into it with the <base> element that buildHTML() has put in:
			fontPath = path.join(exportPath, exportFolder) if exportFolder else exportPath
			htmlPath = exportPath

			if shouldCreateSamsa:
				print("🐜 Building Samsa...")
				# build samsa config:
				samsaURL = "https://lorp.github.io/samsa/src/"  # "https://www.axis-praxis.org/samsa"
				samsaFileName = "samsa-config.js"
				terminalCommand = "cd '%s'; printf \"CONFIG.fontList = [\n\t{\n\t\tname: '%s',\n\t\tpreload: true,\n\t\turl: 'data:font/ttf;base64,%%s',\n\t}\n];\n\" `base64 -i '%s'` > %s" % (
					fontPath,
					fullName,
					# samsaURL, samsaURL,
					fileName,
					samsaFileName,
				)
				system(terminalCommand)
				print(f"✅ Created {samsaFileName}")

				# download samsa files:
				samsaFiles = ("samsa-core.js", "samsa-gui.html", "samsa-gui.css")  # "fonts/IBMPlexSansVar-Roman.ttf", "fonts/IBMPlexSansVar-Italic.ttf")
				for samsaFile in samsaFiles:
					terminalCommand = "curl --create-dirs %s/%s -o '%s'" % (samsaURL, samsaFile, path.join(fontPath, samsaFile))
					system(terminalCommand)
					print(f"⬇️ Downloaded {samsaFile}")

				# fix css links:
				terminalCommand = "cd '%s'; sed -i '' 's|url(fonts|url(https://www.axis-praxis.org/samsa/fonts|g' samsa-gui.css" % fontPath
				system(terminalCommand)

			print("🕸 Building HTML file...")
			strippedFileName = ".".join(fileName.split(".")[:-1])  # removes the last dot-suffix
			htmlFileName = f"{strippedFileName} fonttest.html"
			# two export settings can share a file name but not an export folder any more:
			counter = 1
			while htmlFileName in writtenHTMLFileNames:
				counter += 1
				htmlFileName = f"{strippedFileName} {counter} fonttest.html"
			writtenHTMLFileNames.append(htmlFileName)

			if saveFileInLocation(content=htmlContent, fileName=htmlFileName, filePath=htmlPath):
				print("✅ Successfully wrote file to disk.")
				glyphs4ShowsInFinder = Glyphs.versionNumber >= 4 and Glyphs.defaults["GSVariableExportShowInFinder"] == 1
				if not glyphs4ShowsInFinder:
					system(f'open "{htmlPath}"')
				# webbrowser.open() can raise UnicodeEncodeError on macOS when the
				# osascript pipe defaults to ASCII, so open the file via `open` instead:
				system(f'open "{htmlPath}/{htmlFileName}"')
			else:
				print("🛑 Error writing file to disk.")
		else:
			Message(title="OTVar Test HTML Error", message="Could not determine export path. Have you exported any variable fonts yet?", OKButton=None)
