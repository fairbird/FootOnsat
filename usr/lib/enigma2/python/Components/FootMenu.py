# -*- coding: utf-8 -*-
from Components.config import config, configfile
from Components.GUIComponent import GUIComponent
from Components.MultiContent import MultiContentEntryText , MultiContentEntryPixmap, MultiContentEntryPixmapAlphaTest
from enigma import eListboxPythonMultiContent, eListbox, ePixmap, eLabel, eSize, ePoint, gFont, getDesktop
from Tools.LoadPixmap import LoadPixmap
from Tools.Directories import resolveFilename, SCOPE_PLUGINS, fileExists
from skin import parseColor
import math

from sys import version_info
PY3 = version_info[0] == 3
reswidth = getDesktop(0).size().width()

try:
	from enigma import BT_SCALE, BT_ALIGN_CENTER, BT_KEEP_ASPECT_RATIO
except ImportError:
	BT_SCALE = 0
	BT_ALIGN_CENTER = 0
	BT_KEEP_ASPECT_RATIO = 0

# --- Page dots (FootIcons glyphs) offset on WQHD ---
# The three page dots are text glyphs, so the visible dots are not drawn exactly where the label is centred.
# Measured on 2560x1440 screenshots: on OpenATV they are 7.5 px to the right of the centre of the tile grid and
# 4 px above the centre of the skin pill; on DreamOS they are 1.5 px to the right. The offset is applied to the label.
if reswidth == 2560:
	if fileExists("/var/lib/dpkg/status"):
		PAGER_DX, PAGER_DY = -1, 0	# DreamOS
	else:
		PAGER_DX, PAGER_DY = -8, 4	# Open source
else:
	PAGER_DX, PAGER_DY = 0, 0


# --- Safe wrappers for backward compatibility ---
def mcentry_pixmap(pos, size, png, flags=None):
	try:
		if flags is not None:
			return MultiContentEntryPixmap(pos=pos, size=size, png=png, flags=flags)
		else:
			return MultiContentEntryPixmap(pos=pos, size=size, png=png)
	except TypeError:
		return MultiContentEntryPixmap(pos=pos, size=size, png=png)

def mcentry_pixmap_alpha(pos, size, png, flags=None):
	try:
		if flags is not None:
			return MultiContentEntryPixmapAlphaTest(pos=pos, size=size, png=png, flags=flags)
		else:
			return MultiContentEntryPixmapAlphaTest(pos=pos, size=size, png=png)
	except TypeError:
		return MultiContentEntryPixmapAlphaTest(pos=pos, size=size, png=png)


class FlexibleMenu(GUIComponent):

	def __init__(self, list):
		GUIComponent.__init__(self)
		self.l = eListboxPythonMultiContent()
		self.list = list
		self.entries = dict()
		self.onSelectionChanged = []
		self.current = 0
		self.currentPage = 1
		self.total_pages = 1
		self.itemPerPage = 7
		self.columns = self.itemPerPage // 2
		self.margin = 5
		self.boxwidth = 240
		self.boxheight = 250
		self.activeboxwidth = 290
		self.activeboxheight = 295
		self.panelheight = 500
		self.ptr_pagerleft = LoadPixmap(resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/icon/pager_left.png"))
		self.ptr_pagerright = LoadPixmap(resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/icon/pager_right.png"))
		self.itemPixmap = None
		self.selPixmap = None
		self.listWidth = 0
		self.listHeight = 0
		if PY3:
			import html
			self.selectedicon = str(html.unescape("&#xe837;"))
			self.unselectedicon = str(html.unescape("&#xe836;"))
		else:
			import HTMLParser
			h = HTMLParser.HTMLParser()
			self.selectedicon = str(h.unescape("&#xe837;"))
			self.unselectedicon = str(h.unescape("&#xe836;"))

	def applySkin(self, desktop, parent):
		attribs = []
		for (attrib, value) in self.skinAttributes:
			if attrib == "itemPerPage":
				self.itemPerPage = int(value)
				self.columns = int(value) // 2
			elif attrib == "panelheight":
				self.panelheight = int(value)
			elif attrib == "margin":
				self.margin = int(value)
			elif attrib == "boxSize":
				if value.find(',') == -1:
					self.boxwidth = int(value)
					self.boxheight = int(value)
				else:
					self.boxwidth = int(str(value).split(",")[0])
					self.boxheight = int(str(value).split(",")[1])
			elif attrib == "activeSize":
				if value.find(',') == -1:
					self.activeboxwidth = int(value)
					self.activeboxheight = int(value)
				else:
					self.activeboxwidth = int(str(value).split(",")[0])
					self.activeboxheight = int(str(value).split(",")[1])
			elif attrib == "size":
				self.listWidth = int(str(value).split(",")[0])
				self.listHeight = int(str(value).split(",")[1])
				if self.instance:
					self.instance.resize(eSize(self.listWidth, self.listHeight))
			elif attrib == "itemPixmap":
				self.itemPixmap = LoadPixmap(value)
			elif attrib == "selPixmap":
				self.selPixmap = LoadPixmap(value)
			else:
				attribs.append((attrib, value))
		self.default_layout = (
			self.itemPerPage,
			self.columns,
			self.margin,
			self.boxwidth,
			self.boxheight,
			self.activeboxwidth,
			self.activeboxheight
		)
		self.density_index = 1
		self.l.setFont(0, gFont("FootFont", 23))
		self.l.setItemHeight(self.panelheight)
		self.pager_left.resize(eSize(20, 20))
		self.pager_right.resize(eSize(20, 20))
		self.pager_left.setPixmap(self.ptr_pagerleft)
		self.pager_right.setPixmap(self.ptr_pagerright)
		self.pager_left.setScale(2)
		self.pager_right.setScale(2)
		self.pager_left.setAlphatest(2)
		self.pager_right.setAlphatest(2)
		self.pager_left.hide()
		self.pager_right.hide()
		self.pager_center.hide()
		self.pagelabel.setTransparent(1)
		self.pagelabel.setVAlign(eLabel.alignCenter)
		self.pagelabel.setHAlign(eLabel.alignCenter)
		self.pagelabel.setZPosition(100)
		self.pager_center.setBackgroundColor(parseColor("#00272727"))

		if reswidth == 1920:
		      self.pagelabel.setFont(gFont("FootIcons", 18))
		      self.pagelabel.setBackgroundColor(parseColor("#FF272727"))
		      self.pagelabel.move(ePoint(0, self.panelheight - 10))
		      self.pagelabel.resize(eSize(1660, 20))
		elif reswidth == 2560:
		      self.pagelabel.setFont(gFont("FootIcons", 40))
		      self.pagelabel.setBackgroundColor(parseColor("#00000000"))
		      self.pagelabel.move(ePoint((self.listWidth - 1985) // 2 + PAGER_DX, self.panelheight - 75 + PAGER_DY))
		      self.pagelabel.resize(eSize(1985, 46))
		      self.pager_center.resize(eSize(0, 0))
		      self.pager_center.setTransparent(0)
		      self.pager_center.setBackgroundColor(parseColor("#50494f4f"))
		      self.pager_center.setCornerRadius(25, 15)

		self.skinAttributes = attribs
		saved_density = config.plugins.FootOnSat.iconDensity.value
		if saved_density != 1:
			self.total_pages = 2
			self.changeDensity(saved_density - 1)
		else:
			self.buildEntry()
		return GUIComponent.applySkin(self, desktop, parent)

	GUI_WIDGET = eListbox

	def postWidgetCreate(self, instance):
		self.instance = instance
		instance.setContent(self.l)
		instance.setSelectionEnable(0)
		instance.setScrollbarMode(eListbox.showNever)
		self.pager_left = ePixmap(self.instance)
		self.pager_center = eLabel(self.instance)
		self.pager_right = ePixmap(self.instance)
		self.pagelabel = eLabel(self.instance)

	def preWidgetRemove(self, instance):
		instance.setContent(None)
		self.instance = None

	def selectionChanged(self):
		for f in self.onSelectionChanged:
			f()

	def setList(self,list):
		self.list = list
		if self.instance:
			self.setL(True)

	def changeDensity(self, direction):
		if direction > 0 and self.total_pages <= 1:
			return

		if reswidth >= 2560 and direction < 0 and self.itemPerPage == self.default_layout[0]:
			self.density_index = 1
			target = 0
		else:
			target = self.density_index + direction

		target = max(-5, target)
		self.density_index = target
		config.plugins.FootOnSat.iconDensity.value = target
		config.plugins.FootOnSat.iconDensity.save()
		configfile.save()

		if target == 1:
			(
				self.itemPerPage,
				self.columns,
				self.margin,
				self.boxwidth,
				self.boxheight,
				self.activeboxwidth,
				self.activeboxheight
			) = self.default_layout
		else:
			if target < 1:
				if target <= -5:
					columns, rows = 1, 1
				elif target == -4:
					columns, rows = 2, 1
				else:
					columns = max(1, 5 + target)
					rows = 2
				items = columns * rows
				margin, extra = 18, 24
			else:
				base_columns = 10 if reswidth >= 2560 else 8
				columns = base_columns + target - 2
				rows = 3
				items = columns * rows
				margin, extra = 10, 20

			layout_height = self.panelheight - (100 if reswidth >= 2560 else 0)
			max_width = (self.listWidth - (columns - 1) * margin - extra) // columns
			max_height = (layout_height - (rows - 1) * margin - extra) // rows
			box_size = max(1, min(max_width, max_height))

			box_width = max(1, max_width) if columns > 1 and (target < 0 or (reswidth >= 2560 and target == 0)) else box_size

			self.itemPerPage = items
			self.columns = columns
			self.margin = margin
			self.boxwidth = box_width
			self.boxheight = box_size
			self.activeboxwidth = box_width + extra
			self.activeboxheight = box_size + extra

		self.entries.clear()
		self.buildEntry()
		self.selectionChanged()

	def buildEntry(self):
		if len(self.list) > 0:
			width = self.boxwidth + self.margin
			height = self.boxheight + self.margin
			xoffset = ((self.activeboxwidth - self.boxwidth) // 2) if self.activeboxwidth > self.boxwidth else 0
			yoffset = ((self.activeboxheight - self.boxheight) // 2) if self.activeboxheight > self.boxheight else 0
			start_x = 0
			start_y = 0
			rows = int(math.ceil(float(self.itemPerPage) / self.columns))
			grid_width = (self.columns - 1) * width + self.activeboxwidth
			start_x = max(0, (self.listWidth - grid_width) // 2)

			if self.density_index != 1:
				layout_height = self.panelheight - (100 if reswidth >= 2560 else 0)
				grid_height = (rows - 1) * height + self.activeboxheight
				start_y = max(0, (layout_height - grid_height) // 2)

			x = start_x
			y = start_y
			count = 0
			page = 1
			list_dummy = []

			self.total_pages = int(math.ceil(float(len(self.list)) / self.itemPerPage))

			excluded_icons = ["icons_italia2012"] # Add future exclusions here
			is_icon_excluded = config.plugins.FootOnSat.icons.value in excluded_icons
			show_match_today_text = not is_icon_excluded

			for elem in self.list:
				if count > self.itemPerPage - 1:
					count = 0
					page += 1
					x = start_x
					y = start_y
				logo = None
				logoPath = resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/compet/icons/{}.png".format(elem[0]))
				if fileExists(logoPath):
					logo = LoadPixmap(logoPath)
				#text_match = "Match" if (elem[0] == "today" and show_match_today_text) else ""
				#text_today = "Today" if (elem[0] == "today" and show_match_today_text) else ""
				text_match = ""
				text_today = ""
				self.entries.update({
					elem[0]:{
						"active":(
							mcentry_pixmap_alpha(pos=(x, y), size=(self.activeboxwidth,self.activeboxheight), png=self.selPixmap, flags=BT_SCALE),
							mcentry_pixmap_alpha(pos=(x, y), size=(self.activeboxwidth,self.activeboxheight), png=logo, flags=BT_SCALE|BT_ALIGN_CENTER|BT_KEEP_ASPECT_RATIO),
							MultiContentEntryText(pos=(x+70 if reswidth >= 2560 else x+57, y+168), size=(self.activeboxwidth, 34), font=0, text=text_match),
							MultiContentEntryText(pos=(x+220 if reswidth >= 2560 else x+170, y+168), size=(self.activeboxwidth, 34), font=0, text=text_today),
						),
						"u_active":(
							mcentry_pixmap(pos=(x+xoffset, y+yoffset), size=(self.boxwidth,self.boxheight), png=self.itemPixmap, flags=BT_SCALE),
							mcentry_pixmap_alpha(pos=(x+xoffset, y+yoffset), size=(self.boxwidth,self.boxheight), png=logo, flags=BT_SCALE|BT_ALIGN_CENTER|BT_KEEP_ASPECT_RATIO),
							MultiContentEntryText(pos=(x+70 if reswidth >= 2560 else x+60, y+160), size=(self.boxwidth, 34), font=0, text=text_match),
							MultiContentEntryText(pos=(x+220 if reswidth >= 2560 else x+170, y+160), size=(self.boxwidth, 34), font=0, text=text_today),
						),
						"page":page
					}
				})
				x += width
				list_dummy.append(elem[0])
				if len(list_dummy) == self.columns:
					list_dummy[:] = []
					x = start_x
					y += height
				count += 1
			self.setL()

	def setL(self,refresh=False):
		if refresh:
			self.entries.clear()
			if reswidth >= 2560:
				self.setpage()
			self.buildEntry()
			return
		if len(self.entries) > 0 and len(self.list) > 0:
			res = [None]
			if reswidth >= 2560:
				try:
					current = self.entries[self.list[self.current][0]]
				except IndexError:
					self.current -= 1
					current = self.entries[self.list[self.current][0]]
			else:
				if self.current > (len(self.list)-1):
					self.current = (len(self.list)-1)
				current = self.entries[self.list[self.current][0]]
			current_page = current['page']
			for _, value in self.entries.items():
				if current_page == value['page'] and value != current:
					res.append(value['u_active'][0])
					res.append(value['u_active'][1])
					res.append(value['u_active'][2])
					res.append(value['u_active'][3])
			res.append(current['active'][0])
			res.append(current['active'][1])
			res.append(current['active'][2])
			res.append(current['active'][3])
			self.l.setList([res])
			self.setpage()

	def setpage(self):
		if self.total_pages > 1:
			self.pagetext = ""
			if len(self.list) > 0:
				for i in range(1, self.total_pages + 1):
					if self.getCurrentPage() > 0 and i == self.getCurrentPage():
						self.pagetext += " " + self.selectedicon
					else:
						self.pagetext += " " + self.unselectedicon
				self.pagetext += " "
			self.pagelabel.setText(self.pagetext)
			w = int(self.pagelabel.calculateSize().width() / 2)
			if self.total_pages > 1:
				x1 = (self.listWidth // 2) - w + 19
				x2 = (self.listWidth // 2) + (w-16)
				y = self.panelheight - 10
				if reswidth >= 2560:
					pager_width = max(168, x2 - x1 + 56)
					pager_x = (self.listWidth - pager_width) // 2
					pager_y = self.panelheight - 75 + PAGER_DY
					self.pager_center.resize(eSize(pager_width, 46))
					self.pager_center.move(ePoint(pager_x, pager_y))
					self.pager_left.hide()
					self.pager_right.hide()
					self.pager_center.show()
					self.pagelabel.move(ePoint((self.listWidth - 1985) // 2 + PAGER_DX, self.panelheight - 75 + PAGER_DY))
					self.pagelabel.resize(eSize(1985, 46))
					self.pagelabel.setFont(gFont("FootIcons", 40))
					self.pagelabel.setBackgroundColor(parseColor("#00000000"))
					self.pagelabel.show()
				else:
					self.pager_center.resize(eSize(x2 - x1, 20))
					self.pager_center.move(ePoint((self.listWidth // 2) - w + 20, y))
					self.pager_left.move(ePoint((self.listWidth // 2) - w, y))
					self.pager_right.move(ePoint((self.listWidth // 2) + (w - 16), y))
					self.pager_left.show()
					self.pager_right.show()
					self.pager_center.show()
					self.pagelabel.show()
		else:
			self.pager_left.hide()
			self.pager_right.hide()
			self.pager_center.hide()
			self.pagelabel.hide()

	def getCurrentPage(self):
		if len(self.entries) > 0 and len(self.list) >0:
			if reswidth >= 2560:
				try:
					current = self.entries[self.list[self.current][0]]
				except IndexError:
					self.current -= 1
					current = self.entries[self.list[self.current][0]]
			else:
				if self.current > (len(self.list)-1):
					self.current = (len(self.list)-1)
				current = self.entries[self.list[self.current][0]]
			return current['page']
		else:
			return 0

	def left(self):
		self.move(1, 'backwards')
		
	def right(self):
		self.move(1, 'forward')
		
	def up(self):
		self.move(self.columns,'backwards')
		
	def down(self):
		if len(self.list) > 0:
			if self.current+self.columns > (len(self.list) -1) and self.current != (len(self.list) -1):
				self.current = len(self.list)-1
				self.setL()
				self.selectionChanged()
			else:
				self.move(self.columns,'forward')
	
	def move(self, step, direction):
		if len(self.list) > 0:
			if direction == 'backwards':
				self.current -= step
			else:
				self.current += step
			if self.current > (len(self.list)-1):
				self.current = 0
			if self.current < 0:
				self.current = len(self.list)-1
			self.setL()
			self.selectionChanged()

	def getCurrent(self):
		if len(self.list) >0:
			return self.list[self.current]
	
	def getSelectedIndex(self):
		return self.current
	
	def setIndex(self , index):
		self.current = index
		if self.instance:
			self.setL()
