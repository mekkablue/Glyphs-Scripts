# MenuTitle: Batch Grader

__doc__ = """
Batch-add graded masters to a multiple-master setup.
"""

import time
import datetime
from copy import copy
import vanilla
from Foundation import NSPoint, NSAutoreleasePool
from AppKit import NSColor, NSFont, NSLayoutConstraintOrientationHorizontal, NSLayoutConstraintOrientationVertical, NSLayoutPriorityDefaultHigh, NSLayoutPriorityDefaultLow, NSLayoutPriorityRequired, NSLayoutPriorityWindowSizeStayPut, NSTextAlignmentRight
from GlyphsApp import Glyphs, GSLayer, GSAxis, GSInstance, GSCustomParameter, GSSMOOTH, GSOFFCURVE, Message
from mekkablue import mekkaObject, UpdateButton, reportFontName, SteppingEditText, integerFormatter, makeWindowResizable


def biggestSubstringInStrings(strings):
	if len(strings) > 1:
		sortedStrings = sorted(strings, key=lambda string: len(string))
		shortestString = sortedStrings[0]
		shortestLength = len(shortestString)
		otherStrings = sortedStrings[1:]

		if len(shortestString) > 2:
			for stringLength in range(shortestLength, 1, -1):
				for position in range(shortestLength - stringLength + 1):
					subString = shortestString[position: position + stringLength]
					if all([subString in s for s in otherStrings]):
						return subString

	elif len(strings) == 1:
		return strings[0]

	return ""


def updateBraceLayers(font, defaultValue=0, newAxisTag=None, newAxisValue=None):
	axisRanges = font.variationAxesRanges_(None)  # ["GRAD"][0]
	# newAxisIdx = axisIndexForTag(font, tag=newAxisTag)

	for glyph in font.glyphs:
		if not glyph.hasSpecialLayers():
			continue
		print(glyph.name)
		count = 0
		try:
			newBraceCoordinates = []
			for layer in glyph.layers:
				isBraceLayer = (
					layer.isSpecialLayer
					and layer.attributes
					and layer.attributes["coordinates"]
				)
				if isBraceLayer:
					coords = dict(layer.attributes["coordinates"])
					allAxisIDs = []
					changed = False
					for axis in font.axes:
						# add missing axis (GRAD axis just added) to brace layer:
						allAxisIDs.append(axis.id)
						if axis.id not in coords.keys():
							coords[axis.id] = defaultValue
							changed = True

						# fix range errors for recently subsetted file,
						# e.g. slnt=0 when all the font is slnt=-10:
						axisMin = axisRanges[axis.axisTag][0]
						axisMax = axisRanges[axis.axisTag][2]
						axisValue = coords[axis.id]
						if axisValue < axisMin or axisValue > axisMax:
							axisValue = min(axisMax, axisValue)
							axisValue = max(axisMin, axisValue)
							coords[axis.id] = axisValue
							changed = True

					# clean out axes from brace layer if they are not in the file anymore:
					existingKeys = tuple(coords.keys())
					for key in existingKeys:
						if key not in allAxisIDs:
							del coords[key]
							changed = True

					if changed:
						layer.attributes["coordinates"] = coords
						count += 1

					if newAxisTag:
						for axis in font.axes:
							if axis.axisTag == newAxisTag:
								coords[axis.id] = newAxisValue
						newBraceCoordinates.append((layer.associatedMasterId, coords))

			if not newBraceCoordinates:
				continue
			newBraceLayerCount = 0
			for masterID, newBraceCoordinate in newBraceCoordinates:
				# clean existing layers with the same coordinates
				for i in range(len(glyph.layers) - 1, -1, -1):
					layer = glyph.layers[i]
					if layer.isSpecialLayer and layer.attributes and layer.attributes["coordinates"]:
						if layer.attributes["coordinates"] == newBraceCoordinate:
							print(f"❌ Deleting preexisting brace layer in {glyph.name}...")
							del glyph.layers[i]
				# add and reinterpolate the brace layer
				newBraceLayerCount += 1
				newBraceLayer = GSLayer()
				glyph.layers.append(newBraceLayer)
				originalMaster = font.fontMasterForId_(masterID)
				axes = originalMaster.axes
				for i, axis in enumerate(font.axes):
					if axis.axisTag == newAxisTag:
						axes[i] = newAxisValue
						break
				for master in font.masters:
					if master.axes == axes:
						newBraceLayer.associatedMasterId = master.id
				newBraceLayer.attributes["coordinates"] = newBraceCoordinate
				newBraceLayer.reinterpolate()
			print(f"✅ Added {newBraceLayerCount} new brace layer{'' if newBraceLayerCount == 1 else 's'} with {newAxisTag}={newAxisValue}.")

		except IndexError:
			pass

		if count > 0:
			print(f"🦾 Updated {count} brace layer{'' if count == 1 else 's'} for ‘{glyph.name}’")


def fixOpenPathEndNodes(font):
	for glyph in font.glyphs:
		for layer in glyph.layers:
			for path in layer.paths:
				if not path.closed:
					path.nodes[0].smooth = False
					path.nodes[-1].smooth = False


def axisIndexForTag(font, tag="wght"):
	for i, a in enumerate(font.axes):
		if a.axisTag == tag:
			return i
	return None


def fitSidebearings(layer, targetWidth, left=0.5):
	if not layer.shapes:
		layer.width = targetWidth
	else:
		diff = targetWidth - layer.width
		diff *= left
		layer.LSB += diff
		layer.width = targetWidth


def straightenBCPs(layer):
	def closestPointOnLine(P, A, B):
		# vector of line AB
		AB = NSPoint(B.x - A.x, B.y - A.y)
		# vector from point A to point P
		AP = NSPoint(P.x - A.x, P.y - A.y)
		# dot product of AB and AP
		dotProduct = AB.x * AP.x + AB.y * AP.y
		ABsquared = AB.x**2 + AB.y**2
		if ABsquared < 0.0001:
			return NSPoint(1000000, 0)
		t = dotProduct / ABsquared
		x = A.x + t * AB.x
		y = A.y + t * AB.y
		return NSPoint(x, y)

	def ortho(n1, n2):
		xDiff = n1.x - n2.x
		yDiff = n1.y - n2.y
		# must not have the same coordinates,
		# and either vertical or horizontal:
		if xDiff != yDiff and xDiff * yDiff == 0.0:
			return True
		return False

	for p in layer.paths:
		for n in p.nodes:
			if n.connection != GSSMOOTH:
				continue
			nn, pn = n.nextNode, n.prevNode
			if any((nn.type == GSOFFCURVE, pn.type == GSOFFCURVE)):
				# surrounding points are BCPs
				smoothen, center, opposite = None, None, None
				for handle in (nn, pn):
					if ortho(handle, n):
						center = n
						opposite = handle
						smoothen = nn if nn != handle else pn
						p.setSmooth_withCenterNode_oppositeNode_(smoothen, center, opposite)
						break
				if smoothen == center == opposite is None:
					newPos = closestPointOnLine(n.position, nn, pn)
					if newPos.x < 1000000:
						n.position = newPos

			# elif n.type != GSOFFCURVE and (nn.type, pn.type).count(GSOFFCURVE) == 1:
			# 	# only one of the surrounding points is a BCP
			# 	center = n
			# 	if nn.type == GSOFFCURVE:
			# 		smoothen = nn
			# 		opposite = pn
			# 	elif pn.type == GSOFFCURVE:
			# 		smoothen = pn
			# 		opposite = nn
			# 	else:
			# 		continue  # should never occur
			# 	p.setSmooth_withCenterNode_oppositeNode_(
			# 		smoothen, center, opposite,
			# 	)


class BatchGrader(mekkaObject):
	prefDict = {
		# "prefName": defaultValue,
		"graderCode": "# mastername: wght+=100, wdth=100 ",
		"axisName": "Grade",
		"gradeAxisTag": "GRAD",
		"grade": 100,
		"searchFor": "GD0",
		"replaceWith": "GD100",
		"excludeFromInterpolation": "Grade, GD100",
		"addSyncMetricCustomParameter": True,
		"keepCenteredGlyphsCentered": True,
		"keepCenteredThreshold": 2,
		"onlyCurrentGlyph": False,
		"addGradedBraceLayers": False,
		"temporarilySwitchToDefaultInterpolation": True,
	}

	def __init__(self):
		# Window 'self.w':
		windowWidth = 540
		windowHeight = 1  # Auto Layout grows the window to the height the content needs
		self.w = vanilla.FloatingWindow(
			(windowWidth, windowHeight),  # default window size
			"Batch Grader",  # window title
			autosaveName=self.domain("mainwindow"),  # stores last window position and size
		)

		# UI elements:
		inset = 15

		tooltipText = "The Grade value. Should roughly correspnd to the weight value. E.g., Grade 100 means that the shapes appear to be of the weight that is 100 above the current weight."
		self.w.gradeText = vanilla.TextBox("auto", "Add grade", sizeStyle="small")
		self.w.gradeText.setToolTip(tooltipText)
		self.w.grade = vanilla.ComboBox("auto", ("-100", "-50", "50", "100"), sizeStyle="small", callback=self.SavePreferences)
		self.w.grade.setToolTip(tooltipText)

		tooltipText = "The Grade axis. Specify a four-letter axis tag (default ‘GRAD’) and a human-readable name (default ‘Grade’). Use all-caps letters for the axis tag as long as Grade is not a registered axis in the OpenType spec. The update button will insert the current convention: tag ‘GRAD’ and name ‘Grade’."
		self.w.gradeAxisTagText = vanilla.TextBox("auto", "Axis tag & name", sizeStyle="small")
		self.w.gradeAxisTagText.setToolTip(tooltipText)
		self.w.gradeAxisTag = vanilla.EditText("auto", "GRAD", callback=self.SavePreferences, sizeStyle="small")
		self.w.gradeAxisTag.setToolTip(tooltipText)
		self.w.axisName = vanilla.EditText("auto", "Grade", callback=self.SavePreferences, sizeStyle="small")
		self.w.axisName.setToolTip(tooltipText)
		self.w.axisReset = UpdateButton("auto", callback=self.updateUI)
		self.w.axisReset.setToolTip(tooltipText)

		tooltipText = "Renaming for the newly added graded masters. You can search and replace in the name of the base master, the result will be used as name for the graded master. Leave the ‘Search for’ field empty if you want to just add a particle to the end of the master name, e.g. ‘Graded’ only in the ‘Replace with’ field."
		self.w.searchForText = vanilla.TextBox("auto", "In name, search for", sizeStyle="small")
		self.w.searchForText.setToolTip(tooltipText)
		self.w.searchFor = vanilla.EditText("auto", self.pref("searchFor"), callback=self.SavePreferences, sizeStyle="small")
		self.w.searchFor.setToolTip(tooltipText)
		self.w.replaceWithText = vanilla.TextBox("auto", "and replace with", sizeStyle="small")
		self.w.replaceWithText.setToolTip(tooltipText)
		self.w.replaceWith = vanilla.EditText("auto", self.pref("replaceWith"), callback=self.SavePreferences, sizeStyle="small")
		self.w.replaceWith.setToolTip(tooltipText)

		tooltipText = "Specify which masters are ignored for (a) interpolating the graded masters and (b) resetting the recipe. Add comma-separated name particles. All masters containing these particles will be ignored."
		self.w.excludeFromInterpolationText = vanilla.TextBox("auto", "Ignore masters containing", sizeStyle="small")
		self.w.excludeFromInterpolationText.setToolTip(tooltipText)
		self.w.excludeFromInterpolation = vanilla.EditText("auto", self.prefDict["excludeFromInterpolation"], callback=self.SavePreferences, sizeStyle="small")
		self.w.excludeFromInterpolation.setToolTip(tooltipText)
		self.w.ignoreReset = UpdateButton("auto", callback=self.updateUI)
		self.w.ignoreReset.setToolTip(tooltipText)

		self.w.addGradedBraceLayers = vanilla.CheckBox("auto", "Add graded brace layers (slow)", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.addGradedBraceLayers.setToolTip("Also create graded versions of existing brace layers in the font. This is slow and rarely needed.")
		self.w.temporarilySwitchToDefaultInterpolation = vanilla.CheckBox("auto", "Use default interpolation", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.temporarilySwitchToDefaultInterpolation.setToolTip("Temporarily set Font Type to 'Default' during grading. Useful when the font uses a non-default interpolation model that would interfere with the grade calculation.")

		self.w.addSyncMetricCustomParameter = vanilla.CheckBox("auto", "Add custom parameter ‘Link Metrics With Master’ (recommended)", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.addSyncMetricCustomParameter.setToolTip("Will add a custom parameter that links the spacing and kerning of the graded master to its respective base master. Keep this checkbox on unless you know what you are doing.")

		tooltipText = "Will actively recenter glyphs after interpolation if they are centered in the base master. The threshold specifies the maximum difference between LSB and RSB that is acceptable to consider the glyph centered. Best to use 1 or 2."
		self.w.keepCenteredGlyphsCentered = vanilla.CheckBox("auto", "Keep centered glyphs centered; max SB diff threshold", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.keepCenteredGlyphsCentered.setToolTip(tooltipText)
		thresholdFormatter = integerFormatter(0)
		self.w.keepCenteredThreshold = SteppingEditText("auto", "2", callback=self.SavePreferences, sizeStyle="small", formatter=thresholdFormatter)
		self.w.keepCenteredThreshold.setToolTip(tooltipText)

		self.w.onlyCurrentGlyph = vanilla.CheckBox("auto", "Only apply to selected glyph", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.onlyCurrentGlyph.setToolTip("Limits grading to the currently selected glyph only. Useful for testing: much quicker than running the full font.")

		self.w.descriptionText = vanilla.TextBox("auto", "Recipe for new graded masters", sizeStyle="small")
		self.w.descriptionText.setToolTip("Enter one recipe line per master. Prefix a line with # to deactivate it. Syntax: MASTERNAME: AXISTAG+=100, AXISTAG=400, AXISTAG-=10")

		self.w.graderCode = vanilla.TextEditor("auto", text=self.prefDict["graderCode"], callback=self.SavePreferences, checksSpelling=False)
		self.w.graderCode.setToolTip("- Prefix comments with hashtag (#)\n- Empty line are ignored\n- Recipe syntax: MASTERNAME: AXISTAG+=100, AXISTAG=400, AXISTAG-=10")
		self.w.graderCode.getNSScrollView().setHasVerticalScroller_(1)
		self.w.graderCode.getNSScrollView().setHasHorizontalScroller_(1)
		self.w.graderCode.getNSScrollView().setRulersVisible_(0)
		textView = self.w.graderCode.getNSTextView()
		try:
			legibleFont = NSFont.userFixedPitchFontOfSize_(NSFont.systemFontSize())
			textView.setFont_(legibleFont)
		except Exception as e:
			print(e)

		# Buttons:
		self.w.resetButton = vanilla.Button("auto", "Reset", callback=self.ResetGraderCode)
		self.w.resetButton.setToolTip("Rebuilds the recipe from the current masters and settings. Existing active lines are deactivated (prefixed with #) and moved to the bottom so you can refer back to them. Duplicate commented lines are not added again.")
		self.w.helpButton = vanilla.HelpButton("auto", callback=self.openURL)
		self.w.helpButton.setToolTip("Opens a Loom video explaining the script. Requires an internet connection.")
		self.w.status = vanilla.TextBox("auto", "🤖 Ready. 💬 See tooltips for help.", sizeStyle="small")
		self.w.status.getNSTextField().setTextColor_(NSColor.tertiaryLabelColor())
		self.w.status.setToolTip("Reports the master and glyph being graded. After a crash, it shows the last item the script worked on.")
		self.w.runButton = vanilla.Button("auto", "Add Grades", callback=self.BatchGraderMain)
		self.w.runButton.setToolTip("Runs the recipe: adds graded masters and interpolates the grade shapes into them according to the recipe above.")
		self.w.setDefaultButton(self.w.runButton)

		# the status line takes the leftover width, the buttons stay as wide as their titles need:
		self.w.status.getNSTextField().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		self.w.status.getNSTextField().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		for buttonName in ("resetButton", "runButton"):
			nsButton = getattr(self.w, buttonName).getNSButton()
			nsButton.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			nsButton.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)

		# labels: right-aligned, one shared width per column
		for labelName in ("gradeText", "searchForText", "excludeFromInterpolationText", "gradeAxisTagText", "replaceWithText"):
			nsLabel = getattr(self.w, labelName).getNSTextField()
			nsLabel.setAlignment_(NSTextAlignmentRight)
			nsLabel.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			nsLabel.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)

		# checkboxes and square buttons stretch vertically by default; with everything
		# hugging, the window ends up exactly as tall as the content
		for view in self.w.getNSWindow().contentView().subviews():
			view.setContentHuggingPriority_forOrientation_(NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationVertical)

		def sameAttribute(attribute, viewName, referenceName):
			return {"view1": getattr(self.w, viewName), "attribute1": attribute, "view2": getattr(self.w, referenceName), "attribute2": attribute}

		rules = [
			"H:|-inset-[gradeText]-gap-[grade(60)]-gap-[gradeAxisTagText]-gap-[gradeAxisTag(45)]-gap-[axisName]-gap-[axisReset(24)]-inset-|",
			"H:|-inset-[searchForText]-gap-[searchFor]-gap-[replaceWithText]-gap-[replaceWith]-inset-|",
			"H:|-inset-[excludeFromInterpolationText]-gap-[excludeFromInterpolation]-gap-[ignoreReset(24)]-inset-|",
			"H:|-inset-[addGradedBraceLayers]-gap-[temporarilySwitchToDefaultInterpolation]-(>=inset)-|",
			"H:|-inset-[addSyncMetricCustomParameter]-(>=inset)-|",
			"H:|-inset-[keepCenteredGlyphsCentered]-gap-[keepCenteredThreshold(50)]-(>=inset)-|",
			"H:|-inset-[onlyCurrentGlyph]-(>=inset)-|",
			"H:|-inset-[descriptionText]-inset-|",
			"H:|-inset-[graderCode]-inset-|",
			"H:|-inset-[status]-inset-|",
			"H:|-inset-[resetButton(>=70)]-gap-[helpButton]-(>=gap)-[runButton(>=70)]-inset-|",
			"V:|-inset-[grade]-row-[searchFor]-row-[excludeFromInterpolation]-row-[addGradedBraceLayers]-checkRow-[addSyncMetricCustomParameter]-checkRow-[keepCenteredThreshold]-checkRow-[onlyCurrentGlyph]-section-[descriptionText]-gap-[graderCode(>=140)]-inset-[status]-row-[runButton]-inset-|",
			"V:[resetButton]-inset-|",
			"V:[helpButton]-inset-|",
			sameAttribute("width", "searchFor", "grade"),
			sameAttribute("width", "searchForText", "gradeText"),
			sameAttribute("width", "excludeFromInterpolationText", "gradeText"),
			sameAttribute("width", "replaceWithText", "gradeAxisTagText"),
			sameAttribute("centerY", "gradeText", "grade"),
			sameAttribute("centerY", "gradeAxisTagText", "grade"),
			sameAttribute("centerY", "gradeAxisTag", "grade"),
			sameAttribute("centerY", "axisName", "grade"),
			sameAttribute("centerY", "axisReset", "grade"),
			sameAttribute("centerY", "searchForText", "searchFor"),
			sameAttribute("centerY", "replaceWithText", "searchFor"),
			sameAttribute("centerY", "replaceWith", "searchFor"),
			sameAttribute("centerY", "excludeFromInterpolationText", "excludeFromInterpolation"),
			sameAttribute("centerY", "ignoreReset", "excludeFromInterpolation"),
			sameAttribute("centerY", "temporarilySwitchToDefaultInterpolation", "addGradedBraceLayers"),
			sameAttribute("centerY", "keepCenteredGlyphsCentered", "keepCenteredThreshold"),
			sameAttribute("centerY", "helpButton", "resetButton"),
		]
		# the text editor takes the extra height when the window is resized:
		self.w.graderCode.getNSScrollView().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationVertical)

		self.w.addAutoPosSizeRules(rules, metrics={"inset": inset, "gap": 8, "row": 6, "checkRow": 5, "section": 12})

		makeWindowResizable(self.w, vertical=True)  # the text editor takes the extra height

		# Load Settings:
		self.LoadPreferences()

		# Open window and focus on it:
		self.w.open()
		self.w.makeKey()

	def updateUI(self, sender=None):
		if sender == self.w.axisReset:
			self.w.gradeAxisTag.set("GRAD")
			self.w.axisName.set("Grade")
			self.SavePreferences()
		elif sender == self.w.ignoreReset:
			excludeParticles = []
			thisFont = Glyphs.font
			grade = self.prefInt("grade")
			gradeAxisTag = f'{self.pref("gradeAxisTag").strip()[:4]:4}'
			axisIdx = axisIndexForTag(thisFont, gradeAxisTag)
			if axisIdx is not None:
				masterNames = [m.name for m in thisFont.masters if m.axes[axisIdx] == grade]
				commonParticle = biggestSubstringInStrings(masterNames)
				if commonParticle:
					excludeParticles.append(commonParticle)
			for prefName in ("replaceWith", "axisName"):
				if self.pref(prefName):
					excludeParticles.append(self.pref(prefName))
			if excludeParticles:
				self.w.excludeFromInterpolation.set(", ".join(set(excludeParticles)))
			self.SavePreferences()
		else:
			self.w.keepCenteredThreshold.enable(
				self.w.keepCenteredGlyphsCentered.get()
				and self.w.keepCenteredGlyphsCentered.isEnabled()
			)

	def openURL(self, sender=None):
		URL = None
		if sender == self.w.helpButton:
			URL = "https://www.loom.com/share/3883d03e5f194b35ae80a90b2aca1395?sid=a1619ac8-c38a-4e30-879d-f08ea907d045"
		if URL:
			import webbrowser

			webbrowser.open(URL)

	def ResetGraderCode(self, sender=None):
		thisFont = Glyphs.font
		gradeValue = self.prefInt("grade")
		wghtCode = f"wght+={gradeValue}".replace("+=-", "-=")

		newLines = ["# mastername: wght+=100, wdth=100"]
		for m in thisFont.masters:
			if self.shouldExcludeMaster(m):
				continue
			newLines.append(f"{m.name}: {wghtCode}")

		# deactivate existing active lines and move them to the bottom (no duplicates)
		existingCode = self.w.graderCode.get()
		existingSet = set(newLines)
		for line in existingCode.splitlines():
			stripped = line.strip()
			if stripped and not stripped.startswith("#"):
				commented = f"# {stripped}"
				if commented not in existingSet:
					newLines.append(commented)
					existingSet.add(commented)

		self.w.graderCode.set("\n".join(newLines) + "\n")

	def shouldExcludeMaster(self, master):
		excludedParticles = self.pref("excludeFromInterpolation")
		excludedParticles = [p.strip() for p in excludedParticles.split(",") if p]
		for particle in excludedParticles:
			if particle in master.name:
				return True  # yes, exclude
		return False  # no, don't exclude

	def masterAxesString(self, master):
		font = master.font
		return ", ".join(
			[f"{a.axisTag}={master.axes[i]}" for i, a in enumerate(font.axes)]
		)

	def subsettedFontKeepAxes(self, font, axesValues, relevantAxes=("opsz", "wght", "wdth")):
		skipAxisIndexs = []
		axisIndex = 0
		for axis in font.axes:
			if axis.axisTag not in relevantAxes:
				skipAxisIndexs.append(axisIndex)
			axisIndex += 1
		return self.subsettedFontSkipAxis(font, axesValues, skipAxisIndexs)

	# compatibilty with Glyphs 3
	def axesValuesArrayFontAxes(self, layer, font):
		valuesArray = []

		coordinates = layer.attributes["coordinates"]
		if coordinates is None:
			return None
		master = font.fontMasterForId_(layer.associatedMasterId)

		for axis in font.axes:
			value = coordinates.get(axis.axisId)
			valuesArray.append(value if value else master.internalAxesValues[axis.axisId])
		return valuesArray

	def subsettedFontSkipAxis(self, font, axesValues, skipAxisIndexs):
		font = font.copy()
		masters = []
		neededMasterIds = set()
		for master in font.masters:
			masterAxes = master.axes
			needsMaster = True
			for skipAxisIndex in skipAxisIndexs:
				instanceAxisValue = axesValues[skipAxisIndex]
				masterAxisValue = masterAxes[skipAxisIndex]
				if instanceAxisValue != masterAxisValue:
					needsMaster = False
					break
			if needsMaster:
				masters.append(master)
				neededMasterIds.add(master.id)
		for glyph in font.glyphs:
			glyph.setUndoManager_(None)
			for layer in list(glyph.layers.values()):
				layer.background = None
				if layer.associatedMasterId not in neededMasterIds:
					glyph.removeLayerForId_(layer.layerId)
					continue

				if Glyphs.versionNumber >= 4:
					if not layer.isBraceLayer:
						continue
					layerAxes = layer.axesValues
				else:
					layerAxes = self.axesValuesArrayFontAxes(layer, font)
					if layerAxes is None:
						continue
				for skipAxisIndex in skipAxisIndexs:
					instanceAxisValue = axesValues[skipAxisIndex]
					layerAxisValue = layerAxes[skipAxisIndex]
					if instanceAxisValue != layerAxisValue:
						glyph.removeLayerForId_(layer.layerId)
						break
		font.masters = masters
		return font

	def updateGradeAxis(self, thisFont):
		# add or update Grade axis if necessary:
		axisName = self.pref("axisName").strip()
		gradeAxisTag = f'{self.pref("gradeAxisTag").strip()[:4]:4}'
		existingAxisTags = [a.axisTag for a in thisFont.axes]
		if gradeAxisTag not in existingAxisTags:
			print(f"Adding axis ‘{axisName}’ ({gradeAxisTag})")
			gradeAxis = GSAxis()
			gradeAxis.name = axisName
			gradeAxis.axisTag = gradeAxisTag
			gradeAxis.hidden = False
			thisFont.axes.append(gradeAxis)
			thisFont.didChangeValueForKey_("axes")
		else:
			gradeAxis = thisFont.axisForTag_(gradeAxisTag)
			if gradeAxis.name != axisName:
				print(f"Updating {gradeAxisTag} axis name: {gradeAxis.name} → {axisName}")
				gradeAxis.name = axisName
		return gradeAxis

	def addGradeLayers(self, master, weightedFont, gradeMaster, baseGlyph):
		baseLayer = baseGlyph.layers[master.id]
		baseWidth = baseLayer.width

		# get interpolated layer and prepare for width adjustment
		weightedGlyph = weightedFont.glyphs[baseGlyph.name]
		if weightedGlyph is None:
			print(f"⚠️ ‘{baseGlyph.name}’ missing from interpolated grade font, skipping.")
			return
		weightedLayer = weightedGlyph.layers[0]
		straightenBCPs(weightedLayer)
		weightedWidth = weightedLayer.width
		if weightedWidth != baseWidth:
			fitSidebearings(weightedLayer, targetWidth=baseWidth, left=0.5)

		# bring the interpolated shapes back into the open font:
		gradeLayer = baseGlyph.layers[gradeMaster.id]
		gradeLayerCopy = weightedLayer.copy()
		gradeLayer.width = baseWidth
		gradeLayer.shapes = gradeLayerCopy.shapes
		gradeLayer.anchors = gradeLayerCopy.anchors
		gradeLayer.hints = gradeLayerCopy.hints
		gradeLayer.roundCoordinates()

		# cancel out glyph metrics keys:
		if baseGlyph.leftMetricsKey:
			gradeLayer.leftMetricsKey = f"=={baseGlyph.name}"
		else:
			gradeLayer.leftMetricsKey = None
		if baseGlyph.rightMetricsKey:
			gradeLayer.rightMetricsKey = f"=={baseGlyph.name}"
		else:
			gradeLayer.rightMetricsKey = None
		if baseGlyph.widthMetricsKey:
			gradeLayer.widthMetricsKey = f"=={baseGlyph.name}"
		else:
			gradeLayer.widthMetricsKey = None

	def addMissingAxisLocations(self, thisFont, gradeAxis):
		if Glyphs.versionNumber >= 4:
			return

		axisName = self.pref("axisName")

		def upsertGradeLocation(axLoc, gradeValue):
			# update existing entry or append a new one
			for i, entry in enumerate(axLoc):
				if entry.get("Axis") == axisName:
					newEntry = dict(entry)  # entries are immutable NSDictionaries
					newEntry["Location"] = gradeValue
					axLoc[i] = newEntry
					return axLoc
			axLoc.append({"Axis": axisName, "Location": gradeValue})
			return axLoc

		gradeAxisIdx = axisIndexForTag(thisFont, gradeAxis.axisTag)

		print("📐 Updating Axis Locations in masters...")
		for thisMaster in thisFont.masters:
			axLoc = thisMaster.customParameters["Axis Location"]
			if axLoc:
				gradeValue = thisMaster.axes[gradeAxisIdx]
				thisMaster.customParameters["Axis Location"] = upsertGradeLocation(list(axLoc), gradeValue)

		print("📐 Updating Axis Locations in instances...")
		for thisInstance in thisFont.instances:
			axLoc = thisInstance.customParameters["Axis Location"]
			if axLoc:
				gradeValue = thisInstance.axisValueValueForId_(gradeAxis.id)
				thisInstance.customParameters["Axis Location"] = upsertGradeLocation(list(axLoc), gradeValue)
			# Glyphs 4:
			# thisMaster.setExternAxisValueValue_forId_(thisMaster.axisValueValueForId_(gradeID), gradeID)
			# thisMaster.externalAxesValues[gradeID] = thisMaster.internalAxesValues[gradeID]

		# update Axis Locations in Virtual Masters if there are any:
		for parameter in thisFont.customParameters:
			if parameter.name == "Virtual Master":
				print("Updating Virtual Master...")
				axLoc = parameter.value
				if len(axLoc) < len(thisFont.axes):
					axLoc.append({
						"Axis": axisName,
						"Location": 0,
					})
				parameter.value = axLoc

	def gradeMaster(self, thisFont, master, grade, gradeAxisIdx, searchFor, replaceWith):

		gradeAxes = list(master.axes)
		gradeAxes[gradeAxisIdx] = grade

		gradeMaster = None
		for m in thisFont.masters[::-1]:
			if m.axes == gradeAxes:
				gradeMaster = m
				# print(f"Ⓜ️ Found master: ‘{gradeMaster.name}’")
		if not gradeMaster:
			gradeMaster = copy(master)
			if searchFor and replaceWith:
				gradeMaster.name = master.name.replace(searchFor, replaceWith)
			elif replaceWith:
				gradeMaster.name = master.name + replaceWith
			else:
				gradeMaster.name = f"{master.name} Grade {grade}"
			gradeMaster.font = thisFont
			gradeMaster.axes = gradeAxes
			if self.pref("addSyncMetricCustomParameter"):
				gradeMaster.customParameters.append(
					GSCustomParameter(
						"Link Metrics With Master",
						master.id,
					)
				)
			print(f"Ⓜ️ Adding master: ‘{gradeMaster.name}’")
			thisFont.masters.append(gradeMaster)
		return gradeMaster

	def processCodeLine(self, codeLine, thisFont, fontWithoutGrades, grade, gradeAxisIdx, searchFor, replaceWith, keepCenteredGlyphsCentered, keepCenteredThreshold, onlyGlyphName, gradeCount):

		pool = NSAutoreleasePool.alloc().init()
		if "#" in codeLine:
			codeLine = codeLine[: codeLine.find("#")]
		codeLine = codeLine.strip()
		if not codeLine:
			return gradeCount

		if ":" not in codeLine:
			print(f"⚠️ Could not parse (missing colon): {codeLine}\n")
			return gradeCount

		masterName, axes = codeLine.split(":", 1)
		masterName = masterName.strip()
		master = thisFont.fontMasterForName_(masterName)
		if not master:
			print(f"⚠️ No master called ‘{masterName}’")
			return gradeCount

		if self.shouldExcludeMaster(master):
			return gradeCount

		weightedAxes = master.axes[:]
		axisCodes = [a.strip() for a in axes.split(",") if "=" in a]
		if not axisCodes:
			print(f"⚠️ Could not parse: {codeLine}\n")
			return gradeCount

		gradeCount += 1
		print(f"{gradeCount}. {codeLine}")
		self.setStatus(f"🛠️ Grading master ‘{masterName}’…")
		axesWithInfluence = []
		for axisCode in axisCodes:
			if "+=" in axisCode:
				axisTag, value = axisCode.split("+=")
				valueFactor = 1
			elif "-=" in axisCode:
				axisTag, value = axisCode.split("-=")
				valueFactor = -1
			else:
				axisTag, value = axisCode.split("=")
				valueFactor = 0
			axesWithInfluence.append(axisTag.strip())
			axisIdx = axisIndexForTag(thisFont, tag=axisTag.strip())
			value = int(value.strip())

			if valueFactor == 0:
				weightedAxes[axisIdx] = value
			else:
				weightedAxes[axisIdx] = (weightedAxes[axisIdx] + value * valueFactor)

		subsettedFont = self.subsettedFontKeepAxes(fontWithoutGrades, weightedAxes, relevantAxes=axesWithInfluence)
		fixOpenPathEndNodes(subsettedFont)
		# weighted instance/font: the shapes
		weightedInstance = GSInstance()
		weightedInstance.font = subsettedFont
		weightedInstance.name = "###DELETEME###"
		weightedInstance.axes = weightedAxes
		print(f"🛠️ Interpolating grade: {self.masterAxesString(weightedInstance)}")
		weightedFont = weightedInstance.interpolatedFont
		if weightedFont is None:
			subsettedMasterNames = ", ".join(f"‘{m.name}’" for m in subsettedFont.masters) or "none"
			print(f"⚠️ Could not interpolate ‘{codeLine}’: Glyphs returned no font for this axis combination.")
			print(f"\tMasters available for interpolation ({len(subsettedFont.masters)}): {subsettedMasterNames}")
			print("\tCheck that at least two of these masters differ only in the axis you are grading, and that no axis value in the recipe falls outside their range.\n")
			return gradeCount

		# get the graded master
		gradeMaster = self.gradeMaster(thisFont, master, grade, gradeAxisIdx, searchFor, replaceWith)

		# add interpolated content to new (graded) layer of each glyph:
		if onlyGlyphName:
			baseGlyph = thisFont.glyphs[onlyGlyphName]
			self.setStatus(f"🔠 {master.name}: {baseGlyph.name}")
			self.addGradeLayers(master, weightedFont, gradeMaster, baseGlyph)
		else:
			for baseGlyph in thisFont.glyphs:
				self.setStatus(f"🔠 {master.name}: {baseGlyph.name}")
				self.addGradeLayers(master, weightedFont, gradeMaster, baseGlyph)

		# recenter centered glyphs
		# (in separate loop so we have all component references up to date from the previous loop)
		if keepCenteredGlyphsCentered:
			print("↔️ Recentering centered glyphs...")
			for baseGlyph in thisFont.glyphs:
				if onlyGlyphName and baseGlyph.name != onlyGlyphName:
					continue
				self.setStatus(f"🔠 {master.name}: {baseGlyph.name} (recentering)")
				baseLayer = baseGlyph.layers[master.id]
				if abs(baseLayer.LSB - baseLayer.RSB) <= keepCenteredThreshold:
					gradeLayer = baseGlyph.layers[gradeMaster.id]
					offCenter = gradeLayer.RSB - gradeLayer.LSB
					if abs(offCenter) > 1:
						gradeLayer.applyTransform((1, 0, 0, 1, offCenter // 2, 0))
		print()
		del pool
		return gradeCount

	def addGradedBraceLayers(self, thisFont, gradeAxis, grade):
		if not self.pref("addGradedBraceLayers"):
			return

		print("\nGrading brace layers...")
		updateBraceLayers(thisFont, defaultValue=0, newAxisTag=gradeAxis.axisTag, newAxisValue=grade)
		glyphsWithBraceLayers = []
		for glyph in thisFont.glyphs:
			for layer in glyph.layers:
				if layer.isSpecialLayer and layer.attributes and "coordinates" in layer.attributes.keys():
					glyphsWithBraceLayers.append(glyph.name)
					break
		thisFont.newTab("/" + "/".join(glyphsWithBraceLayers))

	def BatchGraderMain(self, sender=None):
		try:
			# clear macro window log:
			Glyphs.clearLog()
			self.setStatus("🛠️ Preparing…")
			start = time.time()
			# update settings to the latest user input:
			self.SavePreferences()

			thisFont = Glyphs.font  # frontmost font
			if thisFont is None:
				Message(
					title="No Font Open",
					message="The script requires a font. Open a font and run the script again.",
					OKButton=None,
				)
				self.setStatus("⚠️ No font open.")
				return

			reportName = reportFontName(thisFont)
			print(f"Batch Grader Report for {reportName}")
			print()

			# store original font type:
			originalFontType = thisFont.fontType()
			if self.pref("temporarilySwitchToDefaultInterpolation"):
				thisFont.setFontType_(0)  # default font type

			gradeAxis = self.updateGradeAxis(thisFont)

			# avoid ‘Master is outside of the interpolation space’ error:
			updateBraceLayers(thisFont)
			print()

			gradeAxisIdx = axisIndexForTag(thisFont, gradeAxis.axisTag)

			# query more user choices:
			searchFor = self.pref("searchFor")
			replaceWith = self.pref("replaceWith")
			keepCenteredGlyphsCentered = self.prefBool("keepCenteredGlyphsCentered")
			keepCenteredThreshold = self.prefInt("keepCenteredThreshold")
			grade = self.prefInt("grade")
			onlyCurrentGlyph = self.prefBool("onlyCurrentGlyph")
			onlyGlyphName = None
			if onlyCurrentGlyph:
				layer = thisFont.currentTab.activeLayer() if thisFont.currentTab else None
				if layer:
					onlyGlyphName = layer.parent.name

			# parse code and step through masters:
			gradeCount = 0
			graderCode = self.pref("graderCode").strip()

			skipAxisIndexes = []
			weightedAxes = []
			axisIndex = 0

			for axis in thisFont.axes:
				if axis.axisTag == gradeAxis.axisTag:
					skipAxisIndexes.append(axisIndex)
				axisIndex += 1
				weightedAxes.append(0)
			fontWithoutGrades = self.subsettedFontSkipAxis(thisFont, weightedAxes, skipAxisIndexes)

			fontWithoutGrades.kerning = None

			needGlyphs = None
			if onlyGlyphName and len(fontWithoutGrades.glyphs) > 100:
				needGlyph = fontWithoutGrades.glyphs[onlyGlyphName]
				layer = needGlyph.layers[fontWithoutGrades.masters[0].id]
				needGlyphs = set()
				componentNames = layer.componentNamesTraverseComponents_(True)
				if componentNames:
					needGlyphs.update(componentNames)
				needGlyphs.add(onlyGlyphName)
				for glyph in list(fontWithoutGrades.glyphs):
					if glyph.name not in needGlyphs:
						fontWithoutGrades.removeGlyph_(glyph)

			for codeLine in graderCode.splitlines():
				gradeCount = self.processCodeLine(codeLine, thisFont, fontWithoutGrades, grade, gradeAxisIdx, searchFor, replaceWith, keepCenteredGlyphsCentered, keepCenteredThreshold, onlyGlyphName, gradeCount)

			# add missing axis locations if base master has axis locations:
			self.addMissingAxisLocations(thisFont, gradeAxis)

			self.addGradedBraceLayers(thisFont, gradeAxis, grade)

			if self.pref("temporarilySwitchToDefaultInterpolation"):
				thisFont.setFontType_(originalFontType)  # return to original font type

			if originalFontType != 0:
				print("⚠️ Font Info > Other > Font Type is not ‘Default’.")

			thisFont.didChangeValueForKey_("fontMasters")
			if thisFont.currentTab:  # update the Edit view, which draws the changed content live
				thisFont.currentTab.redraw()
				thisFont.currentTab.reflow()
			self.w.close()  # delete if you want window to stay open
			timeStr = str(datetime.timedelta(seconds=round(time.time() - start)))
			self.setStatus(f"✅ Graded {gradeCount} master{'' if gradeCount == 1 else 's'} in {timeStr} s.")
			print(f"\n✅ Done in {timeStr} s.\n")

		except Exception as e:
			# brings macro window to front and reports error:
			Glyphs.showMacroWindow()
			self.setStatus(f"❌ {self.w.status.get()}")  # keeps the last item visible
			print(f"Batch Grader Error: {e}")
			import traceback

			print(traceback.format_exc())


BatchGrader()
