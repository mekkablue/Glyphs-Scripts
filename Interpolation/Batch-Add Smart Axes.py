# MenuTitle: Batch-Add Smart Axes
__doc__ = """
Will add smart axes and additional smart layers to selected glyphs.
"""

from copy import copy

import vanilla
from mekkablue import mekkaObject, getLegibleFont, reportFontName, makeWindowResizable
from GlyphsApp import Glyphs, Message, GSSmartComponentAxis
from AppKit import NSColor, NSLayoutConstraintOrientationVertical, NSLayoutPriorityDefaultLow, NSLayoutPriorityWindowSizeStayPut

defaultRecipe = """
Height: Low: 0
Width: Narrow: 0
# comments are ignored
""".strip()


class BatchAddSmartAxes(mekkaObject):
	prefDict = {
		# "prefName": defaultValue,
		"recipe": defaultRecipe,
	}

	def __init__(self):
		# Window 'self.w':
		windowWidth = 370
		windowHeight = 260
		# the window stays resizable, so the user can enlarge the recipe editor:
		self.w = vanilla.FloatingWindow(
			(windowWidth, windowHeight),  # default window size
			"Batch-Add Smart Axes",  # window title
			autosaveName=self.domain("mainwindow")  # stores last window position and size
		)

		# UI elements:
		inset = 15
		self.w.descriptionText = vanilla.TextBox("auto", "Per line: axisName:smartLayerName:smartLayerMinMax (0/1)", sizeStyle="small", selectable=True)

		self.w.recipe = vanilla.TextEditor("auto", text=defaultRecipe, callback=self.SavePreferences, checksSpelling=False)
		self.w.recipe.getNSScrollView().setHasVerticalScroller_(1)
		self.w.recipe.getNSScrollView().setHasHorizontalScroller_(1)
		self.w.recipe.getNSScrollView().setRulersVisible_(0)
		self.w.recipe.setToolTip("Syntax:\n<NAME FOR PROPERTY>: <NAME PARTICLE FOR NEW LAYER>: <0=NEW LAYER IS MIN, 1=NEW LAYER IS MAX>\n\nE.g.: Height:High:1, Height:Low:0, Width:Narrow:0, Width:Wide:1, Bend:Straight:0, Bend:Curvy:1")

		legibleFont = getLegibleFont()

		textView = self.w.recipe.getNSTextView()
		textView.setFont_(legibleFont)
		textView.setHorizontallyResizable_(1)
		textView.setVerticallyResizable_(1)
		textView.setAutomaticDataDetectionEnabled_(1)
		textView.setAutomaticLinkDetectionEnabled_(1)
		textView.setDisplaysLinkToolTips_(1)
		textView.setUsesFindBar_(1)
		textSize = textView.minSize()
		textSize.width = 500
		textView.setMinSize_(textSize)

		# Run Button:
		self.w.resetButton = vanilla.Button("auto", "Reset", callback=self.reset)
		self.w.resetButton.setToolTip("Resets the recipe to the default example.")
		self.w.runButton = vanilla.Button("auto", "Smartify", callback=self.BatchAddSmartAxesMain)
		self.w.runButton.setToolTip("Adds the smart axes and smart layers from the recipe to the selected glyphs.")
		self.w.setDefaultButton(self.w.runButton)

		self.w.status = vanilla.TextBox("auto", "🤖 Ready. 💬 See tooltips for help.", sizeStyle="small")
		self.w.status.getNSTextField().setTextColor_(NSColor.tertiaryLabelColor())
		self.w.status.setToolTip("Shows the progress and the result of the run.")

		# everything but the recipe editor hugs vertically, so the editor takes all the leftover height:
		for view in self.w.getNSWindow().contentView().subviews():
			view.setContentHuggingPriority_forOrientation_(NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationVertical)
		self.w.recipe.getNSScrollView().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationVertical)

		self.w.addAutoPosSizeRules(
			[
				"H:|-inset-[descriptionText]-inset-|",
				"H:|-1-[recipe]-1-|",
				"H:|-inset-[resetButton(>=70)]-(>=gap)-[runButton(>=100)]-inset-|",
				"H:|-inset-[status]-inset-|",
				"V:|-inset-[descriptionText]-gap-[recipe(>=120)]-inset-[status]-gap-[runButton]-inset-|",
				"V:[resetButton]-inset-|",
			],
			metrics={"inset": inset, "gap": 8},
		)

		makeWindowResizable(self.w, vertical=True)  # resizable, limits in content sizes

		# Load Settings:
		self.LoadPreferences()

		# Open window and focus on it:
		self.w.open()
		self.w.makeKey()

	def reset(self, sender=None):
		self.w.recipe.set(defaultRecipe)
		self.SavePreferences()

	def BatchAddSmartAxesMain(self, sender=None):
		glyphNameForStatus = "start"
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
				selectedLayers = thisFont.selectedLayers
				self.setStatus(f"🛠️ Processing {len(selectedLayers)} glyphs …")
				report = reportFontName(thisFont)
				print(f"Batch-Add Smart Axes Report for {report}:")
				print()

				# EXAMPLES:
				"""
				Height: Low: 0
				Height: High: 1
				Width: Narrow: 0
				Width: Wide: 1
				Bend: Straight: 0
				Bend: Curvy: 1
				"""

				# prepare axis input:
				recipe = self.pref("recipe")
				# only the part before a comment counts:
				axisInput = [line.split("#")[0].replace(" ", "").strip() for line in recipe.strip().splitlines() if line.split("#")[0].count(":") == 2]

				print("Parsed input:")
				print("\n".join(axisInput))
				print()

				for selectedLayer in selectedLayers:
					thisGlyph = selectedLayer.parent
					glyphNameForStatus = thisGlyph.name
					self.setStatus(f"🔠 {thisGlyph.name}")
					print(f"🔡 {thisGlyph.name}...")
					existingAxes = []
					if thisGlyph.smartComponentAxes:
						existingAxes = [a.name for a in thisGlyph.smartComponentAxes]

					# add missing smart axes:
					for axisInfo in axisInput:
						axisName, layerName, isMax = axisInfo.split(":")
						if axisName not in existingAxes:
							print(f"   Adding axis {axisName}...")
							axis = GSSmartComponentAxis()
							axis.name = axisName
							axis.topValue = 100
							axis.bottomValue = 0
							thisGlyph.smartComponentAxes.append(axis)
						else:
							print(f"   Axis already exists: {axisName}")

					# set up master layers:
					for master in thisFont.masters:
						mID = master.id
						masterLayer = thisGlyph.layers[mID]
						print(f"   Setting up master layer {masterLayer.name}...")
						for axisInfo in axisInput:
							axisName, layerName, isMax = axisInfo.split(":")
							isMax = int(isMax)
							axis = thisGlyph.smartComponentAxes[axisName]
							masterLayer.smartComponentPoleMapping[axis.id] = 2 if isMax == 0 else 1

					# add and set up smart layers
					for axisInfo in axisInput:
						axisName, layerName, isMax = axisInfo.split(":")
						isMax = int(isMax)
						axis = thisGlyph.smartComponentAxes[axisName]
						for master in thisFont.masters:
							mID = master.id
							masterLayer = thisGlyph.layers[mID]
							smartLayer = copy(masterLayer)
							smartLayer.name = f"{masterLayer.name} {layerName}"
							smartLayer.smartComponentPoleMapping[axis.id] = 1 if isMax == 0 else 2
							smartLayerExistsAlready = False
							for anyLayer in [layer for layer in thisGlyph.layers if layer.associatedMasterId == mID and not layer.isMasterLayer]:
								if anyLayer.smartComponentPoleMapping == smartLayer.smartComponentPoleMapping:
									smartLayerExistsAlready = True
									print(f"   {smartLayer.name} exists already: {anyLayer.name}")
								else:
									# overwrite setting of other layers:
									try:
										anyLayer.smartComponentPoleMapping[axis.id]  # will throw an error if missing
									except:
										print(f"   Resetting {smartLayer.name}...")
										anyLayer.smartComponentPoleMapping[axis.id] = 2 if isMax == 0 else 1
							if not smartLayerExistsAlready:
								print(f"   Adding layer {smartLayer.name}...")
								smartLayer.associatedMasterId = mID
								thisGlyph.layers.append(smartLayer)

				if selectedLayers:
					self.setStatus(f"✅ Processed {len(selectedLayers)} glyphs.")
				else:
					self.setStatus("⚠️ No glyphs selected.")

			print("\nDone.")
			if thisFont.currentTab:  # update the Edit view, which draws the changed content live
				thisFont.currentTab.redraw()
				thisFont.currentTab.reflow()

		except Exception as e:
			# brings macro window to front and reports error:
			Glyphs.showMacroWindow()
			self.setStatus(f"❌ Error at {glyphNameForStatus}. Details in Macro Window.")
			print(f"Batch-Add Smart Axes Error: {e}")
			import traceback
			print(traceback.format_exc())


BatchAddSmartAxes()
