# MenuTitle: Duplexer
__doc__="""
Duplexes all masters according to one master you pick, so all widths are synced across all masters. Great for preparing your font for the Sync Metrics with First Master parameter.
"""

import vanilla
from mekkablue import mekkaObject, UpdateButton, reportFontName, makeWindowResizable
from GlyphsApp import Glyphs, GSLayer, GSCustomParameter, Message
from AppKit import (
	NSAffineTransform,
	NSColor,
	NSLayoutConstraintOrientationHorizontal,
	NSLayoutConstraintOrientationVertical,
	NSLayoutPriorityDefaultHigh,
	NSLayoutPriorityDefaultLow,
	NSLayoutPriorityRequired,
	NSLayoutPriorityWindowSizeStayPut,
)
from Foundation import NSMidX

def mixedGlyphDatabase(glyphs):
	mixedDict = {}
	for glyph in glyphs:
		if not isMixed(glyph):
			continue
		mixedDict[glyph.name] = {}
		for layer in glyph.layers:
			if not layer.isMasterLayer and not layer.isSpecialLayer:
				continue
			mixedDict[glyph.name][layer.layerId] = [layer.width, layer.LSB]
			for shape in layer.shapes:
				center = NSMidX(shape.bounds)
				mixedDict[glyph.name][layer.layerId].append(center)
	return mixedDict

def fixMixedGlyphs(glyphs, mixedDict):
	for glyph in glyphs:
		if glyph.name in mixedDict.keys():
			fixMixedGlyph(glyph, mixedDict[glyph.name])

def fixMixedGlyph(glyph, layerInfos):
	for layer in glyph.layers:
		if layer.layerId in layerInfos.keys():
			fixMixedLayer(layer, layerInfos[layer.layerId])

def fixMixedLayer(layer, layerInfo):
	originalWidth = layerInfo.pop(0)
	originalLSB = layerInfo.pop(0)
	duplexWidth = layer.width
	duplexShift = (duplexWidth - originalWidth) // 2
	for i, shape in enumerate(layer.shapes):
		currentCenter = NSMidX(shape.bounds)
		originalCenter = layerInfo[i]
		hShift = originalCenter - currentCenter + duplexShift
		if hShift != 0.0:
			hMove = NSAffineTransform.transform()
			hMove.translateXBy_yBy_(hShift, 0)
			shape.applyTransform(hMove.transformStruct())
	if abs(layer.LSB - (originalLSB + duplexShift)) > 1.0:
		print(f"❌ LSB shift: {layer.parent.name} {layer.name}")

def isMixed(glyph):
	for layer in glyph.layers:
		if not layer.isMasterLayer and not layer.isSpecialLayer:
			continue
		if len(layer.components) > 0 and len(layer.paths) > 0:
			return True
	return False

def duplexLayerWidth(layer, referenceLayer):
	change = referenceLayer.width - layer.width
	leftChange = int(change/2)
	layer.LSB += leftChange
	layer.width = referenceLayer.width
	return True

def duplexGlyph(glyph, referenceMasterID, fixMetricsKeys=False):
	referenceLayer = glyph.layers[referenceMasterID]
	if not referenceLayer:
		print(f"❌ no reference layer in {glyph.name}")
		return
	
	if fixMetricsKeys:
		# assign layer-specific metrics key:
		referenceLayer.leftMetricsKey = referenceLayer.leftMetricsKey or glyph.leftMetricsKey
		if referenceLayer.leftMetricsKey:
			referenceLayer.leftMetricsKey.replace("=", "==").replace("===", "==")

		referenceLayer.rightMetricsKey = referenceLayer.rightMetricsKey or glyph.rightMetricsKey
		if referenceLayer.rightMetricsKey:
			referenceLayer.rightMetricsKey.replace("=", "==").replace("===", "==")

		# get rid of all other metrics keys:
		glyph.leftMetricsKey = None
		glyph.rightMetricsKey = None
		for layer in glyph.layers:
			if layer is referenceLayer:
				continue
			layer.leftMetricsKey = None
			layer.rightMetricsKey = None
	
	changed = False
	for layer in glyph.layers:
		if layer is referenceLayer:
			print(f"  ← {layer.name} ({layer.width})")
			continue
		if not layer.isMasterLayer and not layer.isSpecialLayer:
			continue
		if layer.hasAlignedWidth():
			continue
		
		layerChanged = duplexLayerWidth(layer, referenceLayer)
		changed = changed or layerChanged
		print(f"  → width {layer.width} for {layer.name} ")

	return changed

class Duplexer(mekkaObject):
	prefDict = {
		# "prefName": defaultValue,
		"base": 0,
		"allGlyphs": 1,
		"excludeSpecialGlyphs": 1,
		"fixMetricsKeys": 1,
		"addSyncParameter": 0,
	}
	
	def __init__( self ):
		# Window 'self.w':
		windowWidth = 400
		windowHeight = 1  # Auto Layout grows the window to the height the content needs
		self.w = vanilla.FloatingWindow(
			(windowWidth, windowHeight),  # default window size
			"Duplexer",  # window title
			autosaveName=self.domain("mainwindow")  # stores last window position and width
		)

		# UI elements:
		inset = 15
		self.w.descriptionText = vanilla.TextBox("auto", "Sync widths of all masters (‘duplex’)", sizeStyle="small", selectable=True)

		self.w.baseText = vanilla.TextBox("auto", "Based on:", sizeStyle="small", selectable=True)
		self.w.base = vanilla.PopUpButton("auto", [], sizeStyle="small", callback=self.SavePreferences)
		self.w.baseUpdate = UpdateButton("auto", callback=self.updateUI)
		self.w.baseUpdate.setToolTip("Updates the list of masters from the frontmost font.")
		tooltipText = "The master whose widths are copied to all other masters."
		self.w.baseText.setToolTip(tooltipText)
		self.w.base.setToolTip(tooltipText)
		# the label hugs its text, the popup takes the leftover width and truncates long master entries:
		self.w.baseText.getNSTextField().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
		self.w.base.getNSPopUpButton().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		self.w.base.getNSPopUpButton().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)

		self.w.allGlyphs = vanilla.CheckBox("auto", "Apply to ALL glyphs (otherwise selected only)", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.allGlyphs.setToolTip("If enabled, duplexes all glyphs of the font. Otherwise only the selected glyphs.")

		self.w.excludeSpecialGlyphs = vanilla.CheckBox("auto", "Exclude special glyphs (_corner, _smart, etc.)", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.excludeSpecialGlyphs.setToolTip("Skips special glyphs, i.e., those with names that start with an underscore, such as corner and smart component glyphs.")

		self.w.fixMetricsKeys = vanilla.CheckBox("auto", "Keep metrics keys on base master only", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.fixMetricsKeys.setToolTip("Keeps metrics keys on the base master and removes them from the other masters, so the base master drives the widths.")

		self.w.addSyncParameter = vanilla.CheckBox("auto", "Add ‘Link Metrics With Master’ parameter", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.addSyncParameter.setToolTip("Adds the ‘Link Metrics With Master’ parameter to the font, so metrics stay synced with the base master.")

		# Run Button:
		self.w.runButton = vanilla.Button("auto", "Duplex", sizeStyle="regular", callback=self.DuplexerMain)
		self.w.runButton.setToolTip("Syncs the widths of all masters to the base master.")
		self.w.setDefaultButton(self.w.runButton)

		self.w.status = vanilla.TextBox("auto", "🤖 Ready. 💬 See tooltips for help.", sizeStyle="small")
		self.w.status.getNSTextField().setTextColor_(NSColor.tertiaryLabelColor())
		self.w.status.setToolTip("Reports what the script is doing and how it ended.")
		# the status line takes the leftover width, the button stays as wide as its title needs:
		self.w.status.getNSTextField().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		self.w.status.getNSTextField().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		self.w.runButton.getNSButton().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
		self.w.runButton.getNSButton().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)

		# checkboxes stretch vertically by default; with everything hugging, the window
		# ends up exactly as tall as the content
		for view in self.w.getNSWindow().contentView().subviews():
			view.setContentHuggingPriority_forOrientation_(NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationVertical)

		self.w.addAutoPosSizeRules(
			[
				"H:|-inset-[descriptionText]-inset-|",
				"H:|-inset-[baseText]-gap-[base]-gap-[baseUpdate]-inset-|",
				"H:|-inset-[allGlyphs]-(>=inset)-|",
				"H:|-inset-[excludeSpecialGlyphs]-(>=inset)-|",
				"H:|-inset-[fixMetricsKeys]-(>=inset)-|",
				"H:|-inset-[addSyncParameter]-(>=inset)-|",
				"H:|-inset-[status]-gap-[runButton(>=80)]-inset-|",
				"V:|-gap-[descriptionText]-row-[base]-row-[allGlyphs]-checkRow-[excludeSpecialGlyphs]-checkRow-[fixMetricsKeys]-checkRow-[addSyncParameter]-inset-[runButton]-inset-|",
				{"view1": self.w.baseText, "attribute1": "centerY", "view2": self.w.base, "attribute2": "centerY"},
				{"view1": self.w.baseUpdate, "attribute1": "centerY", "view2": self.w.base, "attribute2": "centerY"},
				{"view1": self.w.status, "attribute1": "centerY", "view2": self.w.runButton, "attribute2": "centerY"},
			],
			metrics={"inset": inset, "gap": 8, "row": 6, "checkRow": 5},
		)
		
		# Load Settings:
		if not self.LoadPreferences():
			print("⚠️ ‘Duplexer’ could not load preferences. Will resort to defaults.")
		
		makeWindowResizable(self.w)  # resizable horizontally only

		# Open window and focus on it:
		self.w.open()
		self.w.makeKey()

	def masterList(self, sender=None):
		menu = []
		font = Glyphs.font
		if font:
			for i, master in enumerate(font.masters):
				masterText = f"{i+1}. {font.familyName} ‘{master.name}’ (ID: {master.id})"
				menu.append(masterText)
		return menu

	def updateUI(self, sender=None):
		currentSelection = max(0, self.pref("base"))
		menu = self.masterList()
		if self.w.base.getItems() != menu:
			self.w.base.setItems(menu)
		if currentSelection+1 > len(menu):
			self.w.base.set(0)
		else:
			self.w.base.set(currentSelection)

	def DuplexerMain(self, sender=None):
		glyphName = ""
		try:
			# clear macro window log:
			Glyphs.clearLog()
			
			# update settings to the latest user input:
			if not self.SavePreferences():
				print("⚠️ ‘Duplexer’ could not write preferences.")

			self.setStatus("🛠️ Duplexing…")
			font = Glyphs.font # frontmost font
			if font is None:
				self.setStatus("⚠️ No font open.")
				Message(title="No Font Open", message="The script requires a font. Open a font and run the script again.", OKButton=None)
			else:
				reportName = reportFontName(font)
				print(f"Duplexer Report for {reportName}")

				base = self.pref("base")
				if self.w.base.getItems() != self.masterList():
					self.setStatus("⚠️ Font mismatch. Update the master menu.")
					menu = self.w.base.getItems()
					firstMaster = menu[0] if menu else "no font"
					firstMaster = firstMaster[firstMaster.find(".")+1:firstMaster.find("‘")].strip()
					masterCount = len(menu)
					Message(
						title="Font mismatch",
						message=f"The settings in the script appear to be for a different font ({firstMaster} with {masterCount} masters) than the current frontmost font ({font.familyName} with {len(font.masters)} masters). Press the update button next to the master menu and try again.",
						OKButton=None,
						)
					return

				# determine duplex source master (‘base’):
				baseMaster = font.masters[base]
				masterID = baseMaster.id
				print(f"Ⓜ️ Duplexing based on master ‘{baseMaster.name}’ (ID: {masterID})")

				# determine glyph span:
				allGlyphs = self.pref("allGlyphs")
				if allGlyphs:
					glyphs = font.glyphs
				else:
					glyphs = [l.parent for l in font.selectedLayers if isinstance(l, GSLayer)]

				# Exclude special glyphs:
				excludeSpecialGlyphs = self.pref("excludeSpecialGlyphs")
				if excludeSpecialGlyphs:
					glyphs = [g for g in glyphs if not g.name.startswith("_")]

				# Collect data of mixed glyphs:
				mixedDict = mixedGlyphDatabase(glyphs)

				# Start processing:
				print(f"🔢 Processing {len(glyphs)} glyphs...\n")
				font.disableUpdateInterface()
				try:
					fixMetricsKeys = self.pref("fixMetricsKeys")
					count = 0
					tabText = ""
					for glyph in glyphs:
						glyphName = glyph.name
						self.setStatus(f"🔠 {glyphName}")
						if glyph.name in mixedDict.keys():
							tabText += f"/{glyph.name}"

						print(f"🔡 Duplexing: {glyph.name}")
						success = duplexGlyph(glyph, masterID, fixMetricsKeys=fixMetricsKeys)
						if success:
							count += 1
						else:
							print("  🥴 (no change)")

					# fix positions in mixed glyphs:
					if mixedDict:
						fixMixedGlyphs(glyphs, mixedDict)
					
					# Link Metrics With Master:
					parameterName = "Link Metrics With Master"
					if self.pref("addSyncParameter"):
						for master in font.masters:
							# remove preexisting parameters:
							while master.customParameterForKey_(parameterName):
								master.removeObjectFromCustomParametersForKey_(parameterName)
							
							# do not add to base master:
							if master.id == masterID:
								continue
							
							# add parameter:
							parameter = GSCustomParameter(parameterName, masterID)
							master.customParameters.append(parameter)
						
					# report mixed glyphs:
					currentTabText = ""
					if font.currentTab:
						for l in font.currentTab.layers:
							if isinstance(l, GSLayer):
								currentTabText += f"/{l.parent.name}"

					if tabText and tabText != currentTabText:
						font.newTab(tabText)
				except Exception as e:
					raise e
				finally:
					font.enableUpdateInterface()
					if font.currentTab:  # update the Edit view, which draws the changed content live
						font.currentTab.redraw()
						font.currentTab.reflow()

				print(f"\n✅ Done. Duplexed {count} glyphs.")
				self.setStatus(f"✅ Duplexed {count} glyphs.")

		except Exception as e:
			# brings macro window to front and reports error:
			Glyphs.showMacroWindow()
			print(f"Duplexer Error: {e}")
			import traceback
			print(traceback.format_exc())
			self.setStatus(f"❌ Error at 🔠 {glyphName}" if glyphName else "❌ Error. See Macro Window.")

Duplexer()
