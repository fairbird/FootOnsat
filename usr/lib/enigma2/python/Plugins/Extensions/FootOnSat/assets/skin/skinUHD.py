# -*- coding: utf-8 -*-
from os.path import join, exists
from Components.config import config
from Plugins.Extensions.FootOnSat.ui.setup import * # Do not remove it important for langauges codes

def DreamOS():
	if exists('/var/lib/dpkg/status'):
		return True
	return False

try:
	STREACH="stretch"
except:
	STREACH="streach"

if config.plugins.FootOnSat.backcolor.value == "default":
	Box_on="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/Box_on.png"
elif config.plugins.FootOnSat.backcolor.value == "rad":
	Box_on="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/Box_on_red.png"
elif config.plugins.FootOnSat.backcolor.value == "blue":
	Box_on="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/Box_on_blue.png"
elif config.plugins.FootOnSat.backcolor.value == "white":
	Box_on="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/Box_on_white.png"
elif config.plugins.FootOnSat.backcolor.value == "black":
	Box_on="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/Box_on_black.png"
elif config.plugins.FootOnSat.backcolor.value == "yellow":
	Box_on="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/Box_on_yellow.png"
elif config.plugins.FootOnSat.backcolor.value == "green":
	Box_on="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/Box_on_green.png"
elif config.plugins.FootOnSat.backcolor.value == "radtransparent":
	Box_on="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/Box_on_red_transparent.png"
elif config.plugins.FootOnSat.backcolor.value == "bluetransparent":
	Box_on="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/Box_on_blue_transparent.png"
elif config.plugins.FootOnSat.backcolor.value == "whitetransparent":
	Box_on="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/Box_on_white_transparent.png"
elif config.plugins.FootOnSat.backcolor.value == "blacktransparent":
	Box_on="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/Box_on_black_transparent.png"
elif config.plugins.FootOnSat.backcolor.value == "yellowtransparent":
	Box_on="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/Box_on_yellow_transparent.png"
elif config.plugins.FootOnSat.backcolor.value == "greentransparent":
	Box_on="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/Box_on_green_transparent.png"
else:
	Box_on="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/Box_on.png"


_background_width, _background_height = getDesktopSize()

Background = config.plugins.FootOnSat.background.value

if Background != "disabled" and exists(Background):
	Background = '<ePixmap position="0,0" zPosition="-20" size="%d,%d" pixmap="%s" scale="1" />' % (
		_background_width,
		_background_height,
		Background
	) + '<ePixmap position="0,0" size="2560,1440" zPosition="-10" pixmap="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/launcher_black_50.png" alphatest="blend" scale="1" />'
else:
	Background = ""


SKIN_launcher = """
<screen name="FootOnsatLauncher" position="0,0" size="2560,1440" backgroundColor="transparent" flags="wfNoBorder" title="MenuLauncher">
    %s
    <widget name="menu" boxSize="300" activeSize="330" panelheight="760" itemPerPage="12" margin="30" __BOX_OFF__ selPixmap="%s" position="185,center" size="2214,780" transparent="1"/>
    <eLabel backgroundColor="#80000000" position="0,1160" size="2560,174" transparent="1" />
    <eLabel backgroundColor="#494f4f" position="0,1334" size="2560,174" transparent="1" />
    <ePixmap position="0,1160" size="2560,174" zPosition="1" pixmap="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/launcher_black_50.png" alphatest="blend" scale="1" />
    <ePixmap position="0,1334" size="2560,174" zPosition="1" pixmap="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/launcher_gray_80.png" alphatest="blend" scale="1" />
    <widget backgroundColor="#80000000" font="FootFont;44" foregroundColor="#00ffffff" halign="right" noWrap="1" position="40,1259" render="Label" size="2072,54" source="session.Event_Now" transparent="1" valign="center" zPosition="5">
        <convert type="FootNextEventTime">TitleStartAndEndTime</convert>
    </widget>
    <widget backgroundColor="#80000000" font="FootFont;44" foregroundColor="#00ffffff" halign="right" noWrap="1" position="1507,1187" render="Label" size="600,47" source="session.CurrentService" transparent="1" valign="center" zPosition="110">
        <convert type="ServiceName">Name</convert>
        <convert type="FootNextTextToUpper" />
    </widget>
    <widget backgroundColor="#00999999" foregroundColor="#000E85A5" position="1914,1310" render="Progress" pixmap="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/prograss_top.png" size="200,7" source="session.Event_Now" transparent="0" zPosition="5">
        <convert type="EventTime">Progress</convert>
    </widget>
    <widget alphatest="blend" position="2194,1158" render="FootPicon" size="294,176" source="session.CurrentService" zPosition="5">
        <convert type="ServiceName">Reference</convert>
    </widget>
    <ePixmap alphatest="blend" pixmap="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/play_topbgUHD.png" position="0,0" size="2560,267" zPosition="-12" transparent="1" />
    <widget backgroundColor="#ff2c2d2b" font="FootFont;147" foregroundColor="#00ffffff" halign="right" position="2115,50" render="Label" size="221,200" source="global.CurrentTime" transparent="1" valign="top" zPosition="20">
        <convert type="ClockToText">Format: %%H</convert>
    </widget>
    <widget backgroundColor="#ff2c2d2b" font="FootFont;74" foregroundColor="#00ffffff" halign="left" position="2347,67" render="Label" size="134,74" source="global.CurrentTime" transparent="1" valign="top" zPosition="20">
        <convert type="ClockToText">Format: %%M</convert>
    </widget>
    <widget backgroundColor="#ff2c2d2b" font="FootFont;40" foregroundColor="#00ffffff" halign="left" position="2338,154" render="Label" size="152,98" source="global.CurrentTime" transparent="1" valign="top" zPosition="20">
        <convert type="ClockToText">Format: %%b %%d</convert>
    </widget>
    <eLabel backgroundColor="#00ffffff" position="2338,147" size="152,4" zPosition="20" />
    <eLabel text="FootOnsat" position="79,78" size="500,80" zPosition="1" font="FootFont;64" halign="left" foregroundColor="#00ffffff" backgroundColor="#ff2c2d2b" transparent="1" />
    <ePixmap alphatest="blend" pixmap="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/ball.png" position="20,87" size="54,54" zPosition="-12" transparent="1" />
    <eLabel backgroundColor="red" position="0,1434" size="640,7" zPosition="2" />
    <widget backgroundColor="#494f4f" font="FootFont;40" foregroundColor="foreground" halign="center" name="red" position="0,1334" size="640,100" transparent="0" valign="center" zPosition="2" />
    <eLabel backgroundColor="green" position="640,1434" size="640,7" zPosition="2" />
    <widget backgroundColor="#494f4f" font="FootFont;40" foregroundColor="foreground" halign="center" name="green" position="640,1334" size="640,100" transparent="0" valign="center" zPosition="2" />
    <eLabel backgroundColor="yellow" position="1280,1434" size="640,7" zPosition="2" />
    <widget backgroundColor="#494f4f" font="FootFont;40" foregroundColor="foreground" halign="center" name="yellow" position="1280,1334" size="640,100" transparent="0" valign="center" zPosition="2" />
    <eLabel backgroundColor="blue" position="1920,1434" size="640,7" zPosition="2" />
    <widget backgroundColor="#494f4f" font="FootFont;40" foregroundColor="foreground" halign="center" name="blue" position="1920,1334" size="640,100" transparent="0" valign="center" zPosition="2" />
    <ePixmap alphatest="off" pixmap="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/menu_UHD.png" position="19,1366" size="110,50" zPosition="5" transparent="1"/>
</screen>
""" % (Background, Box_on)
SKIN_launcher = SKIN_launcher.replace("__BOX_OFF__", Box_off)

SKIN_interface = """
<screen name="footonsat" position="0,0" size="2560,1440" backgroundColor="transparent" flags="wfNoBorder" title="FootOnSat">
    %s
    <ePixmap position="0,0" zPosition="-1" size="2560,1440" pixmap="__INTERFACE_BGLIST__" scale="%s" alphatest="blend" />
    <ePixmap position="0,0" zPosition="1" size="2560,94" pixmap="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/infobar_topuhd.png" alphatest="blend" scale="%s" />
    <eLabel position="1774,782" zPosition="5" size="80,80" text="" foregroundColor="#00ffffff" backgroundColor="#16000000" font="FootIcons;80" transparent="1" />
    <eLabel position="1774,894" zPosition="5" size="80,85" text="" foregroundColor="#00ffffff" backgroundColor="#16000000" font="FootIcons;80" transparent="1" />
    <eLabel position="1776,1011" zPosition="5" size="80,85" text="" foregroundColor="#00ffffff" backgroundColor="#16000000" font="FootIcons;80" transparent="1" />
    <eLabel position="1780,1115" zPosition="5" size="80,80" text="" foregroundColor="#00ffffff" backgroundColor="#16000000" font="FootIcons;80" transparent="1" />
    <widget name="menu" position="171,32" size="822,58" font="FootFont;40" halign="left" foregroundColor="#00ffffff" backgroundColor="#101c1c1c" zPosition="5" transparent="1" />
    <widget name="menu2" position="1563,32" size="825,58" font="FootFont;40" halign="right" foregroundColor="#00ffffff" backgroundColor="#101c1c1c" zPosition="5" transparent="1" />
    <widget name="channel" position="1934,796" size="514,52" font="FootFont;36" halign="left" foregroundColor="#00ffffff" backgroundColor="#101c1c1c" zPosition="5" transparent="1" />
    <widget name="sat" position="1934,912" size="514,52" font="FootFont;36" halign="left" foregroundColor="#00ffffff" backgroundColor="#101c1c1c" zPosition="5" transparent="1" />
    <widget name="freq" position="1934,1028" size="514,52" font="FootFont;36" halign="left" foregroundColor="#00ffffff" backgroundColor="#101c1c1c" zPosition="5" transparent="1" />
    <widget name="enc" position="1934,1132" size="514,54" font="FootFont;36" halign="left" foregroundColor="#00ffffff" backgroundColor="#101c1c1c" zPosition="5" transparent="1" />
    <widget name="key_red" position="296,1150" font="FootFont;40" halign="right" foregroundColor="#FF0000" backgroundColor="#0000FF" zPosition="5" transparent="1" size="353,100" />
    <widget name="key_green" position="296,1170" size="353,54" font="FootFont;40" halign="right" foregroundColor="#00FF00" backgroundColor="#101c1c1c" zPosition="5" transparent="1" />
    <widget name="key_yellow" position="1173,1150" font="FootFont;40" halign="left" foregroundColor="yellow" backgroundColor="#0000FF" zPosition="5" transparent="1" size="441,100" />
    <widget name="key_blue" position="2067,1200" size="514,54" font="FootFont;40" halign="left" foregroundColor="#1E90FF" backgroundColor="#0000FF" zPosition="5" transparent="1" />
    <widget name="list1" position="76,194" size="1627,875" scrollbarMode="showNever" selectionPixmap="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/button1450x175.png" foregroundColor="#00ffffff" foregroundColorSelected="#00F9C731" backgroundColorSelected="#0000FF" enableWrapAround="1" transparent="1" zPosition="2" /> 
    <widget name="list2" position="1754,200" size="747,456" scrollbarMode="showNever" selectionPixmap="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/list22selectionpixmap.png" foregroundColor="#00ffffff" foregroundColorSelected="#00F9C731" backgroundColorSelected="#0000FF" enableWrapAround="1" transparent="1" zPosition="3" />
    <widget font="FootFont;38" foregroundColor="#00ffffff" backgroundColor="#16000000" halign="center" position="center,13" render="Label" size="657,70" source="global.CurrentTime" transparent="1" valign="center" zPosition="5">
        <convert type="ClockToText">Format:%%H:%%M  %%a. %%d.%%m.%%Y</convert>
    </widget>
    <widget name="counter" foregroundColor="#00ffffff" backgroundColor="#16000000" position="756,1167" halign="center" size="309,70" font="FootFont;45" transparent="1" valign="center" zPosition="5" />
    <ePixmap position="767,1180" zPosition="6" size="43,43" pixmap="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/spin-down.png" alphatest="blend" />
    <ePixmap position="1011,1180" zPosition="6" size="43,43" pixmap="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/spin-up.png" alphatest="blend" />
</screen>
""" % (Background, STREACH, STREACH)
SKIN_interface = SKIN_interface.replace("__INTERFACE_BGLIST__", Interface_bglist)

SKIN_FootOnsatNotif = """
<screen name="LiveOnsatNotifScreen" position="734,54" zPosition="10" size="1200,234" title="Notif" backgroundColor="#262626" flags="wfNoBorder">
    <widget name="compet" zPosition="3" position="10,8" size="427,218" />
    <widget name="flag1" zPosition="5" position="451,94" size="54,40" alphatest="blend" />
    <widget name="flag2" zPosition="5" position="1134,94" size="54,40" alphatest="blend" />
    <widget name="match" font="FootFont;32" position="509,54" zPosition="2" valign="center" halign="center" size="622,120" backgroundColor="transparent" transparent="1" />
    <widget name="message" font="FootFont;35" position="509,114" zPosition="2" valign="center" halign="center" size="622,120" backgroundColor="transparent" transparent="1" />
    <widget name="live" zPosition="5" position="753,10" size="150,83" pixmap="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/live_notifuhd.png" alphatest="blend" />
    <ePixmap position="0,0" zPosition="1" size="1200,234" pixmap="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/notif_baruhd.png" alphatest="blend" />
</screen>
"""

SKIN_standings = """
<screen name="StandingsScreen" position="0,0" size="2560,2160" backgroundColor="#16000000" flags="wfNoBorder" title="Standings">
  <ePixmap position="0,0" zPosition="1" size="2560,140" pixmap="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/infobar_topuhd.png" alphatest="blend" />
  {10}
  <!-- Title -->
  <widget name="title" position="0,12" size="2560,122" font="FootFont;70" halign="center" valign="center" foregroundColor="#00ffffff" backgroundColor="#16000000" transparent="1" zPosition="5" />
    <!-- Top separator line -->
    <eLabel backgroundColor="#00ffffff" position="65,360" size="2428,6" zPosition="5" />
    <!-- Column headers -->
    <eLabel text="{0}" font="FootFont;34" foregroundColor="#00ffffff" backgroundColor="#16000000" position="50,300" size="118,70" zPosition="5" transparent="1" halign="center" />
    <eLabel text="{1}" font="FootFont;34" foregroundColor="#00ffffff" backgroundColor="#16000000" position="235,300" size="260,70" zPosition="5" transparent="1" halign="center" />
    <eLabel text="{2}" font="FootFont;34" foregroundColor="#00ffffff" backgroundColor="#16000000" position="614,300" size="300,70" zPosition="5" transparent="1" halign="center" />
    <eLabel text="{3}" font="FootFont;34" foregroundColor="#00ffffff" backgroundColor="#16000000" position="880,300" size="260,70" zPosition="5" transparent="1" halign="center" />
    <eLabel text="{4}" font="FootFont;34" foregroundColor="#00ffffff" backgroundColor="#16000000" position="1123,300" size="260,70" zPosition="5" transparent="1" halign="center" />
    <eLabel text="{5}" font="FootFont;34" foregroundColor="#00ffffff" backgroundColor="#16000000" position="1375,300" size="260,70" zPosition="5" transparent="1" halign="center" />
    <eLabel text="{6}" font="FootFont;34" foregroundColor="#00ffffff" backgroundColor="#16000000" position="1610,300" size="260,70" zPosition="5" transparent="1" halign="center" />
    <eLabel text="{7} | {8} | {9}" font="FootFont;34" foregroundColor="#00ffffff" backgroundColor="#16000000" position="1882,300" size="610,70" zPosition="5" transparent="1" halign="center" />
    <!-- Standings list -->  
    <widget name="standings_list" position="65,380" size="2434,940" scrollbarMode="showNever"
    		foregroundColor="#ffffff" foregroundColorSelected="#ffff00" enableWrapAround="1" transparent="1" zPosition="2" />
    <!-- Red key label -->
    <widget name="key_red" position="61,1358" size="502,60" font="FootFont;38" halign="left" foregroundColor="#00ffffff" backgroundColor="#0000FF" zPosition="5" transparent="1" />
</screen>
""".format(title196, title197, title198, title199, title200, title201, title202, title203, title204, title205, Background)

SKIN_standingsbasketball = """
<screen name="StandingsScreen" position="0,0" size="2560,2160" backgroundColor="#16000000" flags="wfNoBorder" title="Standings">
  <ePixmap position="0,0" zPosition="1" size="2560,140" pixmap="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/infobar_topuhd.png" alphatest="blend" />
    {7}
    <!-- Title -->
    <widget name="title" position="0,12" size="2560,122" font="FootFont;70" halign="center" valign="center" foregroundColor="#00ffffff" backgroundColor="#16000000" transparent="1" zPosition="5" />
    <!-- Top separator line -->
    <eLabel backgroundColor="#00ffffff" position="65,360" size="2428,6" zPosition="5" />
    <!-- Column headers -->
    <eLabel text="{0}" font="FootFont;34" foregroundColor="#00ffffff" backgroundColor="#16000000" position="50,300" size="118,70" zPosition="5" transparent="1" halign="center" />
    <eLabel text="{1}" font="FootFont;34" foregroundColor="#00ffffff" backgroundColor="#16000000" position="250,300" size="260,70" zPosition="5" transparent="1" halign="center" />
    <eLabel text="{2}" font="FootFont;34" foregroundColor="#00ffffff" backgroundColor="#16000000" position="730,300" size="300,70" zPosition="5" transparent="1" halign="center" />
    <eLabel text="{3}" font="FootFont;34" foregroundColor="#00ffffff" backgroundColor="#16000000" position="1030,300" size="260,70" zPosition="5" transparent="1" halign="center" />
    <eLabel text="{4}" font="FootFont;34" foregroundColor="#00ffffff" backgroundColor="#16000000" position="1330,300" size="260,70" zPosition="5" transparent="1" halign="center" />
    <eLabel text="%s" font="FootFont;34" foregroundColor="#00ffffff" backgroundColor="#16000000" position="1630,300" size="260,70" zPosition="5" transparent="1" halign="center" />
    <eLabel text="{5}" font="FootFont;34" foregroundColor="#00ffffff" backgroundColor="#16000000" position="1930,300" size="260,70" zPosition="5" transparent="1" halign="center" />
    <eLabel text="{6}" font="FootFont;34" foregroundColor="#00ffffff" backgroundColor="#16000000" position="2230,300" size="260,70" zPosition="5" transparent="1" halign="center" />
    <!-- Standings list -->  
    <widget name="standings_list" position="65,380" size="2434,948" scrollbarMode="showNever" foregroundColor="#ffffff" foregroundColorSelected="#ffff00" enableWrapAround="1" transparent="1" zPosition="2" />
    <!-- Red key label -->
    <widget name="key_red" position="61,1358" size="502,60" font="FootFont;38" halign="left" foregroundColor="#00ffffff" backgroundColor="#0000FF" zPosition="5" transparent="1" />
</screen>
""".format(title196, title197, title198, title200, title202, title205, title206, Background)

SKIN_MatchDetails = """
<screen name="MatchDetailsScreen" position="0,0" size="2560,1440" title="Match Details" flags="wfNoBorder" backgroundColor="#16000000">
    {2}
    <eLabel position="0,0" size="2560,208" backgroundColor="#003366" zPosition="0" />
    <widget name="title" position="52,40" size="2462,131" font="FootFont;70" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#003366" transparent="1" zPosition="1" />
    <widget name="home_name_big" position="50,210" size="980,160" font="FootFont;80" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#101010" transparent="1" />
    <widget name="away_name_big" position="1535,210" size="980,160" font="FootFont;80" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#101010" transparent="1" />
    <widget name="home_team" position="50,375" size="980,115" backgroundColor="#101010" transparent="1" alphatest="blend" />
    <widget name="away_team" position="1535,375" size="980,115" backgroundColor="#101010" transparent="1" alphatest="blend" />
    <widget name="score" position="970,145" size="640,300" font="FootFont;80" halign="center" valign="center" foregroundColor="#ffcc00" backgroundColor="#101010" transparent="1" />
    <widget name="status" position="52,370" size="2462,120" font="FootFont;80" halign="center" valign="center" foregroundColor="#00ff00" backgroundColor="#101010" transparent="1" />
    <widget name="details_list" position="50,510" size="2462,780" scrollbarMode="showOnDemand" transparent="1" />
    <eLabel text="&lt; {0} | {1} &gt;" position="1716,1330" size="800,120" font="FootFont;50" foregroundColor="#ffffff" backgroundColor="#16000000" zPosition="5" transparent="1" halign="right" />  
    <widget name="key_red" position="50,1300" size="800,120" zPosition="1" font="FootFont;50" halign="left" valign="center" backgroundColor="#101010" transparent="1" foregroundColor="red" />
</screen>
""".format(title179, title197, Background)

SKIN_MatchStatistics = """
<screen name="MatchStatisticsScreen" position="0,0" size="2560,1440" title="Match Statistics" flags="wfNoBorder" backgroundColor="#101010">
    {2}
    <eLabel position="0,0" size="2560,208" backgroundColor="#006633" zPosition="0" />
    <widget name="title" position="48,40" size="2462,131" font="FootFont;70" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#006633" transparent="1" zPosition="1" />
    <widget name="home_team" position="50,210" size="980,160" font="FootFont;80" halign="center" valign="center" foregroundColor="#ffffff" transparent="1" />
    <widget name="away_team" position="1535,210" size="980,160" font="FootFont;80" halign="center" valign="center" foregroundColor="#ffffff" transparent="1" />
    <widget name="stats_list" position="50,429" size="2462,780" scrollbarMode="showOnDemand" transparent="1" />
    <eLabel text="&lt; {0} | {1} &gt;" position="1716,1330" size="800,120" font="FootFont;50" foregroundColor="#ffffff" backgroundColor="#16000000" zPosition="5" transparent="1" halign="right" />  
    <eLabel position="0,2152" size="2560,8" backgroundColor="#333333" />
    <widget name="key_red" position="50,1300" size="800,120" font="FootFont;50" halign="left" valign="center" backgroundColor="#101010" transparent="1" foregroundColor="red" />
</screen>
""".format(title171, title179, Background)

SKIN_MatchMedia = """
<screen name="MatchMediaScreen" position="0,0" size="2560,1440" title="Match Media" flags="wfNoBorder" backgroundColor="#16000000">
    {2}
    <eLabel position="0,0" size="2560,208" backgroundColor="#660000" zPosition="0" />
    <widget name="title" position="45,40" size="2462,131" font="FootFont;70" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#660000" transparent="1" zPosition="1" />
    <widget name="media_list" position="50,291" size="2462,999" scrollbarMode="showOnDemand" transparent="1" />
    <eLabel text="&lt; {0} | {1} &gt;" position="1716,1290" size="800,120" font="FootFont;50" foregroundColor="#ffffff" backgroundColor="#16000000" zPosition="5" transparent="1" halign="right" valign="center" />
    <widget name="key_red" position="50,1300" size="800,120" zPosition="1" font="FootFont;50" halign="left" valign="center" backgroundColor="#101010" transparent="1" foregroundColor="red" />
</screen>
""".format(title177, title171, Background)

if DreamOS():
	SKIN_MenuFootOnSat = """
		<screen name="MenuFootOnSat" position="0,0" size="2560,1440" backgroundColor="transparent" flags="wfNoBorder" title="MenuFootOnSat">
		__BACKGROUND__
		<ePixmap position="0,0" zPosition="-1" size="2560,1440" pixmap="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/bglist.png" alphatest="blend" scale="%s" />
		<ePixmap position="0,0" zPosition="1" size="2560,94" pixmap="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/infobar_topuhd.png" alphatest="blend" scale="%s" />
		<eLabel position="76,194" size="1627,875" backgroundColor="#262626" zPosition="0" />
		<eLabel position="226,1235" size="300,3" backgroundColor="#FF0000" zPosition="5" />
		<eLabel position="740,1235" size="300,3" backgroundColor="#00FF00" zPosition="5" />
		<eLabel position="1245,1235" size="300,3" backgroundColor="#0000FF" zPosition="5" />
		<widget source="key_red" render="Label" position="201,1185" size="353,50" font="FootFont;40" halign="center" foregroundColor="#00ffffff" backgroundColor="#0000FF" zPosition="5" transparent="1" />
		<widget source="key_green" render="Label" position="710,1185" size="353,50" font="FootFont;40" halign="center" foregroundColor="#00ffffff" backgroundColor="#101c1c1c" zPosition="5" transparent="1" />
		<widget source="key_blue" render="Label" position="1215,1185" size="353,50" font="FootFont;40" halign="center" foregroundColor="#00ffffff" backgroundColor="#101c1c1c" zPosition="5" transparent="1" />	    
		<widget name="config" position="76,194" size="1627,900" backgroundColor="#00000000" backgroundColorSelected="#000033" foregroundColor="#ffffff" foregroundColorSelected="#ffff00" scrollbarMode="showOnDemand" transparent="1" zPosition="2" />
		<widget source="help" render="Label" position="1760,239" size="710,471" font="FootFont;40" foregroundColor="#00e5b243" backgroundColor="#16000000" halign="center" transparent="1" zPosition="5" />
		<widget name="Picture" position="1900,830" size="480,340" zPosition="5" alphatest="blend" />
		<widget source="global.CurrentTime" render="Label" font="FootFont;50" foregroundColor="#00ffffff" backgroundColor="#16000000" halign="center" position="center,13" size="811,70" transparent="1" valign="center" zPosition="5">
			<convert type="ClockToText">Format:%%H:%%M:%%S</convert>
			</widget>
		</screen>
	""" .replace("__BACKGROUND__", Background) % (STREACH, STREACH)
else:
	SKIN_MenuFootOnSat = """
		<screen name="MenuFootOnSat" position="0,0" size="2560,1440" backgroundColor="transparent" flags="wfNoBorder" title="MenuFootOnSat">
			__BACKGROUND__
			<ePixmap position="0,0" zPosition="-1" size="2560,1440" pixmap="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/bglist.png" alphatest="blend" scale="%s" />
			<ePixmap position="0,0" zPosition="1" size="2560,94" pixmap="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/infobar_topuhd.png" alphatest="blend" scale="%s" />
			<eLabel position="76,194" size="1627,875" backgroundColor="#262626" zPosition="0" />
			<eLabel position="326,1235" size="300,3" backgroundColor="#FF0000" zPosition="5" />
			<eLabel position="785,1235" size="300,3" backgroundColor="#00FF00" zPosition="5" />
			<eLabel position="1245,1235" size="300,3" backgroundColor="#0000FF" zPosition="5" />
			<widget source="key_red" render="Label" position="296,1185" size="353,50" font="FootFont;40" halign="center" foregroundColor="#00ffffff" backgroundColor="#0000FF" zPosition="5" transparent="1" />
			<widget source="key_green" render="Label" position="760,1185" size="353,50" font="FootFont;40" halign="center" foregroundColor="#00ffffff" backgroundColor="#101c1c1c" zPosition="5" transparent="1" />
			<widget source="key_blue" render="Label" position="1215,1185" size="353,50" font="FootFont;40" halign="center" foregroundColor="#00ffffff" backgroundColor="#101c1c1c" zPosition="5" transparent="1" />
			<widget name="config" font="FootFont;28" secondfont="FootFont;28" itemHeight="50" position="76,194" size="1627,900" backgroundColor="#00000000" backgroundColorSelected="#262626" foregroundColor="#ffffff" foregroundColorSelected="#ffff00" scrollbarMode="showOnDemand" transparent="1" zPosition="2" />
			<widget source="help" render="Label" position="1760,389" size="710,188" font="FootFont;40" foregroundColor="#00e5b243" backgroundColor="#16000000" halign="center" transparent="1" zPosition="5" />
			<widget name="Picture" position="1900,830" size="480,340" zPosition="5" alphatest="blend" />
			<widget source="global.CurrentTime" render="Label" font="FootFont;50" foregroundColor="#00ffffff" backgroundColor="#16000000" halign="center" position="center,13" size="811,70" transparent="1" valign="center" zPosition="5">
				<convert type="ClockToText">Format:%%d-%%m-%%Y     %%H:%%M:%%S</convert>
			</widget>
		</screen>
	""" .replace("__BACKGROUND__", Background) % (STREACH, STREACH)

SKIN_SelectionScreen = """
<screen name="SelectionScreen" position="center,center" size="738,524" title="Select Options">
	<widget source="list" render="Listbox" position="10,10" size="716,461" scrollbarMode="showOnDemand">
		<convert type="TemplatedMultiContent">
			{
				"template": [
					MultiContentEntryText(pos=(85,10), size=(650,50), font=0, text=0),
					MultiContentEntryPixmapAlphaBlend(pos=(0,0), size=(50,50), png=1)
				],
				"fonts": [gFont("FootFont", 45)],
				"itemHeight": 60
			}
		</convert>
	</widget>
	<eLabel text="" foregroundColor="#00ff2525" backgroundColor="#00ff2525" position="105,517" size="165,2" zPosition="-10"/>
	<eLabel text="" foregroundColor="#00389416" backgroundColor="#00389416" position="482,517" size="165,2" zPosition="-10"/>
	<widget name="key_red" position="70,480" size="246,45" zPosition="5" valign="center" halign="center" backgroundColor="#16000000" font="FootFont;40" transparent="1" foregroundColor="#00ffffff" shadowColor="black"/>
	<widget name="key_green" position="445,480" size="246,45" zPosition="5" valign="center" halign="center" backgroundColor="#16000000" font="FootFont;40" transparent="1" foregroundColor="#00ffffff" shadowColor="black" shadowOffset="-1,-1"/>
</screen>
"""

if DreamOS():
	SKIN_TeamListScreen = """
	<screen name="TeamListScreen" position="center,center" size="1400,850" backgroundColor="#4a4b4c" flags="wfNoBorder" title="Select">
		<eLabel position="3,3" size="1394,72" backgroundColor="#2f3233" zPosition="0" />
		<widget name="title_label" position="23,3" size="1354,72" font="FootFont;40" foregroundColor="#00ffffff" backgroundColor="#2f3233" halign="center" valign="center" transparent="1" zPosition="2" />
		<eLabel position="3,78" size="1394,769" backgroundColor="#262626" zPosition="0" />
		<widget name="list" position="13,88" size="1374,750" backgroundColor="#00262626" backgroundColorSelected="#00000033" foregroundColor="#00ffffff" foregroundColorSelected="#00ffff00" scrollbarMode="showOnDemand" zPosition="2" />
	</screen>
"""
else:
	SKIN_TeamListScreen = """
	<screen name="TeamListScreen" position="center,center" size="1400,850" backgroundColor="#4a4b4c" flags="wfNoBorder" title="Select">
		<eLabel position="3,3" size="1394,72" backgroundColor="#2f3233" zPosition="0" />
		<widget name="title_label" position="23,3" size="1354,72" font="FootFont;40" foregroundColor="#00ffffff" backgroundColor="#2f3233" halign="center" valign="center" transparent="1" zPosition="2" />
		<eLabel position="3,78" size="1394,769" backgroundColor="#262626" zPosition="0" />
		<widget name="list" position="13,88" size="1374,750" font="FootFont;38" itemHeight="70" backgroundColor="#00262626" backgroundColorSelected="#00000033" foregroundColor="#00ffffff" foregroundColorSelected="#00ffff00" scrollbarMode="showOnDemand" zPosition="2" />
</screen>
"""
	
if DreamOS():
	SKIN_CombinedNotificationsScreen = """
	<screen position="center,center" size="2160,1100" title="Notification Settings" backgroundColor="#16000000">
		<widget name="list" position="40,40" size="2075,900" scrollbarMode="showOnDemand" backgroundColor="#16000000" />
		<widget name="key_red" position="500,982" size="600,80" font="FootFont;45" halign="center" valign="center" foregroundColor="#00ffffff" transparent="1" />
		<widget name="key_green" position="1160,982" size="600,80" font="FootFont;45" halign="center" valign="center" foregroundColor="#00ffffff" transparent="1" />
		<eLabel position="500,1065" size="600,4" backgroundColor="#FF0000" zPosition="5" />
		<eLabel position="1160,1065" size="600,4" backgroundColor="#00FF00" zPosition="5" />
		<widget name="selection" position="72,174" size="600,122" pixmap="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/notification_selection_uhd.png" alphatest="blend" zPosition="5" />
	</screen>
	"""
else:
	SKIN_CombinedNotificationsScreen = """
	<screen position="center,center" size="2160,1100" title="Notification Settings" backgroundColor="#16000000">
		<widget name="list" position="40,40" size="2075,900" scrollbarMode="showOnDemand" backgroundColor="#16000000" />
		<widget name="key_red" position="500,982" size="600,80" font="FootFont;45" halign="center" valign="center" foregroundColor="#00ffffff" transparent="1" />
		<widget name="key_green" position="1160,982" size="600,80" font="FootFont;45" halign="center" valign="center" foregroundColor="#00ffffff" transparent="1" />
		<eLabel position="500,1065" size="600,4" backgroundColor="#FF0000" zPosition="5" />
		<eLabel position="1160,1065" size="600,4" backgroundColor="#00FF00" zPosition="5" />
		<widget name="selection" position="72,174" size="600,122" pixmap="/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat/assets/icon/notification_selection_uhd.png" alphatest="blend" zPosition="5" />
	</screen>
	"""

SKIN_BackupSelectionScreen = """
<screen name="BackupSelectionScreen" position="center,center" size="1500,1000" title="Select Files/Folders">
	<widget name="list" position="30,30" size="1440,780" scrollbarMode="showOnDemand" />
	<eLabel position="110,880" size="260,5" backgroundColor="#FF0000" />
	<widget name="key_red" position="110,820" size="260,50" font="FootFont;46" halign="center" valign="center" foregroundColor="#ffffff" transparent="1" />
	<eLabel position="430,880" size="260,5" backgroundColor="#00FF00" />
	<widget name="key_green" position="430,820" size="260,50" font="FootFont;46" halign="center" valign="center" foregroundColor="#ffffff" transparent="1" />
	<eLabel position="750,880" size="260,5" backgroundColor="#FFFF00" />
	<widget name="key_yellow" position="750,820" size="260,50" font="FootFont;46" halign="center" valign="center" foregroundColor="#ffffff" transparent="1" />
	<eLabel position="1070,880" size="260,5" backgroundColor="#0000FF" />
	<widget name="key_blue" position="1070,820" size="260,50" font="FootFont;46" halign="center" valign="center" foregroundColor="#ffffff" transparent="1" />
</screen>"""

if DreamOS():
	SKIN_NotifSoundFileSelect = """
	<screen name="NotifSoundFileSelect" position="center,center" size="1400,850" title="%s">
		<eLabel position="200,780" size="250,4" foregroundColor="#00ff2525" backgroundColor="#00ff2525"/>
		<eLabel position="580,780" size="250,4" foregroundColor="#00389416" backgroundColor="#00389416"/>
		<eLabel position="960,780" size="250,4" foregroundColor="#00389416" backgroundColor="#000080ff"/>
		<widget name="list_head" position="20,20" size="1360,50" foregroundColor="#00cccc40"/>
		<widget name="checkList" position="20,80" size="1360,620" scrollbarMode="showOnDemand"/>
		<widget source="key_red" render="Label" position="200,720" zPosition="1" size="250,50" font="Regular;36" halign="center" valign="center" backgroundColor="#9f1313" transparent="1" />
		<widget source="key_green" render="Label" position="580,720" zPosition="1" size="250,50" font="Regular;36" halign="center" valign="center" backgroundColor="#1f771f" transparent="1" />
		<widget source="key_blue" render="Label" position="960,720" zPosition="1" size="250,50" font="Regular;36" halign="center" valign="center" backgroundColor="#1f771f" transparent="1" />
	</screen>""".format(title378)
else:
	SKIN_NotifSoundFileSelect = """
	<screen name="NotifSoundFileSelect" position="center,center" size="1400,850" title="%s">
		<eLabel position="200,780" size="250,4" foregroundColor="#00ff2525" backgroundColor="#00ff2525"/>
		<eLabel position="580,780" size="250,4" foregroundColor="#00389416" backgroundColor="#00389416"/>
		<eLabel position="960,780" size="250,4" foregroundColor="#00389416" backgroundColor="#000080ff"/>
		<widget name="list_head" position="20,20" size="1360,50" font="Regular;36" foregroundColor="#00cccc40"/>
		<widget name="checkList" position="20,80" size="1360,620" font="Regular;42" itemHeight="65" scrollbarMode="showOnDemand"/>
		<widget source="key_red" render="Label" position="200,720" zPosition="1" size="250,50" font="Regular;36" halign="center" valign="center" backgroundColor="#9f1313" transparent="1" />
		<widget source="key_green" render="Label" position="580,720" zPosition="1" size="250,50" font="Regular;36" halign="center" valign="center" backgroundColor="#1f771f" transparent="1" />
		<widget source="key_blue" render="Label" position="960,720" zPosition="1" size="250,50" font="Regular;36" halign="center" valign="center" backgroundColor="#1f771f" transparent="1" />
	</screen>""".format(title378)

if DreamOS():
	SKIN_NotifSoundScreen = """
	<screen name="NotifSoundScreen" position="center,center" size="1400,1222" title="%s">
		<eLabel position="300,1205" size="300,6" foregroundColor="#00ff2525" backgroundColor="#00ff2525"/>
		<eLabel position="800,1205" size="300,6" foregroundColor="#00389416" backgroundColor="#00389416"/>
		<widget name="config" position="20,20" size="1360,1102" scrollbarMode="showOnDemand"/>
		<widget source="key_red" render="Label" position="300,1150" zPosition="1" size="300,50" font="Regular;45" halign="center" valign="center" backgroundColor="#9f1313" transparent="1" />
		<widget source="key_green" render="Label" position="800,1150" zPosition="1" size="300,50" font="Regular;45" halign="center" valign="center" backgroundColor="#1f771f" transparent="1" />
		</screen>""".format(title369)
else:
	SKIN_NotifSoundScreen = """
	<screen name="NotifSoundScreen" position="center,center" size="1400,1222" title="%s">
		<eLabel position="300,1205" size="300,6" foregroundColor="#00ff2525" backgroundColor="#00ff2525"/>
		<eLabel position="800,1205" size="300,6" foregroundColor="#00389416" backgroundColor="#00389416"/>
		<widget name="config" position="20,20" size="1360,1102" font="Regular;42" itemHeight="65" scrollbarMode="showOnDemand"/>
		<widget source="key_red" render="Label" position="300,1150" zPosition="1" size="300,50" font="Regular;45" halign="center" valign="center" backgroundColor="#9f1313" transparent="1" />
		<widget source="key_green" render="Label" position="800,1150" zPosition="1" size="300,50" font="Regular;45" halign="center" valign="center" backgroundColor="#1f771f" transparent="1" />
		</screen>""".format(title369)

SKIN_KeyCaptureScreen = """
<screen position="center,center" size="874,220" title="" flags="wfNoBorder">
	<widget name="label" position="10,10" size="860,203" font="Regular;50" halign="center" valign="center"/>
</screen>
"""

SKIN_SoundPlayPopup = """
<screen name="SoundPlayPopup" position="center,center" size="976,172" title="Playing sound" flags="wfNoBorder" backgroundColor="#16000000">
	<widget name="filename" position="10,10" size="952,155" font="Regular;35" halign="center" valign="center" backgroundColor="#16000000"/>
</screen>
"""
