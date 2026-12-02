# MenuTitle: Axis Mapper
__doc__ = """
Extracts, resets and inserts an ‘avar’ axis mapping for the Axis Mappings parameter.
"""

from collections import OrderedDict

import vanilla
from axisMethods import extremeMasterValuesNative, coefficient, valueForCoefficient, masterValueForAxisTag, extremeStyleValuesNative, styleValueForAxisTag
from mekkablue import mekkaObject, getLegibleFont, UpdateButton, SteppingEditText, makeWindowResizable
from GlyphsApp import Glyphs, Message
from AppKit import NSColor, NSLayoutConstraintOrientationHorizontal, NSLayoutConstraintOrientationVertical, NSLayoutPriorityDefaultHigh, NSLayoutPriorityDefaultLow, NSLayoutPriorityRequired, NSLayoutPriorityWindowSizeStayPut
from Foundation import NSMutableDictionary, NSNumberFormatter

fallbackText = """
Only lines containing a dash "-" followed by a greater sign ">" are interpreted
Write comments freely, anything after a hashtag "#" will always be ignored
# SYNTAX: slider value the user *sees* -> slider value the user *gets*
"""


def addAxisMappingGlyphsFontLevel(thisFont, minValue, maxValue, mappingRecipe, axisTag):
	axisMapping = NSMutableDictionary.alloc().init()

	# axis extremes must be there:
	nativeLow, nativeHigh = extremeMasterValuesNative(thisFont, axisTag=axisTag)
	for masterExtreme in (nativeLow, nativeHigh):
		axisMapping.addObject_forKey_(masterExtreme, masterExtreme)
	print("✅ Added axis extremes to mapping: %i→%i, %i→%i" % (nativeLow, nativeLow, nativeHigh, nativeHigh))

	# process line
	for line in mappingRecipe.splitlines():
		if "#" in line:
			line = line[:line.find("#")]
		if "->" in line:
			line = line.strip()
			userValue, targetValue = [float(v.strip()) for v in line.split("->")]
			userCoeff = coefficient(userValue, minValue, maxValue)
			targetCoeff = coefficient(targetValue, minValue, maxValue)
			nativeUserValue = valueForCoefficient(userCoeff, nativeLow, nativeHigh)
			nativeTargetValue = valueForCoefficient(targetCoeff, nativeLow, nativeHigh)
			axisMapping.addObject_forKey_(nativeTargetValue, nativeUserValue)
			print("✅ Translating %i→%i to %i→%i" % (userValue, targetValue, nativeUserValue, nativeTargetValue))

	parameterName = "Axis Mappings"
	mappings = thisFont.customParameters[parameterName]
	if not mappings:
		print("🙌 Adding new %s parameter" % parameterName)
		mappings = NSMutableDictionary.alloc().initWithObject_forKey_(axisMapping, axisTag)
	else:
		print("🧩 Inserting %s mapping into existing %s parameter" % (axisTag, parameterName))
		mappings = NSMutableDictionary.dictionaryWithDictionary_(mappings)  # the stored parameter may be immutable
		mappings.setObject_forKey_(axisMapping, axisTag)
	thisFont.customParameters[parameterName] = mappings
	return len(axisMapping.allKeys())


def addAxisMappingGlyphsInstanceLevel(thisFont, minValue, maxValue, mappingRecipe, axisTag):

	tagToNameDict = OrderedDict([(axis.axisTag, axis.name) for axis in thisFont.axes])
	if axisTag not in tagToNameDict:
		print("❌ No axis with the tag ‘%s’ in this font." % axisTag)
		return 0
	axisName = tagToNameDict[axisTag]
	axisIndex = list(tagToNameDict.keys()).index(axisTag)

	entriesCount = 0

	# axis extremes for further calculations:
	nativeLow, nativeHigh = extremeMasterValuesNative(thisFont, axisTag=axisTag)

	# process line
	for line in mappingRecipe.splitlines():
		if "#" in line:
			line = line[:line.find("#")]
		if "->" in line:
			line = line.strip()
			userValue, targetValue = [float(v.strip()) for v in line.split("->")]
			userCoeff = coefficient(userValue, minValue, maxValue)
			targetCoeff = coefficient(targetValue, minValue, maxValue)
			nativeUserValue = valueForCoefficient(userCoeff, nativeLow, nativeHigh)
			nativeTargetValue = valueForCoefficient(targetCoeff, nativeLow, nativeHigh)

			for thisInstance in thisFont.instances:
				if thisInstance.axes[axisIndex] != nativeUserValue:
					continue

				# checking if Axis Location Parameter already exists
				customParameterNames = [customParameter.name for customParameter in thisInstance.customParameters]
				if 'Axis Location' in customParameterNames:
					axisLocation = thisInstance.customParameters['Axis Location']

					# making sure that we have python types
					newAxisLocation = []
					axisIsListed = False
					for entry in axisLocation:
						thisAxisName = entry['Axis']
						thisAxisLocation = entry['Location']
						if thisAxisName == axisName:
							thisAxisLocation = nativeTargetValue
							axisIsListed = True
						newAxisLocation.append(dict(Axis=thisAxisName, Location=thisAxisLocation))
					if not axisIsListed:
						newAxisLocation.append(dict(Axis=axisName, Location=nativeTargetValue))
					thisInstance.customParameters['Axis Location'] = newAxisLocation
					print("🧩 Inserting %s mapping into existing 'Axis Location' parameter of '%s' instance" % (axisName, thisInstance.name))
					entriesCount += 1
				else:
					thisInstance.customParameters['Axis Location'] = [dict(Axis=axisName, Location=nativeTargetValue)]
					print("🙌 Adding new 'Axis Location' parameter to an '%s' instance" % (thisInstance.name))
					entriesCount += 1

			print("✅ Translating %i→%i to %i→%i" % (userValue, targetValue, nativeUserValue, nativeTargetValue))
	return entriesCount


class AxisMapper(mekkaObject):
	prefDict = {
		"minValue": 0,
		"maxValue": 100,
		"axisPicker": "wght",
		"mappingRecipe": fallbackText
	}

	def __init__(self):
		# Window 'self.w':
		windowWidth = 550
		windowHeight = 260
		# the window stays resizable, so the user can enlarge the recipe editor:
		self.w = vanilla.FloatingWindow(
			(windowWidth, windowHeight),  # default window size
			"Axis Mapper",  # window title
			autosaveName=self.domain("mainwindow")  # stores last window position and size
		)

		# UI elements:
		inset = 15

		self.w.descriptionText = vanilla.TextBox("auto", "Axis Mapping from user-visible (not native) values", sizeStyle='small')

		self.w.axisPicker = vanilla.ComboBox("auto", self.AxisListForFrontmostFont(), callback=self.SavePreferences, sizeStyle='small')
		self.w.axisPicker.setToolTip("Pick or type the 4-letter tag of the axis for which you want to edit the mapping.")
		self.w.axisReset = UpdateButton("auto", callback=self.resetAxisList)
		self.w.axisReset.setToolTip("Will populate the axis picker with the tags for all axes in the frontmost font.")

		self.w.minText = vanilla.TextBox("auto", "Axis Min", sizeStyle='small')
		self.w.minValue = SteppingEditText("auto", self.MinimumForCurrentAxis(), callback=self.SavePreferences, sizeStyle='small', formatter=NSNumberFormatter.alloc().init())
		tooltipText = "User-visible slider minimum, typically set with an Axis Location parameter. Not (necessarily) the native master value."
		self.w.minText.setToolTip(tooltipText)
		self.w.minValue.setToolTip(tooltipText)
		self.w.minValueReset = UpdateButton("auto", callback=self.resetMinimum)
		self.w.minValueReset.setToolTip("Will attempt to guess the user-visible slider minimum of the frontmost font.")

		self.w.maxText = vanilla.TextBox("auto", "Axis Max", sizeStyle='small')
		self.w.maxValue = SteppingEditText("auto", self.MaximumForCurrentAxis(), callback=self.SavePreferences, sizeStyle='small', formatter=NSNumberFormatter.alloc().init())
		tooltipText = "User-visible slider maximum, typically set with an Axis Location parameter. Not (necessarily) the native master value."
		self.w.maxText.setToolTip(tooltipText)
		self.w.maxValue.setToolTip(tooltipText)
		self.w.maxValueReset = UpdateButton("auto", callback=self.resetMaximum)
		self.w.maxValueReset.setToolTip("Will attempt to guess the user-visible slider maximum of the frontmost font.")
		self.w.mappingLevel = vanilla.PopUpButton("auto", ['instance level', 'font level'], sizeStyle='small')
		self.w.mappingLevel.setToolTip("Choose level in which the custom parameter for axis mapping will be added.")

		self.w.mappingRecipe = vanilla.TextEditor("auto", text=fallbackText.strip(), callback=self.SavePreferences, checksSpelling=False)
		self.w.mappingRecipe.setToolTip("One mapping per line, written as userValue -> targetValue. Text after a # is a comment.")

		legibleFont = getLegibleFont()

		textView = self.w.mappingRecipe.getNSTextView()
		textView.setFont_(legibleFont)

		# Status line (above the buttons, because the buttons take the whole row) and buttons:
		self.w.status = vanilla.TextBox("auto", "🤖 Ready. 💬 See tooltips for help.", sizeStyle="small")
		self.w.status.getNSTextField().setTextColor_(NSColor.tertiaryLabelColor())
		self.w.status.setToolTip("Reports what the script is doing: the axis it is mapping, and the result.")
		self.w.status.getNSTextField().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		self.w.status.getNSTextField().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)

		self.w.recipeButton = vanilla.Button("auto", "Reset Recipe", callback=self.ResetRecipe)
		self.w.recipeButton.setToolTip("Construct a fallback axis mapping recipe for axis and the min/max values above, based on the existing active instances. Can be a good start for creating new mappings. Respects the weightClass settings for the 'wght' axis.")

		self.w.extractButton = vanilla.Button("auto", "Extract Recipe", callback=self.ExtractAxisMapping)
		self.w.extractButton.setToolTip("Extract the axis mapping recipe for the chosen axis from an existing Axis Mappings parameter, and into the min/max values specified above. Will do nothing if it fails. Great for editing existing mappings.")

		self.w.runButton = vanilla.Button("auto", "Map", callback=self.AxisMapperMain)
		self.w.runButton.setToolTip("Write the current mapping recipe into an Axis Mappings parameter for the frontmost font.")
		self.w.setDefaultButton(self.w.runButton)

		# everything but the recipe editor hugs vertically, so the editor takes all the leftover height:
		for view in self.w.getNSWindow().contentView().subviews():
			view.setContentHuggingPriority_forOrientation_(NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationVertical)
		self.w.mappingRecipe.getNSScrollView().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationVertical)

		# the labels hug their text, the popup takes the leftover width:
		for label in (self.w.minText, self.w.maxText):
			nsLabel = label.getNSTextField()
			nsLabel.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			nsLabel.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)

		topRowViews = (
			self.w.axisReset, self.w.minText, self.w.minValue, self.w.minValueReset,
			self.w.maxText, self.w.maxValue, self.w.maxValueReset, self.w.mappingLevel,
		)
		self.w.addAutoPosSizeRules(
			[
				"H:|-inset-[descriptionText]-inset-|",
				"H:|-inset-[axisPicker(70)]-4-[axisReset]-sectionGap-[minText]-gap-[minValue(50)]-4-[minValueReset]-sectionGap-[maxText]-gap-[maxValue(50)]-4-[maxValueReset]-sectionGap-[mappingLevel(>=110)]-inset-|",
				"H:|[mappingRecipe]|",
				"H:|-inset-[status]-inset-|",
				"H:|-inset-[recipeButton(>=70)]-gap-[extractButton(>=70)]-(>=gap)-[runButton(>=70)]-inset-|",
				"V:|-gap-[descriptionText]-gap-[axisPicker]-gap-[mappingRecipe(>=120)]-gap-[status]-gap-[runButton]-inset-|",
				"V:[recipeButton]-inset-|",
				"V:[extractButton]-inset-|",
			] + [
				# one baseline for the top row:
				{"view1": view, "attribute1": "centerY", "view2": self.w.axisPicker, "attribute2": "centerY"}
				for view in topRowViews
			],
			metrics={"inset": inset, "gap": 8, "sectionGap": 14},
		)

		makeWindowResizable(self.w, vertical=True)  # resizable, limits in content sizes

		# Load Settings:
		self.LoadPreferences()

		# Open window and focus on it:
		self.w.open()
		self.w.makeKey()

	def AxisListForFrontmostFont(self, sender=None):
		thisFont = Glyphs.font
		if thisFont:
			axes = thisFont.axes
			if axes:
				return [a.axisTag for a in axes]
		return ()

	def allMasterValuesForAxisTag(self, sender=None, axisTag="wght"):
		collectedValues = []
		thisFont = Glyphs.font
		if thisFont:
			axes = thisFont.axes
			if axes:
				for axis in axes:
					if axis.axisTag == axisTag:
						collectedValues = []
						for master in thisFont.masters:
							axisLocationParameter = master.customParameters["Axis Location"]
							axisValue = None

							# prefer axis location parameter
							if axisLocationParameter:
								for location in axisLocationParameter:
									if location.objectForKey_("Axis") == axis.name:
										axisValue = location.objectForKey_("Location")

							# default to native value if there is no axis location parameter:
							if axisValue is None:
								axisValue = masterValueForAxisTag(master, axisTag=axisTag)

							if axisValue is not None:
								collectedValues.append(float(axisValue))

						return collectedValues

		return collectedValues

	def MinimumForCurrentAxis(self, sender=None):
		currentAxisTag = self.w.axisPicker.get()
		if currentAxisTag:
			values = self.allMasterValuesForAxisTag(axisTag=currentAxisTag)
			if values:
				return min(values)
		return 0  # fallback value

	def MaximumForCurrentAxis(self, sender=None):
		currentAxisTag = self.w.axisPicker.get()
		if currentAxisTag:
			values = self.allMasterValuesForAxisTag(axisTag=currentAxisTag)
			if values:
				return max(values)
		return 100  # fallback value

	def resetMinimum(self, sender=None):
		value = self.MinimumForCurrentAxis()
		self.w.minValue.set(value)

	def resetMaximum(self, sender=None):
		value = self.MaximumForCurrentAxis()
		self.w.maxValue.set(value)

	def resetAxisList(self, sender=None):
		axisList = self.AxisListForFrontmostFont()
		self.w.axisPicker.setItems(axisList)
		if axisList:
			self.w.axisPicker.set(axisList[0])

	def ResetRecipe(self, sender=None):
		text = ""
		font = Glyphs.font
		axisTag = self.w.axisPicker.get()
		if font and axisTag:
			nativeMasterMin, nativeMasterMax = extremeMasterValuesNative(font, axisTag=axisTag)
			nativeStyleMin, nativeStyleMax = extremeStyleValuesNative(font, axisTag=axisTag)

			self.SavePreferences()
			userMasterMin, userMasterMax = self.prefFloat("minValue"), self.prefFloat("maxValue")

			mappingDict = {
				userMasterMin: "%i -> %i  # Min" % (userMasterMin, userMasterMin),
				userMasterMax: "%i -> %i  # Max" % (userMasterMax, userMasterMax),
			}

			for style in font.instances:
				if style.active:
					nativeValue = styleValueForAxisTag(style, axisTag=axisTag)
					coeff = coefficient(nativeValue, nativeMasterMin, nativeMasterMax)
					trueSliderValue = valueForCoefficient(coeff, userMasterMin, userMasterMax)
					visibleSliderValue = trueSliderValue

					# better guess for weight axis:
					if axisTag == "wght":
						weightClass = style.weightClassValue()
						if userMasterMin <= weightClass <= userMasterMax:
							visibleSliderValue = weightClass

					mappingDict[visibleSliderValue] = "%i -> %i  # %s" % (visibleSliderValue, trueSliderValue, style.name)

			for mappingValue in sorted(mappingDict.keys()):
				line = mappingDict[mappingValue]
				text += line
				text += "\n"

		if font:
			text += "\n"
			text += "\nBased on "
			if font.filepath:
				text += "%s\n" % font.filepath.lastPathComponent()
			else:
				text += "%s (unsaved)\n" % font.familyName
		text += fallbackText
		self.w.mappingRecipe.set(text.strip())

	def ExtractAxisMapping(self, sender=None):
		try:
			# update settings to the latest user input:
			self.SavePreferences()

			text = ""
			axisTag = self.pref("axisPicker")
			thisFont = Glyphs.font  # frontmost font
			if thisFont:
				mappings = thisFont.customParameters["Axis Mappings"]
				if mappings:
					axisMapping = mappings.objectForKey_(axisTag)
					if axisMapping:
						minValue = self.prefFloat("minValue")
						maxValue = self.prefFloat("maxValue")
						minValueNative, maxValueNative = extremeMasterValuesNative(thisFont, axisTag=axisTag)
						for nativeUserValue in sorted(axisMapping.allKeys()):
							nativeTargetValue = axisMapping.objectForKey_(nativeUserValue)

							# user value:
							coeff = coefficient(nativeUserValue, minValueNative, maxValueNative)
							userValue = valueForCoefficient(coeff, minValue, maxValue)

							# target value:
							coeff = coefficient(nativeTargetValue, minValueNative, maxValueNative)
							targetValue = valueForCoefficient(coeff, minValue, maxValue)

							text += "%g -> %g  # native: %i -> %i\n" % (userValue, targetValue, nativeUserValue, nativeTargetValue)
			if text:
				text += "\nBased on "
				if thisFont.filepath:
					text += "%s\n" % thisFont.filepath.lastPathComponent()
				else:
					text += "%s (unsaved)\n" % thisFont.familyName
				text += "Range translated: %i-%i → %i-%i:\n" % (minValueNative, maxValueNative, minValue, maxValue)
				text += fallbackText
				self.setPref("mappingRecipe", text.strip())
				self.LoadPreferences()
		except Exception as e:  # noqa: F841
			raise e

	def AxisMapperMain(self, sender=None):
		try:
			# clear macro window log:
			Glyphs.clearLog()

			# update settings to the latest user input:
			self.SavePreferences()

			thisFont = Glyphs.font  # frontmost font
			if thisFont is None:
				self.setStatus("❌ No font open.")
				Message(title="No Font Open", message="The script requires a font. Open a font and run the script again.", OKButton=None)
			else:
				print("Axis Mapper Report for %s" % thisFont.familyName)
				if thisFont.filepath:
					print(thisFont.filepath)
				else:
					print("⚠️ The font file has not been saved yet.")
				print()

				minValue = self.prefFloat("minValue")
				maxValue = self.prefFloat("maxValue")
				mappingRecipe = self.pref("mappingRecipe")
				axisTag = self.pref("axisPicker")

				print("🔠 Building Mapping for: %s" % axisTag)
				self.setStatus("🛠️ Building mapping…")
				self.setStatus("🔠 %s" % axisTag)
				if self.w.mappingLevel.get() == 0:
					entriesNumber = addAxisMappingGlyphsInstanceLevel(thisFont, minValue, maxValue, mappingRecipe, axisTag)
				else:
					entriesNumber = addAxisMappingGlyphsFontLevel(thisFont, minValue, maxValue, mappingRecipe, axisTag)

				# Final report:
				Glyphs.showNotification(
					"‘%s’ mapping for %s" % (axisTag, thisFont.familyName),
					"Inserted ‘%s’ mapping with %i entries. Details in Macro Window" % (axisTag, entriesNumber),
				)
				print("\nDone.")
				self.setStatus("✅ Inserted ‘%s’ mapping with %i entries." % (axisTag, entriesNumber))

		except Exception as e:
			# brings macro window to front and reports error:
			Glyphs.showMacroWindow()
			print("Axis Mapper Error: %s" % e)
			self.setStatus("❌ %s" % e)
			import traceback
			print(traceback.format_exc())


if Glyphs.versionNumber < 3.0:
	Message(title="Glyphs Version Error", message="This script requires GLyphs 3.0 or later.", OKButton=None)
else:
	AxisMapper()
