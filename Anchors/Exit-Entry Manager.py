# MenuTitle: Exit-Entry Manager
__doc__ = """
Toolbox for managing exit/entry and #exit/#entry anchors used for cursive attachment.
Insert anchors at sidebearings, at selected nodes, or for positional glyphs;
add or remove the # prefix; swap or delete anchors — all from one place.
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
)
from mekkablue import mekkaObject, makeWindowResizable, newAnchorWithName, scopeChoices, scopeFlags, fontsInScope, glyphsInScope, fontFileName
from Foundation import NSPoint
from GlyphsApp import Glyphs, GSAnchor, GSPath, GSNode, GSOFFCURVE, GSBIDI, GSLTR


class ExitEntryManager(mekkaObject):
	prefDict = {
		"useHashtag": True,
		"assumeBidiLTR": True,
		"overwriteExisting": False,
		"scope": 1,
	}

	def __init__(self):
		windowWidth = 470
		windowHeight = 1  # Auto Layout grows the window to the height the content needs
		self.w = vanilla.FloatingWindow(
			(windowWidth, windowHeight),
			"Exit-Entry Manager",
			autosaveName=self.domain("mainwindow"),  # stores last window position and width
		)

		# UI elements:
		inset = 15

		self.w.insertSideText = vanilla.TextBox("auto", "Insert #exit/#entry at sidebearings:", sizeStyle="small", selectable=True)
		self.w.insertSideButton = vanilla.Button("auto", "Insert", callback=self.insertAtSidebearings, sizeStyle="small")
		self.w.insertNodeText = vanilla.TextBox("auto", "Insert #exit/#entry at outermost selected nodes:", sizeStyle="small", selectable=True)
		self.w.insertNodeButton = vanilla.Button("auto", "Insert", callback=self.insertAtSelectedNodes, sizeStyle="small")
		self.w.insertPositionalText = vanilla.TextBox("auto", "Insert #exit/#entry for positional glyphs:", sizeStyle="small", selectable=True)
		self.w.insertPositionalButton = vanilla.Button("auto", "Insert", callback=self.insertForPositionalGlyphs, sizeStyle="small")
		self.w.addHashText = vanilla.TextBox("auto", "Add # prefix: exit → #exit, entry → #entry:", sizeStyle="small", selectable=True)
		self.w.addHashButton = vanilla.Button("auto", "Add #", callback=self.addHashPrefix, sizeStyle="small")
		self.w.removeHashText = vanilla.TextBox("auto", "Remove # prefix: #exit → exit, #entry → entry:", sizeStyle="small", selectable=True)
		self.w.removeHashButton = vanilla.Button("auto", "Remove #", callback=self.removeHashPrefix, sizeStyle="small")
		self.w.swapText = vanilla.TextBox("auto", "Swap exit ↔ entry anchor positions:", sizeStyle="small", selectable=True)
		self.w.swapButton = vanilla.Button("auto", "Swap", callback=self.swapExitEntry, sizeStyle="small")
		self.w.removeAnchorText = vanilla.TextBox("auto", "Remove all exit/entry anchors (with and without #):", sizeStyle="small", selectable=True)
		self.w.removeAnchorButton = vanilla.Button("auto", "Remove", callback=self.removeAnchors, sizeStyle="small")
		self.w.useHashtag = vanilla.CheckBox("auto", "Use # prefix for insert operations (#exit, #entry)", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.assumeBidiLTR = vanilla.CheckBox("auto", "Assume bidirectional glyphs as LTR", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.overwriteExisting = vanilla.CheckBox("auto", "Overwrite existing exit/entry anchors", value=False, callback=self.SavePreferences, sizeStyle="small")
		tooltipText = "Which glyphs and layers to process: the current master or all masters, special layers included (brace and bracket layers), of the selected glyphs, of all glyphs in the frontmost font, or of all glyphs in all open fonts. 'Insert at outermost selected nodes' needs selected nodes in the frontmost font and works on the selected glyphs only."
		self.w.scopeText = vanilla.TextBox("auto", "Scope", sizeStyle="small", selectable=True)
		self.w.scope = vanilla.PopUpButton("auto", scopeChoices(withMasters=True, warn=(2, 3, 4)), callback=self.SavePreferences, sizeStyle="small")
		self.w.scopeText.setToolTip(tooltipText)
		self.w.scope.setToolTip(tooltipText)
		self.w.status = vanilla.TextBox("auto", "🤖 Ready. 💬 See tooltips for help.", sizeStyle="small")
		self.w.status.getNSTextField().setTextColor_(NSColor.tertiaryLabelColor())
		self.w.status.setToolTip("Shows the progress and the result of the run.")
		self.w.separator1 = vanilla.HorizontalLine("auto")
		self.w.separator2 = vanilla.HorizontalLine("auto")
		self.w.separator3 = vanilla.HorizontalLine("auto")

		self.w.insertSideText.setToolTip("LTR: entry@LSB, exit@RSB; RTL: vice versa. LTR glyphs: entry at x=0 (LSB), exit at x=width (RSB). RTL glyphs: exit at x=0, entry at x=width. Respects '# prefix' and 'Overwrite' checkboxes.")
		self.w.insertSideButton.setToolTip("Insert entry/exit anchors at sidebearings, direction-aware.")
		self.w.insertNodeText.setToolTip("y=0, direction-aware. Uses x of outermost selected nodes to place entry/exit at y=0. LTR: entry left, exit right. RTL: exit left, entry right. Always uses the current selection of the frontmost font; available for the scopes with selected glyphs only.")
		self.w.insertNodeButton.setToolTip("Place entry/exit anchors at x of outermost selected nodes, y=0, direction-aware.")
		self.w.insertPositionalText.setToolTip(".init/.medi/.fina, direction-aware. RTL (.init/.medi): exit at x=0; (.medi/.fina): entry at rightmost oncurve. LTR (.init/.medi): exit at rightmost oncurve; (.medi/.fina): entry at leftmost oncurve. Skips non-positional glyphs.")
		self.w.insertPositionalButton.setToolTip("Insert exit/entry anchors for positional glyphs (.init/.medi/.fina), direction-aware.")
		self.w.addHashText.setToolTip("Renames 'exit' to '#exit' and 'entry' to '#entry' in the glyphs of the scope. The '#' prefix disables automatic curs feature generation by Glyphs.")
		self.w.addHashButton.setToolTip("Add # prefix to all exit/entry anchors (disables curs feature generation).")
		self.w.removeHashText.setToolTip("Renames '#exit' to 'exit' and '#entry' to 'entry' in the glyphs of the scope. This re-enables automatic curs feature generation.")
		self.w.removeHashButton.setToolTip("Remove # prefix from all #exit/#entry anchors (enables curs feature generation).")
		self.w.swapText.setToolTip("Exchanges the x/y positions of exit and entry anchors (both with and without # prefix). Useful when converting between LTR and RTL layouts.")
		self.w.swapButton.setToolTip("Swap positions of exit and entry anchors in the glyphs of the scope.")
		self.w.removeAnchorText.setToolTip("Deletes all exit, entry, #exit, and #entry anchors from the glyphs of the scope, in all processed layers.")
		self.w.removeAnchorButton.setToolTip("Delete all exit/entry anchors (with or without # prefix) from the glyphs of the scope.")
		self.w.useHashtag.setToolTip("When inserting anchors, use '#exit'/'#entry' (checked) or 'exit'/'entry' (unchecked). Applies to all three Insert operations above, and to their labels.")
		self.w.assumeBidiLTR.setToolTip("If checked, bidirectional glyphs (e.g. punctuation) will be treated as left-to-right, i.e., the entry anchor will be added on the left, exit on the right.")
		self.w.overwriteExisting.setToolTip("If checked, existing exit/entry anchors are replaced. If unchecked, existing anchors are kept and only missing ones are added.")

		# checkboxes stretch vertically by default; hug so the window is as tall as its content
		for view in self.w.getNSWindow().contentView().subviews():
			view.setContentHuggingPriority_forOrientation_(NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationVertical)

		# labels hug their text but may shrink their width in a narrow window; buttons keep their width; the Scope popup takes the leftover width
		for rowName in ('insertSide', 'insertNode', 'insertPositional', 'addHash', 'removeHash', 'swap', 'removeAnchor'):
			nsLabel = getattr(self.w, f"{rowName}Text").getNSTextField()
			nsLabel.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
			nsLabel.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)
			nsButton = getattr(self.w, f"{rowName}Button").getNSButton()
			nsButton.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			nsButton.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)
		nsScopeLabel = self.w.scopeText.getNSTextField()
		nsScopeLabel.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
		nsScopeLabel.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)

		nsStatus = self.w.status.getNSTextField()
		nsStatus.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		nsStatus.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)

		buttonNames = ('insertSideButton', 'insertNodeButton', 'insertPositionalButton', 'addHashButton', 'removeHashButton', 'swapButton', 'removeAnchorButton')
		rules = [
			"H:|-inset-[separator1]-inset-|",
			"H:|-inset-[separator2]-inset-|",
			"H:|-inset-[separator3]-inset-|",
			"H:|-inset-[scopeText]-gap-[scope]-inset-|",
			"H:|-inset-[status]-inset-|",
			{"view1": self.w.scopeText, "attribute1": "centerY", "view2": self.w.scope, "attribute2": "centerY"},
		]
		for rowName in ('insertSide', 'insertNode', 'insertPositional', 'addHash', 'removeHash', 'swap', 'removeAnchor'):
			rules.append(f"H:|-inset-[{rowName}Text]-gap-[{rowName}Button(>=90)]-inset-|")
			rules.append({"view1": getattr(self.w, f"{rowName}Text"), "attribute1": "centerY", "view2": getattr(self.w, f"{rowName}Button"), "attribute2": "centerY"})
		rules += [{"view1": getattr(self.w, name), "attribute1": "width", "view2": self.w.insertSideButton, "attribute2": "width"} for name in buttonNames[1:]]
		for checkName in ('useHashtag', 'assumeBidiLTR', 'overwriteExisting'):
			rules.append(f"H:|-inset-[{checkName}]-(>=inset)-|")
		rules += [
			"V:|-gap-[insertSideButton]-row-[insertNodeButton]-row-[insertPositionalButton]-row-[useHashtag]-section-[separator1(1)]-section-"
			"[addHashButton]-row-[removeHashButton]-section-[separator2(1)]-section-"
			"[swapButton]-row-[removeAnchorButton]-section-[separator3(1)]-section-"
			"[assumeBidiLTR]-checkRow-[overwriteExisting]-row-[scope]-inset-[status]-inset-|",
		]
		self.w.addAutoPosSizeRules(rules, metrics={"inset": inset, "gap": 8, "row": 6, "section": 8, "checkRow": 5})

		makeWindowResizable(self.w)  # resizable horizontally only: the Scope popup stretches

		self.LoadPreferences()
		self.w.open()
		self.w.makeKey()

	# ── Helpers ─────────────────────────────────────────────────────────────────

	def anchorName(self, baseName):
		"""Returns anchor name with or without # prefix based on the useHashtag setting."""
		prefix = "#" if self.prefBool("useHashtag") else ""
		return "%s%s" % (prefix, baseName)

	def isGlyphLTR(self, glyph):
		"""Returns True if the glyph runs left to right, i.e. it is an LTR glyph, or a bidirectional one while the assumeBidiLTR setting is on."""
		if glyph.direction == GSLTR:
			return True
		return glyph.direction == GSBIDI and self.prefBool("assumeBidiLTR")

	def scopeSettings(self):
		"""Returns (fonts, allGlyphs, allMasters) for the current scope."""
		allFonts, allGlyphs, allMasters = scopeFlags(self.prefInt("scope"), withMasters=True)
		return fontsInScope(allFonts), allGlyphs, allMasters

	def getLayersFromGlyph(self, glyph, allMasters):
		if allMasters:
			return [layer for layer in glyph.layers if layer.isMasterLayer or layer.isSpecialLayer]
		else:
			currentMasterId = glyph.parent.selectedFontMaster.id
			return [layer for layer in glyph.layers if layer.associatedMasterId == currentMasterId and layer.isMasterLayer]

	def _getPaths(self, layer):
		try:
			return [p for p in layer.shapes if isinstance(p, GSPath)]
		except Exception:
			return layer.paths

	def rightmostOncurve(self, layer):
		"""Returns the rightmost oncurve node in the layer, or None."""
		result = None
		for path in self._getPaths(layer):
			for node in path.nodes:
				if node.type != GSOFFCURVE:
					if result is None or node.x > result.x:
						result = node
		return result

	def leftmostOncurve(self, layer):
		"""Returns the leftmost oncurve node in the layer, or None."""
		result = None
		for path in self._getPaths(layer):
			for node in path.nodes:
				if node.type != GSOFFCURVE:
					if result is None or node.x < result.x:
						result = node
		return result

	def updateUI(self, sender=None):
		# the labels of the Insert rows show the anchor names as they will be inserted:
		prefix = "#" if self.prefBool("useHashtag") else ""
		self.w.insertSideText.set(f"Insert {prefix}exit/{prefix}entry at sidebearings:")
		self.w.insertNodeText.set(f"Insert {prefix}exit/{prefix}entry at outermost selected nodes:")
		self.w.insertPositionalText.set(f"Insert {prefix}exit/{prefix}entry for positional glyphs:")
		# "Insert at selected nodes" only works with an active node selection in the frontmost font, i.e., for the selected glyphs
		self.w.insertNodeButton.enable(self.prefInt("scope") in (0, 1))

	def report(self, msg, prefix="✅"):
		"""Shows the result in the status line and as a notification."""
		self.setStatus(f"{prefix} {msg}")
		Glyphs.showNotification("Exit-Entry Manager", msg)

	def finishFont(self, font):
		"""Re-enables the interface of the font and redraws its Edit view, which draws the changed content live."""
		font.enableUpdateInterface()
		if font.currentTab:
			font.currentTab.redraw()
			font.currentTab.reflow()

	# ── Insert operations ────────────────────────────────────────────────────────

	def insertAtSidebearings(self, sender=None):
		self.setStatus("🛠️ Processing…")
		fonts, allGlyphs, allMasters = self.scopeSettings()
		overwrite = self.prefBool("overwriteExisting")
		exitName = self.anchorName("exit")
		entryName = self.anchorName("entry")
		count = 0
		glyphCount = 0

		for font in fonts:
			print(f"📄 {fontFileName(font)}")
			glyphs = glyphsInScope(font, allGlyphs)
			glyphCount += len(glyphs)
			font.disableUpdateInterface()
			try:
				for glyph in glyphs:
					self.setStatus(f"🔠 {glyph.name}")
					isLTR = self.isGlyphLTR(glyph)
					for layer in self.getLayersFromGlyph(glyph, allMasters):
						xEntry = 0.0 if isLTR else layer.width
						xExit = layer.width if isLTR else 0.0
						for anchorName, x in ((entryName, xEntry), (exitName, xExit)):
							if not layer.anchors[anchorName] or overwrite:
								newAnchor = GSAnchor()
								newAnchor.name = anchorName
								newAnchor.position = NSPoint(x, 0.0)
								layer.anchors.append(newAnchor)
								count += 1
			finally:
				self.finishFont(font)
		if not glyphCount:
			self.report("No glyphs to process.", prefix="⚠️")
			return
		self.report("Inserted %i anchor%s in %i glyph%s." % (count, "" if count == 1 else "s", glyphCount, "" if glyphCount == 1 else "s"))

	def insertAtSelectedNodes(self, sender=None):
		# needs the node selection of the frontmost font, so it works on the selected glyphs only; the scope decides about the layers
		font = Glyphs.font
		if not font:
			self.setStatus("⚠️ No font open.")
			return
		self.setStatus("🛠️ Processing…")
		allMasters = scopeFlags(self.prefInt("scope"), withMasters=True)[2]

		overwrite = self.prefBool("overwriteExisting")
		exitName = self.anchorName("exit")
		entryName = self.anchorName("entry")
		count = 0
		glyphsProcessed = 0

		print(f"📄 {fontFileName(font)}")
		font.disableUpdateInterface()
		try:
			for activeLayer in font.selectedLayers:
				glyph = activeLayer.parent
				if not glyph:
					continue
				self.setStatus(f"🔠 {glyph.name}")

				isLTR = self.isGlyphLTR(glyph)
				selectedNodes = sorted(
					[item for item in activeLayer.selection if isinstance(item, GSNode)],
					key=lambda n: n.x,
				)
				if not selectedNodes:
					continue

				bounds = activeLayer.bounds
				if bounds.size.width == 0:
					continue
				threshold = bounds.origin.x + bounds.size.width / 2

				xEntry = None
				xExit = None
				if isLTR:
					# LTR: entry on the left, exit on the right
					if selectedNodes[0].x <= threshold:
						xEntry = selectedNodes[0].x
					if selectedNodes[-1].x >= threshold:
						xExit = selectedNodes[-1].x
				else:
					# RTL: exit on the left, entry on the right
					if selectedNodes[0].x <= threshold:
						xExit = selectedNodes[0].x
					if selectedNodes[-1].x >= threshold:
						xEntry = selectedNodes[-1].x

				glyphsProcessed += 1
				for layer in self.getLayersFromGlyph(glyph, allMasters):
					if xEntry is not None and (not layer.anchors[entryName] or overwrite):
						layer.anchors.append(newAnchorWithName(entryName, NSPoint(xEntry, 0.0)))
						count += 1
					if xExit is not None and (not layer.anchors[exitName] or overwrite):
						layer.anchors.append(newAnchorWithName(exitName, NSPoint(xExit, 0.0)))
						count += 1
		finally:
			self.finishFont(font)
		if not glyphsProcessed:
			self.report("No selected glyph with selected nodes.", prefix="⚠️")
			return
		self.report("Inserted %i anchor%s in %i glyph%s." % (count, "" if count == 1 else "s", glyphsProcessed, "" if glyphsProcessed == 1 else "s"))

	def insertForPositionalGlyphs(self, sender=None):
		self.setStatus("🛠️ Processing…")
		fonts, allGlyphs, allMasters = self.scopeSettings()
		overwrite = self.prefBool("overwriteExisting")
		exitName = self.anchorName("exit")
		entryName = self.anchorName("entry")
		count = 0
		skipped = 0
		glyphCount = 0

		for font in fonts:
			print(f"📄 {fontFileName(font)}")
			glyphs = glyphsInScope(font, allGlyphs)
			glyphCount += len(glyphs)
			font.disableUpdateInterface()
			try:
				for glyph in glyphs:
					self.setStatus(f"🔠 {glyph.name}")
					glyphName = glyph.name
					isInit = ".init" in glyphName
					isMedi = ".medi" in glyphName
					isFina = ".fina" in glyphName
					if not (isInit or isMedi or isFina):
						skipped += 1
						continue
					isLTR = self.isGlyphLTR(glyph)
					for layer in self.getLayersFromGlyph(glyph, allMasters):
						hasPaths = bool(self._getPaths(layer))
						if not hasPaths:
							continue
						if isLTR:
							# LTR cursive: exit connects to the right, entry connects from the left
							if isInit or isMedi:
								node = self.rightmostOncurve(layer)
								if node and (not layer.anchors[exitName] or overwrite):
									layer.anchors.append(newAnchorWithName(exitName, NSPoint(node.x, node.y)))
									count += 1
							if isMedi or isFina:
								node = self.leftmostOncurve(layer)
								if node and (not layer.anchors[entryName] or overwrite):
									layer.anchors.append(newAnchorWithName(entryName, NSPoint(node.x, node.y)))
									count += 1
						else:
							# RTL cursive (Arabic): exit connects to the left (x=0), entry from the right
							if isInit or isMedi:
								if not layer.anchors[exitName] or overwrite:
									layer.anchors.append(newAnchorWithName(exitName, NSPoint(0.0, 0.0)))
									count += 1
							if isMedi or isFina:
								node = self.rightmostOncurve(layer)
								if node and (not layer.anchors[entryName] or overwrite):
									layer.anchors.append(newAnchorWithName(entryName, NSPoint(node.x, node.y)))
									count += 1
			finally:
				self.finishFont(font)
		if not glyphCount:
			self.report("No glyphs to process.", prefix="⚠️")
			return
		msg = "Inserted %i anchor%s." % (count, "" if count == 1 else "s")
		if skipped:
			msg += " Skipped %i non-positional glyph%s." % (skipped, "" if skipped == 1 else "s")
		self.report(msg)

	# ── Prefix operations ────────────────────────────────────────────────────────

	def addHashPrefix(self, sender=None):
		self.setStatus("🛠️ Processing…")
		fonts, allGlyphs, allMasters = self.scopeSettings()
		count = 0
		glyphCount = 0
		for font in fonts:
			print(f"📄 {fontFileName(font)}")
			glyphs = glyphsInScope(font, allGlyphs)
			glyphCount += len(glyphs)
			font.disableUpdateInterface()
			try:
				for glyph in glyphs:
					self.setStatus(f"🔠 {glyph.name}")
					for layer in self.getLayersFromGlyph(glyph, allMasters):
						for anchor in layer.anchors:
							if anchor.name in ("exit", "entry"):
								anchor.name = "#" + anchor.name
								count += 1
			finally:
				self.finishFont(font)
		if not glyphCount:
			self.report("No glyphs to process.", prefix="⚠️")
			return
		self.report("Added # prefix to %i anchor%s." % (count, "" if count == 1 else "s"))

	def removeHashPrefix(self, sender=None):
		self.setStatus("🛠️ Processing…")
		fonts, allGlyphs, allMasters = self.scopeSettings()
		count = 0
		glyphCount = 0
		for font in fonts:
			print(f"📄 {fontFileName(font)}")
			glyphs = glyphsInScope(font, allGlyphs)
			glyphCount += len(glyphs)
			font.disableUpdateInterface()
			try:
				for glyph in glyphs:
					self.setStatus(f"🔠 {glyph.name}")
					for layer in self.getLayersFromGlyph(glyph, allMasters):
						for anchor in layer.anchors:
							if anchor.name in ("#exit", "#entry"):
								anchor.name = anchor.name[1:]
								count += 1
			finally:
				self.finishFont(font)
		if not glyphCount:
			self.report("No glyphs to process.", prefix="⚠️")
			return
		self.report("Removed # prefix from %i anchor%s." % (count, "" if count == 1 else "s"))

	# ── Utility operations ───────────────────────────────────────────────────────

	def swapExitEntry(self, sender=None):
		self.setStatus("🛠️ Processing…")
		fonts, allGlyphs, allMasters = self.scopeSettings()
		count = 0
		glyphCount = 0
		for font in fonts:
			print(f"📄 {fontFileName(font)}")
			glyphs = glyphsInScope(font, allGlyphs)
			glyphCount += len(glyphs)
			font.disableUpdateInterface()
			try:
				for glyph in glyphs:
					self.setStatus(f"🔠 {glyph.name}")
					for layer in self.getLayersFromGlyph(glyph, allMasters):
						for prefix in ("", "#"):
							exitAnchor = layer.anchors["%sexit" % prefix]
							entryAnchor = layer.anchors["%sentry" % prefix]
							if exitAnchor and entryAnchor:
								exitPos = NSPoint(exitAnchor.position.x, exitAnchor.position.y)
								exitAnchor.position = NSPoint(entryAnchor.position.x, entryAnchor.position.y)
								entryAnchor.position = exitPos
								count += 2
							elif exitAnchor and not entryAnchor:
								exitAnchor.name = "%sentry" % prefix
								count += 1
							elif entryAnchor and not exitAnchor:
								entryAnchor.name = "%sexit" % prefix
								count += 1
			finally:
				self.finishFont(font)
		if not glyphCount:
			self.report("No glyphs to process.", prefix="⚠️")
			return
		self.report("Swapped/renamed %i anchor%s." % (count, "" if count == 1 else "s"))

	def removeAnchors(self, sender=None):
		self.setStatus("🛠️ Processing…")
		fonts, allGlyphs, allMasters = self.scopeSettings()
		targetNames = {"exit", "entry", "#exit", "#entry"}
		count = 0
		glyphCount = 0
		for font in fonts:
			print(f"📄 {fontFileName(font)}")
			glyphs = glyphsInScope(font, allGlyphs)
			glyphCount += len(glyphs)
			font.disableUpdateInterface()
			try:
				for glyph in glyphs:
					self.setStatus(f"🔠 {glyph.name}")
					for layer in self.getLayersFromGlyph(glyph, allMasters):
						toRemove = [a for a in layer.anchors if a.name in targetNames]
						for anchor in toRemove:
							layer.anchors.remove(anchor)
							count += 1
			finally:
				self.finishFont(font)
		if not glyphCount:
			self.report("No glyphs to process.", prefix="⚠️")
			return
		self.report("Removed %i anchor%s." % (count, "" if count == 1 else "s"))


ExitEntryManager()
