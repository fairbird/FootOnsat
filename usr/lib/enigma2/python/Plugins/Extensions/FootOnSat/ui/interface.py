# -*- coding: utf-8 -*-
import os
import re
import io
import gc
import sys
import math
import codecs
import random
import time
import shutil
import difflib
import requests
import subprocess
import signal
from time import strftime
from sqlite3 import connect
from bs4 import BeautifulSoup
from unicodedata import normalize
from difflib import SequenceMatcher
from datetime import date, datetime, timedelta
from os.path import join, exists
from enigma import eSize, eTimer, gRGB, loadPNG, gPixmapPtr, RT_WRAP, ePoint, gFont, \
			RT_HALIGN_CENTER, RT_HALIGN_LEFT, RT_VALIGN_CENTER, eActionMap, \
			eListboxPythonMultiContent, eConsoleAppContainer, eServiceCenter, eServiceReference
from Components.MultiContent import MultiContentEntryText, MultiContentEntryPixmap, MultiContentEntryPixmapAlphaBlend
from Components.MenuList import MenuList
from Components.Label import Label
from Components.Button import Button
from Components.Pixmap import Pixmap
from Components.ActionMap import ActionMap
from Components.NimManager import nimmanager
from Components.config import config
from Components.PluginComponent import plugins
from Components.Sources.StaticText import StaticText
from Screens.Screen import Screen
from Screens.InfoBar import InfoBar, MoviePlayer
from Screens.ChoiceBox import ChoiceBox
from Screens.MessageBox import MessageBox
from Screens.ChannelSelection import ChannelSelection
from Screens.VirtualKeyBoard import VirtualKeyBoard
from Plugins.Plugin import PluginDescriptor
from Tools.Directories import resolveFilename, SCOPE_PLUGINS, fileExists
from Tools.LoadPixmap import LoadPixmap
from twisted.internet import defer, reactor
from twisted.internet.defer import Deferred
from twisted.python.failure import Failure
from twisted.internet.ssl import ClientContextFactory
from twisted.internet.threads import deferToThread
from twisted.internet._sslverify import ClientTLSOptions
from twisted.internet.threads import blockingCallFromThread
from twisted.web.client import getPage, downloadPage
from .fetch_sources import WebClientContextFactory, TLSAdapter, get_live_fetcher
from .YouTubeVideoUrl import YouTubeVideoUrl
from .compat import *
from .setup import *
from .fetch_details import *
from .notify_debug import start_match_log, write_match_log

try:
	import urllib3
	urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
except Exception:
	pass

try:
	from skin import parseColor
except ImportError:
	parseColor = False

try:
	import ujson as json
except ImportError:
	import json

### images path
OPENBH="/usr/lib/enigma2/python/Screens/BpBlue.py"
OPENBH2="/usr/lib/enigma2/python/Screens/BpBlue.pyc"
OPENVIX="/usr/lib/enigma2/python/Plugins/SystemPlugins/ViX"

PLUGINPATH="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat"

# Check for PIL availability first, and import if found
try:
	from PIL import Image
	PIL_AVAILABLE = True
except ImportError:
	PIL_AVAILABLE = False
	# Log a warning if PIL is not available, as conversion will fail
	if debug_Standings: logdata("Logos", "WARNING: PIL/Pillow library not found. Non-PNG logo conversion will fail.")

try:
	from enigma import BT_SCALE, RT_VALIGN_CENTER, RT_HALIGN_LEFT
except ImportError:
	BT_SCALE = 0
	RT_VALIGN_CENTER = 0
	RT_HALIGN_LEFT = 0

try:
	from enigma import RT_HALIGN_RIGHT
except ImportError:
	RT_HALIGN_RIGHT = 2

if isUHD():
        from Plugins.Extensions.FootOnSat.assets.skin.skinUHD import *
else:
        from Plugins.Extensions.FootOnSat.assets.skin.skinFHD import *

# Use thess url to download missing log of team (Extra code)
log_urls = {
	# Champions league
	"championsleague": "https://www.worldfootball.net/competition/champions-league/",
	# Europa league
	"europaleague": "https://www.worldfootball.net/competition/europa-league/",
	# Conference league
	"ConferenceLeague": "https://www.worldfootball.net/competition/conference-league/",
	# England league
	"premierleague": "https://www.worldfootball.net/competition/eng-premier-league/",
	# champion ship league
	"championship": "https://www.worldfootball.net/competition/eng-championship/",
	# Italy league
	"seriea": "https://www.worldfootball.net/competition/ita-serie-a/",
	# France league
	"ligue1": "https://www.worldfootball.net/competition/fra-ligue-1/",
	# Spain league 1 + 2
	"laliga": "https://www.worldfootball.net/competition/esp-primera-division/",
	"laliga2": "https://www.worldfootball.net/competition/esp-segunda-division/",
	# Germany league 1 + 2
	"bundesliga": "https://www.worldfootball.net/competition/bundesliga/",
	"bundesliga2": "https://www.worldfootball.net/competition/co3/germany-2-bundesliga/",
	# Portugal league
	"liganos": "https://www.worldfootball.net/competition/por-primeira-liga/",
	# Belgium league
	"belgianpro": "https://www.worldfootball.net/competition/bel-pro-league/",
	# Turkey league
	"superLig": "https://www.worldfootball.net/competition/tur-sueperlig/",
	# Netherlands league
	"eredivisie": "https://www.worldfootball.net/competition/ned-eredivisie/",
	# Saudi Arabia league
	"saudiarabia": "https://www.worldfootball.net/competition/ksa-saudi-pro-league/",
	# Asia Champions league Elite
	"afcchampions": "https://www.worldfootball.net/competition/afc-champions-league-elite/",
	# Asia Champions league two
	"afcchampionstwo": "https://www.worldfootball.net/competition/afc-champions-league-two/",
	# World Cup
	"worldcup": "https://www.worldfootball.net/competition/co139/fifa-world-cup/",
}

SPORTS = {
	"basketball", "euroleague", "nba", "hockey", "nfl"
}
FOOTBALL = {
	"championsleague", "europaleague", "ConferenceLeague", "premierleague",
	"laliga", "laliga2", "championship", "seriea", "ligue1", "eredivisie", "saudiarabia",
	"bundesliga", "bundesliga2", "belgianpro", "superLig", "liganos", "afcchampions", "afcchampionstwo", "worldcup"
}

def getSTBModel():
	if exists("/proc/stb/info/model"):
		with open("/proc/stb/info/model", "r") as f:
			return f.read().strip().lower()
	return ""


def fitFlagSize(path, box_w, box_h):
	# Size of the flag image scaled to fit inside box_w x box_h keeping its aspect ratio.
	# Falls back to the box itself if the image size cannot be read.
	try:
		size = loadPNG(path).size()
		w, h = size.width(), size.height()
		if w > 0 and h > 0:
			scale = min(float(box_w) / w, float(box_h) / h)
			return max(1, int(round(w * scale))), max(1, int(round(h * scale)))
	except Exception:
		pass
	return box_w, box_h


def cleanMatchName(match):
	# Team names coming from the league pages can carry leading/trailing (non-breaking) spaces,
	# which makes a centred text look shifted. Used only for the WQHD league lists.
	try:
		if PY3:
			return " ".join(match.replace(u"\xa0", " ").split())
		return " ".join(match.replace("\xc2\xa0", " ").split())
	except Exception:
		return str(match)



# Place this function at the top level of your script (outside the StandingsScreen class)
def sanitize_team_name(team):
	"""Replaces problematic characters (non-ASCII, spaces, etc.) for use in permanent filenames."""
	# 1. Standard Replacements (spaces, slashes, quotes)
	name = team.replace(" ", "_").replace("/", "_").replace("'", "")
	
	# 2. Universal Character Replacements for ASCII safety
	name = name.replace("ü", "ue").replace("ä", "ae").replace("ö", "oe").replace("ß", "ss") 
	name = name.replace("å", "aa").replace("æ", "ae").replace("ø", "oe") 
	name = name.replace("ç", "c").replace("ş", "s").replace("ğ", "g") 
	name = name.replace("á", "a").replace("é", "e").replace("í", "i").replace("ó", "o").replace("ú", "u") 
	return name


def _var_decision_title(incident):
	decision = str(
		incident.get('var_decision') or
		incident.get('incidentClass') or ''
	)
	confirmed = incident.get(
		'var_confirmed',
		incident.get('confirmed')
	)

	var_reason = incident.get('var_reason', '')

	if decision in ('goalAwarded', 'goalNotAwarded'):
		awarded = decision == 'goalAwarded'

		if confirmed is False:
			awarded = not awarded

		return title397 if awarded else title328

	elif decision in ('penaltyAwarded', 'penaltyNotAwarded'):
		awarded = decision == 'penaltyAwarded'

		if confirmed is False:
			awarded = not awarded

		return title400 if awarded else title401

	elif decision == 'cardUpgrade':
		return title409 if confirmed is False else title402

	elif decision == 'cardDowngrade':
		return title410 if confirmed is False else title403

	elif decision == 'redCardGiven':
		return title408 if confirmed is False else title404

	elif decision == 'mistakenIdentity':
		return title405

	elif decision == 'review':
		return title407 if confirmed is False else title406

	elif decision == 'goalDisallowed':
		return str(var_reason or title328)

	if var_reason:
		return str(var_reason)

	return title399


class ArchiveDaysMenu(Screen):
	def __init__(self, session, list_data, parent_screen, callback):
		Screen.__init__(self, session)
		self.parent_screen = parent_screen
		self.callback = callback
		self.list_data = list_data

		self.native_action_map = eActionMap.getInstance()
		self.native_keys_supported = hasattr(self.native_action_map, "unbindNativeKey") and hasattr(self.native_action_map, "bindKey")

		if self.native_keys_supported:
			for key in (0, 1, 4, 5):
				self.native_action_map.unbindNativeKey("ListboxActions", key)

		if isUHD():
			if DreamOS():
				self.skin = """
				<screen name="ArchiveDaysMenu" position="296,794" size="453,356" backgroundColor="#4a4b4c" flags="wfNoBorder" zPosition="1000" title="">
					<widget name="archive_list" position="3,3" size="447,350" foregroundColor="#00ffffff" foregroundColorSelected="#00ffff00" backgroundColor="#00262626" backgroundColorSelected="#00000033" scrollbarMode="showNever" enableWrapAround="0" transparent="0" />
				</screen>"""
			else:
				self.skin = """
				<screen name="ArchiveDaysMenu" position="296,794" size="453,356" backgroundColor="#4a4b4c" flags="wfNoBorder" zPosition="1000" title="">
					<widget name="archive_list" position="3,3" size="447,350" font="FootFont;36" itemHeight="70" foregroundColor="#00ffffff" foregroundColorSelected="#00ffff00" backgroundColor="#00262626" backgroundColorSelected="#00000033" scrollbarMode="showNever" enableWrapAround="0" transparent="0" />
				</screen>"""
			item_height = 70
		else:
			if DreamOS():
				self.skin = """
				<screen name="ArchiveDaysMenu" position="108,640" size="385,230" backgroundColor="#16000000" flags="wfNoBorder" zPosition="1000" title="">
					<widget name="archive_list" position="5,5" size="375,220" foregroundColor="#00ffffff" foregroundColorSelected="#00ffffff" backgroundColor="#16000000" backgroundColorSelected="#00666666" scrollbarMode="showNever" enableWrapAround="0" transparent="0" />
				</screen>"""
			else:
				self.skin = """
				<screen name="ArchiveDaysMenu" position="108,640" size="385,230" backgroundColor="#16000000" flags="wfNoBorder" zPosition="1000" title="">
					<widget name="archive_list" position="5,5" size="375,220" font="Regular;28" itemHeight="44" foregroundColor="#00ffffff" foregroundColorSelected="#00ffffff" backgroundColor="#16000000" backgroundColorSelected="#00666666" scrollbarMode="showNever" enableWrapAround="0" transparent="0" />
				</screen>"""
			item_height = 44

		display_list = [item[0] for item in list_data]
		if isUHD():
			# WQHD: plugin font and palette (same as the settings menu), fixed left margin, vertically centered text
			self["archive_list"] = MenuList([], enableWrapAround=True, content=eListboxPythonMultiContent)
			self["archive_list"].l.setItemHeight(item_height)
			self["archive_list"].l.setFont(0, gFont('FootFont', 36))
			archive_rows = []
			for txt in display_list:
				archive_rows.append([MultiContentEntryText(),
					MultiContentEntryText(pos=(20, 0), size=(393, item_height), font=0, flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER, text=txt)])
			self["archive_list"].setList(archive_rows)
		else:
			self["archive_list"] = MenuList(display_list, enableWrapAround=True)
			self["archive_list"].l.setItemHeight(item_height)

		self["actions"] = ActionMap(["DirectionActions", "FootOnsatActions", "ColorActions", "OkCancelActions"], {
			"up": self.listUp,
			"down": self.listDown,
			"ok": self.okClicked,
			"cancel": self.cancelClicked
		}, 10 if self.native_keys_supported else -2)
		#logdata("ArchiveDebug", "ACTIONMAP: prio=%s enabled=%s active=%s" % (str(getattr(self["actions"], "prio", None)), str(getattr(self["actions"], "enabled", None)), str(getattr(self["actions"], "execActive", None))))

	def listUp(self):
		before = self["archive_list"].getSelectedIndex()
		#logdata("ArchiveDebug", "ARCHIVE UP: before=%s" % str(before))
		self["archive_list"].up()
		#logdata("ArchiveDebug", "ARCHIVE UP: after=%s" % str(self["archive_list"].getSelectedIndex()))

	def listDown(self):
		before = self["archive_list"].getSelectedIndex()
		#logdata("ArchiveDebug", "ARCHIVE DOWN: before=%s" % str(before))
		self["archive_list"].down()
		#logdata("ArchiveDebug", "ARCHIVE DOWN: after=%s" % str(self["archive_list"].getSelectedIndex()))

	def finishMenu(self, result=None):
		parent_screen = self.parent_screen
		callback = self.callback
		native_action_map = self.native_action_map
		native_keys_supported = self.native_keys_supported
		session = self.session
		#logdata("ArchiveDebug", "CLOSE START: result=%s" % str(result))
		self.execEnd()
		session.deleteDialog(self)

		if native_keys_supported:
			native_action_map.bindKey("keymap.xml", "generic", 103, 5, "ListboxActions", "moveUp")
			native_action_map.bindKey("keymap.xml", "generic", 108, 5, "ListboxActions", "moveDown")
			native_action_map.bindKey("keymap.xml", "generic", 105, 5, "ListboxActions", "pageUp")
			native_action_map.bindKey("keymap.xml", "generic", 106, 5, "ListboxActions", "pageDown")

		parent_screen["setupActions"].setEnabled(True)
		parent_screen.execBegin()

		if callback:
			callback(result)

	def okClicked(self):
		#logdata("ArchiveDebug", "OK PRESSED: index=%s" % str(self["archive_list"].getSelectedIndex()))
		idx = self["archive_list"].getSelectedIndex()
		if idx >= 0 and idx < len(self.list_data):
			self.finishMenu(self.list_data[idx][1])

	def cancelClicked(self):
		#logdata("ArchiveDebug", "CANCEL PRESSED")
		self.finishMenu(None)


class FootOnSat(Screen):
	def __init__(self, session, link, *args):
		#logdata("FootOnSat", "Plugin initialization started.")
		self.session = session
		Screen.__init__(self, session)
		self.link = link
		if self.link == "yesterday":
			y_date = date.today() - timedelta(days=1)
			day_name = y_date.strftime('%A')
			self.MENUTEXT = "{0} - {1} - {2}".format(title114, day_name, y_date.strftime('%d-%m-%Y'))
		elif self.link in ["live", "end"]:
			t_date = date.today()
			day_name = t_date.strftime('%A')
			self.MENUTEXT = "{0} - {1} - {2}".format(title115, day_name, t_date.strftime('%d-%m-%Y'))
		elif self.link == "tomorrow":
			tm_date = date.today() + timedelta(days=1)
			day_name = tm_date.strftime('%A')
			self.MENUTEXT = "{0} - {1} - {2}".format(title296, day_name, tm_date.strftime('%d-%m-%Y'))
#		elif self.link == "favorite":
#			self.MENUTEXT = "{0}".format(title284)
		elif is_standings_available(config.plugins.FootOnSat.source.value, self.link):
			self.MENUTEXT = _("%s") % title116
		else:
			self.MENUTEXT = _("%s") % title116
		self.skin = SKIN_interface
		self["setupActions"] = ActionMap(["FootOnsatActions", "ColorActions"],
		{
			"menu": self.menu,
			"ok": self.ok,
			"down": self.listDOWN,
			"up": self.listUP,
			"left": self.left,
			"right": self.right,
			"red": self.keyRed,
			"green": self.keyGreen,
			"yellow": self.keyYellow,
			"blue": self.keyBlue,
			"cancel": self.exit,
			"Forward": self.forward,
			"Backward": self.backward,
			"info": self.info,
		}, -1)
		self["counter"] = Label()
		self["channel"] = Label()
		self["sat"] = Label()
		self["freq"] = Label()
		self["enc"] = Label()
		self["menu"] = Label()
		self["menu2"] = Label()
		self["key_red"] = Button(_("%s") % title117)
		self["key_yellow"] = Button(_("%s") % title118)
		self["key_blue"] = Button(_("%s") % title119)
		self["key_green"] = Button(_("%s") % title120)
		self["key_red"].hide()
		self["key_yellow"].hide()
		self["key_blue"].hide()
		self["key_green"].hide()
		self["list1"] = MenuList([], enableWrapAround=True, content=eListboxPythonMultiContent)
		self["list2"] = MenuList([], enableWrapAround=True, content=eListboxPythonMultiContent)
		self.selectedList = self["list1"]
		self.canScan = False
		self.execing = False
		self.is_closed = False
		self.fetch_timestamp = 0
		self.channelData = []
		self.matches = []
		# Set items per page based on resolution (5 for QHD/2560, 4 for others)
		self.items_per_page = 5 if isUHD() else 4
		self.create_table()
		self.callAPI()

	def createSummary(self):
		print("[FootOnSat] createSummary called")
		return FootOnSatSummary

	def onWindowShow(self):
		self["list1"].onSelectionChanged.append(self.getChannels)
		self.enablelist1()
		self.disablelist2()
		self.iniMenu()

	def iniMenu(self):
		LIVECOLORE = int(config.plugins.FootOnSat.livecolor.value, 16)

		if self.link == "live":
			self["menu"].setText("")
			self["menu2"].setText("")

		if self.link == "favorite" and len(self.matches) > 0:
			seen = set()
			uniq = []
			for m in self.matches:
				if (m[0], m[1]) not in seen:
					seen.add((m[0], m[1]))
					uniq.append(m)
			self.matches = uniq
		if len(self.matches) > 0:
			# This code only for test 
			#self.matches[0][5] = "6"
			#self.matches[0][6] = "8"
			#self.matches[0][7] = "70 min"
			res = []
			gList = []
			self["list1"].l.setItemHeight(175)
			sel = self["list1"].getSelectionIndex()
			if sel >= 0 and sel < len(self.matches):
				match = self.matches[sel][0] 
				if self.checkIfexist(match):
					self["menu"].setText(_("%s") % title121)
					if parseColor and self["menu"].instance:
						self["menu"].instance.setForegroundColor(parseColor("#ff0000"))
					if PY3:
						key = re.sub(r'\s+', '', match.replace(u'\xa0', u''))
					else:
						key = re.sub(r'\s+', '', match.decode('utf-8').replace(u'\xa0', u''))
					if not PY3:
						key = key.decode('utf-8') if isinstance(key, str) else key
					try:
						with connect(join(PLUGINPATH, "db/footonsat.db")) as conn: # <-- FIX: Use 'with' statement for guaranteed closing
							c = conn.cursor()
							c.execute("SELECT ref FROM zap_channels WHERE match = ?", (key,))
							z = c.fetchone()
						if z:
							service_ref_string = z[0]
							if debug_ZAP: logdata("iniMenu ZAP_DEBUG", "Raw zap ref from DB: '%s' (type: %s)" % (service_ref_string, type(service_ref_string)))
							if not PY3 and isinstance(service_ref_string, unicode):
								service_ref_string = service_ref_string.encode('utf-8', 'ignore')
							service_ref = eServiceReference(service_ref_string)
							info = eServiceCenter.getInstance().info(service_ref)
							channel_name = info.getName(service_ref) if info else ""
							if debug_ZAP: logdata("iniMenu ZAP_DEBUG", "Fetched channel name: '%s'" % channel_name)
							if channel_name:
								self["menu2"].setText("%s >> %s" % (title275, channel_name))
								if parseColor and self["menu2"].instance:
									self["menu2"].instance.setForegroundColor(parseColor("#ff0000"))
							else:
								if not self.link == "favorite":
									self["menu2"].setText(_("%s") % title300)
									if parseColor and self["menu2"].instance:
										self["menu2"].instance.setForegroundColor(parseColor("#ffffff"))
								else:
									self["menu2"].setText("")
						else:
							if debug_ZAP: logdata("iniMenu ZAP_DEBUG", "No zap ref found for match → '%s'" % key)
							if not self.link == "favorite":
								self["menu2"].setText(_("%s") % title300)
								if parseColor and self["menu2"].instance:
									self["menu2"].instance.setForegroundColor(parseColor("#ffffff"))
							else:
								self["menu2"].setText("")
					except Exception as e:
						if debug_ZAP: logdata("iniMenu ZAP_DEBUG", "Error fetching zap ref: %s" % str(e))
						if not self.link == "favorite":
							self["menu2"].setText(_("%s") % title300)
							if parseColor and self["menu2"].instance:
								self["menu2"].instance.setForegroundColor(parseColor("#ffffff"))
						else:
							self["menu2"].setText("")
				else:
					# Force update based on current link
					if self.link == "yesterday":
						display_text = self.MENUTEXT
					elif self.link in ["live", "end"]:
						t_date = date.today()
						display_text = "{0} - {1} - {2}".format(title115, t_date.strftime('%A'), t_date.strftime('%d-%m-%Y'))
					elif self.link == "tomorrow":
						tm_date = date.today() + timedelta(days=1)
						display_text = "{0} - {1} - {2}".format(title296, tm_date.strftime('%A'), tm_date.strftime('%d-%m-%Y'))
					#elif self.link == "favorite":
					#	display_text = "{0}".format(title284)
					else:
						display_text = self.MENUTEXT

					self["menu"].setText(display_text)
					if parseColor and self["menu"].instance:
						m_color = "#0000ff00" if self.link == "yesterday" else "#00ffffff"
						self["menu"].instance.setForegroundColor(parseColor(m_color))
					if not self.link == "favorite":
						self["menu2"].setText(_("%s") % title300)
						if parseColor and self["menu2"].instance:
							self["menu2"].instance.setForegroundColor(parseColor("#ffffff"))
					else:
						self["menu2"].setText("")
			else:
				# Same logic for the second branch to ensure sync
				if self.link == "yesterday":
					display_text = self.MENUTEXT
				elif self.link in ["live", "end"]:
					t_date = date.today()
					display_text = "{0} - {1} - {2}".format(title115, t_date.strftime('%A'), t_date.strftime('%d-%m-%Y'))
				elif self.link == "tomorrow":
					tm_date = date.today() + timedelta(days=1)
					display_text = "{0} - {1} - {2}".format(title296, tm_date.strftime('%A'), tm_date.strftime('%d-%m-%Y'))
				#elif self.link == "favorite":
				#		display_text = "{0}".format(title284)
				else:
					display_text = self.MENUTEXT

				self["menu"].setText(display_text)
				if parseColor and self["menu"].instance:
					m_color = "#0000ff00" if self.link == "yesterday" else "#00ffffff"
					self["menu"].instance.setForegroundColor(parseColor(m_color))
				if not self.link == "favorite":
					self["menu2"].setText(_("%s") % title300)
					if parseColor and self["menu2"].instance:
						self["menu2"].instance.setForegroundColor(parseColor("#ffffff"))
				else:
					self["menu2"].setText("")

			if isUHD():
				self["list1"].l.setFont(0, gFont('FootFont', 36))
			else:
				self["list1"].l.setFont(0, gFont('FootFont', 28))
			for i in range(0, len(self.matches)):
				match = self.matches[i][0]
				match_date = self.matches[i][1]
				compet = self.matches[i][2]
				team1 = self.matches[i][3]
				team2 = self.matches[i][4]
				parts = re.split(r'\s+v[s]?\s+', match, 1, flags=re.IGNORECASE)
				if len(parts) < 2:
					parts = [match, match]
				log1 = parts[0].strip()
				log2 = parts[1].strip()
				team1_score = self.matches[i][5]  # Team1 score
				team2_score = self.matches[i][6]  # Team2 score
				match_status = self.matches[i][7]  # Match status (e.g., '70', 'HT', 'FT')

				# =======================================================
				# *** NEW LOGIC START: Format the Status/Time ***
				# =======================================================
				display_status = str(match_status).strip()
				
				# 1. Remove the single quote and plus sign for cleaning purposes
				clean_status = display_status.replace("'", "").replace("+", "").strip()

				# 2. Map known status abbreviations to full text and check for running time
				# NOTE: Assuming clean_status is the uppercased status from the scraper (e.g., 'FINISHED', 'HALFTIME', '90')
				# NOTE: Assuming display_status is the original status (e.g., 'Half Time', '90+', 'FINISHED')				
				STATUS_DISPLAY = {
					'CANCELED': (title124, title122),
					'FINISHED': (title125, title122),
					'FT':       (title126, title122),
					'AET':      (title127, title122),
					'PEN':      (title128, title122),
					'HALFTIME': (title129, title123),
					'DELAYED':  (title215, title123),
					'DELAY':    (title215, title123),
					'INTERRUPTED': (title299, title123),
				}
				if clean_status in STATUS_DISPLAY:
					status_text, prefix_key = STATUS_DISPLAY[clean_status]
				elif clean_status.isdigit() or re.search(r'^\d+[\'+]*\+?\d*$', clean_status):
					status_text = "%s %s" % (display_status, title131)
					prefix_key = title123
				else:
					status_text = display_status
					prefix_key = title123

				if self.link != "live":
					prefix_key = title122

				display_prefix = "%s : " % prefix_key
				# =======================================================
				# *** NEW LOGIC END ***
				# =======================================================
				flagTeam1 = resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/flags/{}.png".format(team1))
				flagTeam2 = resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/flags/{}.png".format(team2))
				teamlog1 = resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/teamlog/{}.png".format(log1))
				teamlog2 = resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/teamlog/{}.png".format(log2))
				basketdefault = resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/teamlog/baskedefault.png")
				footdefault = resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/teamlog/footdefault.png")
				hockeydefault = resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/teamlog/hockeydefault.png")
				nfldefault = resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/teamlog/nfldefault.png")
				banner = FootOnSat.setCompet(str(compet).lower())
				match_date = self.getTime(match_date)
				if not fileExists(flagTeam1):
					flagTeam1 = resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/flags/default.png")
				if not fileExists(flagTeam2):
					flagTeam2 = resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/flags/default.png")
				if not fileExists(teamlog1):
					if self.link in ("basketball", "euroleague", "nba"):
						teamlog1 = basketdefault
					elif self.link in ("hockey"):
						teamlog1 = hockeydefault
					elif self.link in ("nfl"):
						teamlog1 = nfldefault
					else:
						teamlog1 = footdefault
				if not fileExists(teamlog2):
					if self.link in ("basketball", "euroleague", "nba"):
						teamlog2 = basketdefault
					elif self.link in ("hockey"):
						teamlog2 = hockeydefault
					elif self.link in ("nfl"):
						teamlog2 = nfldefault
					else:
						teamlog2 = footdefault
				notif_status = self.checkIfexist(match)
				if notif_status == 2:
					notif = resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/icon/notif_on2.png")
				elif notif_status == 1:
					notif = resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/icon/notif_on.png")
				else:
					notif = resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/icon/notif_off.png")
				# Initialize list entry
				res.append(MultiContentEntryText())
				# Team 1 flag/logteam
				if self.link in (SPORTS | FOOTBALL):
					res.append(MultiContentEntryPixmapAlphaBlend(pos=(70, 5), size=(160, 160), png=loadPNG(teamlog1)))
					if config.plugins.FootOnSat.enableflag.value:
						res.append(MultiContentEntryPixmapAlphaBlend(pos=(212, 75 if isUHD() else 70), size=(40, 30), png=loadPNG(flagTeam1)))
				else:
					res.append(MultiContentEntryPixmapAlphaBlend(pos=(420, 76 if isUHD() else 74), size=(40, 30), png=loadPNG(flagTeam1)))
				# Score team 1
				if self.link not in SPORTS:
					if isUHD():
						if self.link in FOOTBALL:
							res.append(MultiContentEntryText(pos=(1020, 120), size=(50, 36), font=0, flags=RT_VALIGN_CENTER | RT_HALIGN_LEFT, text=str(team1_score), color=LIVECOLORE))
						else:
							res.append(MultiContentEntryText(pos=(500, 63), size=(50, 50), font=0, flags=RT_VALIGN_CENTER | RT_HALIGN_LEFT, text=str(team1_score), color=LIVECOLORE))
					else:
						if self.link in FOOTBALL:
							res.append(MultiContentEntryText(pos=(700, 120), size=(50, 36), font=0, flags=RT_VALIGN_CENTER | RT_HALIGN_LEFT, text=str(team1_score), color=LIVECOLORE))
						else:
							res.append(MultiContentEntryText(pos=(482, 60), size=(50, 50), font=0, flags=RT_VALIGN_CENTER | RT_HALIGN_LEFT, text=str(team1_score), color=LIVECOLORE))
				# Place a checkmark (-) between the results in the section FOOTBALL
				if (team1_score != "" or match_status != "") and self.link in FOOTBALL and self.link not in SPORTS:
					if isUHD():
						res.append(MultiContentEntryText(pos=(1050, 120), size=(50, 36), font=0, flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str("-"), color=LIVECOLORE))
					else:
						res.append(MultiContentEntryText(pos=(750, 120), size=(50, 36), font=0, flags=RT_VALIGN_CENTER | RT_HALIGN_LEFT, text=str("-"), color=LIVECOLORE))
				# Team 2 flag/logteam
				if isUHD():
					if self.link in (SPORTS | FOOTBALL):
						res.append(MultiContentEntryPixmapAlphaBlend(pos=(1440, 5), size=(160, 160), png=loadPNG(teamlog2)))
						if config.plugins.FootOnSat.enableflag.value:
							res.append(MultiContentEntryPixmapAlphaBlend(pos=(1420, 75), size=(40, 30), png=loadPNG(flagTeam2)))
					else:
						res.append(MultiContentEntryPixmapAlphaBlend(pos=(1550, 74), size=(40, 30), png=loadPNG(flagTeam2)))
				else:
					if self.link in (SPORTS | FOOTBALL):
						res.append(MultiContentEntryPixmapAlphaBlend(pos=(1030, 10), size=(160, 160), png=loadPNG(teamlog2)))
						if config.plugins.FootOnSat.enableflag.value:
							res.append(MultiContentEntryPixmapAlphaBlend(pos=(1012, 70), size=(40, 30), png=loadPNG(flagTeam2)))
					else:
						res.append(MultiContentEntryPixmapAlphaBlend(pos=(1550, 76), size=(40, 30), png=loadPNG(flagTeam2)))
				# Score team 2
				if self.link not in SPORTS:
					if isUHD():
						if self.link in FOOTBALL:
							res.append(MultiContentEntryText(pos=(1110, 120), size=(50, 36), font=0, flags=RT_VALIGN_CENTER | RT_HALIGN_LEFT, text=str(team2_score), color=LIVECOLORE))
						else:
							res.append(MultiContentEntryText(pos=(1490, 69), size=(50, 50), font=0, flags=RT_VALIGN_CENTER | RT_HALIGN_LEFT, text=str(team2_score), color=LIVECOLORE))
					else:
						if self.link in FOOTBALL:
							res.append(MultiContentEntryText(pos=(792, 120), size=(50, 36), font=0, flags=RT_VALIGN_CENTER | RT_HALIGN_LEFT, text=str(team2_score), color=LIVECOLORE))
						else:
							res.append(MultiContentEntryText(pos=(1092, 60), size=(50, 50), font=0, flags=RT_VALIGN_CENTER | RT_HALIGN_LEFT, text=str(team2_score), color=LIVECOLORE))
				# Competition banner
				if self.link not in (SPORTS | FOOTBALL):
					try:
						res.append(MultiContentEntryPixmapAlphaBlend(pos=(65, 6), size=(320, 163), png=loadPNG(banner), flags=BT_SCALE))
					except TypeError:
						res.append(MultiContentEntryPixmapAlphaBlend(pos=(65, 6), size=(320, 163), png=loadPNG(banner)))
				# Notification icon
				if self.link not in ["live", "end", "yesterday"]:
					res.append(MultiContentEntryPixmapAlphaBlend(pos=(-20, 63), size=(70, 50), png=loadPNG(notif)))
				# Match name
				if isUHD():
					if self.link in (SPORTS | FOOTBALL):
						res.append(MultiContentEntryText(pos=(262, 64), size=(1148, 50), font=0, flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=cleanMatchName(match)))
					else:
						res.append(MultiContentEntryText(pos=(550, 64), size=(900, 50), font=0, flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str(match)))
				else:
					if self.link in (SPORTS | FOOTBALL):
						res.append(MultiContentEntryText(pos=(310, 66), size=(660, 36), font=0, flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER, text=str(match)))
					else:
						res.append(MultiContentEntryText(pos=(500, 66), size=(570, 36), font=0, flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str(match)))
				# status_text + match_status
				if (team1_score != "" or match_status != "") and self.link not in SPORTS:
					# If score or status exists, display the dynamic status/time (e.g., "Live: 70 min" or "Status : FT")
					if isUHD():
						if self.link in FOOTBALL:
							res.append(MultiContentEntryText(pos=(430, 120), size=(400, 48), font=0, flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER, text=str(display_prefix + "%s" % status_text), color=LIVECOLORE))
						else:
							res.append(MultiContentEntryText(pos=(420, 120), size=(1000, 48), font=0, flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER, text=str(display_prefix + "%s" % status_text), color=LIVECOLORE))
					else:
						if self.link in FOOTBALL:
							res.append(MultiContentEntryText(pos=(320, 120), size=(240, 36), font=0, flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER, text=str(display_prefix + "%s" % status_text), color=LIVECOLORE))
						else:
							res.append(MultiContentEntryText(pos=(420, 120), size=(450, 36), font=0, flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER, text=str(display_prefix + "%s" % status_text), color=LIVECOLORE))
				else:
					# Otherwise, display the scheduled Kick-off time
					if self.link in ["end", "yesterday"]:
						KICKOFF = "%s" % title132
					else:
						KICKOFF = "%s : %s" % (title133, match_date)
					if isUHD():
						if self.link in (SPORTS | FOOTBALL):
							res.append(MultiContentEntryText(pos=(350, 120), size=(600, 48), font=0, flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER, text=str(KICKOFF)))
						else:
							res.append(MultiContentEntryText(pos=(420, 120), size=(1000, 48), font=0, flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER, text=str(KICKOFF)))
					else:
						if self.link in (SPORTS | FOOTBALL):
							res.append(MultiContentEntryText(pos=(320, 120), size=(550, 36), font=0, flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER, text=str(KICKOFF)))
						else:
							res.append(MultiContentEntryText(pos=(420, 120), size=(520, 36), font=0, flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER, text=str(KICKOFF)))
				# Competition name
				if isUHD():
					if self.link in (SPORTS | FOOTBALL):
						res.append(MultiContentEntryText(pos=(350, 10), size=(1070, 50), font=0, flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER, text=str(compet)))
					else:
						res.append(MultiContentEntryText(pos=(420, 10), size=(1180, 50), font=0, flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER, text=str(compet)))
				else:
					if self.link in (SPORTS | FOOTBALL):
						res.append(MultiContentEntryText(pos=(320, 15), size=(650, 36), font=0, flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER, text=str(compet)))
					else:
						res.append(MultiContentEntryText(pos=(420, 15), size=(785, 36), font=0, flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER, text=str(compet)))
				gList.append(res)
				res = []
			self["list1"].setList(gList)
			if self.link in ["today", "tomorrow"]:
				self['key_red'].show()
				self['key_yellow'].show()
				self['key_green'].hide()
				self['key_blue'].hide()
			elif self.link == "favorite":
				self['key_red'].show()
				self['key_red'].setText(_("%s") % title285)
				self['key_yellow'].show()
				self['key_yellow'].setText(_("%s") % title286)
				self['key_green'].hide()
				self['key_blue'].hide()
			elif self.link == "live":
				self['key_red'].hide()
				self['key_yellow'].hide()
				self['key_green'].show()
				self['key_blue'].hide()
				self["menu"].setText("")
				self["menu2"].setText("")
				sel = self["list1"].getSelectionIndex()
				if sel >= 0 and sel < len(self.matches):
					match = self.matches[sel][0]
					if self.checkIfexist(match):
						self['key_green'].setText(_("%s") % title332)
					else:
						self['key_green'].setText(_("%s") % title331)
				else:
					self['key_green'].setText(_("%s") % title331)
			elif self.link in ["end", "yesterday"]:
				if self.link == "yesterday" or getattr(self, 'is_yesterday', False):
					self['key_red'].show()
					self['key_red'].setText(_("%s") % title134)
					self['key_green'].hide()
				else:
					self['key_green'].show()
					self['key_green'].setText(_("%s") % title114)
			elif is_standings_available(config.plugins.FootOnSat.source.value, self.link):
				self['key_red'].hide()
				self['key_yellow'].hide()
				self['key_green'].show()
				self['key_green'].setText(_("%s") % title120)
			else:
				self['key_red'].hide()
				self['key_yellow'].hide()
				self['key_green'].hide()
			self.updateCounter()
			self.getChannels()  # Update channel for selected match
		else:
			# If no data is found, display message in the list instead of a MessageBox
			gList = []
			if self.link == "live":
				no_schedules_text = _("%s") % title136
			elif self.link == "end":
				no_schedules_text = _("%s") % title137
			elif self.link == "yesterday":
				no_schedules_text = _("%s") % title138
			elif self.link == "favorite":
				no_schedules_text = _("%s") % title292
			else:
				no_schedules_text = _("%s") % title139
			# Set font and height (mirroring the 'if' block setup)
			self["list1"].l.setItemHeight(175)
			if isUHD():
				self["list1"].l.setFont(0, gFont('FootFont', 45))
			else:
				self["list1"].l.setFont(0, gFont('FootFont', 28))
			# Create the single list entry with centered text
			res = []
			res.append(MultiContentEntryText()) # Starts the list item
			# Text centered vertically (y=70 is roughly the center of 175 height item) and horizontally
			res.append(MultiContentEntryText(
				pos=(0, 57 if isUHD() else 70), 
				size=(850 if isUHD() else 660, 60 if isUHD() else 36),
				font=0, 
				flags=RT_HALIGN_CENTER | RT_VALIGN_CENTER, 
				text=no_schedules_text
			))
			gList.append(res)
			# Set the list
			self["list1"].setList(gList)
			# Clear all auxiliary information and hide buttons
			if self.link in ["today", "tomorrow"]:
				self['key_red'].show()
				self['key_red'].setText(_("%s") % title117)
				self['key_yellow'].show()
				self['key_yellow'].setText(_("%s") % title118)
				self['key_green'].hide()
				self['key_blue'].hide()
			elif self.link == "live":
				self['key_red'].hide()
				self['key_yellow'].hide()
				self['key_blue'].hide()
				self['key_green'].hide()
				self["menu"].setText("")
				self["menu2"].setText("")
			elif self.link == "favorite":
				self['key_red'].show()
				self['key_red'].setText(_("%s") % title285)
				self['key_yellow'].show()
				self['key_yellow'].setText(_("%s") % title286)
				self['key_green'].hide()
				self['key_blue'].hide()
			elif self.link in ["end", "yesterday"]:
				if getattr(self, "is_yesterday", False):
					self['key_green'].hide()
				else:
					self['key_green'].show()
					self['key_green'].setText(_("%s") % title114)
			elif is_standings_available(config.plugins.FootOnSat.source.value, self.link):
				self['key_green'].show()
				self['key_green'].setText(_("%s") % title135)
			else:
				self['key_green'].hide()
			self["counter"].setText("0/0")
			self["channel"].setText("")
			self["sat"].setText("")
			self["freq"].setText("")
			self["enc"].setText("")
			self.getChannels() # This will ensure list2 is also cleared
			#self.session.openWithCallback(self.exit, MessageBox, _('No schedules in this section at this time'), MessageBox.TYPE_INFO, timeout=10)

	def enablelist1(self):
		instance = self["list1"].instance
		instance.setSelectionEnable(1)

	def enablelist2(self):
		instance = self["list2"].instance
		instance.setSelectionEnable(1)

	def disablelist1(self):
		instance = self["list1"].instance
		instance.setSelectionEnable(0)

	def disablelist2(self):
		instance = self["list2"].instance
		instance.setSelectionEnable(0)

	def info(self):
		sel = self["list1"].getCurrent()
		try:
			if debug_favorite: logdata("info", "Selected item: " + str(sel))
		except: pass
		if not sel: return
		home_team, away_team = "", ""
		if isinstance(sel, (list, tuple)):
			for item in sel:
				if isinstance(item, dict):
					home_team = item.get("home_team", "")
					away_team = item.get("away_team", "")
				elif hasattr(item, "home_team"):
					home_team = getattr(item, "home_team", "")
					away_team = getattr(item, "away_team", "")
				elif isinstance(item, str) and " vs " in item:
					parts = item.split(" vs ")
					if len(parts) == 2:
						home_team, away_team = parts[0].strip(), parts[1].strip()
				elif isinstance(item, (list, tuple)):
					for sub_item in item:
						if isinstance(sub_item, str) and " vs " in sub_item:
							parts = sub_item.split(" vs ")
							if len(parts) == 2:
								home_team, away_team = parts[0].strip(), parts[1].strip()
								break
				if home_team or away_team: break
		elif isinstance(sel, dict):
			home_team = sel.get("home_team", "")
			away_team = sel.get("away_team", "")
		elif hasattr(sel, "home_team"):
			home_team = getattr(sel, "home_team", "")
			away_team = getattr(sel, "away_team", "")
		try:
			if debug_favorite: logdata("info", "Parsed Teams - Home: %s, Away: %s" % (str(home_team), str(away_team)))
		except: pass
		teams_list = []
		if home_team: teams_list.append((str(home_team).strip(), str(home_team).strip()))
		if away_team: teams_list.append((str(away_team).strip(), str(away_team).strip()))
		if teams_list:
			try:
				self.session.openWithCallback(self.addFavorite, TeamListScreen, teams_list, title287)
			except NameError:
				from .interface import TeamListScreen
				self.session.openWithCallback(self.addFavorite, TeamListScreen, teams_list, title287)
		else:
			try:
				if debug_favorite: logdata("info", "No teams found to add.")
			except: pass

	def forward(self):
		if len(self.matches) > 0:
			current_index = self["list1"].getSelectionIndex()
			total_pages = int(math.ceil(float(len(self.matches)) / self.items_per_page))
			current_page = int(math.ceil((current_index + 1) / float(self.items_per_page)))
			if current_page < total_pages:
				new_index = min(current_page * self.items_per_page, len(self.matches) - 1)
				self["list1"].instance.moveSelectionTo(new_index)
				self.updateCounter()
				self.resetChannelinfo()

	def backward(self):
		if len(self.matches) > 0:
			current_index = self["list1"].getSelectionIndex()
			current_page = int(math.ceil((current_index + 1) / float(self.items_per_page)))
			if current_page > 1:
				new_index = max((current_page - 2) * self.items_per_page, 0)
				self["list1"].instance.moveSelectionTo(new_index)
				self.updateCounter()
				self.resetChannelinfo()

	def updateCounter(self):
		if len(self.matches) > 0:
			current_index = self["list1"].getSelectionIndex()
			total_pages = int(math.ceil(float(len(self.matches)) / self.items_per_page))
			current_page = int(math.ceil((current_index) // self.items_per_page)) +1
			self["counter"].setText("{}/{}".format(current_page, total_pages))

	def left(self):
		if self.selectedList == self["list2"]:
			self.selectedList = self["list1"]
			self.enablelist1()
			self.disablelist2()
			self.resetChannelinfo()
		#elif self.selectedList == self["list1"]:
		#	self.exit()

	def right(self):
		if self.selectedList.getCurrent():
			self.selectedList = self["list2"]
			self.enablelist2()
			self.updateChannelData()

	def updateMenuWidgets(self):
		if self.selectedList == self["list1"]:
			self.disablelist2()
			self.updateCounter()
			self.resetChannelinfo()
			sel = self["list1"].getSelectionIndex()
			if sel >= 0 and sel < len(self.matches):
				match = self.matches[sel][0]
				if self.link == "live":
					self["menu"].setText("")
					self["menu2"].setText("")
					if self.checkIfexist(match):
						self["key_green"].setText(_("%s") % title332)
					else:
						self["key_green"].setText(_("%s") % title331)
					return
#				elif self.link in ["end", "yesterday"]:
#					self["menu"].setText("")
#					self["menu2"].setText("")
#					return
				if self.checkIfexist(match):
					self["menu"].setText(_("%s") % title121)
					if parseColor and self["menu"].instance:
						self["menu"].instance.setForegroundColor(parseColor("#ff0000"))
					if PY3:
						key = re.sub(r'\s+', '', match.replace(u'\xa0', u''))
					else:
						key = re.sub(r'\s+', '', match.decode('utf-8').replace(u'\xa0', u''))
					if not PY3:
						key = key.decode('utf-8') if isinstance(key, str) else key
					try:
						with connect(join(PLUGINPATH, "db/footonsat.db")) as conn: # <-- FIX: Use 'with' statement for guaranteed closing
							c = conn.cursor()
							c.execute("SELECT ref FROM zap_channels WHERE match = ?", (key,))
							z = c.fetchone()
						if z:
							service_ref_string = z[0]
							if debug_ZAP: logdata("updateMenuWidgets ZAP_DEBUG", "Raw zap ref from DB: '%s' (type: %s)" % (service_ref_string, type(service_ref_string)))
							if not PY3 and isinstance(service_ref_string, unicode):
								service_ref_string = service_ref_string.encode('utf-8', 'ignore')
							service_ref = eServiceReference(service_ref_string)
							info = eServiceCenter.getInstance().info(service_ref)
							channel_name = info.getName(service_ref) if info else ""
							if debug_ZAP: logdata("updateMenuWidgets ZAP_DEBUG", "Fetched channel name: '%s'" % channel_name)
							if channel_name:
								self["menu2"].setText("%s >> %s" % (title275, channel_name))
								if parseColor and self["menu2"].instance:
									self["menu2"].instance.setForegroundColor(parseColor("#ff0000"))
							else:
								if not self.link == "favorite":
									self["menu2"].setText(_("%s") % title300)
									if parseColor and self["menu2"].instance:
										self["menu2"].instance.setForegroundColor(parseColor("#ffffff"))
								else:
									self["menu2"].setText("")
						else:
							if debug_ZAP: logdata("updateMenuWidgets ZAP_DEBUG", "No zap ref found for match → '%s'" % key)
							if not self.link == "favorite":
								self["menu2"].setText(_("%s") % title300)
								if parseColor and self["menu2"].instance:
									self["menu2"].instance.setForegroundColor(parseColor("#ffffff"))
							else:
								self["menu2"].setText("")
					except Exception as e:
						if debug_ZAP: logdata("updateMenuWidgets ZAP_DEBUG", "Error fetching zap ref: %s" % str(e))
						if not self.link == "favorite":
							self["menu2"].setText(_("%s") % title300)
							if parseColor and self["menu2"].instance:
								self["menu2"].instance.setForegroundColor(parseColor("#ffffff"))
						else:
							self["menu2"].setText("")
				else:
					if self.link == "yesterday":
						display_text = self.MENUTEXT
					elif self.link in ["live", "end"]:
						t_date = date.today()
						display_text = "{0} - {1} - {2}".format(title115, t_date.strftime('%A'), t_date.strftime('%d-%m-%Y'))
					elif self.link == "tomorrow":
						tm_date = date.today() + timedelta(days=1)
						display_text = "{0} - {1} - {2}".format(title296, tm_date.strftime('%A'), tm_date.strftime('%d-%m-%Y'))
					#elif self.link == "favorite":
					#	display_text = "{0}".format(title284)
					else:
						display_text = self.MENUTEXT
					self["menu"].setText(display_text)
					if parseColor and self["menu"].instance:
						m_color = "#0000ff00" if self.link == "yesterday" else "#00ffffff"
						self["menu"].instance.setForegroundColor(parseColor(m_color))
					if not self.link == "favorite":
						self["menu2"].setText(_("%s") % title300)
						if parseColor and self["menu2"].instance:
							self["menu2"].instance.setForegroundColor(parseColor("#ffffff"))
					else:
						self["menu2"].setText("")
			else:
				self["list2"].setList([])
				if self.link == "yesterday":
					display_text = self.MENUTEXT
				elif self.link in ["live", "end"]:
					t_date = date.today()
					display_text = "{0} - {1} - {2}".format(title115, t_date.strftime('%A'), t_date.strftime('%d-%m-%Y'))
				elif self.link == "tomorrow":
					tm_date = date.today() + timedelta(days=1)
					display_text = "{0} - {1} - {2}".format(title296, tm_date.strftime('%A'), tm_date.strftime('%d-%m-%Y'))
				#elif self.link == "favorite":
				#		display_text = "{0}".format(title284)
				else:
					display_text = self.MENUTEXT
				self["menu"].setText(display_text)
				if parseColor and self["menu"].instance:
					m_color = "#0000ff00" if self.link == "yesterday" else "#00ffffff"
					self["menu"].instance.setForegroundColor(parseColor(m_color))
				if not self.link == "favorite":
					self["menu2"].setText(_("%s") % title300)
					if parseColor and self["menu2"].instance:
						self["menu2"].instance.setForegroundColor(parseColor("#ffffff"))
				else:
					self["menu2"].setText("")

		if self.selectedList == self["list2"]:
			self.updateChannelData()

	def listDOWN(self):
		#logdata("ArchiveDebug", "PARENT DOWN: selectedList=%s index=%s" % ("list1" if self.selectedList == self["list1"] else "list2", str(self.selectedList.getSelectionIndex())))
		if self.selectedList.getCurrent():
			instance = self.selectedList.instance
			instance.moveSelection(instance.moveDown)
		self.updateMenuWidgets()

	def listUP(self):
		#logdata("ArchiveDebug", "PARENT UP: selectedList=%s index=%s" % ("list1" if self.selectedList == self["list1"] else "list2", str(self.selectedList.getSelectionIndex())))
		if self.selectedList.getCurrent():
			instance = self.selectedList.instance
			instance.moveSelection(instance.moveUp)
		self.updateMenuWidgets()

	def create_table(self):
		try:
			with connect(join(PLUGINPATH, "db/footonsat.db")) as conn:
				cur = conn.cursor()
				cur.execute('CREATE TABLE IF NOT EXISTS LIVE_NOTIF (MATCH TEXT primary key , COMPET TEXT , DATE TEXT , TEAM1_FLAG TEXT , TEAM2_FLAG TEXT , FIRST_NOTIF TEXT , FIRST_NOTIF_STATUS TEXT , LIVE_NOTIF_STATUS TEXT,MESSAGE TEXT, EVENT_ID TEXT, EVENT_SOURCE TEXT)')
				try:
					cur.execute("ALTER TABLE LIVE_NOTIF ADD COLUMN EVENT_ID TEXT")
				except:
					pass
				try:
					cur.execute("ALTER TABLE LIVE_NOTIF ADD COLUMN EVENT_SOURCE TEXT")
				except:
					pass
		except Exception as e:
			if debug_ZAP: logdata("Database", "Error: %s" % str(e))
			if exists(join(PLUGINPATH, "db/footonsat.db")):
				try:
					os.remove(join(PLUGINPATH, "db/footonsat.db"))
				except:
					pass
			try:
				with connect(join(PLUGINPATH, "db/footonsat.db")) as conn:
					cur = conn.cursor()
					cur.execute('CREATE TABLE IF NOT EXISTS LIVE_NOTIF (MATCH TEXT primary key , COMPET TEXT , DATE TEXT , TEAM1_FLAG TEXT , TEAM2_FLAG TEXT , FIRST_NOTIF TEXT , FIRST_NOTIF_STATUS TEXT , LIVE_NOTIF_STATUS TEXT,MESSAGE TEXT, EVENT_ID TEXT, EVENT_SOURCE TEXT)')
			except:
				if debug_Notif: logdata("Database", "Fatal Error: %s" % str(e))
				pass

	def menu(self):
		if self.link not in ["live", "end", "yesterday"]:
			if self.selectedList != self["list1"] or len(self.matches) == 0:
				return

			index = self['list1'].getSelectionIndex()
			match = self.matches[index][0] if PY3 else self.matches[index][0].decode('utf-8')

			if not self.checkIfexist(match):
				self.session.open(MessageBox, title140, MessageBox.TYPE_INFO, timeout=6)
				return

			self.current_selected_match = match
			if debug_ZAP: logdata("ZAPMenu", "Opening channel selection for: %s" % str(match))

			# YOUR ORIGINAL UNIVERSAL CODE — 100% UNCHANGED
			try:
				from Screens.ChannelSelection import ChannelSelectionSimple
				sel_class = ChannelSelectionSimple
			except:
				try:
					from Screens.ChannelSelection import SimpleChannelSelection
					sel_class = SimpleChannelSelection
				except:
					from Screens.ChannelSelection import ChannelSelection
					sel_class = ChannelSelection

			self.session.openWithCallback(self.channelSelected, sel_class,  title141)

	def channelSelected(self, service_ref=None):
		if not service_ref:
			return

		info = eServiceCenter.getInstance().info(service_ref)
		channel_name = info.getName(service_ref) if info else "Unknown"
		ref_string = service_ref.toString()

		index = self['list1'].getSelectionIndex()
		exact_match = self.matches[index][0]
		
		# 1. Handle non-breaking space (Py2/3 safe)
		try:
			normalized_match = exact_match.replace(u'\xa0', u' ')
		except:
			normalized_match = exact_match.replace('\xa0', ' ')
			
		# 2. Collapse all sequences of whitespace to a single space, strip edges, then remove ALL spaces
		normalized_match = re.sub(r'\s+', ' ', normalized_match).strip()
		normalized_match = normalized_match.replace(' ', '') # REMOVE ALL SPACES to match original SQL intent
		# END FIX

		if debug_ZAP: logdata("channelSelected ZAP_DEBUG", "SAVING ZAP REF → '%s' → %s (%s)" % (normalized_match, channel_name, ref_string))

		try:
			with connect(join(PLUGINPATH, "db/footonsat.db")) as conn: # <-- FIX: Use 'with' for transaction safety and guaranteed close
				c = conn.cursor()
				c.execute('CREATE TABLE IF NOT EXISTS zap_channels (match TEXT primary key, ref TEXT)''')
				# Insert using the fully normalized key (which has no spaces)
				c.execute("INSERT OR REPLACE INTO zap_channels (match, ref) VALUES (?, ?)", (normalized_match, ref_string))
				# conn.commit() is implicitly called if the 'with' block exits without error
			if debug_ZAP: logdata("channelSelected ZAP_DEBUG", "ZAP REF SAVED SUCCESSFULLY → %s" % ref_string)
		except Exception as e:
			if debug_ZAP: logdata("channelSelected ZAP_DEBUG", "SAVE ERROR: %s" % str(e))
			pass

		self.iniMenu()

		self.session.open(MessageBox, "%s\n\n" % title142 + "%s: " % title143 + exact_match + "\n" +
			"%s: " % title144 + channel_name + "\n\n" + title145, MessageBox.TYPE_INFO, timeout=10)

	def ok(self):
		if self.selectedList != self["list1"] or len(self.matches) == 0:
			return

		index = self['list1'].getSelectionIndex()
		current_match = self.matches[index]
		if PY3:
			match_date = self.getTime(current_match[1])
		else:
			match_date = self.getTime(current_match[1].decode('utf8'))

		match_time_obj = datetime.strptime(match_date, "%H:%M - %Y-%m-%d")
		match_in_past = match_time_obj < datetime.now()
		is_live_or_end = (self.link in ["live", "end", "yesterday"]) or (match_in_past)
		if is_live_or_end:
			if len(current_match) > 8 and current_match[8]:
				event_id = current_match[8]
				match_str = current_match[0]
				if debug_MatchDetails: logdata("ok", "Opening Details for: %s (ID: %s)" % (str(match_str), str(event_id)))
				parts = re.split(r'\s+v[s]?\s+', match_str, 1, flags=re.IGNORECASE)
				home_full = parts[0].strip() if len(parts) > 1 else "Home"
				away_full = parts[1].strip() if len(parts) > 1 else "Away"
				self.session.open(MatchDetailsScreen, 
					event_id, 
					current_match[2], 
					home_full, 
					away_full, 
					current_match[3], 
					current_match[4],
					current_match[5],
					current_match[6])
				return
			else:
				src = config.plugins.FootOnSat.source.value
				if src == "sportscore":
					self.session.open(MessageBox, title317, MessageBox.TYPE_INFO, timeout=3)
				else:
					self.session.open(MessageBox, title146, MessageBox.TYPE_INFO, timeout=3)
				return

		if PY3:
			match = self.matches[index][0]
			match = match.replace(u'\xa0', ' ').strip()
			match = ' '.join(match.split())
			match_date = self.getTime(self.matches[index][1])
			compet = self.matches[index][2].replace(u'\xa0', ' ').strip()
			flag1 = self.matches[index][3].strip()
			flag2 = self.matches[index][4].strip()
		else:
			match = self.matches[index][0].decode('utf8').strip()
			match_date = self.getTime(self.matches[index][1].decode('utf8'))
			compet = self.matches[index][2].decode('utf8').strip()
			flag1 = self.matches[index][3].decode('utf8').strip()
			flag2 = self.matches[index][4].decode('utf8').strip()

		if datetime.strptime(match_date, "%H:%M - %Y-%m-%d") > datetime.now():
			with connect(join(PLUGINPATH, "db/footonsat.db")) as conn:
				cur = conn.cursor()
				cur.execute("CREATE TABLE IF NOT EXISTS zap_channels (match TEXT primary key, ref TEXT)")
				if self.checkIfexist(match):
					if debug_Notif: logdata("Ok Database", "Removing match: %s" % str(match))
					clean_match_key = re.sub(r'\s+', '', match.replace(u'\xa0', u''))
					cur.execute("DELETE FROM LIVE_NOTIF WHERE MATCH = ?", (match,))
					cur.execute("DELETE FROM zap_channels WHERE match = ?", (clean_match_key,))
				else:
					if debug_Notif: logdata("Ok Database", "Adding match to notifications: %s" % str(match))
					first_notif, message = self.setFirstNotifTime(match_date)
					event_id = self.matches[index][8] if len(self.matches[index]) > 8 else ""
					try:
						cur.execute("INSERT OR REPLACE INTO LIVE_NOTIF(MATCH,COMPET,DATE,TEAM1_FLAG,TEAM2_FLAG,FIRST_NOTIF,FIRST_NOTIF_STATUS,LIVE_NOTIF_STATUS,MESSAGE,EVENT_ID,EVENT_SOURCE) values (?,?,?,?,?,?,?,?,?,?,?)", (match, compet, match_date, flag1, flag2, first_notif, "Waiting", "Waiting", message, event_id, config.plugins.FootOnSat.source.value))
						conn.commit()
						start_match_log(match, compet, match_date, config.plugins.FootOnSat.source.value, event_id)
						try:
							if FootOnSatNotifDialog.dialog is not None:
								FootOnSatNotifDialog.dialog.LiveEventsTimer.start(10000)
						except Exception:
							pass
						if debug_Notif: logdata("Ok Database", "Successfully added to DB: %s" % match)
					except Exception as e:
						logdata("Ok Database", "Error adding to DB: %s" % str(e))
						self.session.open(MessageBox, _("Error: %s") % str(e), MessageBox.TYPE_ERROR, timeout=5)
		self.iniMenu()


	def toggle_live_notification(self):
		if self.selectedList != self["list1"] or len(self.matches) == 0:
			return

		index = self['list1'].getSelectionIndex()
		match = self.matches[index][0] if PY3 else self.matches[index][0].decode('utf8')
		match = match.replace(u'\xa0', ' ').strip()
		match = ' '.join(match.split())

		with connect(join(PLUGINPATH, "db/footonsat.db")) as conn:
			cur = conn.cursor()
			cur.execute("SELECT MATCH FROM LIVE_NOTIF WHERE MATCH = ?", (match,))
			data = cur.fetchone()

		if data:
			# Remove Notification
			if debug_Notif: logdata("NotifToggle", "Removing match: %s" % str(match))
			clean_match_key = re.sub(r'\s+', '', match.replace(u'\xa0', u''))
			with connect(join(PLUGINPATH, "db/footonsat.db")) as conn:
				cur = conn.cursor()
				cur.execute("DELETE FROM LIVE_NOTIF WHERE MATCH = ?", (match,))
				cur.execute("DELETE FROM zap_channels WHERE match = ?", (clean_match_key,))
				conn.commit()
			self.session.open(MessageBox, _("Notification removed"), MessageBox.TYPE_INFO, timeout=3)
		else:
			# Add Notification
			if debug_Notif: logdata("NotifToggle", "Adding match to notifications: %s" % str(match))
			if PY3:
				match_date = self.getTime(self.matches[index][1])
				compet = self.matches[index][2]
				flag1 = self.matches[index][3]
				flag2 = self.matches[index][4]
			else:
				match_date = self.getTime(self.matches[index][1].decode('utf8'))
				compet = self.matches[index][2].decode('utf8')
				flag1 = self.matches[index][3].decode('utf8')
				flag2 = self.matches[index][4].decode('utf8')
			event_id = self.matches[index][8] if len(self.matches[index]) > 8 else ""
			
			first_notif, message = self.setFirstNotifTime(match_date)
			try:
				with connect(join(PLUGINPATH, "db/footonsat.db")) as conn:
					cur = conn.cursor()
					cur.execute("INSERT OR REPLACE INTO LIVE_NOTIF(MATCH,COMPET,DATE,TEAM1_FLAG,TEAM2_FLAG,FIRST_NOTIF,FIRST_NOTIF_STATUS,LIVE_NOTIF_STATUS,MESSAGE,EVENT_ID,EVENT_SOURCE) values (?,?,?,?,?,?,?,?,?,?,?)", (match, compet, match_date, flag1, flag2, first_notif, "Waiting", "Waiting", message, event_id, config.plugins.FootOnSat.source.value))
					conn.commit()
				start_match_log(match, compet, match_date, config.plugins.FootOnSat.source.value, event_id)
				try:
					if FootOnSatNotifDialog.dialog is not None:
						FootOnSatNotifDialog.dialog.LiveEventsTimer.start(10000)
				except Exception:
					pass
				if debug_Notif: logdata("NotifToggle", "Successfully added to DB: %s" % match)
				self.session.open(MessageBox, _("Notification added"), MessageBox.TYPE_INFO, timeout=3)
			except Exception as e:
				if debug_Notif: logdata("NotifToggle", "DB Error on Add: %s" % str(e))
				self.session.open(MessageBox, "DB Error: %s" % str(e), MessageBox.TYPE_ERROR, timeout=5)
		self.iniMenu()

	def setFirstNotifTime(self, dt):
		dt_obj = datetime.strptime(dt, "%H:%M - %Y-%m-%d")
		now = datetime.now()
		# If Live Events Only is selected, bypass pre-match notifications
		if config.plugins.FootOnSat.notify.value == "0":
			first_notif_str = (dt_obj + timedelta(hours=4)).strftime("%H:%M - %Y-%m-%d")
			message = "Live Events Only"
			return [first_notif_str, message]
		# 1. 30-minute reminder
		notif_30min_time = dt_obj - timedelta(minutes=30)
		if notif_30min_time > now:
			first_notif_str = notif_30min_time.strftime("%H:%M - %Y-%m-%d")
			message = title147 if PY3 else title147.decode('utf-8')
			return [first_notif_str, message]
		# 2. 15-minute reminder
		notif_15min_time = dt_obj - timedelta(minutes=15)
		if notif_15min_time > now:
			first_notif_str = notif_15min_time.strftime("%H:%M - %Y-%m-%d")
			message = title148 if PY3 else title148.decode('utf-8')
			return [first_notif_str, message]
		# 3. Match Start time reminder
		if dt_obj > now:
			first_notif_str = dt_obj.strftime("%H:%M - %Y-%m-%d")
			message = title149 if PY3 else title149.decode('utf-8')
			return [first_notif_str, message]
		# 4. Fallback: Match already started or passed (should be immediately deleted by cleanup)
		first_notif_str = dt_obj.strftime("%H:%M - %Y-%m-%d")
		message = title150 if PY3 else title150.decode('utf-8')
		return [first_notif_str, message]

	def sameDate(self, dt):
		with connect(join(PLUGINPATH, "db/footonsat.db")) as conn:
			cur = conn.cursor()
			cur.execute("SELECT DATE FROM LIVE_NOTIF WHERE DATE = ?", (dt,))
			data = cur.fetchone()
			if data is None:
				return False
			else:
				return True

	def checkIfexist(self, match):
		if PY3:
			match_key = match
		else:
			match_key = match.decode('utf-8')
		match_key = match_key.replace(u'\xa0', ' ').strip()
		# Double check for extra spaces
		match_key = ' '.join(match_key.split())
		
		# if debug_Notif: logdata("NotifToggle", "Checking match in DB: '%s'" % match_key)

		# Connection 1: Using 'with' (Good)
		with connect(join(PLUGINPATH, "db/footonsat.db")) as conn:
			cur = conn.cursor()
			cur.execute("SELECT MATCH FROM LIVE_NOTIF WHERE MATCH = ?", (match_key,))
			data = cur.fetchone()
			if data is None:
				#if debug_Notif: logdata("NotifToggle", "Match NOT found in DB: '%s'" % match_key)
				return 0
			else:
				#if debug_Notif: logdata("NotifToggle", "Match FOUND in DB: '%s'" % match_key)
				pass
		
		key = re.sub(r'\s+', '', match_key)
		if not PY3:
			key = key.decode('utf-8') if isinstance(key, str) else key
		try:
			# Connection 2: FIX! Use 'with' here to ensure the connection is closed
			with connect(join(PLUGINPATH, "db/footonsat.db")) as conn:
				c = conn.cursor()
				c.execute("SELECT ref FROM zap_channels WHERE match = ?", (key,))
				z = c.fetchone()
			# 'conn.close()' is now called automatically when the 'with' block exits
			
			if z:
				return 2
			else:
				return 1
		except Exception as e: # It's good practice to catch a specific exception or log the error
			return 1

	def getTime(self, match_date):
		timezone = strftime("%z")
		if timezone.startswith('+') and timezone != '+0000':
			dif = int(timezone.replace('+', '').replace('00', ''))
			calc = (datetime.strptime(match_date, '%H:%M - %Y-%m-%d') + timedelta(hours=dif)).strftime('%H:%M - %Y-%m-%d')
		elif timezone == '+0000':
			calc = match_date
		else:
			dif = int(timezone.replace('-', '').replace('00', ''))
			calc = (datetime.strptime(match_date, '%H:%M - %Y-%m-%d') - timedelta(hours=dif)).strftime('%H:%M - %Y-%m-%d')
		return calc

	@classmethod
	def setCompet(cls, compet):
#		if debug_Fetch_Live: logdata("FootOnSat", "DEBUG: searching for compet -> %s" % compet)
		with open(resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/compet/package.json"), 'r') as f:
			data = json.load(f)
		try:
			comp_val = compet.decode('utf-8', 'ignore').lower()
		except Exception:
			comp_val = compet.lower()
		for c in data['compet']:
			try:
				lbl = c['label'].decode('utf-8', 'ignore').lower()
			except Exception:
				lbl = c['label'].lower()
			if lbl == comp_val:
#				if debug_Fetch_Live: logdata("FootOnSat", "DEBUG: exact matched -> %s with banner %s" % (c['label'], c['banner']))
				return resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/compet/FHD/{}.png".format(c['banner']))
		for c in data['compet']:
			try:
				lbl = c['label'].decode('utf-8', 'ignore').lower()
			except Exception:
				lbl = c['label'].lower()
			if lbl in comp_val or comp_val in lbl:
#				if debug_Fetch_Live: logdata("FootOnSat", "DEBUG: partial matched -> %s with banner %s" % (c['label'], c['banner']))
				return resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/compet/FHD/{}.png".format(c['banner']))
#		if debug_Fetch_Live: logdata("FootOnSat", "DEBUG: no match found, using random default")
#		banner = random.choice(['default', 'default1', 'default2', 'default3'])
		banner = 'default'
		return resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/compet/default/FHD/{}.png".format(banner))

	def callAPI(self):
		if self.is_closed:
			if debug_Fetch_Live: logdata("FootOnSat", "SKIP: callAPI blocked. Plugin already closed.")
			return
		if self.link == "favorite":
			api_url = 'https://raw.githubusercontent.com/fairbird/footonsat-api/main/api.json'
			def _got_api(api_data):
				try:
					if not PY3 and isinstance(api_data, str):
						api_data = api_data.decode("utf-8", "ignore")
					keys = json.loads(api_data).keys()
					sections = [k for k in keys if k not in ["favorite", "live", "end"]]
				except:
					sections = ["yesterday", "today", "tomorrow"]
				deferreds = []
				for s in sections:
					u = 'https://raw.githubusercontent.com/fairbird/footonsat-api/main/{}.json'.format(s)
					sniFactory = WebClientContextFactory(u)
					deferreds.append(getPage(str.encode(u), contextFactory=sniFactory, timeout=10))
				def _got_all_favs(results):
					combined = []
					for success, data in results:
						if success:
							try:
								if not PY3 and isinstance(data, str):
									data = data.decode("utf-8", "ignore")
								parsed = json.loads(data)
								combined.extend(parsed.get('footonsat', []))
							except: pass
					self.getData(json.dumps({'footonsat': combined}))
				defer.DeferredList(deferreds, consumeErrors=True).addCallback(_got_all_favs)
			sniFactory = WebClientContextFactory(api_url)
			getPage(str.encode(api_url), contextFactory=sniFactory, timeout=10).addCallback(_got_api).addErrback(self.error)
			return
		url_link = "tomorrow" if self.link == "tomorrow" else ("today" if self.link in ["live", "end"] else self.link)
		url = 'https://raw.githubusercontent.com/fairbird/footonsat-api/main/{}.json'.format(url_link)
		sniFactory = WebClientContextFactory(url)
		getPage(str.encode(url), contextFactory=sniFactory).addCallback(self.getData).addErrback(self.error)
		# This code only for test locale json files
#		from twisted.internet import reactor
#		json_file_path = '/media/hdd/today.json'
#		with open(json_file_path, 'r') as f:
#			json_data = f.read()
#		reactor.callLater(0.1, self.getData, json_data)

	def error(self, error=None):
		if error:
			if debug_Fetch_Live: logdata("FootOnSat-Error", "HTTP Error: " + str(error))
			error_msg = _("%s") % title151
			self.session.openWithCallback(self.exit, MessageBox, error_msg, MessageBox.TYPE_ERROR, timeout=10)

	def fetch_live_results(self):
		source = config.plugins.FootOnSat.source.value
		if debug_Fetch_Live:
			logdata("fetch_live_results", "Source: %s" % source)
		fetcher = get_live_fetcher(source, self)
		fetcher.fetch()

	def getData(self, data):
		list = []
		try:
			# Ensure data is string/unicode for json.loads
			if not PY3 and isinstance(data, str):
				data = data.decode("utf-8", "ignore")
			self.js = json.loads(data)
#			data_str = data.decode('utf-8', 'ignore')
#			self.js = json.loads(data_str) # Use the decoded string
			if getattr(self, 'is_yesterday', False) and self.link == "end":
				self['key_red'].show()
				self['key_red'].setText(_("Close"))
				self['key_green'].hide()
		except Exception as e:
			# This is where the missing/corrupted message is triggered
			error_msg = _('%s') % title157 if getattr(self, 'is_yesterday', False) else _('%s') % title158
			self.session.openWithCallback(self.exit, MessageBox, error_msg, MessageBox.TYPE_ERROR, timeout=10)
			return
		# === DEBUG: Save LiveOnSat/GitHub JSON to /tmp (Pretty Print) ===
#		try:
#			liveonsat_debug_path = "/tmp/liveonsat_data.json"
#			# Dump the parsed JSON object back to a pretty-printed string
#			formatted_data_str = json.dumps(self.js, indent=4, ensure_ascii=False)
#			with codecs.open(liveonsat_debug_path, "w", encoding="utf-8") as f:
#				f.write(formatted_data_str)
#			logdata("FootOnSat-DEBUG", "Saved PRETTY-PRINTED LiveOnSat (GitHub) JSON to %s" % liveonsat_debug_path)
#		except Exception as e:
#			logdata("FootOnSat-DEBUG-ERROR", "Failed to save LiveOnSat JSON: %s" % str(e))
		# === END DEBUG ===
		# Do not remove, Move or change this import (It is important like this)
		from .launcher import get_terminated_file, get_data_paths
		cache_file = get_terminated_file()
		terminated_cache = []
		cache_changed = False
		try:
			if exists(cache_file):
				with open(cache_file, 'r') as f: terminated_cache = json.load(f)
		except: pass

		ignored_competitions = []
		try:
			ignored_competitions = self.manageIgnoreFile()
			if debug_Ignore: logdata("getData", "Ignored competitions loaded: %s" % str(ignored_competitions))
		except Exception as e:
			if debug_Ignore: logdata("getData", "Failed to load ignored competitions: %s" % str(e))
			pass
		_, _, fav_file = get_data_paths()
		favs = []
		if self.link == "favorite":
			if exists(fav_file):
				try:
					with open(fav_file, 'r') as f: favs = json.load(f)
				except: pass
			favs = [str(f).lower() for f in favs]

		now = datetime.now()
		# 1. UPDATED: Consider matches live for 2 hours
		try:
			# Check the configuration value for the "finished" duration
			# Skip expiration check if we are viewing yesterday's matches
			if self.link == "yesterday":
				HOUR = 9999
			# Check the configuration value for the "finished" duration
			elif config.plugins.FootOnSat.finished.value == "3":
				HOUR = 3
			elif config.plugins.FootOnSat.finished.value == "4":
				HOUR = 4
			elif config.plugins.FootOnSat.finished.value == "5":
				HOUR = 5
			elif config.plugins.FootOnSat.finished.value == "6":
				HOUR = 6
			elif config.plugins.FootOnSat.finished.value == "7":
				HOUR = 7
			elif config.plugins.FootOnSat.finished.value == "8":
				HOUR = 8
			elif config.plugins.FootOnSat.finished.value == "9999":
				HOUR = 9999
			else:
				HOUR = 3
		except AttributeError:
			HOUR = 3

		# Define the duration for how long a match is considered 'live' or recent
		LIVE_DURATION = timedelta(hours=HOUR) 
		#logdata("FootOnSat-Duration", "Set live duration to %d hours." % HOUR)
		
		# ... (rest of the fetching and parsing logic) ...

		if self.js.get('footonsat') or self.link in ["live", "end", "yesterday"]:
			target_data = self.js.get('footonsat', [])
			for match in target_data:
				try:
					compet = str(match['compet']).strip()
					for suffix in [' - Week ', ' - Matchday ', ' - Round ']:
						if suffix in compet:
							compet = compet.split(suffix)[0].strip()

					if compet not in ignored_competitions or self.link not in ["today", "tomorrow", "live", "end", "yesterday", "favorite"]:
						match_date = datetime.strptime(match['date'] + ' ' + match['time'], '%Y-%m-%d %H:%M')
						match_date_adjusted = datetime.strptime(self.getTime(match['time'] + ' - ' + match['date']), '%H:%M - %Y-%m-%d')

						is_upcoming = match_date_adjusted > now
						is_live = now >= match_date_adjusted and now <= match_date_adjusted + LIVE_DURATION

						# 2. UPDATED: Initialize scores/status from JSON for all live/past matches
						team1_score = str(match.get('score1', "")).strip()
						team2_score = str(match.get('score2', "")).strip()
						match_status = "" # This will be overwritten by fetch_live_results if needed

						# Get status from JSON
						stype = match.get('stype', '').lower()
						match_status = ""
						if stype == 'live': match_status = 'LIVE'
						elif stype == 'canceled': match_status = 'CANCELED'
						elif stype == 'finished': match_status = 'FINISHED'
						elif stype == 'postponed': match_status = 'POSTPONED'

						# This code to correction the names
						match_name = match['match'] \
							.replace("Bodø/Glimt", "Bodø Glimt") \
							.replace("Preston N.E.", "Preston N.E")

						# Logic for moving matches between sections (Row visibility)
						is_really_finished = now > (match_date_adjusted + timedelta(minutes=180))
						is_terminated = any(x in str(match_status).upper() for x in ['FINISHED', 'CANCELED', 'POSTPONED'])
						in_cache = match_name in terminated_cache
						# --- FIX: UPDATE EVENT_ID IN DB IF MATCH GOES LIVE ---
						current_event_id = str(match.get('event_id', '')).strip()
						if current_event_id and not is_upcoming:
							try:
								clean_m_name = match_name.strip()
								with connect(join(PLUGINPATH, "db/footonsat.db")) as conn:
									cur = conn.cursor()
									# Update only if it's currently empty to avoid overwriting
									cur.execute("UPDATE LIVE_NOTIF SET EVENT_ID = ?, EVENT_SOURCE = ? WHERE MATCH = ? AND (EVENT_ID IS NULL OR EVENT_ID = '')", (current_event_id, config.plugins.FootOnSat.source.value, clean_m_name))
									conn.commit()
									if debug_Notif: logdata("getData", "Updated missing EVENT_ID for match: %s -> %s" % (clean_m_name, current_event_id))
							except Exception as e:
								if debug_Notif: logdata("getData", "Error updating EVENT_ID: %s" % str(e))
						# -----------------------------------------------------
							try:
								clean_match_name = match_name.strip()
								clean_match_key = re.sub(r'\s+', '', clean_match_name.replace(u'\xa0', ''))
								if not PY3: clean_match_key = clean_match_key.decode('utf-8') if isinstance(clean_match_key, str) else clean_match_key
								with connect(join(PLUGINPATH, "db/footonsat.db")) as conn:
									cur = conn.cursor()
									cur.execute("DELETE FROM LIVE_NOTIF WHERE MATCH = ?", (clean_match_name,))
									cur.execute("DELETE FROM zap_channels WHERE match = ?", (clean_match_key,))
									conn.commit()
									if debug_Notif: logdata("getData", "Match in end section, removed notification from DB: %s" % clean_match_name)
							except Exception as e:
								if debug_Notif: logdata("getData", "Error removing finished match: %s" % str(e))
						if getattr(self, 'link', None) == "favorite":
							m_lower = match_name.lower()
							# Check if any part of the saved favorite matches the current match name
							if not any(f in m_lower for f in favs):
								continue
							show_match_row = True
							show_scores_status = True
						if getattr(self, 'link', None) == "live":
							if is_really_finished and in_cache:
								terminated_cache.pop(match_name, None)
								cache_changed, in_cache = True, False
							show_match_row = False if (is_terminated or in_cache or is_really_finished) else True
						elif getattr(self, 'link', None) == "end":
							show_match_row = True if (is_terminated or in_cache or is_really_finished) else False
						elif getattr(self, 'link', None) == "today":
							show_match_row = True if is_upcoming else False
						else:
							show_match_row = True
						if not show_match_row:
							continue

						show_scores_status = False
						if is_upcoming:
							show_scores_status = False if getattr(self, 'link', None) in ["live", "end"] else True
							team1_score = "" 
							team2_score = ""
						elif is_live:
							# Keep live matches not visible in today sections
							if getattr(self, 'link', None) == "today":
								show_scores_status = False
							# Keep live matches visible in live and end sections
							elif getattr(self, 'link', None) in ["live", "end"]:
								show_scores_status = True
							else:
								# Keep live matches visible in specific league sections
								if config.plugins.FootOnSat.livescore.value == "2":
									show_scores_status = True
						else:
							# We allow it for both 'live' and 'end' sections here
							if getattr(self, 'link', None) in ["live", "end"]:
								show_scores_status = True
							else:
								show_scores_status = False

						# Final check: if show_scores_status is False, we clear scores but status remains based on config
						if not show_scores_status:
							team1_score = ""
							team2_score = ""
							# If user chose "1" (No live Score + Status), clear status too
							if config.plugins.FootOnSat.livescore.value == "1":
								match_status = ""

						if show_scores_status:
							if getattr(self, 'link', None) == "end":
								if now > (match_date_adjusted + timedelta(hours=HOUR)):
									continue

							list.append([
									str(match_name),
									str(match['time']) + ' - ' + str(match['date']),
									str(match['compet']),
									str(match['flags']['team1']),
									str(match['flags']['team2']),
									team1_score,
									team2_score,
									match_status,
									match.get('event_id', '')])
					else:
						if debug_Fetch_Live: logdata("getData", "Ignored competition: " + str(match['match']) + ", Compet: " + compet)
						pass
				except KeyError:
					#if debug_Fetch_Live: logdata("getData", "KeyError on match: " + str(match))
					pass

			self.matches = list

			if cache_changed:
				try:
					with open(cache_file, 'w') as f: json.dump(terminated_cache, f, ensure_ascii=False)
				except: pass

			#logdata("DEBUG_VALUE", "Value is: %s | Link is: %s" % (str(config.plugins.FootOnSat.livescore.value), str(self.link)))
			# Only fetch live results for live/finished matches if livescore is set to "3"					
			if config.plugins.FootOnSat.livescore.value == "2":
				if config.plugins.FootOnSat.livescoresections.value == "1" and self.link not in ["today", "tomorrow"]: 
					self.fetch_live_results()
				elif config.plugins.FootOnSat.livescoresections.value == "2":
					if self.link in ["live", "end", "yesterday"]:
						self.fetch_live_results()

			self.onWindowShow()
		else:
			self.matches = []  # dummy entry to force iniMenu to show "no schedules"
			self.onWindowShow()
			#self.session.openWithCallback(self.exit, MessageBox, _('No schedules in this section at this time'), MessageBox.TYPE_ERROR, timeout=10)
		
	def getChannels(self):
		list = []
		res = []
		gList = []
		self["list2"].l.setItemHeight(50)
		if isUHD():
			self["list2"].l.setFont(0, gFont('FootFont', 36))
		else:
			self["list2"].l.setFont(0, gFont('FootFont', 30))
		index = self['list1'].getSelectionIndex()
		if len(self.matches) > 0:
			self.match = self.matches[index][0]
			for data in self.js['footonsat']:
				try:
					if data['related_to'] == self.match:
						list.append((str(data['channel']), str(data['sat']), str(data['freq']), str(data['encry']), str(data['link'])))
						res.append(MultiContentEntryText())
						res.append(MultiContentEntryText(pos=(7, 0 if isUHD() else 6), size=(730 if isUHD() else 510, 50 if isUHD() else 40), font=0, flags=RT_VALIGN_CENTER | RT_HALIGN_LEFT, text=str(data['channel'])))
						gList.append(res)
						res = []
				except KeyError:
					pass
			self["list2"].setList([])
			self["list2"].setList(gList)
			self.channelData = list

	def updateChannelData(self):
		if len(self.channelData) > 0:
			index = self['list2'].getSelectionIndex()
			channel = str(self.channelData[index][0] or "")
			sat = str(self.channelData[index][1] or "")
			freq = str(self.channelData[index][2] or "")
			enc = str(self.channelData[index][3] or "")
			self["channel"].setText(channel)
			self["sat"].setText(sat)
			self["freq"].setText(freq)
			self["enc"].setText(enc)
			if 'V' in freq or 'H' in freq:
				self['key_blue'].show()
				self.canScan = True
			else:
				self['key_blue'].hide()
				self.canScan = False

	def resetChannelinfo(self):
		self["channel"].setText("")
		self["sat"].setText("")
		self["freq"].setText("")
		self["enc"].setText("")
		self['key_blue'].hide()
		self.canScan = False

	def keyGreen(self):
		if self.link == "live":
			self.toggle_live_notification()
			return
		if self.link == "end":
			self.openArchiveMenu()
			return
		else:
			source = config.plugins.FootOnSat.source.value
			standings_url = get_standings_url(source, self.link)
			if standings_url is not None:
				if debug_Standings: logdata("keyGreen", "Opening Standings for: %s (source=%s)" % (str(self.link), source))
				self.session.open(StandingsScreen, self.link, standings_url)

	def openArchiveMenu(self):
		today_date = date.today()
		archive_items = [(title114, "yesterday")]

		for days in range(2, 6):
			archive_date = today_date - timedelta(days=days)
			display_date = archive_date.strftime('%d-%m-%Y')
			archive_file = "before_%d_days" % days
			archive_items.append((display_date, archive_file))

		self["setupActions"].setEnabled(False)
		#logdata("ArchiveDebug", "OPEN: parent setupActions enabled=%s" % str(getattr(self["setupActions"], "enabled", "unknown")))
		self.execEnd()
		self.archive_dialog = self.session.instantiateDialog(ArchiveDaysMenu, archive_items, self, self.archiveSelected)
		if PY3:
			self.archive_dialog.standAlone = True
		else:
			self.archive_dialog.stand_alone = True
		self.archive_dialog.execBegin()
		am = self.archive_dialog["actions"]
		#logdata("ArchiveDebug", "STATE: screen_execing=%s action_bound=%s action_enabled=%s action_execActive=%s contexts=%s" % (
		#	str(getattr(self.archive_dialog, "execing", "missing")),
		#	str(getattr(am, "bound", "missing")),
		#	str(getattr(am, "enabled", "missing")),
		#	str(getattr(am, "execActive", "missing")),
		#	str(getattr(am, "contexts", "missing"))
		#))
		self.archive_dialog.show()
		#logdata("ArchiveDebug", "OPEN: dialog shown=%s archive index=%s" % (str(self.archive_dialog.shown), str(self.archive_dialog["archive_list"].getSelectedIndex())))

	def archiveSelected(self, archive_file=None):
		self["setupActions"].setEnabled(True)
		self.archive_dialog = None
		if not archive_file:
			return

		archive_match = re.match(r'^before_(\d+)_days$', archive_file)
		days = int(archive_match.group(1)) if archive_match else 1
		archive_date = date.today() - timedelta(days=days)

		self.archive_file = archive_file

		if archive_file == "yesterday":
			self.MENUTEXT = "{0} - {1} - {2}".format(
				title114, archive_date.strftime('%A'), archive_date.strftime('%d-%m-%Y'))
		else:
			self.MENUTEXT = archive_date.strftime('%A - %d-%m-%Y')

		self.fetch_timestamp = time.time()
		if hasattr(self, 'fetch_deferred') and self.fetch_deferred:
			try: self.fetch_deferred.cancel()
			except: pass

		if debug_Fetch_Live:
			logdata("keyGreen", "Loading archive file: %s" % archive_file)

		self.is_yesterday = True
		self.link = "yesterday"
		self.matches = []
		self['list1'].setList([])
		self['key_green'].setText(title283)
		self.fetchYesterdayData(yesterday=True)

	def fetchYesterdayData(self, yesterday=True):
		self.is_yesterday = yesterday
		url_link = getattr(self, 'archive_file', 'yesterday')
		self.link = "yesterday"
		url = 'https://raw.githubusercontent.com/fairbird/footonsat-api/main/{}.json'.format(url_link)
		if debug_Fetch_Live: logdata("fetchYesterday", "Requesting URL: %s" % url)
		sniFactory = WebClientContextFactory(url)
		getPage(str.encode(url), contextFactory=sniFactory).addCallback(self.getData).addErrback(self.Yesterdayerror)

	def Yesterdayerror(self, failure):
		if debug_Fetch_Live: logdata("API-Error", "Error: %s" % str(failure.getErrorMessage()))
		if getattr(self, 'is_yesterday', False):
			error_msg = title159
		else:
			error_msg = title151
		self.session.openWithCallback(self.exit, MessageBox, error_msg, MessageBox.TYPE_ERROR, timeout=10)

	def keyBlue(self):
		if self.canScan:
			self.scan()

	def scan(self):
		if (nimmanager.hasNimType("DVB-S")):
			nims = nimmanager.getNimListOfType('DVB-S')
			nimList = []
			self.openatv = False
			self.openpli = False
			for elem in nims:
				nim = nimmanager.getNimConfig(elem)
				if hasattr(nim, 'dvbs'):
					self.openatv = True
					if nim.dvbs.configMode.value not in ('loopthrough', 'satposdepends','nothing'):
						nimList.append(elem)
				elif hasattr(nim, 'configMode'):
					self.openpli = True
					if nim.configMode.value not in ('loopthrough', 'satposdepends', 'nothing'):
						nimList.append(elem)

			index = self['list2'].getSelectionIndex()
			freq = self.channelData[index][2].split(' ')[0]
			try:
				freq = int(float(freq))
			except Exception as e:
				if debug_Fetch_Live: logdata("scan_exception", "Failed to parse freq '{}': {}".format(freq, e))
				pass
			symbolrate = self.channelData[index][2].split(' ')[2]
			pos = self.channelData[index][1].split(' ')[-1].replace('°', ' ').split(' ')
			sat = self.getSat(pos)
			fec = self.channelData[index][2].split(' ')[-1]
			polarization = 'V' if 'V' in self.channelData[index][2] else 'H'

			if len(nimList) == 0:
				self.session.open(MessageBox, title160, MessageBox.TYPE_ERROR, timeout=10)
			elif fileExists('/var/lib/dpkg/status'):
				from Plugins.Extensions.FootOnSat.satfinder.dreamos import Satfinder
				self.session.open(Satfinder, self.getfeid(), freq, symbolrate, sat, polarization, fec)
			elif self.openatv:
				from Plugins.Extensions.FootOnSat.satfinder.openatv import Satfinder
				self.session.open(Satfinder, freq, symbolrate, sat, polarization, fec)
			elif self.openpli:
				from Plugins.Extensions.FootOnSat.satfinder.openpli import Satfinder
				self.session.open(Satfinder, freq, symbolrate, sat, polarization, fec)
			else:
				self.session.open(MessageBox, title161, MessageBox.TYPE_ERROR, timeout=10)
		else:
			self['key_blue'].hide()

	def getfeid(self):
		nims = nimmanager.getNimListOfType("DVB-S")
		nimList = []
		for x in nims:
			nim = nimmanager.getNimConfig(x)
			if not nim.sat.configMode.value in ("loopthrough", "satposdepends", "nothing"):
				nimList.append(x)
		if len(nimList) == 1:
			return nimList[0]

	def getSat(self, pos):
		if pos[-1] == 'w':
			sat = int(float(pos[0]) * -1 * 10 + 3600)
		else:
			sat = int(float(pos[0]) * 10)
		return sat

	def exit(self, ret=None):
		self.is_closed = True
		if hasattr(self, 'fetch_deferred') and self.fetch_deferred:
			try:
				self.fetch_deferred.cancel()
				self.fetch_deferred = None 
			except:
				pass
		
		if config.plugins.FootOnSat.live_events.value and not getattr(self, '_is_fetching_exit_ids', False):
			self._is_fetching_exit_ids = True
			try:
				import threading
				threading.Thread(target=self._silent_update_ids_on_exit).start()
			except:
				pass
		
		try:
			gc.collect()
		except:
			pass
		self.close()

	def _silent_update_ids_on_exit(self):
		global _global_exit_fetch_running
		if debug_Notif: logdata("NotifScreen", "DEBUG_EXIT: Starting universal background fetch...")
		try:
			import json
			import re
			from sqlite3 import connect
			from os.path import join

			with connect(join(PLUGINPATH, "db/footonsat.db")) as conn:
				cur = conn.cursor()
				cur.execute("SELECT MATCH, COMPET, DATE FROM LIVE_NOTIF WHERE EVENT_ID IS NULL OR EVENT_ID = ''")
				rows = cur.fetchall()

			if not rows:
				if debug_Notif: logdata("NotifScreen", "DEBUG_EXIT: No missing IDs. Aborting.")
				_global_exit_fetch_running = False
				return

			now = datetime.now()
			active_rows = []

			for row in rows:
				try:
					match_time = datetime.strptime(row[2], "%H:%M - %Y-%m-%d")
					if match_time <= now <= match_time + timedelta(hours=4):
						active_rows.append(row)
				except Exception:
					continue

			if not active_rows:
				if debug_Notif: logdata("NotifScreen", "DEBUG_EXIT: No active matches with missing IDs. Aborting.")
				_global_exit_fetch_running = False
				return

			match_names = [r[0] for r in active_rows]
			match_info = dict((r[0], (r[1], r[2])) for r in active_rows)

			def _norm(s):
				try:
					s = normalize('NFKD', s.lower()).encode('ascii', 'ignore').decode('ascii')
				except Exception:
					s = s.lower()
				return re.sub(r'[^a-z0-9]', '', s)
			source = config.plugins.FootOnSat.source.value
			headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}

			# 1. FLASHSCORE
			if source == 'flashscore':
				try:
					if debug_Notif: logdata("NotifScreen", "DEBUG_EXIT: [FS] Starting fetch for %d matches" % len(match_names))
					urls = [
						"https://local-global.flashscore.ninja/2/x/feed/f_1_0_3_en_1",
						"https://local-global.flashscore.ninja/2/x/feed/f_1_1_3_en_1"
					]
					for url in urls:
						h = headers.copy()
						h['x-fsign'] = 'SW9D1eZo'
						h['Referer'] = 'https://www.flashscore.com/'
						if debug_Notif: logdata("NotifScreen", "DEBUG_EXIT: [FS] Requesting URL: %s" % url)
						
						res = requests.get(url, headers=h, timeout=10, verify=False)
						if debug_Notif: logdata("NotifScreen", "DEBUG_EXIT: [FS] HTTP Status: %s, Length: %s" % (res.status_code, len(res.text) if res.text else 0))
						
						if res.status_code == 200:
							matches_data = res.text.split('~')
							
							def _clean_name_inner(s):
								try:
									if not PY3 and isinstance(s, str):
										s = s.decode('utf-8', 'ignore')
									elif PY3 and isinstance(s, bytes):
										s = s.decode('utf-8', 'ignore')
									s = re.sub(r'\([^)]*\)', '', s)
									s = normalize('NFKD', s).encode('ascii', 'ignore').decode('ascii')
									s = s.lower().replace('.', '')
									s = re.sub(r'[^a-z\s]', ' ', s, flags=re.IGNORECASE)
									s = re.sub(r'\s+', ' ', s).strip()
									return s
								except Exception as e:
									if debug_Notif: logdata("NotifScreen", "DEBUG_EXIT: [FS] Clean Error: %s" % str(e))
									return ""

							with connect(join(PLUGINPATH, "db/footonsat.db")) as conn:
								cur = conn.cursor()
								for m in matches_data:
									if not PY3 and isinstance(m, unicode):
										m = m.encode('utf-8', 'ignore')
										
									if 'AA÷' not in m: continue
									eid_m = re.search(r'AA÷([^¬]+)', m)
									t1_m = re.search(r'AE÷([^¬]+)', m)
									t2_m = re.search(r'AF÷([^¬]+)', m)
									
									if eid_m and t1_m and t2_m:
										eid = eid_m.group(1)
										t1 = t1_m.group(1)
										t2 = t2_m.group(1)
										
										for db_name in match_names:
											db_parts = re.split(r'\s+(?:vs\.?|v\.?|VS\.?|-)\s+', db_name, flags=re.IGNORECASE)
											if len(db_parts) == 2:
												db_t1 = _clean_name_inner(db_parts[0])
												db_t2 = _clean_name_inner(db_parts[1])
												fs_t1 = _clean_name_inner(t1)
												fs_t2 = _clean_name_inner(t2)

												sim1 = SequenceMatcher(None, db_t1, fs_t1).ratio()
												sim2 = SequenceMatcher(None, db_t2, fs_t2).ratio()
												
												if debug_Notif: 
													try:
														logdata("NotifScreen", "DEBUG_EXIT: [FS] DB='%s|%s' API='%s|%s' Sim=(%.2f, %.2f)" % (db_t1, db_t2, fs_t1, fs_t2, sim1, sim2))
													except: pass
												
												if sim1 > 0.6 and sim2 > 0.6:
													if debug_Notif: 
														try: logdata("NotifScreen", "DEBUG_EXIT: [FS] MATCH FOUND! -> %s" % str(eid))
														except: pass
													cur.execute("UPDATE LIVE_NOTIF SET EVENT_ID = ?, EVENT_SOURCE = ? WHERE MATCH = ?", (eid, source, db_name))
													break
								conn.commit()
				except Exception as e:
					if debug_Notif: logdata("NotifScreen", "DEBUG_EXIT: [FS] Exception: %s" % str(e))

			# 2. SOFASCORE
			elif source == 'sofascore':
				try:
					from datetime import date
					selected_date = date.today().isoformat()
					cookie_file = "/tmp/ss_cf_cookies.txt"
					
					subprocess.call([
						"/usr/bin/curl_chrome150", "-s", "-L", "-k",
						"--max-time", "15",
						"-c", cookie_file,
						"https://www.sofascore.com/",
						"-o", "/dev/null"
					], stderr=subprocess.PIPE)
					
					def ss_get(u):
						try:
							cmd = [
								"/usr/bin/curl_chrome150", "-s", "-L", "-k",
								"--max-time", "20",
								"-b", cookie_file,
								"-H", "X-Requested-With: XMLHttpRequest",
								"-H", "Accept: application/json, text/plain, */*",
								"-H", "Referer: https://www.sofascore.com/",
								"-H", "Origin: https://www.sofascore.com",
								u
							]
							return subprocess.check_output(cmd, stderr=subprocess.PIPE)
						except Exception:
							return None

					tourn_urls = []
					for page in [1, 2]:
						t_url = "https://www.sofascore.com/api/v1/sport/football/scheduled-tournaments/%s/page/%d" % (selected_date, page)
						raw_t = ss_get(t_url)
						if not raw_t: break
						try:
							t_data = json.loads(raw_t.decode('utf-8', 'ignore'))
							for item in t_data.get('scheduled', []):
								t = item.get('tournament', {})
								ut = t.get('uniqueTournament')
								if ut and ut.get('id'):
									tourn_urls.append("https://www.sofascore.com/api/v1/unique-tournament/%d/scheduled-events/%s" % (ut['id'], selected_date))
								elif t.get('id'):
									tourn_urls.append("https://www.sofascore.com/api/v1/tournament/%d/scheduled-events/%s" % (t['id'], selected_date))
						except Exception: pass

					all_events = []
					for u in list(set(tourn_urls)):
						raw_ev = ss_get(u)
						if raw_ev:
							try:
								ev_data = json.loads(raw_ev.decode('utf-8', 'ignore'))
								all_events.extend(ev_data.get('events', []))
							except Exception: pass

					with connect(join(PLUGINPATH, "db/footonsat.db")) as conn:
						cur = conn.cursor()
						for ev in all_events:
							eid = str(ev.get('id', ''))
							h_name = ev.get('homeTeam', {}).get('name', '').lower()
							a_name = ev.get('awayTeam', {}).get('name', '').lower()

							norm_h = _norm(h_name)
							norm_a = _norm(a_name)
							for db_name in match_names:
								db_parts = re.split(r'\s+(?:vs\.?|v\.?|VS\.?|-)\s+', db_name.lower(), flags=re.IGNORECASE)
								if len(db_parts) == 2:
									n_db1 = _norm(db_parts[0])
									n_db2 = _norm(db_parts[1])
									
									sim1 = SequenceMatcher(None, n_db1, norm_h).ratio()
									sim2 = SequenceMatcher(None, n_db2, norm_a).ratio()
									sim1_s = SequenceMatcher(None, n_db1, norm_a).ratio()
									sim2_s = SequenceMatcher(None, n_db2, norm_h).ratio()
									
									if (sim1 > 0.6 and sim2 > 0.6) or (sim1_s > 0.6 and sim2_s > 0.6):
										cur.execute("UPDATE LIVE_NOTIF SET EVENT_ID = ?, EVENT_SOURCE = ? WHERE MATCH = ?", (eid, source, db_name))
										if debug_Notif: logdata("NotifScreen", "DEBUG_EXIT: SOFASCORE Updated %s with %s" % (db_name, eid))
										break
						conn.commit()
				except Exception as e:
					if debug_Notif: logdata("NotifScreen", "DEBUG_EXIT: SofaScore error: %s" % str(e))

			# 3. FOTMOB
			elif source == 'fotmob':
				try:
					from datetime import date
					t_date = date.today().strftime('%Y%m%d')
					url = "https://www.fotmob.com/api/data/matches?date=" + t_date
					if debug_Notif: logdata("NotifScreen", "DEBUG_EXIT: [FOTMOB] Fetching URL: %s" % url)
					
					res = requests.get(url, headers=headers, timeout=10, verify=False)
					if debug_Notif: logdata("NotifScreen", "DEBUG_EXIT: [FOTMOB] HTTP Status: %s" % res.status_code)
					
					if res.status_code == 200:
						leagues = res.json().get('leagues', [])
						if debug_Notif: logdata("NotifScreen", "DEBUG_EXIT: [FOTMOB] Found %d leagues" % len(leagues))
						
						with connect(join(PLUGINPATH, "db/footonsat.db")) as conn:
							cur = conn.cursor()
							for lg in leagues:
								for m in lg.get('matches', []):
									eid = str(m.get('id', ''))
									h_name = m.get('home', {}).get('name', '').lower()
									a_name = m.get('away', {}).get('name', '').lower()
									
									if 'kort' in h_name or 'kort' in a_name:
										if debug_Notif: logdata("NotifScreen", "DEBUG_EXIT: [FOTMOB] Checking API: H='%s' A='%s'" % (h_name, a_name))
										
									norm_h = _norm(h_name)
									norm_a = _norm(a_name)
									for db_name in match_names:
										db_parts = re.split(r'\s+(?:vs\.?|v\.?|VS\.?|-)\s+', db_name.lower(), flags=re.IGNORECASE)
										if len(db_parts) == 2:
											n_db1 = _norm(db_parts[0])
											n_db2 = _norm(db_parts[1])
											
											sim1 = SequenceMatcher(None, n_db1, norm_h).ratio()
											sim2 = SequenceMatcher(None, n_db2, norm_a).ratio()
											sim1_s = SequenceMatcher(None, n_db1, norm_a).ratio()
											sim2_s = SequenceMatcher(None, n_db2, norm_h).ratio()
											
											if (sim1 > 0.6 and sim2 > 0.6) or (sim1_s > 0.6 and sim2_s > 0.6):
												if debug_Notif: logdata("NotifScreen", "DEBUG_EXIT: [FOTMOB] MATCH FOUND! %s -> %s" % (db_name, eid))
												cur.execute("UPDATE LIVE_NOTIF SET EVENT_ID = ?, EVENT_SOURCE = ? WHERE MATCH = ?", (eid, source, db_name))
												break
							conn.commit()
					else:
						if debug_Notif: logdata("NotifScreen", "DEBUG_EXIT: [FOTMOB] HTTP Error")
				except Exception as e:
					if debug_Notif: logdata("NotifScreen", "DEBUG_EXIT: FotMob error: %s" % str(e))

			# 4. ESPN
			elif source == 'espn':
				try:
					url = "https://site.api.espn.com/apis/site/v2/sports/soccer/all/scoreboard"
					if debug_Notif: logdata("NotifScreen", "DEBUG_EXIT: [ESPN] Fetching URL: %s" % url)
					res = requests.get(url, headers=headers, timeout=10, verify=False)
					if debug_Notif: logdata("NotifScreen", "DEBUG_EXIT: [ESPN] HTTP Status: %s" % res.status_code)
					
					if res.status_code == 200:
						events = res.json().get('events', [])
						if debug_Notif: logdata("NotifScreen", "DEBUG_EXIT: [ESPN] Found %d events" % len(events))
						
						with connect(join(PLUGINPATH, "db/footonsat.db")) as conn:
							cur = conn.cursor()
							for ev in events:
								eid = str(ev.get('id', ''))
								name = ev.get('name', '').lower()
								
								if 'kort' in name or 'mech' in name:
									if debug_Notif: logdata("NotifScreen", "DEBUG_EXIT: [ESPN] Checking API: %s" % name)

								norm_name = _norm(name)
								espn_parts = re.split(r'\s+(?:vs\.?|v\.?|at)\s+', name, flags=re.IGNORECASE)
								
								for db_name in match_names:
									db_parts = re.split(r'\s+(?:vs\.?|v\.?|VS\.?|-)\s+', db_name.lower(), flags=re.IGNORECASE)
									
									is_match = False
									if len(db_parts) == 2 and len(espn_parts) == 2:
										n_db1 = _norm(db_parts[0])
										n_db2 = _norm(db_parts[1])
										n_e1 = _norm(espn_parts[0])
										n_e2 = _norm(espn_parts[1])
										
										sim1 = SequenceMatcher(None, n_db1, n_e1).ratio()
										sim2 = SequenceMatcher(None, n_db2, n_e2).ratio()
										sim1_s = SequenceMatcher(None, n_db1, n_e2).ratio()
										sim2_s = SequenceMatcher(None, n_db2, n_e1).ratio()
										
										if (sim1 > 0.6 and sim2 > 0.6) or (sim1_s > 0.6 and sim2_s > 0.6):
											is_match = True
									elif _norm(db_name) in norm_name or norm_name in _norm(db_name):
										is_match = True
										
									if is_match:
										if debug_Notif: logdata("NotifScreen", "DEBUG_EXIT: [ESPN] MATCH FOUND! %s -> %s" % (db_name, eid))
										cur.execute("UPDATE LIVE_NOTIF SET EVENT_ID = ?, EVENT_SOURCE = ? WHERE MATCH = ?", (eid, source, db_name))
										break
							conn.commit()
				except Exception as e:
					if debug_Notif: logdata("NotifScreen", "DEBUG_EXIT: ESPN error: %s" % str(e))

			# 5. LIVESCORE
			elif source == 'livescore':
				try:
					url = "https://prod-cdn-mev-api.livescore.com/v1/api/app/live/soccer/0?countryCode=US&locale=en"
					cmd = ['curl', '-s', '-H', 'User-Agent: Mozilla/5.0', url]
					raw_data = subprocess.check_output(cmd).decode('utf-8')
					res_json = json.loads(raw_data)

					def _parse_event_datetime(ev):
						stamp = str(ev.get('Est') or ev.get('Esd') or '').strip()
						if not stamp:
							return None

						if stamp.isdigit():
							if len(stamp) == 10:
								return datetime.fromtimestamp(int(stamp))
							elif len(stamp) == 13:
								return datetime.fromtimestamp(float(stamp) / 1000.0)
							elif len(stamp) == 14:
								parsed = datetime.strptime(stamp, "%Y%m%d%H%M%S")
								return datetime.fromtimestamp(time.mktime(parsed.timetuple()))

						m = re.match(r'^(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2}:\d{2})', stamp)
						if m:
							return datetime.strptime("%s %s" % (m.group(1), m.group(2)), "%Y-%m-%d %H:%M:%S")

						return None

					def _team_similarity(left, right):
						left_norm = _norm(left)
						right_norm = _norm(right)

						if not left_norm or not right_norm:
							return 0.0

						if len(left_norm) >= 4 and (left_norm in right_norm or right_norm in left_norm):
							return 1.0

						return difflib.SequenceMatcher(None, left_norm, right_norm).ratio()

					match_lookup = {}

					for db_name in match_names:
						db_comp, db_date = match_info.get(db_name, ("", ""))

						try:
							db_dt = datetime.strptime(db_date, "%H:%M - %Y-%m-%d")
						except Exception:
							continue

						db_parts = re.split(r'\s+(?:vs\.?|v\.?|-)\s+', db_name, flags=re.IGNORECASE)
						if len(db_parts) != 2:
							continue

						match_lookup[db_name] = (
							db_comp,
							db_dt,
							_norm(db_parts[0]),
							_norm(db_parts[1])
						)

					livescore_candidates = {}

					for stage in res_json.get('Stages', []):
						for ev in stage.get('Events', []) or []:
							eid = str(ev.get('Eid', '')).strip()
							if not eid or eid == '0':
								continue

							event_dt = _parse_event_datetime(ev)
							if event_dt is None:
								continue

							h_name = ev.get('T1', [{}])[0].get('Nm', '')
							a_name = ev.get('T2', [{}])[0].get('Nm', '')

							stage_data = ev.get('Stg') or stage.get('Stg') or stage
							if not isinstance(stage_data, dict):
								stage_data = {}

							api_comp = (
								stage_data.get('Snm') or
								stage_data.get('CompN') or
								''
							)
							api_comp_norm = _norm(api_comp)

							for db_name, details in match_lookup.items():
								db_comp, db_dt, db_home, db_away = details

								time_difference = abs((event_dt - db_dt).total_seconds())
								if time_difference > 10800:
									continue

								db_comp_norm = _norm(db_comp)

								if api_comp_norm and db_comp_norm:
									comp_similarity = difflib.SequenceMatcher(
										None, db_comp_norm, api_comp_norm
									).ratio()

									if (
										api_comp_norm not in db_comp_norm and
										db_comp_norm not in api_comp_norm and
										comp_similarity < 0.75
									):
										continue

								sim1 = _team_similarity(db_home, h_name)
								sim2 = _team_similarity(db_away, a_name)

								sim1_swap = _team_similarity(db_home, a_name)
								sim2_swap = _team_similarity(db_away, h_name)

								match_straight = sim1 >= 0.78 and sim2 >= 0.78
								match_swap = sim1_swap >= 0.78 and sim2_swap >= 0.78

								if not (match_straight or match_swap):
									continue

								livescore_candidates.setdefault(db_name, {})[eid] = True

					with connect(join(PLUGINPATH, "db/footonsat.db")) as conn:
						cur = conn.cursor()

						for db_name in match_names:
							found_ids = livescore_candidates.get(db_name, {})

							if len(found_ids) == 1:
								eid = list(found_ids.keys())[0]

								cur.execute(
									"UPDATE LIVE_NOTIF SET EVENT_ID = ?, EVENT_SOURCE = ? WHERE MATCH = ? AND (EVENT_ID IS NULL OR EVENT_ID = '')",
									(eid, source, db_name)
								)

								if debug_Notif:
									logdata("NotifScreen", "DEBUG_EXIT: LIVESCORE Verified %s with %s" % (db_name, eid))

							elif len(found_ids) > 1:
								if debug_Notif:
									logdata("NotifScreen", "DEBUG_EXIT: LIVESCORE ambiguous IDs for %s: %s" % (
										db_name, ",".join(sorted(found_ids.keys()))
									))

						conn.commit()

				except Exception as e:
					if debug_Notif: logdata("NotifScreen", "DEBUG_EXIT: LiveScore error: %s" % str(e))

			if debug_Notif: logdata("NotifScreen", "DEBUG_EXIT: Background fetch finished for %s" % source)
		except Exception as e:
			if debug_Notif: logdata("NotifScreen", "DEBUG_EXIT: FATAL ERROR: %s" % str(e))
		finally:
			self._is_fetching_exit_ids = False

	def manageIgnoreFile(self, compet=None, reset=False, remove=None):
		if debug_Ignore: logdata("manageIgnoreFile", "Called with compet={}, reset={}, remove={}".format(compet, reset, remove))
		# Create ignore directory if it doesn't exist
		# Do not remove, Move or change this import (It is important like this)
		from .launcher import get_data_paths
		ignore_dir, ignore_file, fav_file = get_data_paths()
		if not exists(ignore_dir):
			try:
				os.makedirs(ignore_dir, 0o755)
				if debug_Ignore: logdata("manageIgnoreFile", "Created ignore directory: " + ignore_dir)
			except Exception as e:
				if debug_Ignore: logdata("manageIgnoreFile", "Failed to create ignore dir: " + str(e))
				return []
		# Determine file open function for Python 2 and 3
		try:
			PY3 = True
		except NameError:
			PY3 = False
		if not PY3:
			def fopen(fname, mode):
				return io.open(fname, mode, encoding='utf-8')
		else:
			fopen = open
		# Handle reset case
		if reset:
			try:
				with fopen(ignore_file, 'w') as f:
					json.dump({"ignored_competitions": []}, f)
				if debug_Ignore: logdata("manageIgnoreFile", "Reset ignore-match.json to empty")
				return []
			except Exception as e:
				if debug_Ignore: logdata("manageIgnoreFile", "Failed to reset ignore file: " + str(e))
				return []
		# Load or initialize ignored competitions
		ignored = []
		if exists(ignore_file):
			try:
				with fopen(ignore_file, 'r') as f:
					data = json.load(f)
					ignored = data.get("ignored_competitions", [])
				if debug_Ignore: logdata("manageIgnoreFile", "Loaded ignored competitions: " + str(ignored))
			except Exception as e:
				if debug_Ignore: logdata("manageIgnoreFile", "Failed to read ignore file: " + str(e))
				# Create empty file if reading fails
				try:
					with fopen(ignore_file, 'w') as f:
						json.dump({"ignored_competitions": []}, f)
					if debug_Ignore: logdata("manageIgnoreFile", "Created empty ignore-match.json after read failure")
				except Exception as e:
					if debug_Ignore: logdata("manageIgnoreFile", "Failed to create ignore file: " + str(e))
					return []
		else:
			try:
				with fopen(ignore_file, 'w') as f:
					json.dump({"ignored_competitions": []}, f)
				if debug_Ignore: logdata("manageIgnoreFile", "Created empty ignore-match.json")
			except Exception as e:
				if debug_Ignore: logdata("manageIgnoreFile", "Failed to create ignore file: " + str(e))
				return []
		# Remove competition if provided
		if remove:
			try:
				compet_str = str(remove).strip()
			except UnicodeEncodeError:
				compet_str = unicode(remove).encode('utf-8').strip()  # Python 2 compatibility
			if debug_Ignore: logdata("manageIgnoreFile", "Attempting to remove compet: " + (compet_str if compet_str else "None"))
			if compet_str in ignored:
				ignored.remove(compet_str)
				try:
					with fopen(ignore_file, 'w') as f:
						json.dump({"ignored_competitions": ignored}, f)
					if debug_Ignore: logdata("manageIgnoreFile", "Removed competition: " + compet_str + ", New list: " + str(ignored))
				except Exception as e:
					if debug_Ignore: logdata("manageIgnoreFile", "Failed to update ignore file after removing " + compet_str + ": " + str(e))
					return ignored
			else:
				if debug_Ignore: logdata("manageIgnoreFile", "Competition not removed: " + (compet_str if compet_str else "None") + " (not in ignore list)")
				pass
			return ignored
		# Add competition if provided
		if compet:
			try:
				compet_str = str(compet).strip()
			except UnicodeEncodeError:
				compet_str = unicode(compet).encode('utf-8').strip()  # Python 2 compatibility
			if debug_Ignore: logdata("manageIgnoreFile", "Received compet: " + (compet_str if compet_str else "None"))
			if compet_str and compet_str not in ignored:
				ignored.append(compet_str)
				try:
					with fopen(ignore_file, 'w') as f:
						json.dump({"ignored_competitions": ignored}, f)
					if debug_Ignore: logdata("manageIgnoreFile", "Added competition to ignore: " + compet_str + ", New list: " + str(ignored))
					return ignored
				except Exception as e:
					if debug_Ignore: logdata("manageIgnoreFile", "Failed to update ignore file with " + compet_str + ": " + str(e))
					return ignored
			else:
				if debug_Ignore: logdata("manageIgnoreFile", "Competition not added: " + (compet_str if compet_str else "None") + " (already ignored or empty)")
				pass
		return ignored

	def selectCompetitionToRemove(self, selected):
		if not selected or not selected[1]:
			self.session.open(MessageBox, title162, MessageBox.TYPE_INFO, timeout=5)
			return
		compet = selected[1]
		if debug_Ignore: logdata("selectCompetitionToRemove", "Removing competition: " + compet)
		self.manageIgnoreFile(remove=compet)
		self.session.open(MessageBox, title163 % compet, MessageBox.TYPE_INFO, timeout=5)
		# Refresh the match list to include removed competition's matches
		self.matches = []
		self["list1"].setList([])
		self.callAPI()

	def searchTeam(self, text):
		if text:
			if debug_favorite: logdata("searchTeam", "Searching for team: " + str(text))
			url = 'http://suggestqueries.google.com/complete/search?client=chrome&q={}'.format(text.replace(' ', '%20'))
			getPage(str.encode(url)).addCallback(self.showSuggestions).addErrback(self.error)

	def showSuggestions(self, data):
		try:
			if isinstance(data, bytes):
				data = data.decode('latin-1')
			js = json.loads(data)
			if not js:
				return
			search_term = js[0]
			suggestions = js[1]
			if debug_favorite: logdata("showSuggestions", "Suggestions received for: " + str(search_term))
			display_list = []
			if search_term:
				display_list.append((str(search_term.title()), str(search_term.title())))
			if suggestions:
				for s in suggestions:
					s_title = str(s.title())
					if (s_title, s_title) not in display_list:
						display_list.append((s_title, s_title))
			if not display_list and search_term:
				display_list.append((str(search_term.title()), str(search_term.title())))
			if display_list:
				self.session.openWithCallback(self.addFavorite, TeamListScreen, list_data=display_list, title_text=_("%s") % title287)
			else:
				self.session.open(MessageBox, title288, MessageBox.TYPE_INFO, timeout=5)
		except Exception as e:
			logdata("showSuggestions", "Error: " + str(e))
			pass

	def addFavorite(self, ret):
		if ret:
			team = ret[0]
			if debug_favorite: logdata("addFavorite", "Adding team to favorites: " + str(team))
			# Do not remove, Move or change this import (It is important like this)
			from .launcher import get_data_paths
			_, _, fav_file = get_data_paths() # Ensure this points to the correct new path
			favs = []
			if exists(fav_file):
				try:
					with open(fav_file, 'r') as f: favs = json.load(f)
				except: pass
			if team not in favs:
				favs.append(team)
				with open(fav_file, 'w') as f: json.dump(favs, f)
			self.matches = []
			self["list1"].setList([])
			self.callAPI()

	def removeFavorite(self, ret):
		if ret:
			team = ret[0]
			if debug_favorite: logdata("removeFavorite", "Removing team from favorites: " + str(team))
			# Do not remove, Move or change this import (It is important like this)
			from .launcher import get_data_paths
			_, _, fav_file = get_data_paths()
			favs = []
			if exists(fav_file):
				try:
					with open(fav_file, 'r') as f: favs = json.load(f)
				except: pass
			if team in favs:
				favs.remove(team)
				with open(fav_file, 'w') as f: json.dump(favs, f)
			self.matches = []
			self["list1"].setList([])
			self.callAPI()

	def keyRed(self):
		if self.link == "yesterday" or getattr(self, 'is_yesterday', False):
			self.is_yesterday = False
			self['key_red'].hide()
			self.close()
			return
		if getattr(self, 'link', None) == "favorite":
			if debug_favorite: logdata("keyRed", "Opening remove favorite screen")
			# Do not remove, Move or change this import (It is important like this)
			from .launcher import get_data_paths
			_, _, fav_file = get_data_paths()
			favs = []
			if exists(fav_file):
				try:
					with open(fav_file, 'r') as f: favs = json.load(f)
				except: pass
			if favs:
				list = [(str(f), str(f)) for f in favs]
				self.session.openWithCallback(self.removeFavorite, TeamListScreen, list_data=list, title_text=title289)
			else:
				self.session.open(MessageBox, title290, MessageBox.TYPE_INFO, timeout=5)
			return
		# Do not remove, Move or change this import (It is important like this)
		from .launcher import get_data_paths
		ignore_dir_path, ignore_file_path, _ = get_data_paths()
		if self.link in ["today", "tomorrow"] and self.selectedList == self["list1"] and len(self.matches) > 0:
			try:
				index = self['list1'].getSelectionIndex()
				compet = str(self.matches[index][2]).strip()
				# Remove week/round/matchday suffixes
				for suffix in [' - Week ', ' - Matchday ', ' - Round ']:
					if suffix in compet:
						compet = compet.split(suffix)[0].strip()
				if not compet:
					self.session.open(MessageBox, title164, MessageBox.TYPE_ERROR, timeout=5)
					return
				# Load current ignored competitions
				ignored_before = self.manageIgnoreFile()
				# Add selected competition to ignore list
				self.manageIgnoreFile(compet=compet)
				ignored_after = self.manageIgnoreFile()
				if compet in ignored_after and compet not in ignored_before:
					# Use the variable containing only the file path string
					path_info = ignore_file_path
					msg = title165 % (compet, path_info)
					self.session.open(MessageBox, msg, MessageBox.TYPE_INFO, timeout=5)
				else:
					if debug_Ignore: logdata("keyRed", "Competition " + compet + " not added (already ignored or failed)")
					pass
				# Refresh the match list to exclude ignored competitions
				self.matches = []
				self["list1"].setList([])
				self.callAPI()
			except Exception as e:
				if debug_Ignore: logdata("keyRed", "Error ignoring competition: " + str(e))
				self.session.open(MessageBox, title166, MessageBox.TYPE_ERROR, timeout=5)

	def keyYellow(self):
		if getattr(self, 'link', None) == "favorite":
			if debug_favorite: logdata("keyYellow", "Opening search team keyboard")
			self.session.openWithCallback(self.searchTeam, VirtualKeyBoard, title=title293, text="")
			return
		if self.link in ["today", "tomorrow"]:
			try:
				ignored_list = self.manageIgnoreFile()
				if not ignored_list:
					self.session.open(MessageBox, title167, MessageBox.TYPE_INFO, timeout=5)
					return
				if debug_Ignore: logdata("keyYellow", "Ignored competitions: " + str(ignored_list))
				list = []
				for comp in ignored_list:
					# Ensure competition name is a string/byte string suitable for ChoiceBox in PY2 and PY3
					if PY3:
						# Python 3: Competition names loaded from JSON are standard strings
						comp_str = comp
					else:
						# Python 2: Competition names loaded from JSON are unicode (u'...')
						# We convert them to a utf-8 encoded byte string for compatibility with ChoiceBox
						try:
							comp_str = comp.encode('utf-8') if isinstance(comp, unicode) else comp
						except Exception as e:
							if debug_Ignore: logdata("keyYellow", "Error converting competition to byte string: " + str(e))
							comp_str = str(comp) # Fallback
					list.append((comp_str, comp_str))
				# If the list is empty after processing, stop
				if not list:
					self.session.open(MessageBox, title168, MessageBox.TYPE_ERROR, timeout=5)
					return
				self.session.openWithCallback(self.selectCompetitionToRemove, TeamListScreen, title_text=_("%s") % title169, list_data=list)
			except Exception as e:
				if debug_Ignore: logdata("keyYellow", "Error selecting competition to remove: " + str(e))
				# This addresses the original error which likely occurred here due to string conversion failure
				self.session.open(MessageBox, title170, MessageBox.TYPE_ERROR, timeout=5)


class TeamListScreen(Screen):
	def __init__(self, session, list_data, title_text=title291):
		Screen.__init__(self, session)
		self.skin = SKIN_TeamListScreen
		self.setTitle(title_text)
		self.list_data = list_data
		self["title_label"] = Label(title_text)
		if debug_favorite: logdata("TeamListScreen", "Opened with title: %s, data count: %d" % (str(title_text), len(list_data)))
		display_list = [item[0] if isinstance(item, tuple) else item for item in list_data]
		if isUHD():
			# WQHD: MultiContent list (string-content lists only accept setFont(font) on DreamOS), FootFont, 70 px rows,
			# fixed left margin and vertically centered text
			self["list"] = MenuList([], enableWrapAround=False, content=eListboxPythonMultiContent)
			self["list"].l.setItemHeight(70)
			self["list"].l.setFont(0, gFont('FootFont', 38))
			team_rows = []
			for txt in display_list:
				team_rows.append([MultiContentEntryText(),
					MultiContentEntryText(pos=(20, 0), size=(1334, 70), font=0, flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER, text=txt)])
			self["list"].setList(team_rows)
		else:
			self["list"] = MenuList(display_list)
		self["actions"] = ActionMap(["OkCancelActions"], {
			"ok": self.okClicked,
			"cancel": self.cancelClicked
		}, -1)

	def okClicked(self):
		idx = self["list"].getSelectedIndex()
		if debug_favorite: logdata("TeamListScreen", "OK clicked, selected index: %d, data: %s" % (idx, str(self.list_data[idx])))
		self.close(self.list_data[idx])

	def cancelClicked(self):
		if debug_favorite: logdata("TeamListScreen", "Cancel clicked")
		self.close(None)


class MatchDetailsScreen(Screen):
	def __init__(self, session, event_id, match_name, home_full, away_full, home_country, away_country, home_score="", away_score=""):
		self.session = session
		Screen.__init__(self, session)
		self.skin = SKIN_MatchDetails
		self.event_id = str(event_id)
		self.passed_home_score = str(home_score)
		self.passed_away_score = str(away_score)
		if debug_MatchDetails: logdata("MatchDetails", "Initializing MatchDetails for event_id: %s, match_name: %s, home_full: %s, away_full: %s, home_country: %s, away_country: %s" % (event_id, match_name, home_full, away_full, home_country, away_country))
		self["title"] = Label(str(match_name) + " - " + title171)
		self["home_name_big"] = Label(str(home_full))
		self["away_name_big"] = Label(str(away_full))
		self["home_team"] = Pixmap()
		self["away_team"] = Pixmap()
		self["score"] = Label("- : -")
		self["status"] = Label(_("%s...") % title172)
		self["key_red"] = Label(_("%s") % title134)
		
		self["details_list"] = MenuList([], enableWrapAround=True, content=eListboxPythonMultiContent)
		
		self["setupActions"] = ActionMap(["FootOnsatActions", "ColorActions"], {
			"cancel": self.close,
			"back": self.close,
			"red": self.close,
			"ok": self.close,
			"up": self.up,
			"down": self.down,
			"left": self.openMedia,
			"right": self.openStats,
		}, -1)

		self.home_country = home_country
		self.away_country = away_country
		self.onLayoutFinish.append(self.onLayoutFinished)

	def onLayoutFinished(self):
		self.fetch_details()
		self.showFlags(self.home_country, self.away_country)

	def showFlags(self, team1, team2):
		if isUHD():
			h_pos, a_pos = (460, 400), (1955, 400)
			# info: Set specific big size for UHD (Width, Height)
			flag_size = eSize(150, 75)
		else:
			h_pos, a_pos = (370, 330), (1400, 330)
			# info: Set specific big size for FHD (Width, Height)
			flag_size = eSize(100, 60)

		flagTeam1 = resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/flags/{}.png".format(team1))
		flagTeam2 = resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/flags/{}.png".format(team2))

		if not fileExists(flagTeam1):
			flagTeam1 = resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/flags/default.png")
		if not fileExists(flagTeam2):
			flagTeam2 = resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/flags/default.png")

		for side, path, pos in [("home_team", flagTeam1, h_pos), ("away_team", flagTeam2, a_pos)]:
			if self[side].instance:
				size, x, y = flag_size, pos[0], pos[1]
				if isUHD():
					# WQHD: setScale(1) stretches the image to the widget, so fit the flag inside the box
					# keeping its own aspect ratio and keep it centred where the box was
					w, h = fitFlagSize(path, flag_size.width(), flag_size.height())
					size = eSize(w, h)
					x = pos[0] + (flag_size.width() - w) // 2
					y = pos[1] + (flag_size.height() - h) // 2
				# info: setScale(1) forces the image to stretch to the new widget size
				self[side].instance.setScale(1)
				self[side].instance.resize(size)
				self[side].instance.setPixmapFromFile(path)
				self[side].instance.move(ePoint(x, y))
				self[side].instance.show()

	def openMedia(self):
		home_val = self["home_name_big"].getText() if "home_name_big" in self else ""
		away_val = self["away_name_big"].getText() if "away_name_big" in self else ""
		self.session.openWithCallback(self.navCallback, MatchMediaScreen, self.event_id, self["title"].getText().replace(" - " + title171, ""), home_val, away_val)

	def openStats(self):
		self.session.openWithCallback(self.navCallback, MatchStatisticsScreen, self.event_id, self["title"].getText().replace(" - " + title171, ""), self["home_name_big"].getText(), self["away_name_big"].getText())

	def navCallback(self, answer=None):
		if answer == "exit_all":
			self.close()

	def up(self):
		self["details_list"].up()

	def down(self):
		self["details_list"].down()

	def fetch_details(self):
		source = config.plugins.FootOnSat.source.value
		if debug_MatchDetails:
			logdata("MatchDetails", "Source: %s" % source)
		fetcher = get_match_details_fetcher(source, self, self.event_id)
		fetcher.fetch()

	def process_data(self, data):
		if not data:
			self["details_list"].setList([])
			return
		try:
			inc_js, ev_js = data
		except (TypeError, ValueError):
			inc_js, ev_js = None, None
		if ev_js and 'event' in ev_js:
			ev = ev_js['event']
			pen_h = ev.get('homeScore', {}).get('penalties')
			pen_a = ev.get('awayScore', {}).get('penalties')
			if pen_h is not None and pen_a is not None:
				h = ev.get('homeScore', {}).get('display', ev.get('homeScore', {}).get('current', 0))
				a = ev.get('awayScore', {}).get('display', ev.get('awayScore', {}).get('current', 0))
			elif self.passed_home_score != "" and self.passed_away_score != "":
				h = self.passed_home_score
				a = self.passed_away_score
			else:
				h = ev.get('homeScore', {}).get('display', ev.get('homeScore', {}).get('current', 0))
				a = ev.get('awayScore', {}).get('display', ev.get('awayScore', {}).get('current', 0))
			if debug_MatchDetails: logdata("MatchDetails", "DEBUG: Score: %s - %s | Penalty: %s - %s" % (h, a, pen_h, pen_a))
			if pen_h is not None and pen_a is not None:
				self["score"].setText("%s(%s)-(%s)%s" % (h, pen_h, pen_a, a))
			else:
				self["score"].setText(str(h) + " - " + str(a))
			STATUS_MAP = {
				"Ended":       title209,
				"1st half":    title210,
				"2nd half":    title211,
				"Halftime":    title212,
				"Postponed":   title213,
				"Canceled":    title214,
				"Delayed":     title215,
				"Interrupted": title299,
				"Extra Time":  title216,
				"Penalties":   title217,
				"Not started": title218,
				"AP":          "%s - %s" % (title209, title217),
				"AET":         "%s - %s" % (title209, title216),
				"FT":          title209,
			}
			raw_status = str(ev.get('status', {}).get('description', ''))
			self["status"].setText(STATUS_MAP.get(raw_status, raw_status))

		gList = []
		if inc_js and 'incidents' in inc_js:
			if isUHD():
				ITEM_H = 65   # Row Height
				FONT_S = 42    # Font Size
				C_X    = 1150  # Minute X Position
				T_W    = 200   # Minute Width
				T_W_Y  = 0    # Vertical Offset
				# --- HOME SIDE ---
				H_TXT_X = 100   # Home Player Name X
				H_TXT_W = 985 # Home Player Name Width
				H_IMG_X = 1135 # Home Icon X
				H_TXT_Y = 0    # Vertical Offset
				# --- AWAY SIDE ---
				A_IMG_X = 1300 # Away Icon X
				A_TXT_X = 1392 # Away Player Name X
				A_TXT_W = 1050 # Away Player Name Width
				A_TXT_Y  = 0  # Vertical Offset
				# --- ICON SIZE ---
				IMG_W  = 80    # Fixed Width
				IMG_H  = 80    # Fixed Height
				IMG_Y  = -7    # Vertical Offset
			else:
				ITEM_H = 70    # Row Height
				FONT_S = 36    # Font Size
				C_X    = 850   # Minute X Position
				T_W    = 100   # Minute Width
				T_W_Y  = 0    # Vertical Offset
				# --- HOME SIDE ---
				H_TXT_X = 10   # Home Player Name X
				H_TXT_W = 750  # Home Player Name Width
				H_IMG_X = 780  # Home Icon X
				H_TXT_Y = 0    # Vertical Offset
				# --- AWAY SIDE ---
				A_IMG_X = 970  # Away Icon X
				A_TXT_X = 1040 # Away Player Name X
				A_TXT_W = 700  # Away Player Name Width
				A_TXT_Y  = 0  # Vertical Offset
				# --- ICON SIZE ---
				IMG_W  = 60    # Fixed Width
				IMG_H  = 80    # Fixed Height
				IMG_Y  = -5    # Vertical Offset

			self["details_list"].l.setItemHeight(ITEM_H)
			self["details_list"].l.setFont(0, gFont('FootFont', FONT_S))

			# Sort: Top to Bottom (Start of match to end)
			sorted_inc = sorted(inc_js['incidents'], key=lambda x: x.get('sequence', x.get('time', 0)), reverse=False)
			player_cards = {}
			normal_incidents = []
			penalty_incidents = []
			for inc in sorted_inc:
				if inc.get('time', 0) < 0 or inc.get('isBenchPlayer', False):
					continue
				itype = inc.get('incidentType')
				if itype not in ('goal', 'card', 'substitution', 'penaltyMissed', 'penaltyShootout', 'var', 'period'): continue
				if itype == 'penaltyShootout':
					penalty_incidents.append(inc)
				else:
					normal_incidents.append(inc)
			final_incidents = list(normal_incidents)
			if penalty_incidents:
				final_incidents.append({'incidentType': 'separator_line'})
				final_incidents.extend(penalty_incidents)
			for inc in final_incidents:
				itype = inc.get('incidentType')
				is_home = inc.get('isHome', True)
				text = ""
				color = 0xFFFFFF
				icon_name = ""
				if itype == 'separator_line':
					text = "------------------------ %s ------------------------" % title217
					color = 0xFFFF00
				elif itype == 'goal':
					is_og = str(inc.get('incidentClass', '')).lower() == 'owngoal'
					is_pen = str(inc.get('incidentClass', '')).lower() == 'penalty'
					if is_og:
						text = str(inc.get('player', {}).get('name', '')) + " (OG)"
						color = 0xFF0000
						icon_name = "owngoal.png"
					else:
						p_name = str(inc.get('playerName') or inc.get('player', {}).get('name', 'Goal'))
						text = (p_name + " (Pen.)") if is_pen else p_name
						color = 0x00FF00
						icon_name = "goal.png"
				elif itype == 'penaltyMissed':
					p_name = str(inc.get('playerName') or inc.get('player', {}).get('name', ''))
					text = "%s (Missed Pen.)" % p_name if p_name else "Missed Penalty"
					color = 0xFF0000
					icon_name = "pen_missed.png"
				elif itype == 'card':
					ic_class = str(inc.get('incidentClass', '')).lower()
					p_name = str(inc.get('playerName') or inc.get('player', {}).get('name', 'unknown'))
					p_id = (p_name, inc.get('isHome', True))
					reason = str(inc.get('reason', '')).strip()
					text = p_name
					if reason:
						text = "%s (%s)" % (p_name, reason)
					if 'yellow' in ic_class:
						player_cards[p_id] = player_cards.get(p_id, 0) + 1
						if player_cards[p_id] >= 2:
							color = 0xFF0000
							icon_name = "redcard.png"
						else:
							color = 0xFFFF00
							icon_name = "yellowcard.png"
					else:
						color = 0xFF0000
						icon_name = "redcard.png"
				elif itype == 'substitution':
					p_in = str(inc.get('playerIn', {}).get('name', ''))
					p_out = str(inc.get('playerOut', {}).get('name', ''))
					text = "%s %s / %s %s" % (p_out, title175, p_in, title176)
					color = 0xFFFFFF
					icon_name = "substitution.png"
				elif itype == 'var':
					p_name = str(inc.get('player', {}).get('name', ''))
					v_reason = _var_decision_title(inc)
					text = "%s - %s" % (p_name, v_reason) if p_name else v_reason
					color = 0xFFAA00
					icon_name = "var.png"
				elif itype == 'period':
					ptext = str(inc.get('text', ''))
					if ptext == 'PEN' or inc.get('period') == 'penalties':
						text = "Penalty Shootout: %s - %s" % (inc.get('homeScore', ''), inc.get('awayScore', ''))
						color = 0xFFFF00
						icon_name = ""
					elif ptext == 'FT':
						text = "Full Time"
						color = 0xAAAAAA
						icon_name = ""
					elif ptext == 'HT':
						text = "Half Time"
						color = 0xAAAAAA
						icon_name = ""
					else:
						continue
				elif itype == 'penaltyShootout':
					ic_class = str(inc.get('incidentClass', '')).lower()
					is_scored = 'missed' not in ic_class and 'save' not in ic_class and 'post' not in ic_class
					p_name = str(inc.get('player', {}).get('name', ''))
					pen_h = inc.get('homeScore')
					pen_a = inc.get('awayScore')
					if pen_h is not None and pen_a is not None:
						if is_home:
							text = "%s - %s  %s" % (pen_h, pen_a, p_name)
						else:
							text = "%s  %s - %s" % (p_name, pen_h, pen_a)
					else:
						text = p_name if is_scored else "%s (Missed)" % p_name
					color = 0x00FF00 if is_scored else 0xFF0000
					icon_name = "pen_scored.png" if is_scored else "pen_missed.png"
					itime = "PEN"
				if itype not in ('separator_line', 'period'):
					if itype == 'penaltyShootout':
						itime = "PEN"
					else:
						itime = str(inc.get('time_display', inc.get('time', ''))) + "'"
				# --- Incident List Row Information ---
				res = [MultiContentEntryText()]
				if itype in ('separator_line', 'period'):
					sep_w = 2462 if isUHD() else 1750
					sep_x = 20 if isUHD() else 0
					sep_y = 0
					res.append(MultiContentEntryText(pos=(sep_x, sep_y), size=(sep_w, ITEM_H), font=0, flags=RT_HALIGN_CENTER|RT_VALIGN_CENTER, text=text, color=color))
					gList.append(res)
					continue
				if isUHD():
					res.append(MultiContentEntryText(pos=(C_X, T_W_Y), size=(T_W, ITEM_H), font=0, flags=RT_HALIGN_CENTER|RT_VALIGN_CENTER, text=itime)) # Match Minute
				else:
					res.append(MultiContentEntryText(pos=(C_X, T_W_Y), size=(T_W, ITEM_H), font=0, flags=RT_HALIGN_CENTER|RT_VALIGN_CENTER, text=itime)) # Match Minute
				
				icon_path = resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/icon/{}".format(icon_name)) # Icon Path
				png = loadPNG(icon_path) # Load Incident Icon

				if is_home:
					if png: res.append(MultiContentEntryPixmapAlphaBlend(pos=(H_IMG_X, IMG_Y), size=(IMG_W, IMG_H), png=png)) # Home Incident Icon
					res.append(MultiContentEntryText(pos=(H_TXT_X, H_TXT_Y), size=(H_TXT_W, ITEM_H), font=0, flags=RT_HALIGN_RIGHT|RT_VALIGN_CENTER, text=text, color=color)) # Home Player Name
				else:
					if png: res.append(MultiContentEntryPixmapAlphaBlend(pos=(A_IMG_X, IMG_Y), size=(IMG_W, IMG_H), png=png)) # Away Incident Icon
					res.append(MultiContentEntryText(pos=(A_TXT_X, A_TXT_Y), size=(A_TXT_W, ITEM_H), font=0, flags=RT_HALIGN_LEFT|RT_VALIGN_CENTER, text=text, color=color)) # Away Player Name
				
				gList.append(res) # Add Row to List
		
		self["details_list"].setList(gList)


class MatchStatisticsScreen(Screen):
	def __init__(self, session, event_id, match_name, home_name, away_name):
		self.session = session
		Screen.__init__(self, session)
		self.skin = SKIN_MatchStatistics
		self.event_id = event_id
		if debug_MatchStatistics: logdata("MatchStatistics", "Initializing MatchStatistics for event_id: %s, match_name: %s, home_name: %s, away_name: %s" % (event_id, match_name, home_name, away_name))
		self["title"] = Label(str(match_name) + " - " + title177)
		self["home_team"] = Label(str(home_name))
		self["away_team"] = Label(str(away_name))
		self["key_red"] = Label(_("%s") % title134)
		self["stats_list"] = MenuList([], enableWrapAround=True, content=eListboxPythonMultiContent)

		self["setupActions"] = ActionMap(["FootOnsatActions", "ColorActions"], {
			"cancel": self.exitAll,
			"back": self.exitAll,
			"red": self.exitAll,
			"up": self.up,
			"down": self.down,
			"left": self.close,
			"right": self.openMedia,
		}, -1)
		
		self.onLayoutFinish.append(self.fetch_stats)

	def exitAll(self):
		self.close("exit_all")

	def openMedia(self):
		clean_title = self["title"].getText().replace(" - " + title177, "")
		home_val = self["home_team"].getText() if "home_team" in self else ""
		away_val = self["away_team"].getText() if "away_team" in self else ""
		self.session.openWithCallback(self.navCallback, MatchMediaScreen, self.event_id, clean_title, home_val, away_val)

	def navCallback(self, answer=None):
		if answer == "exit_all":
			self.close("exit_all")
		else:
			self.close()

	def up(self):
		self["stats_list"].up()

	def down(self):
		self["stats_list"].down()

	def fetch_stats(self):
		source = config.plugins.FootOnSat.source.value
		if debug_MatchStatistics:
			logdata("MatchStatistics", "Source: %s" % source)
		fetcher = get_match_statistics_fetcher(source, self, self.event_id)
		fetcher.fetch()

	def process_stats(self, data):
		gList = []
		if isUHD():
			ITEM_H = 65   # Row Height: Increase to add space between rows
			FONT_S = 42   # Font Size: Increase to make text bigger
			W_LIST = 2462 # Total width of the list box
			W_LIST_X = 0  # Vertical Offset x 
			W_LIST_Y = 0 # Vertical Offset Y
			HOME_X = 131  # Move Home value: Higher = Right, Lower = Left
			HOME_Y = 0   # Vertical Offset
			NAME_X = 731 # Move Stat Name: Higher = Right, Lower = Left
			NAME_Y = 5   # Vertical Offset
			AWAY_X = 1930 # Move Away value: Higher = Right, Lower = Left
			AWAY_Y = 0   # Vertical Offset
			COL_W  = 400  # Width of the value boxes
			NAME_W = 1000  # Width of the middle name box
		else:
			ITEM_H = 80   # Row Height: Increase to add space between rows
			FONT_S = 36   # Font Size: Increase to make text bigger
			W_LIST = 1720 # Total width of the list box
			W_LIST_X = 0  # Vertical Offset x
			W_LIST_Y = 0  # Vertical Offset Y
			HOME_X = 10   # Move Home value: Higher = Right, Lower = Left
			HOME_Y = 0    # Vertical Offset
			NAME_X = 250  # Move Stat Name: Higher = Right, Lower = Left
			NAME_Y = 0    # Vertical Offset
			AWAY_X = 1450 # Move Away value: Higher = Right, Lower = Left
			AWAY_Y = 0    # Vertical Offset
			COL_W  = 250  # Width of the value boxes
			NAME_W = 1220 # Width of the middle name box

		self["stats_list"].l.setItemHeight(ITEM_H)
		self["stats_list"].l.setFont(0, gFont('FootFont', FONT_S))

		if data and 'statistics' in data:
			for period in data['statistics']:
				if period.get('period') == 'ALL':
					for group in period.get('groups', []):
						# --- Group Header (Fixing the not-a-string error here) ---
						res = []
						res.append(MultiContentEntryText()) # Anchor
						STATS_MAP = {
						    # Group Headers
						    "Match overview":         title219,
						    "Shots":                  title220,
						    "Attack":                 title221,
						    "Passes":                 title222,
						    "Duels":                  title223,
						    "Defending":              title224,
						    "Goalkeeping":            title225,
						    # Match overview
						    "Ball possession":        title226,
						    "Expected goals":         title227,
						    "Big chances":            title228,
						    "Total shots":            title229,
						    "Goalkeeper saves":       title230,
						    "Corner kicks":           title231,
						    "Fouls":                  title232,
						    "Tackles":                title233,
						    "Free kicks":             title234,
						    "Yellow cards":           title235,
						    "Offsides":               title236,
						    "Distance covered":       title277,
						    "Number of sprints":      title278,
						    "Red cards":              title279,
						    # Shots
						    "Shots on target":        title237,
						    "Hit woodwork":           title238,
						    "Shots off target":       title239,
						    "Blocked shots":          title240,
						    "Shots inside box":       title241,
						    "Shots outside box":      title242,
						    # Attack
						    "Big chances scored":     title243,
						    "Big chances missed":     title244,
						    "Touches in penalty area":title245,
						    "Fouled in final third":  title246,
						    "Through balls":          title280,
						    # Passes
						    "Accurate passes":        title247,
						    "Throw-ins":              title248,
						    "Final third entries":    title249,
						    "Final third phase":      title250,
						    "Long balls":             title251,
						    "Crosses":                title252,
						    # Duels
						    "Duels":                  title253,
						    "Dispossessed":           title254,
						    "Ground duels":           title255,
						    "Aerial duels":           title256,
						    "Dribbles":               title257,
						    # Defending
						    "Tackles won":            title258,
						    "Total tackles":          title259,
						    "Interceptions":          title260,
						    "Recoveries":             title261,
						    "Clearances":             title262,
						    "Errors lead to a goal":  title267,
						    # Goalkeeping
						    "Total saves":            title263,
						    "Punches":                title264,
						    "Goal kicks":             title265,
						    "Goals prevented":        title272,
						    "High claims":            title273,
						    "Errors lead to a shot":  title274,
						    "Big saves":              title281,
						    "Penalty saves":          title282,
						}
						header_raw = group.get('groupName', '')
						header_text = str("-- " + STATS_MAP.get(header_raw, header_raw) + " --")
						res.append(MultiContentEntryText(pos=(W_LIST_X, W_LIST_Y), size=(W_LIST, ITEM_H), font=0, flags=RT_HALIGN_CENTER|RT_VALIGN_CENTER, text=header_text, color=0xffcc00))
						gList.append(res)
						
						for item in group.get('statisticsItems', []):
							res = []
							res.append(MultiContentEntryText()) # Anchor
							
							# Force all values to strings for Py2
							val_h = str(item.get('home', '0'))
							val_n = str(STATS_MAP.get(item.get('name', ''), item.get('name', '')))
							val_a = str(item.get('away', '0'))
							
							# Home
							res.append(MultiContentEntryText(pos=(HOME_X, HOME_Y), size=(COL_W, ITEM_H), font=0, flags=RT_HALIGN_LEFT|RT_VALIGN_CENTER, text=val_h))
							# Name
							res.append(MultiContentEntryText(pos=(NAME_X, NAME_Y), size=(NAME_W, ITEM_H), font=0, flags=RT_HALIGN_CENTER|RT_VALIGN_CENTER, text=val_n, color=0xaaaaaa))
							# Away
							res.append(MultiContentEntryText(pos=(AWAY_X, AWAY_Y), size=(COL_W, ITEM_H), font=0, flags=RT_HALIGN_RIGHT|RT_VALIGN_CENTER, text=val_a))
							gList.append(res)
					break

		if not gList:
			res = []
			res.append(MultiContentEntryText()) # Anchor
			no_data_text = str(_("%s") % title178)
			res.append(MultiContentEntryText(pos=(W_LIST_X, W_LIST_Y), size=(W_LIST, ITEM_H), font=0, flags=RT_HALIGN_CENTER|RT_VALIGN_CENTER, text=no_data_text, color=0xff0000))
			gList.append(res)
		
		self["stats_list"].setList(gList)


class MatchMediaScreen(Screen):
	def __init__(self, session, event_id, match_name, home_name="", away_name=""):
		self.session = session
		Screen.__init__(self, session)
		self.skin = SKIN_MatchMedia
		self.event_id = event_id
		self.home_name = home_name
		self.away_name = away_name
		if debug_MatchMedia: logdata("MatchMediaScreen", "Initializing MatchMediaScreen for event_id: %s, match_name: %s" % (event_id, match_name))
		self["title"] = Label(str(match_name) + " - " + title179)
		self["key_red"] = Label(_("%s") % title134)
		self["media_list"] = MenuList([], enableWrapAround=True, content=eListboxPythonMultiContent)

		self["setupActions"] = ActionMap(["FootOnsatActions", "ColorActions"], {
			"cancel": self.exitAll, 
			"back": self.exitAll,
			"red": self.exitAll,
			"ok": self.playVideo,
			"up": self.up,
			"down": self.down,
			"left": self.openStats,
			"right": self.close,
		}, -1)
		for p in plugins.getPlugins(where=PluginDescriptor.WHERE_MENU):
			if 'ServiceApp' in p.path and exists("/usr/bin/exteplayer3"):
				break
		else:
			config.plugins.FootOnSat.player.value = '4097'

		self.onLayoutFinish.append(self.fetch_media)

	def up(self):
		self["media_list"].up()

	def down(self):
		self["media_list"].down()

	def exitAll(self):
		self.close("exit_all")

	def openStats(self):
		clean_title = self["title"].getText().replace(" - " + title179, "")
		self.session.openWithCallback(self.navCallback, MatchStatisticsScreen, self.event_id, clean_title, self.home_name, self.away_name)

	def navCallback(self, answer=None):
		if answer == "exit_all":
			self.close("exit_all")
		else:
			self.close()

	def fetch_media(self):
		source = config.plugins.FootOnSat.source.value
		if debug_MatchMedia:
			logdata("MatchMedia", "Source: %s" % source)
		fetcher = get_match_media_fetcher(source, self, self.event_id)
		fetcher.fetch()

	def process_media(self, data):
		gList = []
		if isUHD():
			ITEM_H = 120             # Row Height: Increase to add space between rows
			FONT_S = 42              # Font Size: Increase to make text bigger
			W_LIST = 2462            # Total width of the list box
			W_LIST_Y = 0            # Vertical Offset
			X_OFF  = 40              # Left Padding for text
			IMG_W, IMG_H = 100, 100  # info: Icon dimensions for UHD (100 is width, 100 is height)
			X_TEXT = 200             # info: Start position for text after the icon in UHD
			X_TEXT_Y = 0            # Vertical Offset
		else:
			ITEM_H = 80              # Row Height: Increase to add space between rows
			FONT_S = 36              # Font Size: Increase to make text bigger
			W_LIST = 1720            # Total width of the list box
			W_LIST_Y = 0             # Vertical Offset
			X_OFF  = 20              # Left Padding for text
			IMG_W, IMG_H = 60, 60    # info: Icon dimensions for FHD (60 is width, 60 is height)
			X_TEXT = 120             # info: Start position for text after the icon in FHD
			X_TEXT_Y = 0             # Vertical Offset

		self["media_list"].l.setItemHeight(ITEM_H)
		self["media_list"].l.setFont(0, gFont('FootFont', FONT_S))
		
		path = resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/icon/")
		if isUHD():
			icon_yt = path + "youtube_iconUHD.png"
			icon_tw = path + "twitter_iconUHD.png"
			icon_vs = path + "vsports_iconUHD.png"
			icon_su = path + "superliga_iconUHD.png"
			icon_vbox7 = path + "vbox7_iconUHD.png"
			icon_sf = path + "sofascore_iconUHD.png"
		else:
			icon_yt = path + "youtube_icon.png"
			icon_tw = path + "twitter_icon.png"
			icon_vs = path + "vsports_icon.png"
			icon_su = path + "superliga_icon.png"
			icon_vbox7 = path + "vbox7_icon.png"
			icon_sf = path + "sofascore_icon.png"

		if data and 'media' in data:
			for item in data['media']:
				v_url = item.get('url', '')
				if not v_url: continue
				v_url = str(v_url)
				title = str(item.get('title', 'Video'))
				subtitle = item.get('subtitle')
				display_text = title + " (" + str(subtitle) + ")" if subtitle else title
				
				res = [v_url]
				res.append(MultiContentEntryText()) # Anchor
				
				# info: Check URL for Youtube or Twitter to assign correct icon
				icon_path = None
				if "youtube.com" in v_url.lower() or "youtu.be" in v_url.lower():
					icon_path = icon_yt
				elif "twitter.com" in v_url.lower() or "x.com" in v_url.lower():
					icon_path = icon_tw
				elif "vsports.pt" in v_url.lower():
					icon_path = icon_vs
				elif "vbox7.com" in v_url.lower():
					icon_path = icon_vbox7
				elif "sofascore.com" in v_url.lower():
					icon_path = icon_sf
				elif "superliga.dk" in v_url.lower():
					#icon_path = icon_su # Need to fix later
					continue
				elif "fifa.com" in v_url.lower():
					continue
				else:
					continue

				if icon_path and exists(icon_path):
					# info: Use LoadPixmap with size to force auto-scaling of the PNG file
					ptr = loadPNG(icon_path)
					if ptr:
						try:
							res.append(MultiContentEntryPixmapAlphaBlend(pos=(X_OFF, (ITEM_H - IMG_H)//2), size=(IMG_W, IMG_H), png=ptr, flags=BT_SCALE))
						except TypeError:
							res.append(MultiContentEntryPixmapAlphaBlend(pos=(X_OFF, (ITEM_H - IMG_H)//2), size=(IMG_W, IMG_H), png=ptr))

				# info: Draw the video title text after the fixed icon position
				res.append(MultiContentEntryText(pos=(X_TEXT, X_TEXT_Y), size=(W_LIST - X_TEXT, ITEM_H), font=0, flags=RT_HALIGN_LEFT|RT_VALIGN_CENTER, text=display_text))
				gList.append(res)

		if not gList:
			res = [None, MultiContentEntryText()]
			err_msg = str(_("%s") % title180)
			res.append(MultiContentEntryText(pos=(0, W_LIST_Y), size=(W_LIST, ITEM_H), font=0, flags=RT_HALIGN_CENTER|RT_VALIGN_CENTER, text=err_msg, color=0xff0000))
			gList.append(res)
		
		self["media_list"].setList(gList)

	def playVideo(self):
		cur = self["media_list"].getCurrent()
		if not cur or not cur[0]:
			return
		url = cur[0].strip()
		if debug_MatchMedia: logdata("MatchMedia", "Processing URL: %s" % str(url))
		self.play_timer_conn = None
		self.error_timer_conn = None
		url_lower = str(url).lower()
		is_youtube = "youtube.com" in url_lower or "youtu.be" in url_lower
		is_twitter = "twitter.com" in url_lower or "x.com" in url_lower
		is_vsports = "vsports.pt" in url_lower
		is_superliga = "superliga.dk" in url_lower
		is_vbox7 = "vbox7.com" in url_lower
		is_sofascore = "sofascore.com/video-player.html" in url_lower
		if is_youtube:
			if debug_MatchMedia: logdata("MatchMedia-YOUTUBE", "Start Play: %s" % url)
			pass
		if is_twitter:
			if debug_MatchMedia: logdata("MatchMedia-TWITTER", "Start Play: %s" % url)
			pass
		if is_vsports:
			if debug_MatchMedia: logdata("MatchMedia-VSPORTS", "Start Play: %s" % url)
			pass
		if is_superliga:
			if debug_MatchMedia: logdata("MatchMedia-superliga", "Start Play: %s" % url)
			pass
		if is_vbox7:
			if debug_MatchMedia: logdata("MatchMedia-vbox7", "Start Play: %s" % url)
			pass
		if is_sofascore:
			if debug_MatchMedia: logdata("MatchMedia-SOFASCORE", "Start Play: %s" % url)
			pass
		msg = _("%s") % title181
		if is_youtube:
			self.wait_dialog = self.session.open(MessageBox, msg, MessageBox.TYPE_INFO, enable_input=False)
			def safe_extract(video_url):
				try:
					v_id = video_url
					if 'watch?v=' in v_id: v_id = v_id.split('watch?v=')[-1]
					elif 'youtu.be/' in v_id: v_id = v_id.split('youtu.be/')[-1]
					if '?' in v_id: v_id = v_id.split('?')[0]
					if '&' in v_id: v_id = v_id.split('&')[0]
					ytdl = YouTubeVideoUrl()
					result = ytdl.extract(v_id)
					return str(result) if result else ""
				except Exception as e:
					err_text = str(e)
					#if debug_MatchMedia: logdata("EXTRACT_ERROR_THREAD_FUNC", err_text)
					return "ERROR:" + err_text
			deferToThread(safe_extract, url).addCallback(self.playAfterExtract).addErrback(self.playback_error)
		elif is_twitter:
			self.wait_dialog = self.session.open(MessageBox, msg, MessageBox.TYPE_INFO, enable_input=False)
			deferToThread(self.extract_twitter_stream, url).addCallback(self.playAfterExtract).addErrback(self.playback_error)
		elif is_vsports:
			self.wait_dialog = self.session.open(MessageBox, msg, MessageBox.TYPE_INFO, enable_input=False)
			deferToThread(self.extract_vsports_stream, url).addCallback(self.playAfterExtract).addErrback(self.playback_error)
		elif is_superliga:
			self.wait_dialog = self.session.open(MessageBox, msg, MessageBox.TYPE_INFO, enable_input=False)
			deferToThread(self.extract_superliga_stream, url).addCallback(self.playAfterExtract).addErrback(self.playback_error)
		elif is_vbox7:
			self.wait_dialog = self.session.open(MessageBox, msg, MessageBox.TYPE_INFO, enable_input=False)
			deferToThread(self.extract_vbox7_stream, url).addCallback(self.playAfterExtract).addErrback(self.playback_error)
		elif is_sofascore:
			self.wait_dialog = self.session.open(MessageBox, msg, MessageBox.TYPE_INFO, enable_input=False)
			deferToThread(self.extract_sofascore_stream, url).addCallback(self.playAfterExtract).addErrback(self.playback_error)
		else:
			#self.playAfterExtract(str(url))
			# Fallback for unsupported URLs
			if debug_MatchMedia: logdata("MatchMedia", "Unsupported URL/Video: %s" % str(url))
			msg = _("%s") % title182
			self.session.open(MessageBox, msg, MessageBox.TYPE_INFO, timeout=10)

	def playAfterExtract(self, video_url):
		stb_model = getSTBModel()
		video_url = video_url or ""
		if hasattr(self, 'wait_dialog') and self.wait_dialog:
			self.wait_dialog.close()
		video_url_str = str(video_url)
		if "ERROR:" in video_url_str:
			err_msg = video_url_str.split("ERROR:", 1)[1].lstrip()
			lower_err = err_msg.lower()
			if debug_MatchMedia: logdata("MatchMedia", "playAfterExtract_lower: %s" % lower_err)
			if "country" in lower_err or "not available" in lower_err:
				if debug_MatchMedia: logdata("MatchMedia", "Geo-restriction error (all client retries exhausted): %s" % err_msg)
				msg = _("%s") % title183
				self.error_timer = eTimer()
				if DreamOS():
					self.error_timer_conn = self.error_timer.timeout.connect(lambda: self.session.open(MessageBox, msg, MessageBox.TYPE_ERROR, timeout=10))
				else:
					self.error_timer.callback.append(lambda: self.session.open(MessageBox, msg, MessageBox.TYPE_ERROR, timeout=10))
				self.error_timer.start(250, True)
				return
		if not video_url_str.startswith("http"):
			msg = _("%s") % title184
			self.error_timer = eTimer()
			if DreamOS():
				self.error_timer_conn = self.error_timer.timeout.connect(lambda: self.session.open(MessageBox, msg, MessageBox.TYPE_ERROR, timeout=10))
			else:
				self.error_timer.callback.append(lambda: self.session.open(MessageBox, msg, MessageBox.TYPE_ERROR, timeout=10))
			self.error_timer.start(250, True)
			return
		pure_url = video_url
		user_agent = None
		if "#http_user_agent=" in video_url:
			pure_url, user_agent = video_url.split("#http_user_agent=", 1)
			if "&Referer=" in user_agent:
				user_agent = user_agent.split("&Referer=")[0]
		is_yt = "youtube.com" in pure_url.lower() or "youtu.be" in pure_url.lower() or "googlevideo.com" in pure_url.lower()
		stype = int(config.plugins.FootOnSat.player.value)
		has_exteplayer = exists("/usr/bin/exteplayer3")
		if is_yt and config.plugins.FootOnSat.useDashMP4.value and (not has_exteplayer or stype == 4097):
			if debug_MatchMedia: logdata("MatchMedia", "Full video_url: %s" % str(video_url))
			separator = '#EXT-X-STREAM-INF:AUDIO=' if '#EXT-X-STREAM-INF:AUDIO=' in video_url else SUBURI
			if separator in video_url:
				if debug_MatchMedia: logdata("MatchMedia", "DASH: separate audio found. Starting real-time mux...")
				self.dash_fifo = None
				try:
					v_url = video_url.split(separator)[0]
					if "#http_user_agent=" in v_url: v_url = v_url.split("#http_user_agent=")[0]
					a_url = video_url.split(separator)[-1].replace('"', '').strip()
					if "#http_user_agent=" in a_url: a_url = a_url.split("#http_user_agent=")[0]
					ua = str(user_agent) if user_agent else "Mozilla/5.0"
					fifo = "/tmp/yt_dash.ts"
					try:
						if exists(fifo): os.remove(fifo)
						self.dash_fifo = fifo
					except Exception as fe:
						if debug_MatchMedia: logdata("MatchMedia", "FIFO cleanup error: %s" % str(fe))
					if self.dash_fifo:
						ffmpeg_bin = "/usr/bin/ffmpeg"
						ffmpeg_has_ssl = False
						if config.plugins.FootOnSat.playmethod.value == "1":
							try:
								proto_out = subprocess.Popen([ffmpeg_bin, '-protocols'], stdout=subprocess.PIPE, stderr=subprocess.PIPE).communicate()
								ffmpeg_has_ssl = b'https' in proto_out[0] + proto_out[1]
							except: pass
							if ffmpeg_has_ssl:
								mux_cmd = (
									'%(ff)s -y -hide_banner -loglevel error '
									'-user_agent "%(ua)s" -headers "Referer: https://www.youtube.com/\r\n" '
									'-i "%(v)s" '
									'-user_agent "%(ua)s" -headers "Referer: https://www.youtube.com/\r\n" '
									'-i "%(a)s" '
									'-c copy -f mpegts "%(fifo)s"'
								) % {'ff': ffmpeg_bin, 'ua': ua, 'v': v_url, 'a': a_url, 'fifo': fifo}
							else:
								mux_cmd = (
									'rm -f /tmp/yt_v.fifo /tmp/yt_a.fifo /tmp/yt_dash.ts; '
									'mkfifo /tmp/yt_v.fifo /tmp/yt_a.fifo; '
									'curl -k -g -L -N --user-agent "%(ua)s" -o /tmp/yt_v.fifo "%(v)s" & '
									'curl -k -g -L -N --user-agent "%(ua)s" -o /tmp/yt_a.fifo "%(a)s" & '
									'%(ff)s -y -f mov -i /tmp/yt_v.fifo -f mov -i /tmp/yt_a.fifo '
									'-map 0:v -map 1:a -c:v copy -c:a mp2 -b:a 192k -ar 48000 '
									'-fflags +genpts+nobuffer -f mpegts "%(fifo)s"; '
									'rm -f /tmp/yt_v.fifo /tmp/yt_a.fifo'
								) % {'ff': ffmpeg_bin, 'ua': ua, 'v': v_url, 'a': a_url, 'fifo': fifo}
						else:
							try: os.mkfifo(fifo)
							except: pass
							if debug_MatchMedia: logdata("MatchMedia", "STB Model detected: %s" % stb_model)
							if stb_model in ["one", "two"]:
								if debug_MatchMedia: logdata("MatchMedia", "Using DreamOS Gst-DASH Muxing")
								mux_cmd = (
									'gst-launch-1.0 -q mpegtsmux name=mux ! filesink location="%(fifo)s" '
									'souphttpsrc location="%(v)s" user-agent="com.google.android.youtube/17.31.35 (Linux; U; Android 11) gzip" ! qtdemux name=vdemux vdemux.video_0 ! h264parse ! queue ! mux. '
									'souphttpsrc location="%(a)s" user-agent="com.google.android.youtube/17.31.35 (Linux; U; Android 11) gzip" ! qtdemux name=ademux ademux.audio_0 ! aacparse ! queue ! mux.'
								) % {'v': v_url, 'a': a_url, 'fifo': fifo}
							else:
								if debug_MatchMedia: logdata("MatchMedia", "Using Standard Gst-DASH Muxing")
								mux_cmd = (
									'gst-launch-1.0 -q mpegtsmux name=mux ! filesink location="%(fifo)s" '
									'souphttpsrc location="%(v)s" user-agent="%(ua)s" ! qtdemux ! h264parse ! queue ! mux. '
									'souphttpsrc location="%(a)s" user-agent="%(ua)s" ! qtdemux ! aacparse ! queue ! mux.'
								) % {'ua': ua, 'v': v_url, 'a': a_url, 'fifo': fifo}
						if debug_MatchMedia: logdata("MatchMedia", "DASH mux cmd: %s" % mux_cmd)
						self.dash_process = subprocess.Popen(mux_cmd, shell=True, preexec_fn=os.setsid)
						if config.plugins.FootOnSat.playmethod.value == "1":
							if stb_model in ["one", "two"]:
								time.sleep(1.5)
								for i in range(250):
									if exists(fifo) and os.path.getsize(fifo) > 300000:
										break
									time.sleep(0.5)
								if exists(fifo) and os.path.getsize(fifo) < 150000:
									time.sleep(1)
								stype = 1
								if hasattr(self, 'wait_dialog') and self.wait_dialog:
									self.wait_dialog.close()
									self.wait_dialog = None
								if hasattr(self, 'error_timer') and self.error_timer:
									self.error_timer.stop()
							else:
								time.sleep(8)
						else:
							if stb_model in ["one", "two"]:
								time.sleep(3)
							for i in range(20):
								if exists(fifo): break
								time.sleep(0.05)
						pure_url = fifo
						user_agent = None
						if debug_MatchMedia: logdata("MatchMedia", "DASH mux started. Source: %s" % fifo)
					else:
						if debug_MatchMedia: logdata("MatchMedia", "DASH FIFO unavailable, video-only fallback.")
						pure_url = v_url
				except Exception as e:
					if debug_MatchMedia: logdata("MatchMedia", "DASH mux setup error: %s" % str(e))
					self.dash_fifo = None
		if pure_url.startswith("http") and not is_yt:
			try:
				req = compat_Request(pure_url)
				if user_agent: req.add_header("User-Agent", user_agent)
				req.add_header("Referer", "https://www.youtube.com/")
				req.add_header("Range", "bytes=0-1")
				resp = compat_urlopen(req, timeout=10)
				code = getattr(resp, "getcode", lambda: 200)()
				if code not in (200, 206): raise Exception("HTTP_%s" % code)
			except Exception as e:
				if "403" not in str(e):
					self.session.open(MessageBox, title184, MessageBox.TYPE_ERROR, timeout=10)
					return
		name = str(self["title"].getText())
		ref_str = "%d:0:1:0:0:0:0:0:0:0::%s" % (stype, compat_quote(name))
		ref = eServiceReference(ref_str)
		if user_agent:
			if DreamOS():
				# DreamOS often needs the pure URL + User-Agent separately
				ref.setPath(str(pure_url))
				ref.setData(0, str(user_agent))
			else:
				ref.setPath(str(video_url))
		else:
			ref.setPath(str(pure_url))
		ref.setName(name)
		self.play_timer = eTimer()
		if debug_MatchMedia: logdata("MatchMedia", "pure_url: %s" % str(pure_url))
		if debug_MatchMedia: logdata("MatchMedia", "SREF: %s" % ref.toString())
		if DreamOS():
			self.play_timer_conn = self.play_timer.timeout.connect(lambda: self.session.open(CustomMediaPlayer, ref, self))
		else:
			self.play_timer.callback.append(lambda: self.session.open(CustomMediaPlayer, ref, self))
		self.play_timer.start(200, True)

	def stopDashAudio(self, *args):
		if hasattr(self, 'dash_process') and self.dash_process:
			try:
				os.killpg(os.getpgid(self.dash_process.pid), signal.SIGTERM)
				if debug_MatchMedia: logdata("MatchMedia", "DASH mux process killed.")
			except:
				pass
			try:
				del self.dash_process
			except:
				pass
		fifo = getattr(self, 'dash_fifo', None)
		if fifo:
			try:
				if exists(fifo): os.remove(fifo)
				if debug_MatchMedia: logdata("MatchMedia", "DASH FIFO removed: %s" % fifo)
			except:
				pass
			self.dash_fifo = None
		# info: Clean up all temporary files and the new FIFOs
		for f in ("/tmp/yt_v.fifo", "/tmp/yt_a.fifo", "/tmp/yt_v.mp4", "/tmp/yt_a.mp4", "/tmp/a.mp4", "/tmp/yt_dash.ts"):
			if exists(f):
				try: os.remove(f)
				except: pass

	def extract_sofascore_stream(self, url):
		try:
			if "sofascore.com/video-player.html?url=" in url:
				stream_url = compat_unquote(url.split("url=")[1])
				return str(stream_url)
		except Exception as e:
			if debug_MatchMedia: logdata("MatchMedia", "Sofascore Error: %s" % str(e))
		return None

	def extract_superliga_stream(self, url):
		headers = {
			'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
			'Referer': 'https://superliga.dk/',
		}
		if debug_MatchMedia: logdata("MatchMedia", "Superliga: Starting extraction for %s" % url)
		r = requests.get(url, headers=headers, timeout=15, verify=False)
		if debug_MatchMedia: logdata("MatchMedia", "Superliga: Main page status: %s | Size: %s" % (r.status_code, len(r.text)))
		if r.status_code != 200: return None
		content = r.text
		event_id = None
		# Expanded patterns based on web debug fetch logs (looking for eventId=5222360)
		patterns = [
			r'eventId=(\d+)',
			r'eventId["\']?\s*[:=]\s*["\']?(\d+)',
			r'["\']match["\']\s*:\s*\{\s*["\']id["\']\s*:\s*(\d+)',
			r'["\']matchId["\']\s*:\s*(\d+)',
			r'["\']id["\']\s*:\s*(\d+)\s*,\s*["\']slug["\']\s*:\s*["\']' + url.split('/')[-1],
			r'/events/(\d+)',
			r'data-event-id=["\'](\d+)'
		]
		for pattern in patterns:
			m_ev = re.search(pattern, content)
			if m_ev:
				event_id = m_ev.group(1)
				if debug_MatchMedia: logdata("MatchMedia", "Superliga: Found EventID via pattern [%s]: %s" % (pattern, event_id))
				break
		if not event_id:
			m_id = re.search(r'["\']id["\']\s*:\s*(\d{6,10})', content)
			if m_id:
				event_id = m_id.group(1)
				if debug_MatchMedia: logdata("MatchMedia", "Superliga: Fallback Found generic ID: %s" % event_id)
		if debug_MatchMedia: logdata("MatchMedia", "Superliga: Final EventID: %s" % event_id)
		if not event_id:
			if debug_MatchMedia: logdata("MatchMedia", "Superliga: CONTENT SNIPPET: %s" % content[:1500].replace('\n', ' '))
			return None
		partner_id = "4215093"
		uiconf_id = "56081452"
		m_partner = re.search(r'partnerId["\']?\s*[:=]\s*["\']?(\d+)', content)
		if m_partner:
			partner_id = m_partner.group(1)
			if debug_MatchMedia: logdata("MatchMedia", "Superliga: Found PartnerID: %s" % partner_id)
		m_uiconf = re.search(r'uiconf_id/(\d+)', content)
		if not m_uiconf: m_uiconf = re.search(r'uiConfId["\']?\s*[:=]\s*["\']?(\d+)', content)
		if m_uiconf:
			uiconf_id = m_uiconf.group(1)
			if debug_MatchMedia: logdata("MatchMedia", "Superliga: Found UIConfID: %s" % uiconf_id)
		token = "5b6ab6f5eb84c60031bbbd24"
		api_url = "https://api.superliga.dk/highlights?appName=superligadk&access_token=%s&env=production&eventId=%s&source=kaltura" % (token, event_id)
		if debug_MatchMedia: logdata("MatchMedia", "Superliga: Calling Highlights API: %s" % api_url)
		ra = requests.get(api_url, headers=headers, timeout=10, verify=False)
		entry_id = None
		if ra.status_code == 200:
			data = ra.json()
			if debug_MatchMedia: logdata("MatchMedia", "Superliga: API Response Data: %s" % str(data)[:300])
			if isinstance(data, list) and len(data) > 0:
				entry_id = data[0].get('externalId') or data[0].get('entryId')
		if not entry_id:
			if debug_MatchMedia: logdata("MatchMedia", "Superliga: API fail/empty, scanning content for entry_id")
			m_kal = re.search(r'kaltura/(\w{1,2}_\w+)', content)
			if not m_kal: m_kal = re.search(r'entry_id["\']?\s*[:=]\s*["\']?(\w{1,2}_\w+)', content)
			if m_kal: entry_id = m_kal.group(1)
		if debug_MatchMedia: logdata("MatchMedia", "Superliga: Final EntryID: %s" % entry_id)
		if not entry_id: return None
		# Building standard HLS manifest URL which serves the .ts segments
		manifest_url = "https://cdnapisec.kaltura.com/p/%s/sp/%s00/playManifest/entryId/%s/protocol/https/format/applehttp/a.m3u8?uiConfId=%s" % (partner_id, partner_id, entry_id, uiconf_id)
		if debug_MatchMedia: logdata("MatchMedia", "Superliga: Final URL: %s" % manifest_url)
		return str(manifest_url)

	def extract_vbox7_stream(self, url):
		try:
			headers = {
				'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
				'Referer': 'https://www.vbox7.com/',
			}
			if debug_MatchMedia: logdata("MatchMedia", "Vbox7: Processing %s" % url)
			v_id = url.split(':')[-1].split('?')[0]
			api_url = "https://www.vbox7.com/aj/player/item/options?vid=%s" % v_id
			r = requests.get(api_url, headers=headers, timeout=10, verify=False)
			if r.status_code == 200:
				res = r.json()
				options = res.get('options', {})
				hls_api = "https://www.vbox7.com/aj/player/item/options?vid=%s&device=ios" % v_id
				rh = requests.get(hls_api, headers=headers, timeout=10, verify=False)
				if rh.status_code == 200:
					hls_res = rh.json()
					hls_url = hls_res.get('options', {}).get('src', '')
					if hls_url:
						final = hls_url.replace('\\/', '/')
						if final.startswith('//'): final = 'https:' + final
						if '.mpd' in final:
							final = final.replace('.mpd', '.m3u8')
						# Try to find separate audio track in the m3u8 manifest
						try:
							rm = requests.get(final, headers=headers, timeout=10, verify=False)
							if rm.status_code == 200:
								manifest = rm.text
								# Look for EXT-X-MEDIA audio URI
								m_audio = re.search(r'#EXT-X-MEDIA:.*?TYPE=AUDIO.*?URI="([^"]+)"', manifest, re.DOTALL)
								if m_audio:
									audio_uri = m_audio.group(1)
									base_url = final.rsplit('/', 1)[0] + '/'
									if not audio_uri.startswith('http'):
										audio_uri = base_url + audio_uri
									if debug_MatchMedia: logdata("MatchMedia", "Vbox7: Found audio track: %s" % audio_uri)
									final = final + SUBURI + audio_uri
								else:
									# Fallback: try track2 pattern from URL
									base = final.rsplit('/', 1)[0] + '/'
									v_id_part = v_id
									audio_url = base + v_id_part + '_audio.m3u8'
									# Try common vbox7 audio track naming
									for suffix in ['_track2.m3u8', '_audio.m3u8', '_2.m3u8']:
										test_url = base + v_id_part + suffix
										rt = requests.get(test_url, headers=headers, timeout=5, verify=False)
										if rt.status_code == 200:
											if debug_MatchMedia: logdata("MatchMedia", "Vbox7: Found audio fallback: %s" % test_url)
											final = final + SUBURI + test_url
											break
						except Exception as ae:
							if debug_MatchMedia: logdata("MatchMedia", "Vbox7: Audio extract error: %s" % str(ae))
						if debug_MatchMedia: logdata("MatchMedia", "Vbox7: Found Master HLS: %s" % final)
						return final
				stream = options.get('src', '')
				if stream:
					final = stream.replace('\\/', '/')
					if final.startswith('//'): final = 'https:' + final
					if debug_MatchMedia: logdata("MatchMedia", "Vbox7: Found Direct Stream: %s" % final)
					return final
			r_page = requests.get(url, headers=headers, timeout=10, verify=False)
			content = r_page.text
			m_src = re.search(r'video_src["\']?\s*[:=]\s*["\']([^"\']+)["\']', content)
			if m_src:
				final = m_src.group(1).replace('\\/', '/')
				if final.startswith('//'): final = 'https:' + final
				return final
			if debug_MatchMedia: logdata("MatchMedia", "Vbox7: No stream found")
			return None
		except Exception as e:
			if debug_MatchMedia: logdata("MatchMedia", "Vbox7 Error: %s" % str(e))
			return None

	def extract_vsports_stream(self, url):
		try:
			headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)','Referer': 'https://vsports.pt/'}
			r = requests.get(url, headers=headers, timeout=15, verify=False)
			if r.status_code == 200:
				content = r.content.decode('utf-8', 'ignore')
				match = re.search(r'https://vsports.pt/[^/]+/embd/([^"\'>\s?]+)', content)
				if match:
					embed_url = match.group(0)
					r_emb = requests.get(embed_url, headers=headers, timeout=15, verify=False)
					if r_emb.status_code == 200:
						emb_content = r_emb.content.decode('utf-8', 'ignore')
						sources = re.findall(r'(https?://[^"\']+\.(?:mp4|m3u8)(?:\?[^"\']+)?)', emb_content)
						if sources:
							res_tag = str(config.plugins.FootOnSat.maxResolution.value)
							res_keywords = {'37': '1080', '22': '720', '35': '480', '18': '360'}
							target = res_keywords.get(res_tag, '720')
							for s in sources:
								if target in s: return str(s)
							return str(sources[0])
			return None
		except Exception as e:
			if debug_MatchMedia: logdata("MatchMedia", "Exception: %s" % str(e))
			return None

	def extract_twitter_stream(self, url):
		try:
			import urllib3
			urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
		except: pass
		try:
			if '/status/' in url:
				t_id = url.split('/status/')[1].split('/')[0].split('?')[0]
			else:
				t_id = url.split('/')[-1].split('?')[0]
			api_url = "https://api.fxtwitter.com/i/status/%s" % t_id
			if debug_MatchMedia: logdata("MatchMedia", "API URL: %s" % api_url)
			headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}
			r = requests.get(api_url, headers=headers, timeout=15, verify=False)
			if debug_MatchMedia: logdata("MatchMedia", "Status Code: %d" % r.status_code)
			if r.status_code == 200:
				data = r.json()
				tweet = data.get('tweet', {})
				media = tweet.get('media', {})
				videos = media.get('videos', [])
				if videos:
					res_map = {'38': 4096, '37': 1920, '22': 1280, '35': 854, '18': 640, '5': 400, '17': 176}
					target_width = res_map.get(config.plugins.FootOnSat.maxResolution.value, 1280)
					best_link = videos[0].get('url')
					current_best_diff = float('inf')
					for v in videos:
						v_url, v_width = v.get('url'), v.get('width', 0)
						if v_width <= target_width:
							diff = target_width - v_width
							if diff < current_best_diff:
								current_best_diff, best_link = diff, v_url
					if debug_MatchMedia: logdata("MatchMedia", "Stream Found: %s" % str(best_link))
					if not isinstance(best_link, str):
						best_link = best_link.encode('utf-8')
					return best_link
				else:
					if debug_MatchMedia: logdata("MatchMedia", "No videos in media")
			return None
		except Exception as e:
			if debug_MatchMedia: logdata("MatchMedia", "Exception: %s" % str(e))
			return None

	def playback_error(self, failure):
		if hasattr(self, 'wait_dialog') and self.wait_dialog:
			self.wait_dialog.close()
		if debug_MatchMedia: logdata("MatchMedia", "playback_error_raw : %s" % str(failure))
		msg = _("%s") % title184
		self.error_timer = eTimer()
		if DreamOS():
			self.error_timer_conn = self.error_timer.timeout.connect(lambda: self.session.open(MessageBox, msg, MessageBox.TYPE_ERROR, timeout=10))
		else:
			self.error_timer.callback.append(lambda: self.session.open(MessageBox, msg, MessageBox.TYPE_ERROR, timeout=10))
		self.error_timer.start(250, True)


class CustomMediaPlayer(MoviePlayer):
	def __init__(self, session, service, parent):
		MoviePlayer.__init__(self, session, service)
		self.skinName = ['CustomMediaPlayer', 'MoviePlayer']
		self.parent_screen = parent
		self.service = service
		self['actions'] = ActionMap(['ColorActions',
			'SetupActions', 'DirectionActions', 'MovieSelectionActions', 'MediaPlayerActions'],
			{
				'red': self.leavePlayer,
				'cancel': self.leavePlayer,
				'stop': self.leavePlayer
			}, -1)
		
	def leavePlayer(self):
		if debug_MatchMedia: logdata("MatchMedia", "CustomMediaPlayer: leavePlayer")
		self.close()
	
	def leavePlayerOnExit(self):
		if debug_MatchMedia: logdata("MatchMedia", "CustomMediaPlayer: leavePlayerOnExit")
		self.close()
	
	def doEofInternal(self, playing):
		if debug_MatchMedia: logdata("MatchMedia", "CustomMediaPlayer: doEofInternal")
		self.close()

	def close(self):
		if debug_MatchMedia: logdata("MatchMedia", "CustomMediaPlayer: close - cleanup")
		clist = [(_('Yes, and Close'), 'quit')]
		self.session.openWithCallback(self.callbackClose, ChoiceBox, title=_('Stop playing this movie?'), list=clist)

	def callbackClose(self, answer):
		answer = answer and answer[1]
		if debug_MatchMedia: logdata("MatchMedia", "CustomMediaPlayer: callbackClose answer=%s" % str(answer))
		if answer == 'quit':
			self.parent_screen.stopDashAudio()
			MoviePlayer.close(self)


class StandingsScreen(Screen):
	def __init__(self, session, league, url):
		self.session = session
		Screen.__init__(self, session)
		if debug_Standings: logdata("StandingsScreen_init", "Initializing StandingsScreen for league: %s, url: %s" % (league, url))
		self.league = str(league)
		self.url = str(url)
		self.league = str(league).lower()
		if self.league in ("basketball", "euroleague", "nba", "nfl"):
			label_text = "Ties" if self.league in ("nfl") else "Streak"
			self.skin = SKIN_standingsbasketball % label_text
		else:
			self.skin = SKIN_standings
		self["standings_list"] = MenuList([], enableWrapAround=True, content=eListboxPythonMultiContent)
		# FIX for Python 2 eLabel: encode to UTF-8 if not Python 3
		title_text = "%s %s" % (self.league, title185)
		if not PY3:
			title_text = title_text.encode('utf-8')
		self["title"] = Label(_(title_text))
		self["key_red"] = Button(_("%s") % title186)
		self["setupActions"] = ActionMap(["OkCancelActions", "ColorActions"], {
			"ok": self.close,
			"cancel": self.close,
			"red": self.close
		}, -1)
		self.standings_data = []
		self.logo_cache = {}
		self.flags_dir = resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/standings/")
		
		# Define standard headers for both fetching and logo downloading
		self.headers = {
			"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
			"Accept": "application/json, text/plain, */*",
			"Accept-Language": "en-US,en;q=0.9",
			"Accept-Encoding": "gzip, deflate, br",
			"Connection": "keep-alive",
			"Referer": "https://www.sofascore.com/",
			"Origin": "https://www.sofascore.com",
			"X-Requested-With": "XMLHttpRequest",
			"If-None-Match": 'W/"00000000000000000000000000000000-gn"',
			"Sec-Fetch-Dest": "empty",
			"Sec-Fetch-Mode": "cors",
			"Sec-Fetch-Site": "same-site", # same-site for API calls to different subdomain
			"Cache-Control": "max-age=0",
			# Optional: Sec-Ch-Ua-* headers are typically not mandatory but can be added if issues persist
			# "Sec-Ch-Ua-Mobile": "?0", 
		}
		self.headers2 = {
			"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:128.0) Gecko/20100101 Firefox/128.0", # <-- New User-Agent
			"Accept-Language": "en-US,en;q=0.5",
			"Connection": "keep-alive",
			# You should set this to 'https://api.sofascore.com' or remove it entirely
			"Referer": "https://api.sofascore.com/", 
			"Cache-Control": "max-age=0",
		}
		
		# Use onShown to trigger the fetch process
		self.onShown.append(self.fetch_standings)

	def fetch_standings (self):
		source = config.plugins.FootOnSat.source.value
		if debug_Standings:
			logdata("StandingsScreen", "Source: %s" % source)
		fetcher = get_standings_fetcher(source, self, self.league, self.url)
		fetcher.fetch()
		
	def _parse_standings_data(self, raw_json_content):
		standings = []
		api_url = locals().get('api_url', 'N/A')
		
		try:
			# Decode and parse JSON (raw_json_content is bytes from getPage)
			json_data = raw_json_content.decode('utf-8', errors='ignore')
			data = json.loads(json_data)

			if 'standings' not in data or not data['standings']:
				if debug_Standings: logdata("StandingsScreen", "No 'standings' data found in JSON response.")
				self.standings_data = []
				self.display_standings()
				return

			# 4. Extract and process standings data from JSON
			for table in data['standings']:
				
				# Handle Group/Table names (CRITICAL FIX for separation)
				if 'name' in table and table['name']:
					title = "Table %s" % table['name']
					if not PY3:
						title = title.encode('utf-8')
					standings.append(title)
				elif 'groupName' in table and table['groupName']:
					title = "Table %s" % table['groupName']
					if not PY3:
						title = title.encode('utf-8')
					standings.append(title)
		
				if 'rows' not in table:
					continue
					
				for row in table['rows']:
					team_data = row.get('team', {})
					team_name = team_data.get('name', 'Unknown Team')
					team_id = team_data.get('id')
					logo_url = "https://api.sofascore.app/api/v1/team/{}/image".format(team_id) if team_id else ""
					# Extract all required stats directly from the 'row' dictionary
					position = str(row.get('position', 0))
					played = str(row.get('matches', 0))
					wins = str(row.get('wins', 0))
					losses = str(row.get('losses', 0))
					if self.league not in ("basketball", "euroleague", "nba"):
						draws = str(row.get('draws', 0)) if self.league not in ("hockey") else str(row.get('overtimeLosses', 0))
						points = str(row.get('points', 0))
						goals_scored = str(row.get('scoresFor', 0))
						goals_conceded = str(row.get('scoresAgainst', 0))
						goal_diff = str(row.get('scoreDiffFormatted', 0))
					if self.league in ("basketball", "euroleague", "nba", "nfl"):
						# Calculate streak
						streak_val = row.get('streak', 0)
						if isinstance(streak_val, int):
							if streak_val > 0:
								streak = "W%d" % streak_val
							elif streak_val < 0:
								streak = "L%d" % abs(streak_val)
							else:
								streak = "-"
						else:
							streak = str(streak_val) if streak_val else "-"
						if self.league in ("nfl"):
							streak = str(row.get('draws', 0))
						points_for = row.get('scoresFor', 0)
						points_against = row.get('scoresAgainst', 0)
						diff = str(points_for - points_against)
						if played and int(played) > 0:
							pct = "%.3f" % (float(wins) / float(played))
						else:
							pct = ".000"
						standings.append([
							team_name,
							position,
							played,
							wins,
							losses,
							streak,
							diff,
							pct,
							"",
							"",
							logo_url
							])
					else:
						standings.append([
							team_name,
							position,
							played,
							points,
							wins,
							draws,
							losses,
							goals_scored,
							goals_conceded,
							goal_diff,
							logo_url
							])

			self.standings_data = standings
			
			if standings:
				# Call logo download asynchronously and display when done
				deferToThread(self.check_and_download_logos).addCallback(lambda x: self.display_standings())
				return

			self.display_standings()

		except Exception as e:
			if debug_Standings: logdata("StandingsScreen", "Failed to parse JSON for API %s: %s" % (api_url, str(e)))
			#trace_error()
			self.standings_data = []
			self.display_standings()

	def _standing_error_handler(self, failure, url):
		error_message = failure.getErrorMessage()
		if debug_Standings: logdata("StandingsScreen", "Twisted Fetch Error on %s: %s" % (url, error_message))
		self.standings_data = []
		try:
			self.display_standings()
		except (KeyError, AttributeError):
			pass

	def check_and_download_logos(self):
		headers = self.headers.copy() # Use headers from init
		def normalize_name(name):
			"""Smart normalization: remove punctuation, numbers, generic words, and extra spaces."""
			if not name:
				return ""
			name = name.lower()
			# Remove anything in parentheses or brackets (e.g., "(2025)", "[B]")
			name = re.sub(r"[\(\[].*?[\)\]]", "", name)
			# Remove digits
			name = re.sub(r"\d+", "", name)
			# Replace punctuation with space
			name = re.sub(r"[.,\-'/]", " ", name)
			# Remove common generic football words automatically
			generic_words = r"\b(fc|ac|sc|club|sport|cf|f c|a c|s v|team|association|athletic|united|city|real|atl[eé]tico|gmbh)\b"
			name = re.sub(generic_words, "", name)
			# Remove extra spaces
			name = ' '.join(name.split())
			return name

		def download_and_save_logo(team_name, logo_url, headers, league):
			# Check for generic "no-logo" URLs and placeholders
			if not logo_url or logo_url.endswith("/blank.gif") or 'placeholder' in logo_url or logo_url.endswith("/no-logo.gif"):
				return False

			team_filename = sanitize_team_name(team_name)

			# The final target path is ALWAYS .png (what the E2 interface expects)
			filename_png = resolveFilename(SCOPE_PLUGINS,"Extensions/FootOnSat/assets/standings/{}.png".format(team_filename))

			# Check if PNG version exists
			if exists(filename_png):
				return True

			# Determine file extension from URL (used for temp filename)
			ext = ".gif" if logo_url.lower().endswith(".gif") else (".png" if logo_url.lower().endswith(".png") else ".jpg")
			
			# Temporary file path for raw download (using .temp_raw for safety)
			temp_file = join("/tmp", "{}.temp_raw".format(team_filename))
			# Temporary path for PIL output
			final_temp_png = join("/tmp", "{}.temp_png".format(team_filename))
			
			success = False
			temp_files_to_clean = [temp_file, final_temp_png] # List all files to clean up

			# Use the proven working User-Agent (Bytes for Twisted, must be string for Requests)
			AGENT = b'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/117.0.0.0 Safari/537.36'
			AGENT_STR = AGENT.decode('utf-8', 'ignore')

			try:
				cookie_file = "/tmp/ss_cf_cookies.txt"
				cmd = [
					"/usr/bin/curl_chrome150", "-s", "-L", "-k",
					"--max-time", "15",
					"-b", cookie_file,
					"-H", "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36",
					"-H", "Referer: https://www.sofascore.com/",
					"-H", "Origin: https://www.sofascore.com",
					"-H", "Accept: image/avif,image/webp,image/apng,image/svg+xml,image/*;q=0.8",
					logo_url
				]
				
				if debug_Standings: 
					logdata("Logos", "Executing curl for '%s'" % logo_url)
				
				try:
					data = subprocess.check_output(cmd, stderr=subprocess.PIPE)
				except subprocess.CalledProcessError as e:
					data = b""
					
				# Fallback to requests if curl fails
				if not data or len(data) < 100:
					if debug_Standings: 
						logdata("Logos", "Curl failed for '%s', trying requests fallback..." % team_name)
					try:
						req_headers = {
							'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36',
							'Referer': 'https://www.sofascore.com/',
							'Origin': 'https://www.sofascore.com'
						}
						r = requests.get(logo_url, headers=req_headers, timeout=10, verify=False)
						if r.status_code == 200:
							data = r.content
					except Exception:
						pass
						
				if not data or len(data) < 100:
					if debug_Standings: logdata("Logos", "Empty or too small response for logo: %s (Len: %d)" % (team_name, len(data) if data else 0))
					return False
				
				if not (data.startswith(b'\x89PNG') or data.startswith(b'\xff\xd8') or data.startswith(b'GIF') or data.startswith(b'RIFF')):
					if debug_Standings: logdata("Logos", "ERROR: Downloaded content for '%s' is not an image. Preview: %s" % (team_name, data[:50]))
					return False
					
				with open(temp_file, "wb") as f:
					f.write(data)

				success = False
				if ext == ".png":
					# If already PNG, just copy the file from /tmp to the final .png path
					shutil.copyfile(temp_file, filename_png)
					if debug_Standings: logdata("Logos", "Successfully saved PNG logo for '%s'." % team_name)
					success = True
				elif PIL_AVAILABLE:
					# --- PIL CONVERSION LOGIC ---
					try:
						img = Image.open(temp_file)
						if debug_Standings: logdata("img", "Downloading logo for '%s'" % img)
						
						if img.size[0] < 10 or img.size[1] < 10:
							if debug_Standings: logdata("Logos", "Rejected tiny/blank logo for '%s' (Size: %dx%d)" % (team_name, img.size[0], img.size[1]))
							return False

						# Handle potential transparent GIF/JPG by converting to RGBA
						if img.mode not in ('RGB', 'RGBA'):
							img = img.convert('RGBA')

						img.save(filename_png, 'PNG')
						if debug_Standings: logdata("Logos", "Converted and saved %s logo for '%s' to PNG via PIL." % (ext[1:].upper(), team_name))
						success = True
					except Exception as e:
						if debug_Standings: logdata("Logos", "PIL conversion FAILED for %s: %s" % (team_name, str(e)))
						#trace_error() # Include trace for better debugging
						# Fallback to simple copy if PIL fails (e.g., corrupted file)
						shutil.copyfile(temp_file, filename_png)
						success = True # Still logged as found
				else:
					# --- NO PIL FALLBACK (Will cause display error) ---
					if debug_Standings: logdata("Logos", "WARNING: PIL not available, saving raw %s data as PNG file for '%s'." % (ext[1:].upper(), team_name))
					shutil.copyfile(temp_file, filename_png)
					success = True

				# Clean up the temporary file
				if exists(temp_file):
					os.remove(temp_file)

				return success
					
			except Exception as e:
				if debug_Standings: logdata("Logos", "Failed to download/process logo for %s: %s" % (team_name, str(e)))
				#trace_error()
				return False
			finally:
				# Ensure cleanup regardless of success/failure
				if exists(temp_file):
					os.remove(temp_file)

		if debug_Standings: logdata("Logos", "Starting check for league: %s" % self.league)

		# Ensure standings folder exists
		standings_dir = resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/standings/")
		if not exists(standings_dir):
			try:
				os.makedirs(standings_dir)
				if debug_Standings: logdata("Logos", "Created standings folder: %s" % standings_dir)
			except Exception as e:
				if debug_Standings: logdata("Logos", "Failed to create standings folder %s: %s" % (standings_dir, str(e)))
				return

		# Get list of teams and their primary logo URLs from fetch_standings
		teams_to_process = []
		for item in self.standings_data:
			# CRITICAL FIX: The item must have 11 elements now (index 10 is the logo URL)
			if isinstance(item, list) and len(item) >= 11: 
				original_name = item[0]
				# FIX: logo_url is at index 10 (the last element)
				logo_url = item[10] 
				
				# Store both the original name (for display/saving) and the normalized name (for matching)
				standardized_name = normalize_name(original_name)
				teams_to_process.append({
					"name": standardized_name,
					"original_name": original_name,
					"url": logo_url,
					"found": False
				})

		logos_found = 0
		total_teams = len(teams_to_process)

		# -------------------------------------------------------------------
		# --- PHASE 1: DIRECT DOWNLOAD FROM SOFASCORE (PRIMARY SOURCE) ---
		# -------------------------------------------------------------------
		
		# We must perform the direct SofaScore download here to honor your request 
		# for strict priority and to fix the logical error at the start of the function.
		
		for team_info in teams_to_process:
			team_filename = sanitize_team_name(team_info["original_name"])
			filename_png = resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/standings/{}.png".format(team_filename))
			
			# Check if a PNG already exists
			if exists(filename_png):
				team_info["found"] = True
				logos_found += 1
				continue
				
			if team_info["url"]:
				absolute_url = team_info["url"]
				
				# Add delay to prevent Cloudflare Rate Limiting
				time.sleep(0.3)
				
				# Use the actual download function we defined above
				if download_and_save_logo(team_info["original_name"], absolute_url, headers, self.league):
					team_info["found"] = True
					logos_found += 1
		
		# -------------------------------------------------------------------
		# --- PHASE 2: WORLDFOOTBALL FALLBACK (ONLY for missing logos) ---
		# -------------------------------------------------------------------
		if logos_found < total_teams:
			primary_backup_url = log_urls.get(self.league)
			if primary_backup_url:
				if debug_Standings: logdata("Logos", "Phase 2 (Worldfootball): Scraping primary backup site (%s) for missing logos..." % primary_backup_url)
				try:
					missing_logos = any(not team["found"] for team in teams_to_process)
					if missing_logos:
						# Use general headers for HTML scrape
						html_headers = self.headers2.copy()
						html_headers["Accept"] = "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8"
						try:
							html_headers["Referer"] = "http://www.google.com/"
						except Exception as e:
							html_headers["Referer"] = "https://www.google.com/"
						html_headers["Upgrade-Insecure-Requests"] = "1"

						try:
							cmd = [
								"/usr/bin/curl_chrome150", "-s", "-L", "-k",
								"--max-time", "15",
								"-H", "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
								primary_backup_url
							]
							html = subprocess.check_output(cmd, stderr=subprocess.PIPE)
							if PY3:
								html = html.decode("utf-8", errors="ignore")
						except Exception as e:
							if debug_Standings: logdata("Logos", "Curl HTML fetch failed: %s" % str(e))
							html = ""
						
						soup = BeautifulSoup(html, "html.parser")
						# Look for img tags
						imgs = soup.find_all("img")

						# Prepare a map from normalized scraped name to the original raw scraped name
						normalized_title_map = {}
						normalized_targets = []
						for img in imgs:
							raw_title = img.get("title") or img.get("alt")
							if raw_title:
								normalized = normalize_name(raw_title)
								# Store a unique map entry: normalized -> raw title
								if normalized not in normalized_title_map:
									normalized_title_map[normalized] = raw_title
									normalized_targets.append(normalized)

						for team_info in teams_to_process:
							if team_info["found"]:
								continue

							# Use the pre-normalized name for matching
							team_to_search = team_info["name"]

							# Fuzzy match against the normalized scraped titles
							team_match = difflib.get_close_matches(team_to_search, normalized_targets, n=1, cutoff=0.75)
							
							if debug_Standings: logdata("Logos", "Phase 2 Fuzzy Search for: '%s' (Normalized: '%s'). Match: %s" % (team_info["original_name"], team_to_search, team_match))

							if team_match:
								normalized_matched_title = team_match[0]
								original_title = normalized_title_map.get(normalized_matched_title) # Get the raw title
								img_tag = next((img for img in imgs if (img.get("title") == original_title or img.get("alt") == original_title) and img.get("src")), None)
								
								if img_tag:
									# Worldfootball uses relative paths, so join with the base URL
									logo_src = img_tag.get("src").split("?")[0]
									logo_url = compat_urljoin(primary_backup_url, logo_src)
									
									# Use the original name for logging and saving
									if download_and_save_logo(team_info["original_name"], logo_url, headers, self.league):
										team_info["found"] = True
										logos_found += 1 # Critical counter update
										if debug_Standings: logdata("Logos", "Found logo for '%s' using match to '%s' (worldfootball)." % (team_info["original_name"], original_title))

				except Exception as e:
					if debug_Standings: logdata("Logos", "Error fetching from primary backup site %s -> %s" % (primary_backup_url, str(e)))
					pass
		
		# Final log of any still missing teams
		if debug_Standings:
			for team_info in teams_to_process:
				if not team_info["found"]:
					logdata("Logos", "MISSING FINAL logo for team: '%s'" % team_info["original_name"])

		#if debug_Standings: logdata("Logos", "Completed check_and_download_logos(), total logos found: %d" % logos_found)


	def display_standings(self):
		gList = []

		# Determine ITEM_HEIGHT based on resolution (used multiple times)
		ITEM_HEIGHT = 65 if isFHD() else 85

		self["standings_list"].l.setItemHeight(ITEM_HEIGHT)
		if isUHD():
			self["standings_list"].l.setFont(0, gFont('FootFont', 40))
		else:
			self["standings_list"].l.setFont(0, gFont('FootFont', 28))

		club_idx = 1  # numbering for clubs only

		for standing in self.standings_data:
			if isinstance(standing, str) and standing.startswith("Table "):
				club_idx = 1  # reset numbering for new table
				if isFHD():
					res = [ITEM_HEIGHT, MultiContentEntryText(pos=(450, 0), size=(960, ITEM_HEIGHT), font=0,
												 flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str(standing))]
				else: # UHD skins
					res = [ITEM_HEIGHT, MultiContentEntryText(pos=(0, 0), size=(2428, ITEM_HEIGHT), font=0,
												 flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str(standing))]
				gList.append(res)
				continue


			if self.league in ("basketball", "euroleague", "nba", "nfl"):
				wins = standing[3]
				losses = standing[4]
				raw_diff = standing[6]
				pct = standing[7]
				streak = standing[5]
				diff_int = int(raw_diff) if raw_diff not in (None, "", "-") else 0
				diff = "+{}".format(diff_int) if diff_int > 0 else str(diff_int)
			else:
				wins = standing[4]
				losses = standing[6]
				goals_scored = standing[7]
				goals_conceded = standing[8]
				goal_diff = standing[9]
			team = standing[0]
			position = standing[1]
			played = standing[2]
			points = standing[3]
			draws = standing[5]
			logo_url = standing[10]

			# --- LOGO SIZE AND POSITIONING ---
			if isFHD():
				LOGO_SIZE_H = 50
				LOGO_Y_POS = 8
				LOGO_X_POS = 85
				TEAM_NAME_X_POS = 160
				TEXT_Y_OFFSET = 0  # No offset needed for 1920
			else:  # 2560
				LOGO_SIZE_H = 60
				LOGO_Y_POS = int((ITEM_HEIGHT - LOGO_SIZE_H) / 2)  # Recalculate to center vertically
				LOGO_X_POS = 95
				TEAM_NAME_X_POS = 220
				TEXT_Y_OFFSET = LOGO_Y_POS  # Align text with logo vertical position

			res = [ITEM_HEIGHT]
			# Number
			if isFHD():
				res.append(MultiContentEntryText(pos=(20, 0), size=(50, ITEM_HEIGHT), font=0,
												 flags=RT_HALIGN_CENTER | RT_VALIGN_CENTER, text=str(club_idx)))
			else:  # 2560
				res.append(MultiContentEntryText(pos=(0, 0), size=(70, ITEM_HEIGHT), font=0,
												 flags=RT_HALIGN_CENTER | RT_VALIGN_CENTER, text=str(club_idx)))
			club_idx += 1

			# logo using file path
			flagteam_png = resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/standings/{}.png".format(sanitize_team_name(team)))
			if self.league in ("basketball", "euroleague", "nba", "nfl"): # This for basketball, nba and nfl option codes only
				if isFHD():
					if exists(flagteam_png):
						if PY3:
							res.append(MultiContentEntryPixmapAlphaBlend(pos=(LOGO_X_POS, LOGO_Y_POS), size=(LOGO_SIZE_H, LOGO_SIZE_H),
													png=loadPNG(flagteam_png), flags=BT_SCALE))
						else: # DreamOS
							res.append(MultiContentEntryPixmapAlphaBlend(pos=(LOGO_X_POS, LOGO_Y_POS), size=(LOGO_SIZE_H, LOGO_SIZE_H),
													png=loadPNG(flagteam_png)))
					# team name - increased width for better display
					res.append(MultiContentEntryText(pos=(TEAM_NAME_X_POS, 0), size=(400, ITEM_HEIGHT), font=0,
											flags=RT_VALIGN_CENTER | RT_HALIGN_LEFT, text=str(team or "")))
					# matches played - aligned with "Played" header
					res.append(MultiContentEntryText(pos=(553, 0), size=(80, ITEM_HEIGHT), font=0,
											flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str(played or "")))
					# wins - aligned with "Wins" header
					res.append(MultiContentEntryText(pos=(745, 0), size=(80, ITEM_HEIGHT), font=0,
											flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str(wins or "")))
					# losses - aligned with "Losses" header
					res.append(MultiContentEntryText(pos=(957, 0), size=(80, ITEM_HEIGHT), font=0,
											flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str(losses or "")))
					# Streak - aligned with "Streak" header
					res.append(MultiContentEntryText(pos=(1138, 0), size=(80, LOGO_SIZE_H), font=0,
											flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str(streak or "")))
					# Difference (DIFF) - CORRETO: +24, -6
					res.append(MultiContentEntryText(pos=(1340, 0), size=(80, ITEM_HEIGHT), font=0,
											flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str(diff or "")))
					# Win Percentage (PCT)
					res.append(MultiContentEntryText(pos=(1570, 0), size=(80, ITEM_HEIGHT), font=0,
											flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str(pct or "")))
				else: # UHD skins (2560)
					if exists(flagteam_png):
						if PY3:
							res.append(MultiContentEntryPixmapAlphaBlend(pos=(LOGO_X_POS, LOGO_Y_POS), size=(LOGO_SIZE_H, LOGO_SIZE_H),
												png=loadPNG(flagteam_png), flags=BT_SCALE))
						else: # DreamOS
							res.append(MultiContentEntryPixmapAlphaBlend(pos=(LOGO_X_POS, LOGO_Y_POS), size=(LOGO_SIZE_H, LOGO_SIZE_H),
												png=loadPNG(flagteam_png)))
					# team name - increased width for better display
					res.append(MultiContentEntryText(pos=(200, 0), size=(600, ITEM_HEIGHT), font=0,
											flags=RT_VALIGN_CENTER | RT_HALIGN_LEFT, text=str(team or "")))
					# matches played - aligned with "Played" header
					res.append(MultiContentEntryText(pos=(670, 10), size=(300, LOGO_SIZE_H), font=0,
											flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str(played or "")))
					# wins - aligned with "Wins" header
					res.append(MultiContentEntryText(pos=(970, 10), size=(260, LOGO_SIZE_H), font=0,
											flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str(wins or "")))
					# losses - aligned with "Losses" header
					res.append(MultiContentEntryText(pos=(1270, 10), size=(260, LOGO_SIZE_H), font=0,
											flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str(losses or "")))
					# Streak - aligned with "Streak" header
					res.append(MultiContentEntryText(pos=(1570, 10), size=(260, LOGO_SIZE_H), font=0,
											flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str(streak or "")))
					# Difference (DIFF) - CORRETO: +24, -6
					res.append(MultiContentEntryText(pos=(1870, 10), size=(260, LOGO_SIZE_H), font=0,
											flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str(diff or "")))
					# Win Percentage (PCT)
					res.append(MultiContentEntryText(pos=(2170, 10), size=(260, LOGO_SIZE_H), font=0,
											flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str(pct or "")))
			else:
				if isFHD():
					if exists(flagteam_png):
						if PY3:
							res.append(MultiContentEntryPixmapAlphaBlend(pos=(LOGO_X_POS, LOGO_Y_POS), size=(LOGO_SIZE_H, LOGO_SIZE_H),
													png=loadPNG(flagteam_png), flags=BT_SCALE))
						else: # DreamOS
							res.append(MultiContentEntryPixmapAlphaBlend(pos=(LOGO_X_POS, LOGO_Y_POS), size=(LOGO_SIZE_H, LOGO_SIZE_H),
													png=loadPNG(flagteam_png)))
					# team name - increased width for better display
					res.append(MultiContentEntryText(pos=(TEAM_NAME_X_POS, 0), size=(400, ITEM_HEIGHT), font=0,
											flags=RT_VALIGN_CENTER | RT_HALIGN_LEFT, text=str(team or "")))
					# matches played - aligned with "Played" header
					res.append(MultiContentEntryText(pos=(553, 0), size=(80, ITEM_HEIGHT), font=0,
											flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str(played or "")))
					# points - aligned with "Points" header
					res.append(MultiContentEntryText(pos=(708, 0), size=(80, ITEM_HEIGHT), font=0,
											flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str(points or "")))
					# wins - aligned with "Wins" header
					res.append(MultiContentEntryText(pos=(852, 0), size=(80, ITEM_HEIGHT), font=0,
											flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str(wins or "")))
					# draws - aligned with "Draws" header
					res.append(MultiContentEntryText(pos=(997, 0), size=(80, ITEM_HEIGHT), font=0,
											flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str(draws or "")))
					# losses - aligned with "Losses" header
					res.append(MultiContentEntryText(pos=(1152, 0), size=(80, ITEM_HEIGHT), font=0,
											flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str(losses or "")))
					# goals scored - aligned with "Goals Scored" header
					res.append(MultiContentEntryText(pos=(1342, 0), size=(80, ITEM_HEIGHT), font=0,
											flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str(goals_scored or "")))
					# goals conceded - aligned with "Conceded" header
					res.append(MultiContentEntryText(pos=(1520, 0), size=(80, ITEM_HEIGHT), font=0,
											flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str(goals_conceded or "")))
					# goal diff - aligned with "Difference" header
					res.append(MultiContentEntryText(pos=(1680, 0), size=(80, ITEM_HEIGHT), font=0,
											flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str(goal_diff or "")))
				else: # UHD skins (2560)
					if exists(flagteam_png):
						if PY3:
							res.append(MultiContentEntryPixmapAlphaBlend(pos=(LOGO_X_POS, LOGO_Y_POS), size=(LOGO_SIZE_H, LOGO_SIZE_H),
				                                                       png=loadPNG(flagteam_png), flags=BT_SCALE))
						else: # DreamOS
							res.append(MultiContentEntryPixmapAlphaBlend(pos=(LOGO_X_POS, LOGO_Y_POS), size=(LOGO_SIZE_H, LOGO_SIZE_H),
				                                                       png=loadPNG(flagteam_png)))
					# team name - increased width for better display
					res.append(MultiContentEntryText(pos=(200, 10), size=(550, LOGO_SIZE_H), font=0,
											flags=RT_VALIGN_CENTER | RT_HALIGN_LEFT, text=str(team or "")))
					# matches played - aligned with "Played" header
					res.append(MultiContentEntryText(pos=(630, 10), size=(140, LOGO_SIZE_H), font=0,
											flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str(played or "")))
					# points - aligned with "Points" header
					res.append(MultiContentEntryText(pos=(880, 10), size=(140, LOGO_SIZE_H), font=0,
											flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str(points or "")))
					# wins - aligned with "Wins" header
					res.append(MultiContentEntryText(pos=(1120, 10), size=(140, LOGO_SIZE_H), font=0,
											flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str(wins or "")))
					# draws - aligned with "Draws" header
					res.append(MultiContentEntryText(pos=(1375, 10), size=(140, LOGO_SIZE_H), font=0,
											flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str(draws or "")))
					# losses - aligned with "Losses" header
					res.append(MultiContentEntryText(pos=(1610, 10), size=(140, LOGO_SIZE_H), font=0,
											flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str(losses or "")))
					# goals scored - aligned with "Goals Scored" header
					res.append(MultiContentEntryText(pos=(1865, 10), size=(140, LOGO_SIZE_H), font=0,
											flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str(goals_scored or "")))
					# goals conceded - aligned with "Conceded" header
					res.append(MultiContentEntryText(pos=(2075, 10), size=(140, LOGO_SIZE_H), font=0,
											flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str(goals_conceded or "")))
					# goal diff - aligned with "Difference" header
					res.append(MultiContentEntryText(pos=(2265, 10), size=(140, LOGO_SIZE_H), font=0,
											flags=RT_VALIGN_CENTER | RT_HALIGN_CENTER, text=str(goal_diff or "")))
			gList.append(res)

		self["standings_list"].setList(gList)
		if not self.standings_data:
			#logdata("display_standings", "No standings data, showing MessageBox")
			self.session.openWithCallback(self.close, MessageBox, title187, MessageBox.TYPE_INFO, timeout=10)
		else:
			#logdata("display_standings", "Displaying standings, total entries: %d" % len(gList))
			pass


class FootOnSatNotif:
	def __init__(self):
		self.dialog = None

	def startNotif(self, session):
		self.dialog = session.instantiateDialog(FootOnsatNotifScreen)


FootOnSatNotifDialog = FootOnSatNotif()


class _LiveEventsDummyScreen:
	def __init__(self):
		self.incidents = []
		self.received_data = False
		self.incidents_received = False
		self.event = {}
		self.deferred = Deferred()
		self.timeout_call = None

	def finish(self):
		if self.timeout_call is not None:
			try:
				if self.timeout_call.active():
					self.timeout_call.cancel()
			except Exception:
				pass
			self.timeout_call = None

		if not self.deferred.called:
			self.deferred.callback(None)

	def process_data(self, data):
		if isinstance(data, (list, tuple)):
			incidents_data = data[0] if len(data) > 0 and isinstance(data[0], dict) else {}
			event_data = data[1] if len(data) > 1 and isinstance(data[1], dict) else {}

			self.incidents_received = (
				isinstance(incidents_data, dict) and
				'incidents' in incidents_data
			)

			self.incidents = incidents_data.get('incidents', [])
			self.event = event_data.get('event', {})
			self.received_data = self.incidents_received or bool(self.event)

		self.finish()


class FootOnsatNotifScreen(Screen):
	def __init__(self, session):
		Screen.__init__(self, session)
		self.skin = SKIN_FootOnsatNotif
		if debug_Notif: logdata("NotifScreen", "Initializing NotifScreen")
		# Ensure table exists even if main window is not opened
		try:
			with connect(join(PLUGINPATH, "db/footonsat.db")) as conn:
				cur = conn.cursor()
				cur.execute('CREATE TABLE IF NOT EXISTS LIVE_NOTIF (MATCH TEXT primary key , COMPET TEXT , DATE TEXT , TEAM1_FLAG TEXT , TEAM2_FLAG TEXT , FIRST_NOTIF TEXT , FIRST_NOTIF_STATUS TEXT , LIVE_NOTIF_STATUS TEXT,MESSAGE TEXT, EVENT_ID TEXT, EVENT_SOURCE TEXT)')
				try:
					cur.execute("ALTER TABLE LIVE_NOTIF ADD COLUMN EVENT_SOURCE TEXT")
				except:
					pass
				cur.execute('CREATE TABLE IF NOT EXISTS zap_channels (match TEXT primary key, ref TEXT)')
				conn.commit()
		except Exception as e:
			if debug_Notif: logdata("NotifScreen", "DB Init Error: %s" % str(e))
		self['match'] = Label()
		self['message'] = Label()
		self['compet'] = Pixmap()
		self['flag1'] = Pixmap()
		self['flag2'] = Pixmap()
		self['live'] = Pixmap()
		self.container = eConsoleAppContainer()
		self.FootOnsatTimer = eTimer()
		try:
			self.FootOnsatTimer.timeout.get().append(self.checkforNotif)
		except:
			self.FootOnsatTimer_conn = self.FootOnsatTimer.timeout.connect(self.checkforNotif)
		#self.FootOnsatTimer.start(15000)
		# CRITICAL FIX: Reduce check interval to 1 second for near-exact timing
		self.FootOnsatTimer.start(1000)
		self.onhideTimer = eTimer()
		try:
			# CRITICAL CHANGE: Handler now points to the queue processor
			self.onhideTimer.timeout.get().append(self._display_next_in_queue)
		except:
			self.onhideTimer_conn = self.onhideTimer.timeout.connect(self._display_next_in_queue)
			
		# --- ADDED STATE FOR SEQUENTIAL DISPLAY AND BUG FIX ---
		self.matches_queue = []
		self.is_displaying = False
		self.is_checking = False
		self.woken_up_matches = set()

		# --- LIVE EVENTS NOTIFICATIONS ---
		self.notified_events = set()
		self.initialized_matches = set()
		self.active_live_matches = set()
		self.is_fetching_events = False
		self.live_debug_state = {}
		self.match_debug_seen = set()
		self.LiveEventsTimer = eTimer()
		try:
			self.LiveEventsTimer.timeout.get().append(self._check_live_events_timer)
		except:
			self.LiveEventsTimer_conn = self.LiveEventsTimer.timeout.connect(self._check_live_events_timer)
		self.LiveEventsTimer.start(10000) # Check every 10 seconds

	def _log_live_debug_once(self, key, state, message):
		if not debug_Notif:
			return
		if self.live_debug_state.get(key) != state:
			logdata("NotifScreen", message)
			self.live_debug_state[key] = state

	def _log_match_debug_once(self, match, category, message, key):
		if not config.plugins.FootOnSat.debug_Notif.value:
			return

		seen_key = (match, repr(key))
		if seen_key in self.match_debug_seen:
			return

		self.match_debug_seen.add(seen_key)
		write_match_log(match, category, message)

	def _update_display_only(self, match, compet, team1, team2, message=None, allow_zap=True, event_type=None):
		if not self.instance:
			return
		
		# 1. Handle non-breaking space (Py2/3 safe)
		try:
			normalized_search_key = match.replace(u'\xa0', u' ')
		except:
			normalized_search_key = match.replace('\xa0', ' ')
			
		# 2. Collapse all sequences of whitespace to a single space, strip edges, then remove ALL spaces
		normalized_search_key = re.sub(r'\s+', ' ', normalized_search_key).strip()
		normalized_search_key = normalized_search_key.replace(' ', '') # REMOVE ALL SPACES to match the saved key
		# END FIX
		
		# Initialize zap_ref outside try block for scope
		zap_ref = None
		
		# Only perform lookup if Zap is enabled by config AND the stage allows it
		zap_enabled_by_config = config.plugins.FootOnSat.notify_zap.value in ("1", "2")
		zap_allowed = zap_enabled_by_config and allow_zap 

		if zap_allowed:
			try:
				# FIX! Use 'with' here to ensure the connection is closed
				with connect(join(PLUGINPATH, "db/footonsat.db")) as conn:
					c = conn.cursor()
					
					# Search for the fully normalized key (which has no spaces)
					c.execute("SELECT ref FROM zap_channels WHERE match = ?", (normalized_search_key,))
					row = c.fetchone()
				# 'conn.close()' is now called automatically
				
				if row and row[0]:
					zap_ref = eServiceReference(str(row[0]))
					if debug_Notif: logdata("ZAP_DEBUG", "ZAP BY REFERENCE FOUND → %s (%s)" % (zap_ref.getName(), row[0]))
				else:
					if debug_Notif: logdata("ZAP_DEBUG", "No zap ref found (Search key: '%s')" % normalized_search_key)
					pass
			except Exception as e:
				if debug_Notif: logdata("ZAP_DEBUG", "ZAP LOOKUP ERROR: %s" % str(e))
				zap_ref = None # Ensure it is None on error

		# 🔥 CORRECTED FEATURE LOGIC START
		
		if config.plugins.FootOnSat.notify_zap.value == "2":
			# Case: Zap Only mode. Must suppress notification by NOT calling _do_actual_display.
			if zap_ref:
				# Zap channel found: Execute Zap immediately with sound.
				if debug_zap: logdata("Notification", "Zap Only mode: Executing Zap to %s" % str(zap_ref))
				self._play_tone(event_type) 
				time.sleep(2.0)
				InfoBar.instance.session.nav.playService(zap_ref)
				InfoBar.instance.servicelist.addToHistory(zap_ref)
			else:
				# No Zap channel found: Do nothing. (NO ACTION, NO SOUND)
				if debug_zap: logdata("Notification", "Zap Only mode: No zap channel found, skipping.")
				pass
			
			# Notification is suppressed: Manually advance queue and RETURN
			self._display_next_in_queue()
			return # Exit to prevent calling _do_actual_display
		
		# Default path (Option "1" or Zap disabled): Proceed to display the notification
		self._do_actual_display(match, compet, team1, team2, message, zap_ref=zap_ref, event_type=event_type)

	def _do_actual_display(self, match, compet, team1, team2, message=None, zap_ref=None, event_type=None):
		"""Show notification popup and execute Zap AFTER a 2.0s delay if a channel is found."""
		if not self.instance:
			return

		if message:
			if debug_Notif: logdata("ZAP_DEBUG", "Message: %s" % message)
			pass

		self['match'].setText(str(match))
		if message:
			self['live'].hide()
			self['message'].setText(str(message))
		else:
			self['live'].show()
			self['message'].setText("")

		banner = FootOnSat.setCompet(str(compet).lower())
		if banner:
			self['compet'].instance.setPixmapFromFile(banner)

		flag1 = resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/flags/%s.png" % team1)
		flag2 = resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/flags/%s.png" % team2)
		default_flag = resolveFilename(SCOPE_PLUGINS, "Extensions/FootOnSat/assets/flags/default.png")

		self['flag1'].instance.setPixmapFromFile(str(flag1 if fileExists(flag1) else default_flag))
		self['flag2'].instance.setPixmapFromFile(str(flag2 if fileExists(flag2) else default_flag))

		# Play sound now, tied to the notification display (Option "1")
		self._play_tone(event_type) 

		FootOnSatNotifDialog.dialog.show()

		write_match_log(
			match,
			"NOTIFICATION_DISPLAYED",
			"Message=%s | EventType=%s" % (message, event_type)
		)
		
		# Perform the Zap and Delay HERE for option "1"
		if zap_ref:
			try:
				# 👇 DELAY HERE to let the user see/hear the notification FIRST
				time.sleep(2.0)
				InfoBar.instance.session.nav.playService(zap_ref)
				InfoBar.instance.servicelist.addToHistory(zap_ref)
				if debug_Notif: logdata("ZAP_DEBUG", "playService called — channel switching...")
			except Exception as e:
				if debug_Notif: logdata("ZAP_DEBUG", "ZAP EXECUTION ERROR: %s" % str(e))
				pass
		else:
			if debug_Notif: logdata("ZAP_DEBUG", "Zap not required.")
			pass

	def _display_next_in_queue(self):
		"""Pulls the next match from the queue, displays it, and schedules the next display or hides the dialog."""
		
		self.onhideTimer.stop() 
		
		if not self.matches_queue:
			# Queue is empty: End of sequence, hide the dialog.
			self.hideNotif() 
			return

		# Get the next match to display
		match_data = self.matches_queue.pop(0)
		allow_zap = match_data.get('allow_zap', True)
		event_type = match_data.get('event_type')

		# Display the current match info 
		self._update_display_only(
			match_data['match'], 
			match_data['compet'], 
			match_data['team1'], 
			match_data['team2'], 
			match_data['message'],
			allow_zap=allow_zap,
			event_type=event_type
		)
		
		COMPENSATION_MS = 3000
		notification_seconds = config.plugins.FootOnSat.notiftime.value
		notification_milliseconds = notification_seconds * 1000
		compensated_milliseconds = notification_milliseconds + COMPENSATION_MS
		if compensated_milliseconds < 1000:
			compensated_milliseconds = 1000
		if self.matches_queue:
			# Start timer with compensated value
			self.onhideTimer.start(compensated_milliseconds)
		else:
			# Start final timer with compensated value
			self.onhideTimer.start(compensated_milliseconds)

	def _play_tone(self, event_type=None):
		from .launcher import MenuFootOnSat		
		tone_file = MenuFootOnSat.getToneFile()
		if event_type:
			try:
				selected_path = config.plugins.FootOnSat.devicepath.value
				normalized_path = os.path.normpath(selected_path)
				if normalized_path == "/etc/enigma2/footonsat" or normalized_path.endswith("/footonsat"):
					data_dir = normalized_path
				else:
					data_dir = os.path.join(normalized_path, "footonsat")
				config_file = os.path.join(data_dir, "sounds.json")
				
				if exists(config_file):
					if PY3:
						f = open(config_file, 'r')
					else:
						import io
						f = io.open(config_file, 'r', encoding='utf-8')
						
					with f:
						s_data = json.load(f)
						if event_type in s_data:
							custom_path = s_data[event_type]
							if custom_path and custom_path != title379 and exists(custom_path):
								tone_file = custom_path
			except Exception:
				pass
				
		try:
			if not PY3 and isinstance(tone_file, unicode):
				tone_file = tone_file.encode('utf-8', 'ignore')
			elif not isinstance(tone_file, str):
				tone_file = str(tone_file)
		except:
			tone_file = str(tone_file)
			
		is_mp3 = tone_file.lower().endswith('.mp3')
		
		if is_mp3:
			devnull_in = open(os.devnull, 'r')
			devnull_out = open(os.devnull, 'w')
			try:
				process = subprocess.Popen(
					[
						"gst-launch-1.0", "-q",
						"filesrc", "location=%s" % tone_file,
						"!", "decodebin",
						"!", "audioconvert",
						"!", "audioresample",
						"!", "alsasink"
					],
					stdin=devnull_in,
					stdout=devnull_out,
					stderr=devnull_out,
					close_fds=True
				)
				if debug_Notif:
					logdata("FootOnSatNotif", "MP3 started: %s PID=%s" % (tone_file, process.pid))
			except Exception as e:
				if debug_Notif:
					logdata("FootOnSatNotif", "MP3 playback error: %s" % str(e))
			finally:
				devnull_in.close()
				devnull_out.close()
		else:
			if exists("/usr/bin/aplay"):
				os.system('aplay "%s" &' % tone_file)
			elif exists("/usr/bin/gst-launch-1.0"):
				os.system('(gst-launch-1.0 -q --no-fault filesrc location="%s" ! wavparse ! audioconvert ! audioresample ! alsasink > /dev/null 2>&1 &) &' % tone_file)
			else:
				if debug_Notif: logdata("FootOnSatNotif", "No WAV player found (aplay).")

	def _start_sequential_display(self):
		"""Starts the sequential display process if not already running."""
		if self.is_displaying:
			return

		self.is_displaying = True
		# Sound logic has been MOVED to _play_tone() and is called when action is confirmed.
			
		# Start the sequential timer to immediately process the first item
		self.onhideTimer.start(10)

	def checkforNotif(self):
		
		# --- CRITICAL FIX: Re-entry Lock ---
		if self.is_checking:
			return
		self.is_checking = True

		try:
			if fileExists(join(PLUGINPATH, "db/footonsat.db")):
				self.deloldRecords()
				with connect(join(PLUGINPATH, "db/footonsat.db")) as conn:
					cur = conn.cursor()
					rows = cur.execute("select * from LIVE_NOTIF")
					rows = rows.fetchall()
					now = datetime.strptime(datetime.now().strftime('%Y-%m-%d %H:%M'), "%Y-%m-%d %H:%M")
					now_sec = datetime.now()

					try:
						WakingUp_sec = float(config.plugins.FootOnSat.WakingUp.value)
					except:
						WakingUp_sec = 3

					# Get the user's notification choice ONCE per timer tick
					user_choice = config.plugins.FootOnSat.notify.value

					# If user selected Live Events Only, skip pre-match notifications
					if user_choice == "0":
						self.is_checking = False
						return

					if len(rows) > 0:
						for row in rows:
							match_name = row[0]
							first_notif_str = row[5]
							first_notif_time = datetime.strptime(first_notif_str, "%H:%M - %Y-%m-%d")
							match_time_obj = datetime.strptime(row[2], "%H:%M - %Y-%m-%d")

							# --- PRE-WAKE: Wake device WakingUp_sec seconds BEFORE match start ---
							wakeup_dt = match_time_obj - timedelta(seconds=WakingUp_sec)
							wake_key = match_name + "_wakeup"
							if (match_time_obj - now_sec).total_seconds() <= WakingUp_sec and now_sec < match_time_obj and wake_key not in self.woken_up_matches:
								self.woken_up_matches.add(wake_key)
								try:
									from Screens.Standby import inStandby
									if inStandby and inStandby.isActive():
										if debug_Notif: logdata("FootOnSatNotif", "PRE-WAKE: Waking device %s sec before match start for: %s" % (WakingUp_sec, match_name))
										inStandby.Power()
								except Exception as e:
									if debug_Notif: logdata("FootOnSatNotif", "PRE-WAKE standby error: %s" % str(e))
									try: getPage(b"http://127.0.0.1/web/powerstate?newstate=4")
									except: pass

							# --- Check if the current scheduled reminder time is NOW ---
							if now == first_notif_time:
								time_diff_minutes = int((match_time_obj - first_notif_time).total_seconds() / 60)
								
								if time_diff_minutes == 30:
									# --- Stage 1: 30 Minute Reminder ---
									
									# 1a. Trigger Notification if option includes 30 min (1, 4, 6, 7)
									if user_choice in ("1", "4", "6", "7"):
										# Zap NOT allowed here
										self.notify(match_name.strip(), row[1], row[3], row[4], row[8], allow_zap=False, event_type="before_30")
									
									# 1b. Determine Next Notification Time & Message
									if user_choice in ("1", "3", "5", "7"):
										# Next notification should be 15 min
										message_next = title148 if PY3 else title148.decode('utf-8')
										notif_next_time = (match_time_obj - timedelta(minutes=15)).strftime("%H:%M - %Y-%m-%d")
									elif user_choice in ("2", "6"):
										# Next notification should be start time
										message_next = "%s" % title188
										notif_next_time = match_time_obj.strftime("%H:%M - %Y-%m-%d")
									else:
										# No more notifications required for this choice (e.g., choice 4: 30 min only)
										message_next = "%s" % title189
										# Set next time to 1 minute after match start for guaranteed cleanup
										notif_next_time = (match_time_obj + timedelta(minutes=1)).strftime("%H:%M - %Y-%m-%d")
									
									# 1c. Update Database for next stage
									cur.execute("UPDATE LIVE_NOTIF set FIRST_NOTIF = ?, MESSAGE = ? WHERE MATCH = ?", (notif_next_time, message_next, match_name,))
									#if debug_Notif: logdata("FootOnSatNotif", "TRIGGER: 30-min Notif for %s. Next: %s" % (match_name, message_next))
									continue

								elif time_diff_minutes == 15:
									# --- Stage 2: 15 Minute Reminder ---
									
									# 2a. Trigger Notification if option includes 15 min (1, 3, 5, 7)
									if user_choice in ("1", "3", "5", "7"):
										# Zap NOT allowed here
										self.notify(match_name.strip(), row[1], row[3], row[4], row[8], allow_zap=False, event_type="before_15")
									
									# 2b. Determine Next Notification Time & Message
									if user_choice in ("1", "2", "5", "6"):
										# Next notification should be start time
										message_next = title188 if PY3 else title188.decode('utf-8')
										notif_next_time = match_time_obj.strftime("%H:%M - %Y-%m-%d")
									else:
										# No more notifications required for this choice (e.g., choice 3, 7)
										message_next = title189 if PY3 else title188.decode('utf-8')
										# Set next time to 1 minute after match start for guaranteed cleanup
										notif_next_time = (match_time_obj + timedelta(minutes=1)).strftime("%H:%M - %Y-%m-%d")
										
									# 2c. Update Database for next stage
									cur.execute("UPDATE LIVE_NOTIF set FIRST_NOTIF = ?, MESSAGE = ? WHERE MATCH = ?", (notif_next_time, message_next, match_name,))
									#if debug_Notif: logdata("FootOnSatNotif", "TRIGGER: 15-min Notif for %s. Next: %s" % (match_name, message_next))
									continue

								elif time_diff_minutes <= 1:
									# --- Stage 3: Match Start Notification ---
									
									# 3a. Trigger Notification if option includes Start (1, 2, 5, 6)
									if user_choice in ("1", "2", "5", "6"):
										# Zap IS allowed here
										self.notify(match_name.strip(), row[1], row[3], row[4], allow_zap=True, event_type="match_start")
										if debug_Notif: logdata("FootOnSatNotif", "TRIGGER: Match Start Notif and DB delete for match: %s" % match_name)
									else:
										# Log deletion without triggering final notification
										if debug_Notif: logdata("FootOnSatNotif", "CLEANUP: Deleting record after final stage for match: %s (No Start Notif)" % match_name)
										pass
										
									# 3b. Preserve record if live events are enabled
									live_events_enabled = bool(config.plugins.FootOnSat.live_events.value)
									if live_events_enabled:
										# Keep the record for the live events timer
										new_notif_time = (match_time_obj + timedelta(hours=4)).strftime("%H:%M - %Y-%m-%d")
										cur.execute("UPDATE LIVE_NOTIF set FIRST_NOTIF = ?, MESSAGE = ? WHERE MATCH = ?", (new_notif_time, "Live Events", match_name))
									else:
										# No live events selected, safe to delete
										cur.execute("DELETE FROM LIVE_NOTIF WHERE MATCH = ?", (match_name,))
									continue
					conn.commit()

		except Exception as e:
			if debug_Notif: logdata("FootOnSatNotif", "ERROR in checkforNotif: %s" % str(e))
			pass
		
		finally:
#			if 'gc' in sys.modules and sys.version_info >= (3, 14):  # Checks if the 'gc' (Garbage Collector) module is available and loaded.
#				gc.collect()         # Forces immediate cleanup of unreferenced objects and file handles.
			self.is_checking = False # Reset the lock ensures it can run again later

	def deloldRecords(self):
		if not fileExists(join(PLUGINPATH, "db/footonsat.db")):
			return
			
		with connect(join(PLUGINPATH, "db/footonsat.db")) as conn:
			cur = conn.cursor()
			# row[0]=MATCH, row[1]=COMPET, row[2]=DATE
			rows = cur.execute("select * from LIVE_NOTIF")
			rows = rows.fetchall()
			
			# Note: All necessary modules (datetime, timedelta, re) are available globally
			now = datetime.strptime(datetime.now().strftime('%Y-%m-%d %H:%M'), "%Y-%m-%d %H:%M") 
			if len(rows) > 0:
				for row in rows:
					match_name = row[0] 
					compet_name = row[1] # Reliable field 
					date_string = row[2] # Reliable field
					try:
						# row[2] format: "HH:MM - YYYY-MM-DD"
						record_date = datetime.strptime(date_string, "%H:%M - %Y-%m-%d")
						# Keep match for 3 hours after start time
						cleanup_time = record_date + timedelta(hours=4)
						
						if now > cleanup_time:
							
							# 1. Prepare the key for the ZAP_CHANNELS table (fully cleaned key)
							# This uses the same logic used during the save/lookup
							normalized_zap_key = match_name.replace(u'\xa0', u' ')
							normalized_zap_key = re.sub(r'\s+', ' ', normalized_zap_key).strip()
							normalized_zap_key = normalized_zap_key.replace(' ', '')
							
							# 2. CRITICAL FIX: Delete from LIVE_NOTIF using a reliable composite key (COMPET and DATE).
							# This bypasses the unreliable MATCH primary key string lookup and guarantees deletion.
							cur.execute("DELETE FROM LIVE_NOTIF WHERE COMPET = ? AND DATE = ?", (compet_name, date_string,))
							
							# 3. Delete from zap_channels using the cleaned key
							cur.execute("DELETE FROM zap_channels WHERE match = ?", (normalized_zap_key,))
							
							self.initialized_matches.discard(match_name.strip())
							self.notified_events = set(k for k in self.notified_events if not k.startswith(match_name.strip() + "_"))
							
							if debug_Notif: logdata("FootOnSatNotif", "CLEANUP SUCCESSFUL: Deleted LIVE_NOTIF and zap_channels for match: %s" % match_name)

					except Exception as e:
						if debug_Notif: logdata("FootOnSatNotif", "Error during record cleanup (%s): %s" % (date_string, str(e)))
						pass
			conn.commit()

	def notify(self, match, compet, team1, team2, message=None, allow_zap=True, event_type=None):
		"""
		Queues the notification and starts a sequential display timer.
		Includes a check to prevent duplicate notifications in the queue.
		"""
		if self.instance and FootOnSatNotifDialog.dialog is not None:
			# 1. Package the match details
			match_data = {
				'match': match.strip(),
				'compet': compet,
				'team1': team1,
				'team2': team2,
				'message': message,
				'allow_zap': allow_zap,
				'event_type': event_type,
			}

			# 2. Check for duplicates in the queue
			if match_data in self.matches_queue:
				self._log_match_debug_once(
					match,
					"NOTIFICATION_NOT_QUEUED",
					"Reason=Duplicate notification already in queue | Message=%s | EventType=%s" % (
						message, event_type
					),
					("queue_duplicate", event_type, message)
				)
				if debug_Notif:
					logdata("NotifScreen", "Skipping duplicate notification: %s" % message)
				return

			# 3. Add to queue
			self.matches_queue.append(match_data)

			write_match_log(
				match,
				"NOTIFICATION_QUEUED",
				"Message=%s | EventType=%s | AllowZap=%s" % (
					message, event_type, allow_zap
				)
			)

			# 4. Start the sequential display process if it's not already running
			self._start_sequential_display()
		else:
			write_match_log(
				match,
				"NOTIFICATION_NOT_QUEUED",
				"Reason=Notification dialog is not available | Message=%s | EventType=%s" % (
					message, event_type
				)
			)

	def _check_live_events_timer(self):
		if not self.instance or not config.plugins.FootOnSat.live_events.value:
			return

		if self.is_fetching_events:
			self._log_live_debug_once("fetch_busy", True, "LiveEventsTimer: previous fetch still running, skip")
			return

		self.live_debug_state.pop("fetch_busy", None)

		try:
			with connect(join(PLUGINPATH, "db/footonsat.db")) as conn:
				cur = conn.cursor()
				cur.execute("SELECT DATE FROM LIVE_NOTIF")
				cur.execute("SELECT MATCH, DATE FROM LIVE_NOTIF")
				rows = cur.fetchall()

			if not rows:
				self.active_live_matches = set()
				self.LiveEventsTimer.stop()
				self._log_live_debug_once("timer_state", "empty", "LiveEventsTimer: DB empty, stopping timer")
				return

			now = datetime.now()
			current_matches = set(row[0].strip() for row in rows if row[0])
			new_matches = current_matches - self.active_live_matches

			for match_name in new_matches:
				self.initialized_matches.discard(match_name)
				self.notified_events = set(key for key in self.notified_events if not key.startswith(match_name + "_"))
				self.live_debug_state.pop(("fetch_match", match_name), None)
				self.live_debug_state.pop(("missing_event_id", match_name), None)

			self.active_live_matches = current_matches

			active_matches = []
			for row in rows:
				try:
					match_time = datetime.strptime(row[1], "%H:%M - %Y-%m-%d")
					if match_time <= now <= match_time + timedelta(hours=4):
						active_matches.append(row[0].strip())
				except Exception:
					continue

			if not active_matches:
				waiting_state = tuple(sorted((row[0].strip(), row[1]) for row in rows if row[0]))
				self._log_live_debug_once(
					"timer_state",
					("waiting", waiting_state),
					"LiveEventsTimer: no active matches in window, skipping"
				)
				return

			active_state = tuple(sorted(active_matches))
			self._log_live_debug_once(
				"timer_state",
				("active", active_state),
				"LiveEventsTimer: tick, active matches found"
			)

		except Exception as e:
			if debug_Notif:
				self._log_live_debug_once("timer_error", str(e), "LiveEventsTimer error: %s" % str(e))
			return

		self.live_debug_state.pop("timer_error", None)

		self.is_fetching_events = True

		d = deferToThread(self._do_fetch_live_events)
		d.addCallback(self._process_fetched_events)
		d.addErrback(lambda f: logdata("NotifScreen", "Live events fetch error: %s" % f.getErrorMessage()) if debug_Notif else None)
		d.addBoth(lambda _: setattr(self, 'is_fetching_events', False))

	def _do_fetch_live_events(self):
		try:
			with connect(join(PLUGINPATH, "db/footonsat.db")) as conn:
				cur = conn.cursor()
				cur.execute("SELECT MATCH, COMPET, TEAM1_FLAG, TEAM2_FLAG, DATE, EVENT_ID, EVENT_SOURCE FROM LIVE_NOTIF")
				rows = cur.fetchall()
			if not rows:
				return []

			now = datetime.now()
			live_db_matches = []
			for row in rows:
				try:
					match_time = datetime.strptime(row[4], "%H:%M - %Y-%m-%d")
					# Increase to 4 hours to cover extra time and penalties
					if match_time <= now <= match_time + timedelta(hours=4):
						live_db_matches.append(row)
				except:
					pass
			if not live_db_matches:
				return []

			from .fetch_details import get_match_details_fetcher
			from twisted.internet import reactor
			from twisted.internet.threads import blockingCallFromThread

			source = config.plugins.FootOnSat.source.value
			fetched_data = []
			pending_fetches = []

			window_state = tuple(sorted(
				(db_match[0].strip(), str(db_match[5] or ""), str(db_match[6] or ""))
				for db_match in live_db_matches
			))
			self._log_live_debug_once(
				"fetch_window",
				window_state,
				"LiveEvents: matches in window=%d" % len(live_db_matches)
			)

			for db_match in live_db_matches:
				match_name = db_match[0].strip()
				compet = db_match[1]
				team1 = db_match[2]
				team2 = db_match[3]
				event_id = db_match[5]
				event_source = db_match[6]

				if event_id and event_source != source:
					try:
						with connect(join(PLUGINPATH, "db/footonsat.db")) as conn:
							cur = conn.cursor()
							cur.execute("UPDATE LIVE_NOTIF SET EVENT_ID = NULL, EVENT_SOURCE = NULL WHERE MATCH = ?", (match_name,))
							conn.commit()
						event_id = ""
						if debug_Notif:
							self._log_live_debug_once(
								("source_changed", match_name),
								(event_source, source),
								"Event source changed for %s: %s -> %s" % (match_name, event_source, source)
							)
					except Exception as e:
						if debug_Notif:
							self._log_live_debug_once(
								("source_reset_error", match_name),
								str(e),
								"Event source reset error: %s" % str(e)
							)
						continue

				if not event_id:
					self._log_live_debug_once(
						("missing_event_id", match_name),
						source,
						"LiveEvents: no event_id for %s, fetching from %s..." % (match_name, source)
					)
					try:
						class _Dummy: pass
						dummy = _Dummy()
						dummy._is_fetching_exit_ids = False
						FootOnSat.__dict__['_silent_update_ids_on_exit'](dummy)
					except Exception as e:
						if debug_Notif:
							self._log_live_debug_once(
								("event_id_fetch_error", match_name),
								str(e),
								"LiveEvents: fetch error: %s" % str(e)
							)
					continue

				self.live_debug_state.pop(("missing_event_id", match_name), None)

				self._log_live_debug_once(
					("fetch_match", match_name),
					(source, str(event_id)),
					"LiveEvents: fetching incidents for %s (event_id=%s)" % (match_name, event_id)
				)

				dummy = _LiveEventsDummyScreen()
				fetcher = get_match_details_fetcher(source, dummy, event_id)

				pending_fetches.append((db_match, dummy, fetcher, event_id))
			if pending_fetches:
				from twisted.internet.defer import DeferredList

				def _start_pending_fetches():
					waiting = []

					for db_match, dummy, fetcher, event_id in pending_fetches:
						dummy.timeout_call = reactor.callLater(45, dummy.finish)

						try:
							fetcher.fetch()
						except Exception as e:
							if debug_Notif:
								logdata("NotifScreen", "Live event fetch start error for %s: %s" % (
									db_match[0], str(e)
								))
							dummy.finish()

						waiting.append(dummy.deferred)

					return DeferredList(waiting, consumeErrors=True)

				blockingCallFromThread(reactor, _start_pending_fetches)

				for db_match, dummy, fetcher, event_id in pending_fetches:
					if dummy.incidents_received:
						fetched_data.append({
							'match': db_match[0].strip(),
							'compet': db_match[1],
							'team1': db_match[2],
							'team2': db_match[3],
							'incidents': dummy.incidents,
							'event': dummy.event,
							'date': db_match[4],
							'source': source,
							'event_id': event_id
						})
			return fetched_data
		except Exception as e:
			if debug_Notif: logdata("NotifScreen", "Error in _do_fetch_live_events: %s" % str(e))
			return []

	def _process_fetched_events(self, fetched_data):
		if not fetched_data:
			return

		selected_events = config.plugins.FootOnSat.live_events.value.split(',')
		if not selected_events:
			return

		for data in fetched_data:
			match_name = data['match']
			compet = data['compet']
			team1 = data['team1']
			team2 = data['team2']
			incidents = sorted(
				data['incidents'],
				key=lambda item: item.get('sequence', item.get('time', 0))
			)
			ev = data['event']
			status_desc = ev.get('status', {}).get('description', '')
			is_finished = status_desc in ['Ended', 'Finished', 'FT', 'AET', 'PEN', 'After Extra Time', 'Penalties']
			
			h_score = ev.get('homeScore', {}).get('display', '0')
			a_score = ev.get('awayScore', {}).get('display', '0')
			score_str = "%s-%s" % (h_score, a_score)
			match_source = data.get('source', config.plugins.FootOnSat.source.value)
			match_event_id = data.get('event_id', '')

			self._log_match_debug_once(
				match_name,
				"MATCH_INFO",
				"Competition=%s | Kickoff=%s | Source=%s | EventID=%s" % (
					compet, data.get('date', ''), match_source, match_event_id
				),
				("match_info", match_source, match_event_id, data.get('date', ''))
			)

			self._log_match_debug_once(
				match_name,
				"MATCH_STATE",
				"Status=%s | Score=%s" % (status_desc, score_str),
				("match_state", match_source, match_event_id, status_desc, score_str)
			)

			is_new_match = match_name not in self.initialized_matches
			if is_new_match:
				if debug_Notif: logdata("NotifScreen", "First fetch for %s, populating without notifying" % match_name)
				self.initialized_matches.add(match_name)

			for inc in incidents:
				itype = inc.get('incidentType')
				iclass = inc.get('incidentClass', '')
				time = inc.get('time', 0)
				player = inc.get('player', {}).get('name', '')
				
				inc_id = inc.get('inc_id') or inc.get('id') or ''
				time_display = inc.get('time_display') or time
				event_signature = (
					str(inc_id),
					str(itype),
					str(iclass),
					str(time),
					str(player),
					str(inc.get('isHome')),
					str(inc.get('homeScore')),
					str(inc.get('awayScore')),
					str(inc.get('text')),
					str(inc.get('status')),
					str(inc.get('rescinded')),
					str(time_display),
					str(inc.get('addedTime')),
					str(inc.get('var_decision')),
					str(inc.get('var_confirmed'))
				)

				self._log_match_debug_once(
					match_name,
					"EVENT_RECEIVED",
					"Source=%s | EventID=%s | Minute=%s | Type=%s | Class=%s | Player=%s | Raw=%r" % (
						match_source, inc_id, time, itype, iclass, player, inc
					),
					("incident", event_signature)
				)

				livescore_goal_key = ""

				if match_source == "livescore" and itype == "goal":
					try:
						score_home = int(inc.get('homeScore'))
						score_away = int(inc.get('awayScore'))

						if score_home >= 0 and score_away >= 0 and (score_home + score_away) > 0:
							livescore_goal_key = "%s_goal_score_%d_%d" % (
								match_name, score_home, score_away
							)
					except Exception:
						pass

				is_notif = False
				msg = ""
				event_key = ""

				if itype == 'goal':
					inc_h = inc.get('homeScore', h_score)
					inc_a = inc.get('awayScore', a_score)
					inc_score_str = "%s-%s" % (inc_h, inc_a)
					if iclass == 'penalty':
						if 'penalty' in selected_events or 'goal' in selected_events:
							is_notif = True
							msg = "Penalty Goal! %s (%s)" % (player, inc_score_str)
							event_key = livescore_goal_key or ("%s_pen_%s" % (match_name, inc_id) if inc_id else "%s_pen_%s_%s" % (match_name, time, player))
					elif iclass == 'owngoal':
						if 'goal' in selected_events:
							is_notif = True
							msg = "Own Goal! %s (%s)" % (player, inc_score_str)
							event_key = livescore_goal_key or ("%s_og_%s" % (match_name, inc_id) if inc_id else "%s_og_%s_%s" % (match_name, time, player))
					else:
						if 'goal' in selected_events:
							is_notif = True
							msg = "Goal! %s (%s)" % (player, inc_score_str)
							event_key = livescore_goal_key or ("%s_goal_%s" % (match_name, inc_id) if inc_id else "%s_goal_%s_%s" % (match_name, time, player))
				elif itype == 'penaltyMissed' and 'penalty' in selected_events:
					is_notif = True
					msg = "Penalty Missed! %s" % player
					event_key = "%s_pen_miss_%s" % (match_name, inc_id) if inc_id else "%s_pen_miss_%s_%s" % (match_name, time, player)
				elif itype == 'var' and 'var' in selected_events:
					is_notif = True
					var_text = _var_decision_title(inc)
					msg = "%s - %s" % (player, var_text) if player else var_text
					decision = inc.get('var_decision') or iclass
					event_key = (
						"%s_var_%s" % (match_name, inc_id)
						if inc_id else
						"%s_var_%s_%s_%s" % (
							match_name, decision, time_display, player
						)
					)
				elif itype in ('var', 'varDecision') and 'var' in selected_events:
					is_notif = True
					var_text = _var_decision_title(inc)
					msg = "%s - %s" % (player, var_text) if player else var_text
					decision = inc.get('var_decision') or iclass
					event_key = (
						"%s_var_%s" % (match_name, inc_id)
						if inc_id else
						"%s_var_%s_%s_%s" % (
							match_name, decision, time_display, player
						)
					)
				elif itype == 'card' and iclass == 'red' and 'red_card' in selected_events:
					is_notif = True
					msg = "Red Card! %s" % player
					event_key = "%s_red_%s" % (match_name, inc_id) if inc_id else "%s_red_%s_%s" % (match_name, time, player)
				
				if itype == 'period':
					ptext = inc.get('text', '')
					if ptext == 'HT' and 'half_time' in selected_events:
						is_notif = True
						msg = title129
						event_key = "%s_HT" % match_name
					elif ptext in ('2H', '2nd Half', '2nd half') and 'second_half' in selected_events:
						is_notif = True
						msg = title211
						event_key = "%s_2H" % match_name
					elif ptext == 'FT' and 'full_time' in selected_events:
						is_notif = True
						msg = "%s (%s)" % (title126, score_str)
						event_key = "%s_FT_%s" % (match_name, status_desc)
					elif ptext == 'ET' and 'extra_time' in selected_events:
						is_notif = True
						msg = title216
						event_key = "%s_ET" % match_name
					elif ptext == 'PEN' and 'penalties' in selected_events:
						is_notif = True
						msg = title217
						event_key = "%s_PEN" % match_name

				if is_notif:
					if event_key in self.notified_events:
						self._log_match_debug_once(
							match_name,
							"NOTIFICATION_SKIPPED",
							"Reason=Duplicate event | EventKey=%s | Message=%s" % (event_key, msg),
							("duplicate_notification", event_key)
						)
					else:
						self.notified_events.add(event_key)

						if is_new_match:
							self._log_match_debug_once(
								match_name,
								"NOTIFICATION_SKIPPED",
								"Reason=First fetch baseline | Event=%r | Message=%s" % (inc, msg),
								("first_fetch", event_key)
							)
							continue

						if debug_Notif:
							logdata("NotifScreen", "New Live Event: %s - %s" % (match_name, msg))

						sound_event = itype
						if itype == 'card':
							sound_event = 'red_card'
						elif itype in ('penaltyMissed', 'penalty'):
							sound_event = 'penalty'
						elif itype == 'goal' and iclass == 'penalty':
							sound_event = 'penalty'
						elif itype == 'period':
							ptext = inc.get('text', '')
							if ptext == 'HT':
								sound_event = 'half_time'
							elif ptext in ('2H', '2nd Half', '2nd half'):
								sound_event = 'second_half'
							elif ptext == 'FT':
								sound_event = 'full_time'
							elif ptext == 'ET':
								sound_event = 'extra_time'
							elif ptext == 'PEN':
								sound_event = 'penalties'

						self._log_match_debug_once(
							match_name,
							"NOTIFICATION_TRIGGERED",
							"Message=%s | EventType=%s | EventKey=%s | Minute=%s | Player=%s" % (
								msg, sound_event, event_key, time, player
							),
							("notification_triggered", event_key)
						)

						self.notify(match_name, compet, team1, team2, message=msg, allow_zap=False, event_type=sound_event)

				else:
					self._log_match_debug_once(
						match_name,
						"NOTIFICATION_SKIPPED",
						"Reason=Event not selected or no notification rule | Type=%s | Class=%s | Minute=%s | Player=%s | Selected=%s" % (
							itype, iclass, time, player, ",".join(selected_events)
						),
						("not_selected", event_signature, tuple(sorted(selected_events)))
					)

			if is_finished:
				self._log_match_debug_once(
					match_name,
					"MATCH_FINISHED",
					"FinalStatus=%s | FinalScore=%s" % (status_desc, score_str),
					("match_finished", status_desc, score_str)
				)

				try:
					clean_m_name = match_name.strip()
					clean_key = re.sub(r'\s+', '', clean_m_name.replace(u'\xa0', ''))
					if not PY3: clean_key = clean_key.decode('utf-8') if isinstance(clean_key, str) else clean_key
					with connect(join(PLUGINPATH, "db/footonsat.db")) as conn:
						cur = conn.cursor()
						cur.execute("DELETE FROM LIVE_NOTIF WHERE MATCH = ?", (clean_m_name,))
						cur.execute("DELETE FROM zap_channels WHERE match = ?", (clean_key,))
						conn.commit()
						self.initialized_matches.discard(match_name)
						self.notified_events = set(k for k in self.notified_events if not k.startswith(match_name + "_"))
						if debug_Notif: logdata("NotifScreen", "Match finished, removed from DB: %s" % clean_m_name)
				except Exception as e:
					if debug_Notif: logdata("NotifScreen", "Error removing finished match: %s" % str(e))

	def hideNotif(self):
		"""Standard hide function used by the queue processor."""
		self.is_displaying = False
		FootOnSatNotifDialog.dialog.hide()


class FootOnSatSummary(Screen):
	skin = """
        <screen name="FootOnSatSummary" position="0,0" size="400,240">
        	<widget source="entry" render="Label" position="0,40" size="400,50" font="FootFont;45" valign="center" halign="center" />
        	<widget source="global.CurrentTime" render="Label" position="center,110" size="225,100" font="FootFont;85" halign="center" >
			<convert type="ClockToText">Format:%H:%M</convert>
		</widget>
        </screen>"""

	def __init__(self, session, parent):
		Screen.__init__(self, session, parent=parent)
		link = "%s %s" % (str(getattr(parent, "link", "")).capitalize(), title143) if parent and getattr(parent, "link", "") else ""
		self["entry"] = StaticText(link if link else "FootOnSat")
