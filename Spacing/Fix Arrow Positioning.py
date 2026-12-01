# MenuTitle: Fix Arrow Positioning
__doc__ = """
Fixes the placement and metrics keys of arrows, dependent on a specified default arrow. Adds metric keys and moves arrows vertically. Does not create new glyphs, only works on existing ones.
"""

import vanilla
from AppKit import (
	NSColor,
	NSLayoutConstraintOrientationHorizontal,
	NSLayoutConstraintOrientationVertical,
	NSLayoutPriorityDefaultHigh,
	NSLayoutPriorityDefaultLow,
	NSLayoutPriorityRequired,
	NSLayoutPriorityWindowSizeStayPut,
	NSTextAlignmentRight,
)
from Foundation import NSPoint
from GlyphsApp import Glyphs, Message
from mekkablue import mekkaObject, makeWindowResizable
from mekkablue.geometry import transform


def intersectionsBetweenPoints(thisLayer, startPoint, endPoint):
	"""
	Returns the list of intersections from startPoint to endPoint, as the running Glyphs
	version hands them over: plain NSPoints in Glyphs 4, NSValues in Glyphs 2 and 3. Both
	answer .x and .y, so callers read those rather than calling .pointValue().
	thisLayer ... a glyph layer
	startPoint, endPoint ... NSPoints
	"""

	# prepare layer copy for measurement:
	cleanLayer = thisLayer.copyDecomposedLayer()
	cleanLayer.removeOverlap()

	# measure and return tuple:
	listOfIntersections = cleanLayer.intersectionsBetweenPoints(startPoint, endPoint)
	if len(listOfIntersections) % 2 == 1:
		# an odd count means the measuring line ended inside the outline: measure again, this
		# time including the components. The wrapper method rather than the
		# calculateIntersectionsStartPoint_endPoint_decompose_ selector, which takes a different
		# number of arguments in different Glyphs versions; the wrapper passes the right ones.
		listOfIntersections = cleanLayer.intersectionsBetweenPoints(startPoint, endPoint, components=True)
	return listOfIntersections


class FixArrowPositioning(mekkaObject):
	prefDict = {
		"referenceForHorizontalArrows": 0,
		"referenceForVerticalArrows": 0,
		"referenceForDiagonalArrows": 0,
		"verticalPosOfHorizontalArrows": 1,
		"verticalPosOfDiagonalArrows": 0,
		"addAndUpdateMetricsKeys": 1,
		"suffix": "",
	}
	hArrows = ("rightArrow", "leftArrow")
	vArrows = ("upArrow", "downArrow", "upDownArrow")
	dArrows = ("northEastArrow", "southEastArrow", "southWestArrow", "northWestArrow")

	def __init__(self):
		# Window 'self.w':
		windowWidth = 330
		windowHeight = 1  # Auto Layout grows the window to the height the content needs
		self.w = vanilla.FloatingWindow(
			(windowWidth, windowHeight),  # default window size
			"Fix Arrow Positioning",  # window title
			autosaveName=self.domain("mainwindow")  # stores last window position and width
		)

		# UI elements:
		inset = 15

		self.w.explanation = vanilla.TextBox("auto", "Fixes position and spacing of arrows.", sizeStyle='small', selectable=True)

		self.w.referenceForHorizontalArrowsText = vanilla.TextBox("auto", "Reference for H arrows", sizeStyle='small')
		self.w.referenceForHorizontalArrows = vanilla.PopUpButton("auto", self.hArrows, callback=self.SavePreferences, sizeStyle='small')
		tooltipText = "The horizontal arrow glyph that serves as the reference for the vertical position of all horizontal arrows."
		self.w.referenceForHorizontalArrowsText.setToolTip(tooltipText)
		self.w.referenceForHorizontalArrows.setToolTip(tooltipText)

		self.w.referenceForVerticalArrowsText = vanilla.TextBox("auto", "Reference for V arrows", sizeStyle='small')
		self.w.referenceForVerticalArrows = vanilla.PopUpButton("auto", self.vArrows, callback=self.SavePreferences, sizeStyle='small')
		tooltipText = "The vertical arrow glyph that serves as the reference for the metrics of all vertical arrows."
		self.w.referenceForVerticalArrowsText.setToolTip(tooltipText)
		self.w.referenceForVerticalArrows.setToolTip(tooltipText)

		self.w.referenceForDiagonalArrowsText = vanilla.TextBox("auto", "Reference for D arrows", sizeStyle='small')
		self.w.referenceForDiagonalArrows = vanilla.PopUpButton("auto", self.dArrows, callback=self.SavePreferences, sizeStyle='small')
		tooltipText = "The diagonal arrow glyph that serves as the reference for the vertical position of all diagonal arrows."
		self.w.referenceForDiagonalArrowsText.setToolTip(tooltipText)
		self.w.referenceForDiagonalArrows.setToolTip(tooltipText)

		self.w.suffixText = vanilla.TextBox("auto", "Dot suffix", sizeStyle='small', selectable=False)
		self.w.suffix = vanilla.EditText("auto", "", callback=self.SavePreferences, sizeStyle='small')
		tooltipText = "Optional dot suffix (e.g., ss01) appended to the arrow glyph names, to fix a set of alternate arrows."
		self.w.suffixText.setToolTip(tooltipText)
		self.w.suffix.setToolTip(tooltipText)

		self.w.verticalPosOfHorizontalArrows = vanilla.CheckBox("auto", "Fix vertical positioning of horizontal arrows", value=True, callback=self.SavePreferences, sizeStyle='small')
		self.w.verticalPosOfHorizontalArrows.setToolTip("Shifts the horizontal arrows vertically, so their center strokes match the reference arrow.")
		self.w.verticalPosOfDiagonalArrows = vanilla.CheckBox("auto", "Fix vertical positioning of diagonal arrows", value=True, callback=self.SavePreferences, sizeStyle='small')
		self.w.verticalPosOfDiagonalArrows.setToolTip("Shifts the diagonal arrows vertically, so their vertical centers match the reference arrow.")
		self.w.addAndUpdateMetricsKeys = vanilla.CheckBox("auto", "Add and update metrics keys", value=True, callback=self.SavePreferences, sizeStyle='small')
		self.w.addAndUpdateMetricsKeys.setToolTip("Adds metrics keys to the arrows that refer to the reference arrows, and updates the metrics.")

		# Run Button:
		self.w.runButton = vanilla.Button("auto", "Fix", callback=self.FixArrowPositioningMain)
		self.w.runButton.setToolTip("Fixes position and metrics of the arrows in the frontmost font.")
		self.w.setDefaultButton(self.w.runButton)

		self.w.status = vanilla.TextBox("auto", "🤖 Ready. 💬 See tooltips for help.", sizeStyle="small")
		self.w.status.getNSTextField().setTextColor_(NSColor.tertiaryLabelColor())
		self.w.status.setToolTip("Shows the progress and the result of the run.")

		# checkboxes stretch vertically by default; with everything hugging,
		# the window ends up exactly as tall as the content
		for view in self.w.getNSWindow().contentView().subviews():
			view.setContentHuggingPriority_forOrientation_(NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationVertical)

		# labels: right-aligned, one shared width
		labelNames = ("referenceForHorizontalArrowsText", "referenceForVerticalArrowsText", "referenceForDiagonalArrowsText", "suffixText")
		widestLabel = "referenceForHorizontalArrowsText"
		for labelName in labelNames:
			nsLabel = getattr(self.w, labelName).getNSTextField()
			nsLabel.setAlignment_(NSTextAlignmentRight)
			nsLabel.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			nsLabel.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)
		widthRules = [
			{"view1": getattr(self.w, labelName), "attribute1": "width", "view2": getattr(self.w, widestLabel), "attribute2": "width"}
			for labelName in labelNames if labelName != widestLabel
		]

		nsStatus = self.w.status.getNSTextField()
		nsStatus.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		nsStatus.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		nsRunButton = self.w.runButton.getNSButton()
		nsRunButton.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
		nsRunButton.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)

		self.w.addAutoPosSizeRules(
			[
				"H:|-inset-[explanation]-inset-|",
				"H:|-inset-[referenceForHorizontalArrowsText]-gap-[referenceForHorizontalArrows]-inset-|",
				"H:|-inset-[referenceForVerticalArrowsText]-gap-[referenceForVerticalArrows]-inset-|",
				"H:|-inset-[referenceForDiagonalArrowsText]-gap-[referenceForDiagonalArrows]-inset-|",
				"H:|-inset-[suffixText]-gap-[suffix]-inset-|",
				"H:|-inset-[verticalPosOfHorizontalArrows]-(>=inset)-|",
				"H:|-inset-[verticalPosOfDiagonalArrows]-(>=inset)-|",
				"H:|-inset-[addAndUpdateMetricsKeys]-(>=inset)-|",
				"H:|-inset-[status]-gap-[runButton(>=70)]-inset-|",
				"V:|-gap-[explanation]-headlineGap-[referenceForHorizontalArrows]-row-[referenceForVerticalArrows]-row-[referenceForDiagonalArrows]-row-[suffix]-headlineGap-[verticalPosOfHorizontalArrows]-checkRow-[verticalPosOfDiagonalArrows]-checkRow-[addAndUpdateMetricsKeys]-inset-[runButton]-inset-|",
				{"view1": self.w.referenceForHorizontalArrowsText, "attribute1": "centerY", "view2": self.w.referenceForHorizontalArrows, "attribute2": "centerY"},
				{"view1": self.w.referenceForVerticalArrowsText, "attribute1": "centerY", "view2": self.w.referenceForVerticalArrows, "attribute2": "centerY"},
				{"view1": self.w.referenceForDiagonalArrowsText, "attribute1": "centerY", "view2": self.w.referenceForDiagonalArrows, "attribute2": "centerY"},
				{"view1": self.w.suffixText, "attribute1": "centerY", "view2": self.w.suffix, "attribute2": "centerY"},
				{"view1": self.w.status, "attribute1": "centerY", "view2": self.w.runButton, "attribute2": "centerY"},
			] + widthRules,
			metrics={"inset": inset, "gap": 8, "row": 6, "headlineGap": 10, "checkRow": 5},
		)

		makeWindowResizable(self.w)  # resizable horizontally only

		# Load Settings:
		self.LoadPreferences()

		# Open window and focus on it:
		self.w.open()
		self.w.makeKey()

	def addSuffixIfAny(self, glyphname, suffix):
		suffix = suffix.strip()
		glyphname = glyphname.strip()
		if suffix:
			# add dot if missing:
			suffix = ".%s" % suffix
			suffix = suffix.replace("..", ".")
			glyphname += suffix
		return glyphname

	def measureBottomOfCenterStroke(self, layer):
		extra = 5
		hCenter = layer.bounds.origin.x + layer.bounds.size.width * 0.5
		startY = layer.bounds.origin.y - extra
		endY = startY + layer.bounds.size.height + 2 * extra
		startPoint = NSPoint(hCenter, startY)
		endPoint = NSPoint(hCenter, endY)
		measures = intersectionsBetweenPoints(layer, startPoint, endPoint)
		print(layer.parent.name, len(measures), [round(p.y) for p in measures])
		if len(measures) == 8:
			return measures[3].y
		else:
			return measures[1].y

	def updateMetricsKeys(self, thisGlyph):
		thisFont = thisGlyph.font
		if thisFont:
			# update all master layers:
			for thisMaster in thisFont.masters:
				thisLayer = thisGlyph.layers[thisMaster.id]
				thisLayer.updateMetrics()
				thisLayer.syncMetrics()

	def FixArrowPositioningMain(self, sender):
		lastItem = "start"
		try:
			# update settings to the latest user input (the suffix field is read below):
			self.SavePreferences()

			# query and update reference and other names:
			hArrowName = self.hArrows[self.pref("referenceForHorizontalArrows")]
			vArrowName = self.vArrows[self.pref("referenceForVerticalArrows")]
			dArrowName = self.dArrows[self.pref("referenceForDiagonalArrows")]

			suffix = self.pref("suffix")
			hArrowName = self.addSuffixIfAny(hArrowName, suffix)
			vArrowName = self.addSuffixIfAny(vArrowName, suffix)
			dArrowName = self.addSuffixIfAny(dArrowName, suffix)

			allHArrowNames = self.hArrows + ("leftRightArrow", )  # add leftRightArrow because it cannot be a reference glyph
			allHorizontalArrowGlyphNames = [self.addSuffixIfAny(name, suffix) for name in allHArrowNames]

			allDiagonalArrowGlyphNames = [self.addSuffixIfAny(name, suffix) for name in self.dArrows]

			# bools for what we should do:
			shouldFixHorizontalArrows = self.prefBool("verticalPosOfHorizontalArrows")
			shouldFixDiagonalArrows = self.prefBool("verticalPosOfDiagonalArrows")
			shouldTakeCareOfMetricsKeys = self.prefBool("addAndUpdateMetricsKeys")

			thisFont = Glyphs.font

			if not Glyphs.font:
				self.setStatus("⚠️ No font open.")
				Message(title="Fix Arrow Positioning Error", message="The script requires that a font is open for editing.", OKButton=None)
			else:
				# clears macro window log:
				Glyphs.clearLog()
				warnAboutLayers = []
				fixedCount = 0
				self.setStatus("🛠️ Processing arrows…")

				# HORIZONTAL ARROWS:
				if shouldFixHorizontalArrows:
					hReferenceGlyph = thisFont.glyphs[hArrowName]
					if not hReferenceGlyph:
						self.setStatus(f"⚠️ No glyph found with name: {hArrowName}.")
						Message(title="Fix Arrow Positioning Error", message=u"No glyph found with name: ‘%s’. Cannot fix horizontal arrows." % hArrowName, OKButton=None)
					else:
						print("\nFIXING VERTICAL POSITIONS OF HORIZONTAL ARROWS:")

						# step through arrow glyphs
						for thisMaster in thisFont.masters:
							lastItem = thisMaster.name
							self.setStatus(f"🔠 {thisMaster.name}")
							referenceHeight = self.measureBottomOfCenterStroke(hReferenceGlyph.layers[thisMaster.id])
							print("\nChecking for master %s..." % thisMaster.name)
							for horizontalArrowName in allHorizontalArrowGlyphNames:
								lastItem = horizontalArrowName
								self.setStatus(f"🔠 {horizontalArrowName} ({thisMaster.name})")
								horizontalArrow = thisFont.glyphs[horizontalArrowName]
								if not horizontalArrow:
									print(u"⚠️ WARNING: no glyph found for '%s'." % horizontalArrowName)
								else:
									# do we need to warn?
									if len(horizontalArrow.layers) > len(thisFont.masters):
										warnAboutLayers.append(horizontalArrowName)

									# measure the layer for the current master:
									horizontalArrowLayer = horizontalArrow.layers[thisMaster.id]
									thisHeight = self.measureBottomOfCenterStroke(horizontalArrowLayer)
									shift = referenceHeight - thisHeight

									# shift if necessary:
									if abs(shift) > 0.6:
										shiftTransformMatrix = transform(shiftY=shift).transformStruct()
										horizontalArrowLayer.applyTransform(shiftTransformMatrix)
										fixedCount += 1
										print(u"⚠️ %s: layer '%s' shifted %i units." % (
											horizontalArrow.name,
											horizontalArrowLayer.name,
											shift,
										))
									else:
										print(u"💚 %s: layer '%s' is already OK." % (
											horizontalArrow.name,
											horizontalArrowLayer.name,
										))

				# DIAGONAL METRICS:
				if shouldFixDiagonalArrows:
					dReferenceGlyph = thisFont.glyphs[dArrowName]
					if not dReferenceGlyph:
						self.setStatus(f"⚠️ No glyph found with name: {dArrowName}.")
						Message(title="Fix Arrow Positioning Error", message=u"No glyph found with name: ‘%s’. Cannot fix diagonal arrows." % dArrowName, OKButton=None)
					else:
						print("\nFIXING VERTICAL POSITIONS OF DIAGONAL ARROWS:")

						# step through arrow glyphs
						for thisMaster in thisFont.masters:
							lastItem = thisMaster.name
							self.setStatus(f"🔠 {thisMaster.name}")
							referenceLayer = dReferenceGlyph.layers[thisMaster.id]
							referenceHeight = referenceLayer.bounds.origin.y + referenceLayer.bounds.size.height * 0.5
							print("\nChecking for master %s..." % thisMaster.name)
							for diagonalArrowName in allDiagonalArrowGlyphNames:
								lastItem = diagonalArrowName
								self.setStatus(f"🔠 {diagonalArrowName} ({thisMaster.name})")
								diagonalArrow = thisFont.glyphs[diagonalArrowName]
								if not diagonalArrow:
									print(u"⚠️ WARNING: no glyph found for '%s'." % diagonalArrowName)
								else:
									# do we need to warn?
									if len(diagonalArrow.layers) > len(thisFont.masters):
										warnAboutLayers.append(diagonalArrowName)

									# measure the layer for the current master:
									diagonalArrowLayer = diagonalArrow.layers[thisMaster.id]
									thisHeight = diagonalArrowLayer.bounds.origin.y + diagonalArrowLayer.bounds.size.height * 0.5
									shift = referenceHeight - thisHeight

									# shift if necessary:
									if abs(shift) > 0.6:
										shiftTransformMatrix = transform(shiftY=shift).transformStruct()
										diagonalArrowLayer.applyTransform(shiftTransformMatrix)
										fixedCount += 1
										print(u"⚠️ %s: layer '%s' shifted %i units." % (
											diagonalArrow.name,
											diagonalArrowLayer.name,
											shift,
										))
									else:
										print(u"💚 %s: layer '%s' is already OK." % (
											diagonalArrow.name,
											diagonalArrowLayer.name,
										))

				# SET METRICS KEYS ...
				if shouldTakeCareOfMetricsKeys:
					print("\nSETTING METRICS:")

					# ... FOR HORIZONTAL ARROWS:
					if not thisFont.glyphs[hArrowName]:
						print(u"❌ Reference glyph not found: %s. Cannot update metrics for horizontal arrows." % hArrowName)
					else:
						for thisName in allHArrowNames:
							if thisName != hArrowName:
								lastItem = thisName
								self.setStatus(f"🔠 {thisName}")
								thisGlyph = thisFont.glyphs[thisName]
								if not thisGlyph:
									print(u"⚠️ Warning: '%s' not found in font." % thisName)
								else:
									if "left" in hArrowName and "left" in thisName.lower():
										thisGlyph.leftMetricsKey = "=%s" % hArrowName
										thisGlyph.rightMetricsKey = "=|%s" % hArrowName
									elif "right" in hArrowName and "right" in thisName.lower():
										thisGlyph.leftMetricsKey = "=|%s" % hArrowName
										thisGlyph.rightMetricsKey = "=%s" % hArrowName
									else:
										thisGlyph.leftMetricsKey = "=|%s" % hArrowName
										thisGlyph.rightMetricsKey = "=|%s" % hArrowName
									self.updateMetricsKeys(thisGlyph)
									fixedCount += 1
									print(u"✅ Metrics updated: %s" % thisName)

					# ... FOR DIAGONAL ARROWS:
					if not thisFont.glyphs[dArrowName]:
						print(u"❌ Reference glyph not found: %s. Cannot update metrics for diagonal arrows." % dArrowName)
					else:
						for thisName in self.dArrows:
							if thisName != dArrowName:
								lastItem = thisName
								self.setStatus(f"🔠 {thisName}")
								thisGlyph = thisFont.glyphs[thisName]
								if not thisGlyph:
									print(u"⚠️ Warning: '%s' not found in font." % thisName)
								else:
									# northEastArrow, southEastArrow, southWestArrow, northWestArrow:
									if ("East" in dArrowName and "West" in thisName) or ("West" in dArrowName and "East" in thisName):
										thisGlyph.leftMetricsKey = "=|%s" % dArrowName
										thisGlyph.rightMetricsKey = "=|%s" % dArrowName
									else:
										thisGlyph.leftMetricsKey = "=%s" % dArrowName
										thisGlyph.rightMetricsKey = "=%s" % dArrowName
									self.updateMetricsKeys(thisGlyph)
									fixedCount += 1
									print(u"✅ Metrics updated: %s" % thisName)

					# ... FOR VERTICAL ARROWS:
					if not thisFont.glyphs[vArrowName]:
						print(u"❌ Reference glyph not found: %s. Cannot update metrics for vertical arrows." % vArrowName)
					else:
						for thisName in self.vArrows:
							if thisName != vArrowName:
								lastItem = thisName
								self.setStatus(f"🔠 {thisName}")
								thisGlyph = thisFont.glyphs[thisName]
								if not thisGlyph:
									print(u"⚠️ Warning: '%s' not found in font." % thisName)
								else:
									thisGlyph.leftMetricsKey = "=%s" % vArrowName
									thisGlyph.rightMetricsKey = "=%s" % vArrowName
									self.updateMetricsKeys(thisGlyph)
									fixedCount += 1
									print(u"✅ Metrics updated: %s" % thisName)

				if fixedCount:
					self.setStatus(f"✅ Fixed {fixedCount} arrow layers and metrics.")
				else:
					self.setStatus("⚠️ Nothing needed fixing.")

				if warnAboutLayers:
					Message(
						title="Warning",
						message="The script only corrected the master layers. Double check for brace or bracket layers. These glyphs have non-master layers: %s" %
						", ".join(warnAboutLayers),
						OKButton=None
					)

			self.SavePreferences()

			Glyphs.showMacroWindow()
			if thisFont.currentTab:  # update the Edit view, which draws the changed content live
				thisFont.currentTab.redraw()
				thisFont.currentTab.reflow()
		except Exception as e:
			self.setStatus(f"❌ Error at {lastItem}. Details in Macro Window.")
			# brings macro window to front and reports error:
			Glyphs.showMacroWindow()
			print("Fix Arrow Positioning Error: %s" % e)
			import traceback
			print(traceback.format_exc())


FixArrowPositioning()
