# MenuTitle: Component Mover
__doc__ = """
Batch edit (smart) components across selected glyphs. Change positions, scales and smart properties.
"""

import vanilla
from mekkablue import mekkaObject, UpdateButton, match, SteppingEditText, makeWindowResizable
from GlyphsApp import Glyphs, Message
from AppKit import (
	NSColor,
	NSFont,
	NSLayoutConstraintOrientationHorizontal,
	NSLayoutConstraintOrientationVertical,
	NSLayoutPriorityDefaultHigh,
	NSLayoutPriorityDefaultLow,
	NSLayoutPriorityRequired,
	NSLayoutPriorityWindowSizeStayPut,
	NSTextAlignmentCenter,
	NSLineBreakByTruncatingTail,
	NSTextAlignmentRight,
)
from Foundation import NSNumberFormatter, NSPoint


class ComponentMover(mekkaObject):
	prefDict = {
		# "prefName": defaultValue,
		"changeAttribute": 0,
		"searchString": "",
		"allMasters": False,
		"amount": 10,
		"breakAlignment": False,
	}
	defaultSettings = ["Position", "Scale"]

	def __init__(self):
		# Window 'self.w':
		windowWidth = 250
		windowHeight = 1  # Auto Layout grows the window to the height the content needs
		self.w = vanilla.FloatingWindow(
			(windowWidth, windowHeight),  # default window size
			"Component Mover",  # window title
			autosaveName=self.domain("mainwindow")  # stores last window position and width
		)

		# UI elements:
		inset = 15
		buttonWidth, buttonHeight, gridGap = 60, 34, 2
		gridInset = round((windowWidth - buttonWidth * 3 - gridGap * 2) / 2.0)

		toolTip = "The component attribute to change in all selected glyphs: Position, Scale, or a smart component axis."
		self.w.changeAttributeText = vanilla.TextBox("auto", "Change", sizeStyle="small", selectable=True)
		self.w.changeAttribute = vanilla.PopUpButton("auto", self.defaultSettings + self.availableAttributes(), sizeStyle="small", callback=self.SavePreferences)
		self.w.changeAttributeUpdate = UpdateButton("auto", callback=self.updateUI)
		self.w.changeAttributeText.setToolTip(toolTip)
		self.w.changeAttribute.setToolTip(toolTip)
		self.w.changeAttributeUpdate.setToolTip("Lists the smart axes of the components in the selected glyphs.")

		toolTip = "Name of the component to change in the selected glyphs. Empty means every component. Wildcards * and ? work."
		self.w.searchStringText = vanilla.TextBox("auto", "for", sizeStyle="small", selectable=True)
		self.w.searchString = vanilla.ComboBox("auto", self.availableComponents(), sizeStyle="small", callback=self.SavePreferences)
		self.w.searchString.getNSComboBox().setPlaceholderString_("any component")
		self.w.searchStringUpdate = UpdateButton("auto", callback=self.updateUI)
		self.w.searchStringText.setToolTip(toolTip)
		self.w.searchString.setToolTip(toolTip)
		self.w.searchStringUpdate.setToolTip("Lists the names of all components in the selected glyphs.")

		self.w.upLeft = vanilla.SquareButton("auto", "↖", callback=self.ComponentMoverMain)
		self.w.up = vanilla.SquareButton("auto", "↑", callback=self.ComponentMoverMain)
		self.w.upRight = vanilla.SquareButton("auto", "↗", callback=self.ComponentMoverMain)

		self.w.left = vanilla.SquareButton("auto", "←", callback=self.ComponentMoverMain)
		formatter = NSNumberFormatter.alloc().init()  # decimals and negative numbers are fine
		self.w.amount = SteppingEditText("auto", "10", callback=self.SavePreferences, formatter=formatter)
		self.w.amount.setToolTip("Amount of the move (units), scale change (percent) or smart component axis change. Use the arrow keys to step the value.")
		self.w.amount.getNSTextField().setUsesSingleLineMode_(1)
		self.w.amount.getNSTextField().setAlignment_(NSTextAlignmentCenter)
		self.w.amount.getNSTextField().setFont_(NSFont.systemFontOfSize_(20))
		self.w.right = vanilla.SquareButton("auto", "→", callback=self.ComponentMoverMain)

		self.w.downLeft = vanilla.SquareButton("auto", "↙", callback=self.ComponentMoverMain)
		self.w.down = vanilla.SquareButton("auto", "↓", callback=self.ComponentMoverMain)
		self.w.downRight = vanilla.SquareButton("auto", "↘", callback=self.ComponentMoverMain)

		self.w.breakAlignment = vanilla.CheckBox("auto", "Break alignment if necessary", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.breakAlignment.setToolTip("Disables automatic alignment of a component before moving it.")
		self.w.allMasters = vanilla.CheckBox("auto", "Apply to all masters", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.allMasters.setToolTip("Also change the components in the other masters (and special layers) of the selected glyphs.")

		self.w.status = vanilla.TextBox("auto", "🤖 Ready. 💬 See tooltips for help.", sizeStyle="small")
		self.w.status.setToolTip("Reports which glyph is being changed, and the result.")
		nsStatus = self.w.status.getNSTextField()
		nsStatus.setTextColor_(NSColor.tertiaryLabelColor())
		nsStatus.setLineBreakMode_(NSLineBreakByTruncatingTail)
		# the status line takes whatever width is left, and never widens the window:
		nsStatus.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		nsStatus.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)

		# labels: right-aligned, same width
		labelNames = ("changeAttributeText", "searchStringText")
		widestLabel = "changeAttributeText"  # the label with the longest text
		for labelName in labelNames:
			nsLabel = getattr(self.w, labelName).getNSTextField()
			nsLabel.setAlignment_(NSTextAlignmentRight)
			nsLabel.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			nsLabel.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)
		widthRules = [
			{"view1": getattr(self.w, labelName), "attribute1": "width", "view2": getattr(self.w, widestLabel), "attribute2": "width"}
			for labelName in labelNames if labelName != widestLabel
		]

		# checkboxes and square buttons stretch vertically by default; hug so the window is as tall as its content
		for view in self.w.getNSWindow().contentView().subviews():
			view.setContentHuggingPriority_forOrientation_(NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationVertical)

		gridRows = (
			("upLeft", "up", "upRight"),
			("left", "amount", "right"),
			("downLeft", "down", "downRight"),
		)
		gridRules = []
		for leftName, centerName, rightName in gridRows:
			gridRules.append(f"H:|-gridInset-[{leftName}(buttonWidth)]-gridGap-[{centerName}(buttonWidth)]-gridGap-[{rightName}(buttonWidth)]-gridInset-|")
			for cellName in (leftName, centerName, rightName):
				gridRules.append(f"V:[{cellName}(buttonHeight)]")
			for cellName in (leftName, rightName):
				gridRules.append({"view1": getattr(self.w, cellName), "attribute1": "centerY", "view2": getattr(self.w, centerName), "attribute2": "centerY"})

		self.w.addAutoPosSizeRules(
			[
				"H:|-inset-[changeAttributeText]-gap-[changeAttribute]-gap-[changeAttributeUpdate(20)]-inset-|",
				"H:|-inset-[searchStringText]-gap-[searchString]-gap-[searchStringUpdate(20)]-inset-|",
				"H:|-inset-[breakAlignment]-(>=inset)-|",
				"H:|-inset-[allMasters]-(>=inset)-|",
				"H:|-inset-[status]-inset-|",
				"V:|-gap-[changeAttribute]-row-[searchString]-gridTop-[up]-gridGap-[amount]-gridGap-[down]-gridBottom-[breakAlignment]-checkRow-[allMasters]-row-[status]-inset-|",
				{"view1": self.w.changeAttributeText, "attribute1": "centerY", "view2": self.w.changeAttribute, "attribute2": "centerY"},
				{"view1": self.w.changeAttributeUpdate, "attribute1": "centerY", "view2": self.w.changeAttribute, "attribute2": "centerY"},
				{"view1": self.w.searchStringText, "attribute1": "centerY", "view2": self.w.searchString, "attribute2": "centerY"},
				{"view1": self.w.searchStringUpdate, "attribute1": "centerY", "view2": self.w.searchString, "attribute2": "centerY"},
			] + widthRules + gridRules,
			metrics={
				"inset": inset,
				"gap": 8,
				"row": 6,
				"checkRow": 5,
				"gridInset": gridInset,
				"gridGap": gridGap,
				"gridTop": 14,
				"gridBottom": 14,
				"buttonWidth": buttonWidth,
				"buttonHeight": buttonHeight,
			},
		)

		makeWindowResizable(self.w)  # resizable horizontally only

		# Load Settings:
		self.LoadPreferences()

		# Open window and focus on it:
		self.w.open()
		self.w.makeKey()

	def updateUI(self, sender=None):
		if sender is self.w.changeAttributeUpdate:
			self.w.changeAttribute.setItems(self.defaultSettings + self.availableAttributes())
			self.SavePreferences()
		if sender is self.w.searchStringUpdate:
			self.w.searchString.setItems(self.availableComponents())
			self.SavePreferences()

		moveOrScale = self.pref("changeAttribute") < 2
		self.w.up.enable(moveOrScale)
		self.w.down.enable(moveOrScale)
		self.w.upLeft.setTitle("↖" if moveOrScale else "←×10")
		self.w.upRight.setTitle("↗" if moveOrScale else "→×10")
		self.w.downLeft.setTitle("↙" if moveOrScale else "←÷10")
		self.w.downRight.setTitle("↘" if moveOrScale else "→÷10")

		self.w.breakAlignment.enable(self.pref("changeAttribute") == 0)

		# arrow button tooltips follow the chosen attribute:
		changeAttribute = self.pref("changeAttribute")
		if changeAttribute == 0:
			tooltips = {
				"upLeft": "Move up and left by the amount.",
				"up": "Move up by the amount.",
				"upRight": "Move up and right by the amount.",
				"left": "Move left by the amount.",
				"right": "Move right by the amount.",
				"downLeft": "Move down and left by the amount.",
				"down": "Move down by the amount.",
				"downRight": "Move down and right by the amount.",
			}
		elif changeAttribute == 1:
			tooltips = {
				"upLeft": "Make narrower and taller by the amount (percent).",
				"up": "Make taller by the amount (percent).",
				"upRight": "Make wider and taller by the amount (percent).",
				"left": "Make narrower by the amount (percent).",
				"right": "Make wider by the amount (percent).",
				"downLeft": "Make narrower and shorter by the amount (percent).",
				"down": "Make shorter by the amount (percent).",
				"downRight": "Make wider and shorter by the amount (percent).",
			}
		else:
			tooltips = {
				"upLeft": "Subtract ten times the amount from the smart axis value.",
				"up": "Not available for smart axes.",
				"upRight": "Add ten times the amount to the smart axis value.",
				"left": "Subtract the amount from the smart axis value.",
				"right": "Add the amount to the smart axis value.",
				"downLeft": "Subtract a tenth of the amount from the smart axis value.",
				"down": "Not available for smart axes.",
				"downRight": "Add a tenth of the amount to the smart axis value.",
			}
		for buttonName, tooltip in tooltips.items():
			getattr(self.w, buttonName).setToolTip(tooltip)

	def availableAttributes(self):
		searchString = self.pref("searchString")
		componentValues = []
		font = Glyphs.font
		if font:
			layers = font.selectedLayers
			if layers:
				glyphs = [layer.parent for layer in layers]
				for glyph in glyphs:
					for thisLayer in glyph.layers:
						if thisLayer.isMasterLayer or thisLayer.isSpecialLayer:
							for component in thisLayer.components:
								if not searchString or (searchString != "" and searchString in component.componentName):
									originalGlyph = component.componentLayer.parent
									if originalGlyph.smartComponentAxes:
										for axis in originalGlyph.smartComponentAxes:
											if axis.name not in componentValues:
												componentValues.append(axis.name)
		return componentValues

	def availableComponents(self, sender=None):
		components = []
		font = Glyphs.font
		if font:
			layers = font.selectedLayers
			if layers:
				glyphs = [layer.parent for layer in layers]
				for glyph in glyphs:
					for thisLayer in glyph.layers:
						if thisLayer.isMasterLayer or thisLayer.isSpecialLayer:
							for component in thisLayer.components:
								if component.name not in components:
									components.append(component.name)
		return components

	def getSmartAxisID(self, component, axisName):
		glyph = component.glyph
		font = glyph.parent
		compName = component.componentName
		baseGlyph = font.glyphs[compName]
		if baseGlyph:
			axis = baseGlyph.smartComponentAxes[axisName]
			if axis:
				return axis.id
		return None

	def ComponentMoverMain(self, sender=None):
		lastItem = None
		try:
			# clear macro window log:
			Glyphs.clearLog()

			# update settings to the latest user input:
			self.SavePreferences()

			thisFont = Glyphs.font  # frontmost font
			if thisFont is None:
				self.setStatus("⚠️ No font open.")
				Message(title="No Font Open", message="The script requires a font. Open a font and run the script again.", OKButton=None)
			else:
				self.setStatus("🛠️ Working…")
				if self.prefBool("allMasters"):
					allLayers = []
					for glyph in [layer.parent for layer in thisFont.selectedLayers]:
						for layer in glyph.layers:
							if layer.isMasterLayer or layer.isSpecialLayer:
								allLayers.append(layer)
				else:
					allLayers = thisFont.selectedLayers

				breakAlignment = self.prefBool("breakAlignment")
				changeAttribute = self.prefInt("changeAttribute")
				smartComponent = changeAttribute > 1  # 0=Position, 1=Scale
				attributeToChange = self.w.changeAttribute.getItems()[changeAttribute]
				if smartComponent:
					if sender is self.w.left:
						factor = -1
					elif sender is self.w.right:
						factor = 1
					elif sender is self.w.upLeft:
						factor = -10
					elif sender is self.w.upRight:
						factor = 10
					elif sender is self.w.downLeft:
						factor = -0.1
					elif sender is self.w.downRight:
						factor = 0.1
				else:
					factorX, factorY = 0, 0
					if sender in (self.w.left, self.w.upLeft, self.w.downLeft):
						factorX = -1
					if sender in (self.w.right, self.w.upRight, self.w.downRight):
						factorX = 1
					if sender in (self.w.up, self.w.upLeft, self.w.upRight):
						factorY = 1
					if sender in (self.w.down, self.w.downLeft, self.w.downRight):
						factorY = -1

				amount = self.prefFloat("amount")  # don't know why reading of prefs does not work here
				matchedCount = 0
				for thisLayer in allLayers:
					lastItem = thisLayer.parent.name
					self.setStatus(f"🔠 {lastItem}")
					for thisComponent in thisLayer.components:
						searchString = self.pref("searchString")
						if not searchString or match(searchString, thisComponent.componentName):
							matchedCount += 1
							if smartComponent:
								try:
									axisID = self.getSmartAxisID(thisComponent, attributeToChange)
									if not axisID:
										continue

									originalGlyph = thisComponent.component
									originalLayer = thisComponent.componentLayer

									# check if it is a smart component that has not been touched yet, and initiate it:
									if thisComponent.smartComponentValues[axisID] is None and originalGlyph.isSmartGlyph():
										for originalAxis in originalGlyph.smartComponentAxes:
											poles = (None, originalAxis.bottomValue, originalAxis.topValue)
											index = originalLayer.smartComponentPoleMapping[originalAxis.id]
											originalSmartValue = poles[index]
											if originalSmartValue is not None:
												thisComponent.smartComponentValues[originalAxis.id] = float(originalSmartValue)

									if thisComponent.smartComponentValues[attributeToChange] is not None:
										thisComponent.smartComponentValues[attributeToChange] += amount * factor
									# should work with axisName, circumventing bug in 3.2 (3198):
									elif thisComponent.smartComponentValues[axisID] is not None:
										thisComponent.smartComponentValues[axisID] += amount * factor
									else:
										print(f"⚠️ {thisLayer.parent.name}: {thisComponent.name} has no property ‘{attributeToChange}’.")
								except:
									import traceback
									print(traceback.format_exc())
									pass  # tried to change a non-existing attribute
							elif attributeToChange == "Position":
								if thisComponent.doesAlign() and breakAlignment:
									thisComponent.makeDisableAlignment()
								thisComponent.x += factorX * amount
								thisComponent.y += factorY * amount
							elif attributeToChange == "Scale":
								percentage = amount / 100.0
								scaleX = thisComponent.scale.x + factorX * percentage
								scaleY = thisComponent.scale.y + factorY * percentage
								thisComponent.scale = NSPoint(scaleX, scaleY)

				if thisFont.currentTab:
					thisFont.currentTab.redraw()
					thisFont.currentTab.reflow()
					# NSNotificationCenter.defaultCenter().postNotificationName_object_("GSUpdateInterface", thisFont.currentTab)
				else:
					thisFont.fontView.redraw()
					# NSNotificationCenter.defaultCenter().postNotificationName_object_("GSUpdateInterface", thisFont.fontView)

				if allLayers:
					self.setStatus(f"✅ Changed {matchedCount} component{'' if matchedCount == 1 else 's'} in {len(allLayers)} layer{'' if len(allLayers) == 1 else 's'}.")
				else:
					self.setStatus("⚠️ No glyphs selected.")
		except Exception as e:
			# brings macro window to front and reports error:
			self.setStatus(f"❌ Error at 🔠 {lastItem}" if lastItem else "❌ Error.")
			Glyphs.showMacroWindow()
			print("Component Mover Error: %s" % e)
			import traceback
			print(traceback.format_exc())


ComponentMover()
