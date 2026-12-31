# -*- coding: utf-8 -*-
import json
import re
import os
import subprocess
import time
import requests
import ssl
import unicodedata
from twisted.internet import defer
from twisted.internet.threads import deferToThread
from twisted.python.failure import Failure
from twisted.web.client import getPage
from Components.config import config

from .compat import *
from .setup import *
from .fetch_sources import WebClientContextFactory


## url for Standings table for sofascore
json_urls = {
	"championsleague": "https://www.sofascore.com/tournament/football/europe/uefa-champions-league/7#id:96518",
	"europaleague": "https://www.sofascore.com/tournament/football/europe/uefa-europa-league/679#id:96522",
	"ConferenceLeague": "https://www.sofascore.com/tournament/football/europe/uefa-europa-conference-league/17015#id:96529",
	"premierleague": "https://www.sofascore.com/tournament/football/england/premier-league/17#id:96668",
	"championship": "https://www.sofascore.com/tournament/football/england/championship/18#id:97037",
	"seriea": "https://www.sofascore.com/tournament/football/italy/serie-a/23#id:95836",
	"ligue1": "https://www.sofascore.com/tournament/football/france/ligue-1/34#id:96127",
	"laliga": "https://www.sofascore.com/tournament/football/spain/laliga/8#id:97268",
	"laliga2": "https://www.sofascore.com/tournament/football/spain/laliga-2/54#id:97280",
	"bundesliga": "https://www.sofascore.com/tournament/football/germany/bundesliga/35#id:97464",
	"bundesliga2": "https://www.sofascore.com/tournament/football/germany/2-bundesliga/44#id:97406",
	"liganos": "https://www.sofascore.com/tournament/football/portugal/liga-portugal-betclic/238#id:97436",
	"belgianpro": "https://www.sofascore.com/tournament/football/belgium/pro-league/38#id:96616",
	"superLig": "https://www.sofascore.com/tournament/football/turkey/trendyol-super-lig/52#id:98080",
	"eredivisie": "https://www.sofascore.com/tournament/football/netherlands/eredivisie/37#id:96143",
	"saudiarabia": "https://www.sofascore.com/tournament/football/saudi-arabia/saudi-pro-league/955#id:99275",
	"afcchampions": "https://www.sofascore.com/tournament/football/asia/afc-champions-league/463#id:99217",
	"afcchampionstwo": "https://www.sofascore.com/tournament/football/asia/afc-cup/668#id:97465",
	"basketball": "https://www.sofascore.com/tournament/basketball/international/euroleague/138#id:99582",
	"nba": "https://www.sofascore.com/tournament/basketball/usa/nba/132#id:100772",
	"hockey": "https://www.sofascore.com/tournament/ice-hockey/usa/nhl/234#id:98450",
	"nfl": "https://www.sofascore.com/tournament/american-football/usa/nfl/9464#id:94366",
}

## url for Standings table for ESPN
ESPN_SLUGS = {
	"championsleague": "uefa.champions",
	"europaleague": "uefa.europa",
	"conferenceleague": "uefa.europa.conf",
	"euroleague": "basketball/euroleague",
	"basketball": "basketball/euroleague",
	"nba": "basketball/nba",
	"premierleague": "eng.1",
	"championship": "eng.2",
	"seriea": "ita.1",
	"ligue1": "fra.1",
	"laliga": "esp.1",
	"laliga2": "esp.2",
	"bundesliga": "ger.1",
	"bundesliga2": "ger.2",
	"liganos": "por.1",
	"belgianpro": "bel.1",
	"superlig": "tur.1",
	"eredivisie": "ned.1",
	"saudiarabia": "ksa.1",
	"afcchampions": "afc.champions",
	"afcchampionstwo": "afc.cup",
}


def _make_sofa_session_py2():
	if debug_Standings or debug_MatchDetails or debug_MatchStatistics or debug_MatchMedia:
		logdata("SofaSession", "Building PY2 session with TLSAdapter...")

	session = requests.Session()

	try:
		from .fetch_sources import TLSAdapter, _load_ss_cookies
		session.mount("https://", TLSAdapter())
		if debug_Standings or debug_MatchDetails or debug_MatchStatistics or debug_MatchMedia:
			logdata("SofaSession", "Mounted https:// adapter successfully")
	except Exception as _me:
		if debug_Standings or debug_MatchDetails or debug_MatchStatistics or debug_MatchMedia:
			logdata("SofaSession", "Mount adapter FAILED: %s" % str(_me))
		_load_ss_cookies = None

	try:
		if _load_ss_cookies is not None:
			_load_ss_cookies(session)
			if debug_Standings or debug_MatchDetails or debug_MatchStatistics or debug_MatchMedia:
				logdata("SofaSession", "Loaded cookies, count=%d" % len(session.cookies))
	except Exception as _le:
		if debug_Standings or debug_MatchDetails or debug_MatchStatistics or debug_MatchMedia:
			logdata("SofaSession", "Cookie load FAILED: %s" % str(_le))

	return session


def is_standings_available(source, link):
	if link.lower() in ("basketball", "euroleague"):
		return True
	if source == "espn":
		return link.lower() in ESPN_SLUGS
	if source == "sportscore":
		return False
	if source in ("flashscore", "fotmob", "livescore"):
		return link in json_urls
	return link in json_urls


def get_standings_url(source, link):
	if link.lower() in ("basketball", "euroleague"):
		return json_urls.get("basketball")
	if source == "espn":
		return link if link.lower() in ESPN_SLUGS else None
	if source == "sportscore":
		return None
	if source in ("flashscore", "fotmob"):
		return json_urls.get(link)
	return json_urls.get(link)


FS_BASE = "https://global.flashscore.ninja/2/x/feed/"
FS_HEADERS = {
	'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
	'x-fsign': 'SW9D1eZo',
	'Referer': 'https://www.flashscore.com/',
	'Accept': '*/*',
}


def _fs_request(endpoint, timeout=20):
	try:
		headers = dict(FS_HEADERS)
		# Reuse the same fsign fetcher from fetch_sources
		from .fetch_sources import _get_fs_fsign
		headers['x-fsign'] = _get_fs_fsign()
		r = requests.get(FS_BASE + endpoint, headers=headers, timeout=timeout, verify=False)
		if r.status_code == 200:
			return r.text
		return None
	except Exception:
		return None

def _fs_parse(text):
	if not text:
		return []
	blocks = []
	for chunk in text.split('~'):
		chunk = chunk.strip()
		if not chunk or '÷' not in chunk:
			continue
		fields = []
		for f in chunk.split('¬'):
			if '÷' not in f:
				continue
			k, v = f.split('÷', 1)
			fields.append((k, v))
		if fields:
			blocks.append(fields)
	return blocks


# =========================================================
# Standings
# =========================================================

class StandingsFetcherBase(object):
	def __init__(self, screen, league, url):
		self.screen = screen
		self.league = league
		self.url = url

	def fetch(self):
		raise NotImplementedError


class SofaScoreStandings(StandingsFetcherBase):
	def fetch(self):
		if debug_Standings:
			logdata("StandingsScreen", "SofaScore.fetch started | league=%s | url=%s" % (self.league, self.url))
		url_to_parse = self.url
		if not isinstance(url_to_parse, compat_str):
			url_to_parse = str(url_to_parse)
		parsed_url = compat_urlparse(url_to_parse)
		path_parts = [p for p in parsed_url.path.split('/') if p]
		tournament_id = None
		season_id = None
		try:
			if path_parts and path_parts[-1].isdigit():
				tournament_id = path_parts[-1]
			if parsed_url.fragment and parsed_url.fragment.startswith('id:'):
				season_id = parsed_url.fragment.split(':')[-1]
		except Exception as e:
			if debug_Standings:
				logdata("StandingsScreen", "ERROR during URL parsing: %s" % str(e))
		if debug_Standings:
			logdata("StandingsScreen", "Parsed tournament_id=%s season_id=%s" % (tournament_id, season_id))
		if not tournament_id or not season_id or not tournament_id.isdigit() or not season_id.isdigit():
			if debug_Standings:
				logdata("StandingsScreen", "CRITICAL ERROR: Failed to extract numeric IDs.")
			self.screen.standings_data = []
			self.screen.display_standings()
			return
		api_url = "https://www.sofascore.com/api/v1/unique-tournament/{}/season/{}/standings/total".format(tournament_id, season_id)
		if debug_Standings:
			logdata("StandingsScreen", "Using SofaScore API URL: %s" % api_url)

		def _fetch_standings_curl():
			cookie_file = "/tmp/ss_cf_cookies.txt"
			try:
				subprocess.call(["/usr/bin/curl_chrome150", "-s", "-L", "-k", "--max-time", "15", "-c", cookie_file, "https://www.sofascore.com/", "-o", "/dev/null"], stderr=subprocess.PIPE)
				out = subprocess.check_output([
					"/usr/bin/curl_chrome150", "-s", "-L", "-k",
					"--max-time", "20",
					"-b", cookie_file,
					"-H", "X-Requested-With: XMLHttpRequest",
					"-H", "Accept: application/json, text/plain, */*",
					"-H", "Referer: https://www.sofascore.com/",
					"-H", "Origin: https://www.sofascore.com",
					api_url
				], stderr=subprocess.PIPE)
				if out:
					if debug_Standings:
						logdata("StandingsScreen", "Curl fetch OK, len=%d" % len(out))
					return out
			except Exception as e:
				if debug_Standings:
					logdata("StandingsScreen", "Curl fetch failed: %s" % str(e))
			
			# Fallback to requests if curl fails
			try:
				headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36', 'Referer': 'https://www.sofascore.com/', 'Origin': 'https://www.sofascore.com', 'Accept': 'application/json'}
				r = requests.get(api_url, headers=headers, timeout=15, verify=False)
				if r.status_code == 200:
					return r.content
			except Exception:
				pass
			return None
			
		def _debug_parse_wrapper(raw_data):
			if debug_Standings:
				logdata("StandingsScreen", "DEBUG: Callback triggered -> Sending data to _parse_standings_data. Data length: %s" % (len(raw_data) if raw_data else 0))
			self.screen._parse_standings_data(raw_data)

		d = deferToThread(_fetch_standings_curl)
		d.addCallback(_debug_parse_wrapper)
		d.addErrback(self.screen._standing_error_handler, api_url)


class ESPNStandings(StandingsFetcherBase):
	def fetch(self):
		if debug_Standings:
			logdata("StandingsScreen", "ESPN.fetch started | league=%s" % self.league)
		slug = ESPN_SLUGS.get(self.league.lower())
		if not slug:
			if debug_Standings:
				logdata("StandingsScreen", "ESPN: no mapping for league %s" % self.league)
			self.screen.standings_data = []
			self.screen.display_standings()
			return
		sport_type = "soccer"
		if slug.startswith("basketball/"):
			sport_type = "basketball"
			slug = slug.replace("basketball/", "")
		url = "https://site.api.espn.com/apis/v2/sports/{}/{}/standings".format(sport_type, slug)
		if slug == "euroleague":
			url += "?season=2026"
		if debug_Standings:
			logdata("StandingsScreen", "ESPN API URL: %s" % url)
		def _fetch():
			try:
				r = requests.get(url, timeout=15, verify=False, headers={
					'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
					'Accept': 'application/json',
				})
				if debug_Standings:
					logdata("StandingsScreen", "ESPN HTTP status=%d len=%d" % (r.status_code, len(r.content) if r.content else 0))
				if r.status_code == 200:
					return r.content
				return None
			except Exception as e:
				if debug_Standings:
					logdata("StandingsScreen", "ESPN fetch error: %s" % str(e)[:200])
				return None
		d = deferToThread(_fetch)
		d.addCallback(self._parse)
		d.addErrback(self._err)

	def _err(self, failure):
		if debug_Standings:
			logdata("StandingsScreen", "ESPN deferred errback: %s" % failure.getErrorMessage())
		self.screen.standings_data = []
		try:
			self.screen.display_standings()
		except Exception:
			pass

	def _parse(self, raw):
		if debug_Standings:
			logdata("StandingsScreen", "ESPN._parse started | raw_len=%d" % (len(raw) if raw else 0))
		if not raw:
			if debug_Standings:
				logdata("StandingsScreen", "ESPN._parse: no raw data")
			self.screen.standings_data = []
			try:
				self.screen.display_standings()
			except Exception:
				pass
			return
		try:
			data = json.loads(raw.decode('utf-8', 'ignore'))
		except Exception as e:
			if debug_Standings:
				logdata("StandingsScreen", "ESPN._parse JSON error: %s" % str(e))
			self.screen.standings_data = []
			try:
				self.screen.display_standings()
			except Exception:
				pass
			return
		if debug_Standings:
			logdata("StandingsScreen", "ESPN._parse TOP_KEYS: %s" % list(data.keys())[:15])
		standings = []
		children = data.get("children", []) or [data]
		if debug_Standings:
			logdata("StandingsScreen", "ESPN._parse children=%d" % len(children))
		for child in children:
			group_name = child.get("name", "")
			if group_name:
				title = "Table %s" % group_name
				if not PY3:
					title = title.encode("utf-8")
				standings.append(title)
			table = child.get("standings", {})
			entries = table.get("entries", [])
			if debug_Standings:
				logdata("StandingsScreen", "ESPN._parse child='%s' entries=%d" % (group_name, len(entries)))
			for entry in entries:
				team = entry.get("team", {})
				team_name = team.get("displayName", "Unknown")
				logo_url = ""
				logos = team.get("logos", [])
				if logos:
					logo_url = logos[0].get("href", "")
				stats = {}
				for stat in entry.get("stats", []):
					stats[stat.get("name", "")] = stat.get("displayValue", stat.get("value", ""))
				position = str(stats.get("rank", ""))
				played = str(stats.get("gamesPlayed", ""))
				wins = str(stats.get("wins", ""))
				draws = str(stats.get("ties", ""))
				losses = str(stats.get("losses", ""))
				points = str(stats.get("points", ""))
				goals_scored = str(stats.get("pointsFor", ""))
				goals_conceded = str(stats.get("pointsAgainst", ""))
				goal_diff = str(stats.get("pointDifferential", ""))
				standings.append([
					team_name, position, played, points, wins, draws, losses,
					goals_scored, goals_conceded, goal_diff, logo_url
				])
		if debug_Standings:
			logdata("StandingsScreen", "ESPN._parse total standings=%d" % len(standings))
		self.screen.standings_data = standings
		if standings:
			deferToThread(self.screen.check_and_download_logos).addCallback(lambda x: self.screen.display_standings())
		else:
			try:
				self.screen.display_standings()
			except Exception:
				pass


class SportScoreStandings(StandingsFetcherBase):
	def fetch(self):
		if debug_Standings:
			logdata("StandingsScreen", "SportScore standings not implemented")
		self.screen.standings_data = []
		try:
			self.screen.display_standings()
		except Exception:
			pass


class FlashscoreStandings(StandingsFetcherBase):
	def fetch(self):
		sofa = SofaScoreStandings(self.screen, self.league, self.url)
		sofa.fetch()


def get_standings_fetcher(source, screen, league, url):
	if league.lower() in ("basketball", "euroleague"):
		return SofaScoreStandings(screen, league, url)
	if source == "espn":
		return ESPNStandings(screen, league, url)
	if source == "sportscore":
		return SportScoreStandings(screen, league, url)
	# Use SofaScoreStandings directly for flashscore, fotmob, and sofascore to ensure Py2 compatibility
	return SofaScoreStandings(screen, league, url)


# =========================================================
# Match Details
# =========================================================

class MatchDetailsFetcherBase(object):
	def __init__(self, screen, event_id):
		self.screen = screen
		self.event_id = event_id

	def fetch(self):
		raise NotImplementedError


class SofaScoreMatchDetails(MatchDetailsFetcherBase):
	def fetch(self):
		if debug_MatchDetails:
			logdata("MatchDetails", "SofaScore.fetch started | event_id=%s" % self.event_id)
		url_incidents = "https://www.sofascore.com/api/v1/event/{}/incidents".format(self.event_id)
		url_event = "https://www.sofascore.com/api/v1/event/{}".format(self.event_id)
		if debug_MatchDetails:
			logdata("MatchDetails", "URL incidents=%s" % url_incidents)
			logdata("MatchDetails", "URL event=%s" % url_event)

		def _fetch_details():
			def _get_data(url):
				try:
					out = subprocess.check_output([
						"/usr/bin/curl_chrome150", "-s", "-L", "-k",
						"--max-time", "20",
						"-b", "/tmp/ss_cf_cookies.txt",
						"-H", "X-Requested-With: XMLHttpRequest",
						"-H", "Accept: application/json, text/plain, */*",
						"-H", "Referer: https://www.sofascore.com/",
						"-H", "Origin: https://www.sofascore.com",
						url
					], stderr=subprocess.PIPE)
					if out:
						return json.loads(out.decode('utf-8', 'ignore'))
				except Exception:
					pass
				return None
			
			r1 = _get_data(url_incidents)
			r2 = _get_data(url_event)

			if isinstance(r1, dict):
				raw_incidents = r1.get('incidents', [])

				if isinstance(raw_incidents, list):
					normalized = []

					for index, raw_inc in enumerate(raw_incidents):
						if not isinstance(raw_inc, dict):
							continue

						inc = dict(raw_inc)

						try:
							minute = int(inc.get('time') or 0)
						except (TypeError, ValueError):
							minute = 0

						try:
							added_time = int(inc.get('addedTime') or 0)
						except (TypeError, ValueError):
							added_time = 0

						if added_time >= 999:
							sort_added = 999
							inc['time_display'] = str(minute)
						elif added_time > 0:
							sort_added = added_time
							inc['time_display'] = "%d+%d" % (minute, added_time)
						else:
							sort_added = 0
							inc['time_display'] = str(minute)

						inc['sequence'] = (
							minute * 1000000 +
							sort_added * 1000 +
							index
						)

						raw_id = inc.get('inc_id') or inc.get('id')
						if raw_id is not None:
							inc['inc_id'] = str(raw_id)

						if inc.get('incidentType') == 'varDecision':
							inc['var_decision'] = (
								inc.get('incidentClass') or
								inc.get('decision') or ''
							)
							inc['var_confirmed'] = inc.get('confirmed')
							inc['incidentType'] = 'var'

						normalized.append(inc)

					r1['incidents'] = sorted(
						normalized,
						key=lambda item: item.get('sequence', 0)
					)

			if not r1 and not r2:
				return None

			return [r1 or {}, r2 or {}]
			
			if not r1 and not r2:
				return None

			return [r1 or {}, r2 or {}]

		d = deferToThread(_fetch_details)
		d.addCallback(self.screen.process_data)
		d.addErrback(self._err)

	def _err(self, failure):
		if debug_MatchDetails:
			logdata("MatchDetails", "SofaScore deferred error: %s" % failure.getErrorMessage())

		self.screen.process_data(None)


class ESPNMatchDetails(MatchDetailsFetcherBase):
	def fetch(self):
		if debug_MatchDetails:
			logdata("MatchDetails", "ESPN.fetch started | event_id=%s" % self.event_id)
		raw_eid = str(self.event_id or "").strip()
		if not raw_eid:
			if debug_MatchDetails:
				logdata("MatchDetails", "ESPN: empty event_id")
			self.screen.process_data(None)
			return
		if "|" in raw_eid:
			league_slug, ev_id = raw_eid.split("|", 1)
			slug = league_slug.strip() if league_slug and league_slug.strip().lower() not in ("", "none", "null") else "all"
			ev_id = ev_id.strip()
		else:
			slug = "all"
			ev_id = raw_eid

		def _resolve_espn_event_id(cur_slug, cur_ev_id):
			if cur_ev_id and cur_ev_id.isdigit():
				return cur_slug, cur_ev_id
			h_name = (getattr(self.screen, "home_full", "") or getattr(self.screen, "home_name", "") or "").lower().strip()
			a_name = (getattr(self.screen, "away_full", "") or getattr(self.screen, "away_name", "") or "").lower().strip()
			if not h_name or not a_name:
				return cur_slug, cur_ev_id
			try:
				sb_url = "https://site.api.espn.com/apis/site/v2/sports/soccer/all/scoreboard"
				r = requests.get(sb_url, timeout=12, verify=False, headers={
					'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
					'Accept': 'application/json',
				})
				if r.status_code == 200:
					sdata = r.json()
					for ev in sdata.get("events", []) or []:
						comps = (ev.get("competitions") or [{}])[0]
						competitors = comps.get("competitors") or []
						names = " ".join(
							(c.get("team", {}).get("displayName", "") + " " + c.get("team", {}).get("shortName", ""))
							for c in competitors
						).lower()
						if any(w in names for w in h_name.split() if len(w) > 3) and any(w in names for w in a_name.split() if len(w) > 3):
							lg_slug = ((ev.get("league") or {}).get("slug") or cur_slug or "all").strip()
							return lg_slug, str(ev.get("id") or "")
			except Exception:
				pass
			return cur_slug, cur_ev_id

		def _fetch_all():
			res_slug, res_ev_id = _resolve_espn_event_id(slug, ev_id)
			cur_summary_url = "https://site.api.espn.com/apis/site/v2/sports/soccer/{}/summary?event={}".format(res_slug, res_ev_id)
			cur_plays_url = None
			if res_slug != "all" and res_ev_id:
				cur_plays_url = "https://sports.core.api.espn.com/v2/sports/soccer/leagues/{}/events/{}/competitions/{}/plays?limit=1000".format(res_slug, res_ev_id, res_ev_id)
			if debug_MatchDetails:
				logdata("MatchDetails", "ESPN summary URL=%s" % cur_summary_url)
				if cur_plays_url:
					logdata("MatchDetails", "ESPN plays URL=%s" % cur_plays_url)
			results = {"summary": None, "plays": None}
			try:
				r = requests.get(cur_summary_url, timeout=15, verify=False, headers={
					'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
					'Accept': 'application/json',
				})
				if r.status_code == 200:
					results['summary'] = r.content
			except Exception as e:
				if debug_MatchDetails:
					logdata("MatchDetails", "ESPN summary fetch error: %s" % str(e)[:200])
			if cur_plays_url:
				try:
					all_items = []
					page = 1
					while page <= 20:
						page_url = cur_plays_url + "&page=" + str(page)
						r = requests.get(page_url, timeout=15, verify=False, headers={
							'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
							'Accept': 'application/json',
						})
						if r.status_code != 200:
							if debug_MatchDetails:
								logdata("MatchDetails", "ESPN plays HTTP status=%d page=%d" % (r.status_code, page))
							break
						page_data = r.json()
						page_items = page_data.get('items', []) or []
						if debug_MatchDetails:
							logdata("MatchDetails", "ESPN plays page=%d items=%d pageCount=%s" % (page, len(page_items), page_data.get('pageCount', '?')))
						if not page_items:
							break
						all_items.extend(page_items)
						page_count = page_data.get('pageCount', 1) or 1
						if page >= page_count:
							break
						page += 1
					results['plays'] = json.dumps({"items": all_items}).encode('utf-8')
				except Exception as e:
					if debug_MatchDetails:
						logdata("MatchDetails", "ESPN plays fetch error: %s" % str(e)[:200])
			return results

		d = deferToThread(_fetch_all)
		d.addCallback(self._convert)
		d.addErrback(self._err)

	def _err(self, failure):
		if debug_MatchDetails:
			logdata("MatchDetails", "ESPN deferred errback: %s" % failure.getErrorMessage())
		self.screen.process_data(None)

	def _convert(self, results):
		if debug_MatchDetails:
			logdata("MatchDetails", "ESPN._convert started")

		summary_raw = results.get('summary') if results else None
		plays_raw = results.get('plays') if results else None

		if not summary_raw:
			if debug_MatchDetails:
				logdata("MatchDetails", "ESPN._convert: no summary data")
			self.screen.process_data(None)
			return

		try:
			data = json.loads(summary_raw.decode('utf-8', 'ignore'))
		except Exception as e:
			if debug_MatchDetails:
				logdata("MatchDetails", "ESPN summary JSON error: %s" % str(e))
			self.screen.process_data(None)
			return

		if not plays_raw:
			plays_list = data.get("plays", []) or data.get("keyEvents", []) or []
			if plays_list:
				plays_raw = json.dumps({"items": plays_list}).encode('utf-8')

		if debug_MatchDetails:
			logdata("MatchDetails", "ESPN summary loaded, plays_raw=%s" % ("yes" if plays_raw else "no"))

		header = data.get("header", {})
		comps = header.get("competitions", [{}])
		comp = comps[0] if comps else {}
		competitors = comp.get("competitors", [])
		home = next((c for c in competitors if c.get("homeAway") == "home"), {})
		away = next((c for c in competitors if c.get("homeAway") == "away"), {})
		status = comp.get("status", {})
		status_type = status.get("type", {})

		ev_js = {
			"event": {
				"homeScore": {"current": home.get("score", 0), "display": home.get("score", 0)},
				"awayScore": {"current": away.get("score", 0), "display": away.get("score", 0)},
				"status": {
					"description": status_type.get("description", status.get("displayClock", "")),
					"type": status_type.get("name", ""),
				}
			}
		}

		incidents = []
		home_team_id = str(home.get("team", {}).get("id", ""))
		away_team_id = str(away.get("team", {}).get("id", ""))

		if debug_MatchDetails:
			logdata("MatchDetails", "ESPN home_team_id=%s away_team_id=%s" % (home_team_id, away_team_id))

		if plays_raw:
			try:
				plays_data = json.loads(plays_raw.decode('utf-8', 'ignore'))
				items = plays_data.get('items', []) or []

				if debug_MatchDetails:
					logdata("MatchDetails", "ESPN plays items=%d" % len(items))

				for play in items:
					try:
						play_type = play.get('type', {}) or {}
						type_text = str(play_type.get('text', '')).lower()
						type_key = str(play_type.get('type', '')).lower()

						clock = play.get('clock', {}) or {}
						time_str = str(clock.get('displayValue', ''))
						time_int = 0
						m = re.search(r'(\d+)', time_str)
						if m:
							time_int = int(m.group(1))

						team_ref = ""
						team_obj = play.get('team') or {}
						if isinstance(team_obj, dict):
							team_ref = team_obj.get('$ref', '')
							if not team_ref:
								team_id = team_obj.get('id')
								if team_id:
									team_ref = "/teams/" + str(team_id)
						is_home = True
						if team_ref and home_team_id:
							tid_match = re.search(r'/teams/(\d+)', team_ref)
							if tid_match:
								tid = tid_match.group(1)
								is_home = (tid == home_team_id)

						text = str(play.get('text', ''))
						player_name = ""
						if text.startswith('Goal!') or text.startswith('Own Goal!') or text.startswith('Penalty!'):
							pm = re.search(r'\.\s*([^(]+?)(?:\s*\(|$)', text)
							if pm:
								player_name = pm.group(1).strip()
						if not player_name:
							pm = re.match(r'^\s*([^(]+?)\s*\(', text)
							if pm:
								player_name = pm.group(1).strip()

						combined = (type_key + " " + type_text).replace('-', ' ')

						if re.search(r'\bsecond\s+yellow\b', combined) or 'yellowred' in combined:
							incidents.append({
								"incidentType": "card",
								"incidentClass": "red",
								"isHome": is_home,
								"time": time_int,
								"player": {"name": player_name},
							})
							continue

						if re.search(r'\byellow\b', combined) and not re.search(r'\bred\b', combined):
							incidents.append({
								"incidentType": "card",
								"incidentClass": "yellow",
								"isHome": is_home,
								"time": time_int,
								"player": {"name": player_name},
							})
							continue

						if re.search(r'\bred\b', combined) and not re.search(r'\byellow\b', combined):
							incidents.append({
								"incidentType": "card",
								"incidentClass": "red",
								"isHome": is_home,
								"time": time_int,
								"player": {"name": player_name},
							})
							continue

						if 'penalty' in combined and 'scored' in combined and 'miss' not in combined:
							incidents.append({
								"incidentType": "goal",
								"incidentClass": "penalty",
								"isHome": is_home,
								"time": time_int,
								"player": {"name": player_name},
							})
							continue

						_tl = text.lower()
						_is_real_goal = play.get('scoringPlay', False) or text.startswith('Goal!') or text.startswith('Own Goal!')
						if not play.get('scoringPlay', False):
							if 'goal kick' in _tl or 'goalkeeper' in _tl or 'goal attempt' in _tl or 'goal saved' in _tl or 'goal disallowed' in _tl or 'no goal' in _tl:
								_is_real_goal = False

						if _is_real_goal:
							incident_class = "regular"
							if play.get('ownGoal', False) or 'own goal' in combined:
								incident_class = "owngoal"
							elif play.get('penaltyKick', False) or 'penalty' in combined:
								incident_class = "penalty"
							incidents.append({
								"incidentType": "goal",
								"incidentClass": incident_class,
								"isHome": is_home,
								"time": time_int,
								"player": {"name": player_name},
								"homeScore": home.get("score", 0),
								"awayScore": away.get("score", 0)
							})
							continue

						if 'substitution' in combined:
							player_in = ""
							player_out = player_name

							rm = re.search(r'(?:Substitution,\s*[^.]+\.\s*)?(.+?)\s+replaces\s+(.+?)(?:\s+because\b|\.$|$)', text, re.IGNORECASE)
							if rm:
								player_in = rm.group(1).strip()
								player_out = rm.group(2).strip().rstrip('.')
							else:
								participants = play.get('participants', []) or []
								for p in participants:
									if not isinstance(p, dict):
										continue
									p_name = p.get('athlete', {}).get('displayName', '')
									if p_name and p_name != player_out:
										player_in = p_name
										break

							incidents.append({
								"incidentType": "substitution",
								"isHome": is_home,
								"time": time_int,
								"playerIn": {"name": player_in},
								"playerOut": {"name": player_out},
							})
							continue

					except Exception as pe:
						if debug_MatchDetails:
							logdata("MatchDetails", "ESPN play parse error: %s" % str(pe)[:150])
						continue

				if debug_MatchDetails:
					logdata("MatchDetails", "ESPN._convert produced incidents=%d" % len(incidents))

			except Exception as e:
				if debug_MatchDetails:
					logdata("MatchDetails", "ESPN plays JSON error: %s" % str(e))
		else:
			if debug_MatchDetails:
				logdata("MatchDetails", "ESPN._convert: no plays data")

		inc_js = {"incidents": incidents}
		self.screen.process_data([inc_js, ev_js])


class SportScoreMatchDetails(MatchDetailsFetcherBase):
	def fetch(self):
		if debug_MatchDetails:
			logdata("MatchDetails", "SportScore details not implemented")
		self.screen.process_data(None)


class FotMobMatchDetails(MatchDetailsFetcherBase):
	def fetch(self):
		if debug_MatchDetails:
			logdata("MatchDetails", "FotMob.fetch started | event_id=%s" % self.event_id)
		url = "https://www.fotmob.com/api/data/matchDetails?matchId=" + self.event_id
		def _fetch():
			try:
				r = requests.get(url, timeout=15, verify=False, headers={
					'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
					'Accept': 'application/json',
					'Referer': 'https://www.fotmob.com/',
				})
				if r.status_code == 200:
					return r.content
				return None
			except Exception as e:
				if debug_MatchDetails:
					logdata("MatchDetails", "FotMob fetch error: %s" % str(e)[:200])
				return None
		d = deferToThread(_fetch)
		d.addCallback(self._convert)
		d.addErrback(self._err)

	def _err(self, failure):
		if debug_MatchDetails:
			logdata("MatchDetails", "FotMob deferred errback: %s" % failure.getErrorMessage())
		self.screen.process_data(None)

	def _convert(self, raw):
		if not raw:
			self.screen.process_data(None)
			return
		try:
			data = json.loads(raw.decode('utf-8', 'ignore'))
		except Exception as e:
			if debug_MatchDetails:
				logdata("MatchDetails", "FotMob JSON error: %s" % str(e))
			self.screen.process_data(None)
			return

		incidents = []
		match_facts = data.get("content", {}).get("matchFacts", {})
		events = match_facts.get("events", {}).get("events", [])
		
		for ev in events:
			try:
				itype = ev.get("type")
				time = ev.get("time", 0)
				is_home = ev.get("isHome", True)
				player = ev.get("player", {})
				player_name = player.get("name", "")

				if itype == "Goal":
					is_own = ev.get("ownGoal", False)
					is_pen = ev.get("isPenalty", False)
					ic_class = "owngoal" if is_own else ("penalty" if is_pen else "regular")
					incidents.append({
						"incidentType": "goal",
						"incidentClass": ic_class,
						"isHome": is_home,
						"time": time,
						"player": {"name": player_name},
						"homeScore": ev.get("homeScore", 0),
						"awayScore": ev.get("awayScore", 0)
					})
				elif itype == "Card":
					card_type = str(ev.get("card", "Yellow")).lower()
					card_class = "yellow"
					if "red" in card_type:
						card_class = "red"
					
					incidents.append({
						"incidentType": "card",
						"incidentClass": card_class,
						"isHome": is_home,
						"time": time,
						"player": {"name": player_name},
						"reason": ev.get("reason", ""),
					})
				elif itype == "Substitution":
					swap = ev.get("swap", [])
					player_in = swap[0].get("name", "") if len(swap) > 0 else ""
					player_out = swap[1].get("name", "") if len(swap) > 1 else ""
					incidents.append({
						"incidentType": "substitution",
						"isHome": is_home,
						"time": time,
						"playerIn": {"name": player_in},
						"playerOut": {"name": player_out},
					})
			except Exception:
				continue

		header = data.get("header", {})
		teams = header.get("teams", [])
		home_team = next((t for t in teams if t.get("isHome")), {})
		away_team = next((t for t in teams if not t.get("isHome")), {})
		
		home_score = home_team.get("score", 0)
		away_score = away_team.get("score", 0)
		
		status = match_facts.get("infoBox", {}).get("status", {})
		status_desc = status.get("statusText") or status.get("reason", {}).get("long") or "Ended"
		
		ev_js = {"event": {
			"homeScore": {"current": home_score, "display": home_score},
			"awayScore": {"current": away_score, "display": away_score},
			"status": {"description": status_desc}
		}}

		inc_js = {"incidents": incidents}
		self.screen.process_data([inc_js, ev_js])


class LivescoreMatchDetails(MatchDetailsFetcherBase):
	def fetch(self):
		if debug_MatchDetails:
			logdata("MatchDetails", "Livescore.fetch started | event_id=%s" % self.event_id)

		base_url = "https://prod-cdn-public-api.livescore.com/v1/api/app"
		event_id = str(self.event_id)
		urls = {
			'incidents': "%s/incidents/soccer/%s?locale=en" % (base_url, event_id),
			'scoreboard': "%s/scoreboard/soccer/%s?locale=en" % (base_url, event_id),
			'lineups': "%s/lineups/soccer/%s?locale=en" % (base_url, event_id),
		}

		def _fetch():
			headers = {
				'User-Agent': 'Mozilla/5.0',
				'Accept': 'application/json'
			}
			result = {}

			for key, url in urls.items():
				try:
					r = requests.get(url, headers=headers, timeout=15, verify=False)
					if r.status_code == 200:
						result[key] = r.json()
					elif debug_MatchDetails:
						logdata("MatchDetails", "LiveScore %s HTTP status=%d" % (key, r.status_code))
				except Exception as e:
					if debug_MatchDetails:
						logdata("MatchDetails", "LiveScore %s error: %s" % (key, str(e)[:150]))
			return result

		d = deferToThread(_fetch)
		d.addCallback(self._convert)
		d.addErrback(self._err)

	def _err(self, failure):
		if debug_MatchDetails:
			logdata("MatchDetails", "LiveScore deferred error: %s" % failure.getErrorMessage())
		self.screen.process_data(None)

	def _convert(self, data):
		if not data:
			self.screen.process_data(None)
			return

		incidents = []
		seen = set()
		unknown_types = set()

		def _number(value, default=0):
			try:
				return int(value)
			except (TypeError, ValueError):
				return default

		def _player(item):
			name = item.get('Pn', '')
			if not name:
				name = "%s %s" % (item.get('Fn', ''), item.get('Ln', ''))
			return str(name).strip()

		def _add_event(item, team_hint=None):
			itype = _number(item.get('IT'), -1)
			if itype == 63:
				return

			is_home = str(item.get('Nm', team_hint or '1')) != '2'
			minute = _number(item.get('Min'))
			extra = _number(item.get('MinEx'))
			player = _player(item)
			score = item.get('Sc')
			score_key = tuple(score) if isinstance(score, (list, tuple)) else ()
			key = (itype, minute, extra, is_home, player, score_key)

			if key in seen:
				return

			ir = str(item.get('IR') or '').strip()

			if itype == 62:
				itype_name = 'var'
				incident_class = 'goalDisallowed'
			elif itype == 36:
				itype_name = 'goal'
				incident_class = 'regular'
			elif itype == 37:
				itype_name = 'goal'
				incident_class = 'penalty'
			elif itype == 39:
				itype_name = 'goal'
				incident_class = 'owngoal'
			elif itype == 38:
				itype_name = 'penaltyMissed'
				incident_class = ''
			elif itype == 43:
				itype_name = 'card'
				incident_class = 'yellow'
			elif itype in (44, 45):
				itype_name = 'card'
				incident_class = 'red'
			else:
				unknown_types.add(itype)
				return

			event = {
				'incidentType': itype_name,
				'isHome': is_home,
				'time': minute,
				'time_display': "%d+%d" % (minute, extra) if extra else str(minute),
				'sequence': minute * 10000 + extra * 100 + _number(item.get('Sor')),
				'player': {'name': player},
				'inc_id': str(item.get('ID') or item.get('Aid') or '')
			}

			if incident_class:
				event['incidentClass'] = incident_class

			if itype == 62:
				event['var_decision'] = 'goalNotAwarded'
				event['var_confirmed'] = True
				event['var_reason'] = title328
				event['inc_id'] = "var_%s_%s_%s_%s" % (
					minute, extra, 1 if is_home else 2,
					item.get('Sor') or item.get('Aid') or player
				)

			if isinstance(score, (list, tuple)) and len(score) >= 2:
				event['homeScore'] = score[0]
				event['awayScore'] = score[1]

			seen.add(key)
			incidents.append(event)

			var_decisions = {
				36: ('goalAwarded', title397),
				37: ('penaltyAwarded', title400),
				38: ('penaltyAwarded', title400),
				45: ('redCardGiven', title404)
			}

			if ir.upper() == 'VAR' and itype in var_decisions:
				decision, reason = var_decisions[itype]
				var_event = dict(event)
				var_event['incidentType'] = 'var'
				var_event['incidentClass'] = decision
				var_event['var_decision'] = decision
				var_event['var_confirmed'] = True
				var_event['var_reason'] = reason
				var_event['inc_id'] = "var_%s_%s_%s_%s_%s" % (
					itype, minute, extra, 1 if is_home else 2,
					item.get('Sor') or item.get('Aid') or player
				)
				incidents.append(var_event)

		def _walk(node, team_hint=None, inherited=None):
			if isinstance(node, list):
				for child in node:
					_walk(child, team_hint, inherited)
				return

			if not isinstance(node, dict):
				return

			context = dict(inherited or {})
			for field in ('Min', 'MinEx', 'Nm', 'Sc', 'Sor', 'Pn', 'Fn', 'Ln'):
				if field in node:
					context[field] = node[field]

			current_team = node.get('Nm', team_hint)
			children = node.get('Incs')

			if isinstance(children, (list, dict)) and children:
				_walk(children, current_team, context)
			elif 'IT' in node:
				event = dict(context)
				event.update(node)
				_add_event(event, current_team)
			else:
				for child in node.values():
					if isinstance(child, (list, dict)):
						_walk(child, team_hint, context)

		inc_data = data.get('incidents') or {}
		raw_incs = inc_data.get('Incs', {}) if isinstance(inc_data, dict) else {}

		if isinstance(raw_incs, dict):
			for team_key, items in raw_incs.items():
				hint = team_key if str(team_key) in ('1', '2') else None
				_walk(items, hint)
		else:
			_walk(raw_incs)

		score_data = data.get('scoreboard') or {}
		event = score_data.get('Event') or score_data.get('event') or score_data

		summary = (
			event.get('Incs-s') or score_data.get('Incs-s') or
			event.get('Incs') or score_data.get('Incs')
		)
		if isinstance(summary, dict):
			for items in summary.values():
				_walk(items)
		else:
			_walk(summary)

		lineups = data.get('lineups') or {}
		subs = lineups.get('Subs', {}) if isinstance(lineups, dict) else {}
		all_subs = []
		if isinstance(subs, dict):
			for items in subs.values():
				if isinstance(items, list):
					all_subs.extend(items)
		elif isinstance(subs, list):
			all_subs = subs

		for player_in in all_subs:
			if not isinstance(player_in, dict) or _number(player_in.get('IT')) != 5:
				continue

			minute = _number(player_in.get('Min'))
			in_id = str(player_in.get('ID', ''))
			out_id = str(player_in.get('IDo', ''))
			player_out = None

			for candidate in all_subs:
				if not isinstance(candidate, dict) or _number(candidate.get('IT')) != 4:
					continue
				if _number(candidate.get('Min')) != minute:
					continue
				if ((out_id and str(candidate.get('ID', '')) == out_id) or
						(in_id and str(candidate.get('IDo', '')) == in_id)):
					player_out = candidate
					break

			in_name = _player(player_in)
			out_name = _player(player_out) if player_out else str(player_in.get('PnO') or '')
			is_home = str(player_in.get('Nm', '1')) != '2'
			extra = _number(player_in.get('MinEx'))
			key = ('substitution', minute, extra, is_home, in_name, out_name)

			if key in seen:
				continue
			seen.add(key)
			incidents.append({
				'incidentType': 'substitution',
				'isHome': is_home,
				'time': minute,
				'time_display': "%d+%d" % (minute, extra) if extra else str(minute),
				'sequence': minute * 10000 + extra * 100 + _number(player_in.get('Sor')),
				'playerIn': {'name': in_name},
				'playerOut': {'name': out_name}
			})

		home_score = event.get('Tr1', 0)
		away_score = event.get('Tr2', 0)
		status_desc = event.get('Eps', '')

		eps = str(status_desc).strip().upper()
		esid = event.get('Esid', 0)
		
		if eps == 'HT' or esid == 10:
			incidents.append({
				'incidentType': 'period',
				'text': 'HT',
				'time': 45
			})
		elif eps == 'FT' or esid == 6 or 'FINISHED' in eps:
			incidents.append({
				'incidentType': 'period',
				'text': 'FT',
				'time': 90
			})
		elif esid == 3 or eps == '2H' or (eps.replace('+', '').isdigit() and int(eps.split('+')[0]) > 45):
			incidents.append({
				'incidentType': 'period',
				'text': '2H',
				'time': 46
			})

		ev_js = {
			'event': {
				'homeScore': {
					'current': home_score,
					'display': home_score,
					'penalties': event.get('Trp1')
				},
				'awayScore': {
					'current': away_score,
					'display': away_score,
					'penalties': event.get('Trp2')
				},
				'status': {
					'description': status_desc
				}
			}
		}

		if debug_MatchDetails:
			logdata("MatchDetails", "LiveScore incidents=%d score=%s-%s" % (
				len(incidents), home_score, away_score
			))
			logdata("MatchDetails", "LiveScore unknown IT types=%s" % sorted(unknown_types))

		self.screen.process_data([{'incidents': incidents}, ev_js])


class FlashscoreMatchDetails(MatchDetailsFetcherBase):
	def fetch(self):
		if debug_MatchDetails:
			logdata("MatchDetails", "Flashscore.fetch started | event_id=%s" % self.event_id)
		def _fetch():
			text = _fs_request("df_sui_1_{0}".format(self.event_id), timeout=25)
			logdata("MatchDetails_RAW_SUI", "len=%d preview=%s" % (len(text) if text else 0, (text[:800] if text else "EMPTY")))
			return _fs_parse(text) if text else []
		d = deferToThread(_fetch)
		d.addCallback(self._convert)
		d.addErrback(self._err)

	def _err(self, failure):
		if debug_MatchDetails:
			logdata("MatchDetails", "Flashscore deferred errback: %s" % failure.getErrorMessage())
		self.screen.process_data(None)

	def _detect_team_side(self, entry, home_team, away_team):
		ict = (entry.get('ICT', '') or '').strip()
		m = re.search(r'\(([^)]+)\)', ict)
		if m:
			team = m.group(1).strip().lower()
			if home_team and team in home_team.lower():
				return True
			if away_team and team in away_team.lower():
				return False
		return None

	def _parse_minute(self, s):
		s = (s or '').replace("'", '').strip()
		if not s:
			return 0, ''
		m = re.match(r'^(\d+)(?:\+(\d+))?$', s)
		if m:
			base = int(m.group(1))
			extra = int(m.group(2)) if m.group(2) else 0
			return base + extra, s
		m = re.search(r'(\d+)', s)
		if m:
			return int(m.group(1)), s
		return 0, s

	def _convert(self, blocks):
		incidents = []
		prev_home = 0
		prev_away = 0
		final_home = 0
		final_away = 0
		pen_home = None
		pen_away = None
		is_shootout = False
		processed_pens = set()
		processed_cards = set() # Added set to prevent duplicate cards
		if debug_MatchDetails:
			logdata("DEBUG_FS_START", "=== START CONVERT | event_id: %s ===" % self.event_id)

		for block in blocks:
			context = {}
			entries = []
			current = None

			for k, v in block:
				kk = k
				if kk.endswith('X') and len(kk) > 1 and kk not in ('INX', 'IOX'):
					kk = kk[:-1]
				if kk == 'IE':
					if current is not None:
						entries.append(current)
					current = {'IE': v}
				elif current is None:
					context[kk] = v
				else:
					current[kk] = v
			if current is not None:
				entries.append(current)

			if debug_MatchDetails and ('IG' in context or 'IH' in context):
				logdata("DEBUG_FS_BLOCK", "BLOCK CONTEXT -> IG: %s | IH: %s | AC: %s | is_shootout: %s" % (context.get('IG'), context.get('IH'), context.get('AC'), is_shootout))
			if 'IG' in context:
				try:
					val = int(context['IG'])
					if 'penalt' in str(context.get('AC', '')).lower() or is_shootout:
						pen_home = val
					else:
						final_home = val
				except Exception: pass
			if 'IH' in context:
				try:
					val = int(context['IH'])
					if 'penalt' in str(context.get('AC', '')).lower() or is_shootout:
						pen_away = val
					else:
						final_away = val
				except Exception: pass

			if str(context.get('AC', '')).lower() in ('penalties', 'penalty shootout'):
				is_shootout = True

			if not entries:
				continue

			ia = context.get('IA', '')
			ctx_is_home = True if ia == '1' else (False if ia == '2' else None)

			minute, minute_raw = self._parse_minute(context.get('IB', ''))

			goal_entries = []
			card_entries = []
			disallowed_entry = None
			sub_in = None
			sub_out = None

			for e in entries:
				ik = (e.get('IK', '') or '').strip()
				ik_low = ik.lower()
				ict_low = (e.get('ICT', '') or '').strip().lower()
				ie = e.get('IE', '')
				
				if ie == '8' or 'assistance' in ik_low:
					continue
				if 'substitution' in ik_low and 'in' in ik_low:
					sub_in = e
					continue
				if 'substitution' in ik_low and 'out' in ik_low:
					sub_out = e
					continue
				var_text = (ik_low + ' ' + ict_low + ' ' + str(e.get('IL', '')).lower())
				if 'disallowed' in var_text:
					disallowed_entry = e
					continue
				if is_shootout and ('penalty' in ik_low or 'goal' in ik_low or 'missed' in ik_low or 'saved' in ik_low) and 'awarded' not in ik_low:
					is_missed = 'miss' in ik_low or 'sav' in ik_low or 'miss' in ict_low or 'sav' in ict_low or 'miss' in str(e.get('IL', '')).lower()
					side = ctx_is_home if ctx_is_home is not None else True
					p_key = (e.get('IF', ''), side)
					if p_key not in processed_pens:
						processed_pens.add(p_key)
						incidents.append({
							"incidentType": "penaltyShootout",
							"incidentClass": "missed" if is_missed else "scored",
							"isHome": side,
							"time": 0,
							"player": {"name": e.get('IF', '')}
						})
					continue
				if 'goal' in ik_low:
					goal_entries.append(e)
					continue
				if 'yellow' in ik_low or 'red' in ik_low or 'card' in ik_low:
					card_entries.append(e)
					continue

			if sub_in or sub_out:
				pin = sub_in.get('IF', '') if sub_in else ''
				pout = sub_out.get('IF', '') if sub_out else ''
				side = ctx_is_home if ctx_is_home is not None else True
				incidents.append({
					"incidentType": "substitution",
					"isHome": side,
					"time": minute,
					"time_display": minute_raw,
					"playerIn": {"name": pin},
					"playerOut": {"name": pout},
				})
				continue

			if disallowed_entry:
				side = ctx_is_home if ctx_is_home is not None else True
				v_ik = disallowed_entry.get('IK', 'Goal Disallowed')
				v_il = disallowed_entry.get('IL', '')
				v_reason = v_ik
				if v_il and v_il.lower() not in v_ik.lower():
					v_reason = "%s (%s)" % (v_ik, v_il)
				incidents.append({
					"incidentType": "var",
					"incidentClass": "goalDisallowed",
					"isHome": side,
					"time": minute,
					"time_display": minute_raw,
					"player": {"name": disallowed_entry.get('IF', '')},
					"var_reason": v_reason,
				})
				continue

			for g in goal_entries:
				try:
					new_home = int(g.get('INX', prev_home) or prev_home)
					new_away = int(g.get('IOX', prev_away) or prev_away)
				except Exception:
					new_home = prev_home
					new_away = prev_away
				is_home = new_home > prev_home
				prev_home = new_home
				prev_away = new_away
				ict = (g.get('ICT', '') or '').lower()
				ik_low = (g.get('IK', '') or '').lower()
				if 'own goal' in ict or 'own goal' in ik_low:
					ic_class = 'owngoal'
				elif 'penalty' in ict or 'penalty' in ik_low:
					ic_class = 'penalty'
				else:
					ic_class = 'regular'
				incidents.append({
					"incidentType": "goal",
					"incidentClass": ic_class,
					"isHome": is_home,
					"time": minute,
					"time_display": minute_raw,
					"player": {"name": g.get('IF', '')},
					"homeScore": new_home,
					"awayScore": new_away,
				})

			for c in card_entries:
				ik_low = (c.get('IK', '') or '').lower()
				ict_low = (c.get('ICT', '') or '').lower()

				if ('red card' in ik_low or 'red card' in ict_low or
						'second yellow' in ik_low or 'second yellow' in ict_low or
						'yellowred' in ik_low or 'yellowred' in ict_low):
					card_class = 'red'
				else:
					card_class = 'yellow'

				side = ctx_is_home if ctx_is_home is not None else True
				player_name = c.get('IF', '')

				card_key = (player_name, minute, side)
				if card_key in processed_cards:
					if card_class == 'red':
						for old_inc in reversed(incidents):
							if (old_inc.get('incidentType') == 'card' and
									old_inc.get('time') == minute and
									old_inc.get('isHome') == side and
									old_inc.get('player', {}).get('name', '') == player_name):
								old_inc['incidentClass'] = 'red'
								break
					continue

				processed_cards.add(card_key)

				incidents.append({
					"incidentType": "card",
					"incidentClass": card_class,
					"isHome": side,
					"time": minute,
					"time_display": minute_raw,
					"player": {"name": player_name},
					"reason": c.get('IL', ''),
				})

		if final_home == 0 and final_away == 0:
			final_home = prev_home
			final_away = prev_away

		ev_js = {"event": {
			"homeScore": {"current": final_home, "display": final_home, "penalties": pen_home},
			"awayScore": {"current": final_away, "display": final_away, "penalties": pen_away},
			"status": {"description": "Ended Match - Penalties" if pen_home is not None else ""}
		}}

		if debug_MatchDetails:
			logdata("MatchDetails", "Flashscore incidents=%d score=%d-%d" % (len(incidents), final_home, final_away))
		self.screen.process_data([{"incidents": incidents}, ev_js])

def get_match_details_fetcher(source, screen, event_id):
	if source == "espn":
		return ESPNMatchDetails(screen, event_id)
	if source == "sportscore":
		return SportScoreMatchDetails(screen, event_id)
	if source == "flashscore":
		return FlashscoreMatchDetails(screen, event_id)
	if source == "livescore":
		return LivescoreMatchDetails(screen, event_id)
	if source == "fotmob":
		return FotMobMatchDetails(screen, event_id)
	return SofaScoreMatchDetails(screen, event_id)


# =========================================================
# Match Statistics
# =========================================================

class MatchStatisticsFetcherBase(object):
	def __init__(self, screen, event_id):
		self.screen = screen
		self.event_id = event_id

	def fetch(self):
		raise NotImplementedError


class SofaScoreMatchStatistics(MatchStatisticsFetcherBase):
	def fetch(self):
		if debug_MatchStatistics:
			logdata("MatchStatistics", "SofaScore.fetch started | event_id=%s" % self.event_id)
		url = "https://www.sofascore.com/api/v1/event/{}/statistics".format(self.event_id)
		if debug_MatchStatistics:
			logdata("MatchStatistics", "URL=%s" % url)
		headers = {
			'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0 Safari/537.36',
			'Referer': 'https://www.sofascore.com/',
			'Origin': 'https://www.sofascore.com',
			'Accept': 'application/json',
			'X-Requested-With': 'XMLHttpRequest'
		}
		def _fetch_stats():
			headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36', 'Referer': 'https://www.sofascore.com/', 'Origin': 'https://www.sofascore.com', 'Accept': 'application/json'}
			try:
				r = requests.get(url, headers=headers, timeout=25, verify=False)
				if r.status_code == 200:
					return r.json()
			except Exception:
				pass
			return None
		d = deferToThread(_fetch_stats)
		d.addCallback(self.screen.process_stats)
		d.addErrback(lambda f: self._err(f))

	def _err(self, failure):
		if debug_MatchStatistics:
			logdata("MatchStatistics", "SofaScore deferred errback: %s" % failure.getErrorMessage())
		self.screen.process_stats(None)


class ESPNMatchStatistics(MatchStatisticsFetcherBase):
	ESPN_STAT_MAP = {
		"possessionPct": ("Match overview", "Ball possession"),
		"totalShots": ("Match overview", "Total shots"),
		"shotsOnTarget": ("Match overview", "Shots on target"),
		"wonCorners": ("Match overview", "Corner kicks"),
		"foulsCommitted": ("Match overview", "Fouls"),
		"yellowCards": ("Match overview", "Yellow cards"),
		"redCards": ("Match overview", "Red cards"),
		"offsides": ("Match overview", "Offsides"),
		"saves": ("Match overview", "Goalkeeper saves"),
		"blockedShots": ("Shots", "Blocked shots"),
		"hitWoodwork": ("Shots", "Hit woodwork"),
		"shotsOffTarget": ("Shots", "Shots off target"),
		"shotsFromInsideTheBox": ("Shots", "Shots inside box"),
		"shotsFromOutsideTheBox": ("Shots", "Shots outside box"),
		"bigChancesCreated": ("Attack", "Big chances"),
		"chancesCreated": ("Attack", "Big chances"),
		"touchesInOppositionBox": ("Attack", "Touches in penalty area"),
		"accuratePasses": ("Passes", "Accurate passes"),
		"totalPasses": ("Passes", "Accurate passes"),
		"accurateCrosses": ("Passes", "Crosses"),
		"crosses": ("Passes", "Crosses"),
		"accurateLongBalls": ("Passes", "Long balls"),
		"longBalls": ("Passes", "Long balls"),
		"possessionLost": ("Duels", "Dispossessed"),
		"duelsWon": ("Duels", "Duels"),
		"aerialDuelsWon": ("Duels", "Aerial duels"),
		"groundDuelsWon": ("Duels", "Ground duels"),
		"dribblesWon": ("Duels", "Dribbles"),
		"interceptions": ("Defending", "Interceptions"),
		"tacklesWon": ("Defending", "Tackles won"),
		"effectiveTackles": ("Defending", "Tackles won"),
		"totalTackles": ("Defending", "Total tackles"),
		"clearances": ("Defending", "Clearances"),
		"effectiveClearance": ("Defending", "Clearances"),
		"effectiveClearances": ("Defending", "Clearances"),
		"recoveries": ("Defending", "Recoveries"),
		"errorsLeadToGoal": ("Defending", "Errors lead to a goal"),
		"penaltySaves": ("Goalkeeping", "Penalty saves"),
		"punches": ("Goalkeeping", "Punches"),
		"goalKicks": ("Goalkeeping", "Goal kicks"),
		"highClaims": ("Goalkeeping", "High claims"),
		"errorsLeadToShot": ("Goalkeeping", "Errors lead to a shot"),
		"totalSaves": ("Goalkeeping", "Total saves"),
	}
	GROUP_ORDER = ["Match overview", "Shots", "Attack", "Passes", "Duels", "Defending", "Goalkeeping"]

	def fetch(self):
		if debug_MatchStatistics:
			logdata("MatchStatistics", "ESPN.fetch started | event_id=%s" % self.event_id)
		raw_eid = str(self.event_id or "").strip()
		if not raw_eid:
			if debug_MatchStatistics:
				logdata("MatchStatistics", "ESPN: empty event_id")
			self.screen.process_stats(None)
			return
		if "|" in raw_eid:
			league_slug, ev_id = raw_eid.split("|", 1)
			slug = league_slug.strip() if league_slug and league_slug.strip().lower() not in ("", "none", "null") else "all"
			ev_id = ev_id.strip()
		else:
			slug = "all"
			ev_id = raw_eid

		def _resolve_espn_event_id(cur_slug, cur_ev_id):
			if cur_ev_id and cur_ev_id.isdigit():
				return cur_slug, cur_ev_id
			h_name = (getattr(self.screen, "home_name", "") or "").lower().strip()
			a_name = (getattr(self.screen, "away_name", "") or "").lower().strip()
			if not h_name or not a_name:
				return cur_slug, cur_ev_id
			try:
				sb_url = "https://site.api.espn.com/apis/site/v2/sports/soccer/all/scoreboard"
				r = requests.get(sb_url, timeout=12, verify=False, headers={
					'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
					'Accept': 'application/json',
				})
				if r.status_code == 200:
					sdata = r.json()
					for ev in sdata.get("events", []) or []:
						comps = (ev.get("competitions") or [{}])[0]
						competitors = comps.get("competitors") or []
						names = " ".join(
							(c.get("team", {}).get("displayName", "") + " " + c.get("team", {}).get("shortName", ""))
							for c in competitors
						).lower()
						if any(w in names for w in h_name.split() if len(w) > 3) and any(w in names for w in a_name.split() if len(w) > 3):
							lg_slug = ((ev.get("league") or {}).get("slug") or cur_slug or "all").strip()
							return lg_slug, str(ev.get("id") or "")
			except Exception:
				pass
			return cur_slug, cur_ev_id

		def _fetch():
			res_slug, res_ev_id = _resolve_espn_event_id(slug, ev_id)
			url = "https://site.api.espn.com/apis/site/v2/sports/soccer/{}/summary?event={}".format(res_slug, res_ev_id)
			if debug_MatchStatistics:
				logdata("MatchStatistics", "ESPN URL=%s" % url)
			try:
				r = requests.get(url, timeout=15, verify=False, headers={
					'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
					'Accept': 'application/json',
				})
				if debug_MatchStatistics:
					logdata("MatchStatistics", "ESPN HTTP status=%d len=%d" % (r.status_code, len(r.content) if r.content else 0))
				if r.status_code == 200:
					return r.content
				return None
			except Exception as e:
				if debug_MatchStatistics:
					logdata("MatchStatistics", "ESPN fetch error: %s" % str(e)[:200])
				return None

		d = deferToThread(_fetch)
		d.addCallback(self._convert)
		d.addErrback(self._err)

	def _err(self, failure):
		if debug_MatchStatistics:
			logdata("MatchStatistics", "ESPN deferred errback: %s" % failure.getErrorMessage())
		self.screen.process_stats(None)

	def _convert(self, raw):
		if debug_MatchStatistics:
			logdata("MatchStatistics", "ESPN._convert started | raw_len=%d" % (len(raw) if raw else 0))
		if not raw:
			if debug_MatchStatistics:
				logdata("MatchStatistics", "ESPN._convert: no raw data")
			self.screen.process_stats(None)
			return
		try:
			data = json.loads(raw.decode('utf-8', 'ignore'))
		except Exception as e:
			if debug_MatchStatistics:
				logdata("MatchStatistics", "ESPN._convert JSON error: %s" % str(e))
			self.screen.process_stats(None)
			return
		boxscore = data.get("boxscore", {})
		teams = boxscore.get("teams", [])
		if debug_MatchStatistics:
			logdata("MatchStatistics", "ESPN boxscore teams=%d" % len(teams))
		if len(teams) < 2:
			if debug_MatchStatistics:
				logdata("MatchStatistics", "ESPN: fewer than 2 teams in boxscore")
			self.screen.process_stats(None)
			return
		home = next((t for t in teams if t.get("homeAway") == "home"), teams[0])
		away = next((t for t in teams if t.get("homeAway") == "away"), teams[1])
		home_stats = {}
		away_stats = {}
		for s in home.get("statistics", []) or []:
			home_stats[s.get("name", "")] = s.get("displayValue", s.get("value", ""))
		for s in away.get("statistics", []) or []:
			away_stats[s.get("name", "")] = s.get("displayValue", s.get("value", ""))
		if debug_MatchStatistics:
			logdata("MatchStatistics", "ESPN home_stats keys=%s" % list(home_stats.keys())[:10])

		groups = {}
		unmatched = []
		for key in home_stats:
			if key not in away_stats:
				continue
			info = self.ESPN_STAT_MAP.get(key)
			if not info:
				unmatched.append(key)
				continue
			group_name, display_name = info
			if group_name not in groups:
				groups[group_name] = []
			groups[group_name].append({
				"name": display_name,
				"home": str(home_stats[key]),
				"away": str(away_stats[key]),
			})
		if debug_MatchStatistics:
			logdata("MatchStatistics", "ESPN mapped groups=%s" % list(groups.keys()))
			if unmatched:
				logdata("MatchStatistics", "ESPN unmatched keys=%s" % unmatched[:20])

		stats_groups = []
		for gname in self.GROUP_ORDER:
			if gname in groups and groups[gname]:
				stats_groups.append({
					"groupName": gname,
					"statisticsItems": groups[gname],
				})

		stats_json = {
			"statistics": [{
				"period": "ALL",
				"groups": stats_groups,
			}]
		}
		if debug_MatchStatistics:
			logdata("MatchStatistics", "ESPN final groups=%d items=%d" % (len(stats_groups), sum(len(g["statisticsItems"]) for g in stats_groups)))
		self.screen.process_stats(stats_json)


class FlashscoreMatchStatistics(MatchStatisticsFetcherBase):
	def fetch(self):
		if debug_MatchStatistics:
			logdata("MatchStatistics", "Flashscore.fetch started | event_id=%s" % self.event_id)
		def _fetch():
			text = _fs_request("df_st_1_{0}".format(self.event_id), timeout=25)
			logdata("MatchStatistics_RAW_ST", "len=%d preview=%s" % (len(text) if text else 0, (text[:800] if text else "EMPTY")))
			return _fs_parse(text) if text else []
		d = deferToThread(_fetch)
		d.addCallback(self._convert_stats)
		d.addErrback(self._err)

	def _err(self, failure):
		if debug_MatchStatistics:
			logdata("MatchStatistics", "Flashscore deferred errback: %s" % failure.getErrorMessage())
		self.screen.process_stats(None)

	def _convert_stats(self, blocks):
		GROUP_MAP = {
			'Match': 'Match overview',
			'Top stats': 'Match overview',
			'Shots': 'Shots',
			'Attack': 'Attack',
			'Passes': 'Passes',
			'Duels': 'Duels',
			'Defending': 'Defending',
			'Goalkeeping': 'Goalkeeping',
		}
		STAT_MAP = {
			'Expected goals (xG)': 'Expected goals',
			'Expected goals': 'Expected goals',
			'Ball possession': 'Ball possession',
			'Total shots': 'Total shots',
			'Shots on target': 'Shots on target',
			'Big chances': 'Big chances',
			'Corner kicks': 'Corner kicks',
			'Passes': 'Accurate passes',
			'Yellow cards': 'Yellow cards',
			'Red cards': 'Red cards',
			'Shots off target': 'Shots off target',
			'Blocked shots': 'Blocked shots',
			'Shots inside the box': 'Shots inside box',
			'Shots outside the box': 'Shots outside box',
			'Hit the woodwork': 'Hit woodwork',
			'Touches in opposition box': 'Touches in penalty area',
			'Fouls': 'Fouls',
			'Offsides': 'Offsides',
			'Goalkeeper saves': 'Goalkeeper saves',
			'Saves': 'Total saves',
		}

		groups = {}
		order = []
		current = None

		for block in blocks:
			d = {}
			for k, v in block:
				d.setdefault(k, []).append(v)

			if 'SE' in d:
				name = d['SE'][0]
				mapped = GROUP_MAP.get(name, name)
				if mapped not in groups:
					groups[mapped] = []
					order.append(mapped)
				current = mapped
				continue

			if 'SF' in d:
				name = d['SF'][0]
				mapped = GROUP_MAP.get(name, name)
				if mapped not in groups:
					groups[mapped] = []
					order.append(mapped)
				current = mapped
				continue

			if 'SG' in d and 'SH' in d and 'SI' in d:
				stat_name = d['SG'][0]
				home_val = d['SH'][0]
				away_val = d['SI'][0]
				mapped_name = STAT_MAP.get(stat_name, stat_name)
				if current is None:
					current = 'Match overview'
					if current not in groups:
						groups[current] = []
						order.append(current)
				groups[current].append({
					"name": mapped_name,
					"home": str(home_val),
					"away": str(away_val),
				})

		stats_groups = []
		for gname in order:
			if groups.get(gname):
				stats_groups.append({
					"groupName": gname,
					"statisticsItems": groups[gname],
				})

		stats_json = {
			"statistics": [{
				"period": "ALL",
				"groups": stats_groups,
			}]
		}
		if debug_MatchStatistics:
			logdata("MatchStatistics", "Flashscore groups=%d" % len(stats_groups))
		self.screen.process_stats(stats_json)


class FotMobMatchStatistics(MatchStatisticsFetcherBase):
	def fetch(self):
		if debug_MatchStatistics:
			logdata("MatchStatistics", "FotMob.fetch started | event_id=%s" % self.event_id)
		url = "https://www.fotmob.com/api/data/matchDetails?matchId=" + self.event_id
		def _fetch():
			try:
				r = requests.get(url, timeout=15, verify=False, headers={
					'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
					'Accept': 'application/json',
					'Referer': 'https://www.fotmob.com/',
				})
				if r.status_code == 200:
					return r.content
				return None
			except Exception as e:
				if debug_MatchStatistics:
					logdata("MatchStatistics", "FotMob fetch error: %s" % str(e)[:200])
				return None
		d = deferToThread(_fetch)
		d.addCallback(self._convert)
		d.addErrback(self._err)

	def _err(self, failure):
		if debug_MatchStatistics:
			logdata("MatchStatistics", "FotMob deferred errback: %s" % failure.getErrorMessage())
		self.screen.process_stats(None)

	def _convert(self, raw):
		if not raw:
			self.screen.process_stats(None)
			return
		try:
			data = json.loads(raw.decode('utf-8', 'ignore'))
		except Exception as e:
			if debug_MatchStatistics:
				logdata("MatchStatistics", "FotMob JSON error: %s" % str(e))
			self.screen.process_stats(None)
			return

		stats_groups = []
		stats_obj = data.get("content", {}).get("stats", {})
		
		# Get the list of groups (e.g., Top stats, Shots, etc.)
		groups_data = []
		if isinstance(stats_obj, dict):
			if "Periods" in stats_obj and "All" in stats_obj["Periods"]:
				groups_data = stats_obj["Periods"]["All"].get("stats", [])
			else:
				groups_data = stats_obj.get("stats", [])
		elif isinstance(stats_obj, list):
			groups_data = stats_obj

		if not isinstance(groups_data, list):
			groups_data = []

		for group in groups_data:
			if not isinstance(group, dict):
				continue
				
			group_name = group.get("title", "")
			group_items_data = group.get("stats", [])
			
			if not group_name or not isinstance(group_items_data, list):
				continue
				
			items = []
			for item in group_items_data:
				if not isinstance(item, dict):
					continue
					
				item_title = item.get("title", "")
				item_stats = item.get("stats", [])
				
				if not item_title or not isinstance(item_stats, list) or len(item_stats) < 2:
					continue
					
				home_val = item_stats[0]
				away_val = item_stats[1]
				
				# Handle cases where the value might be a dict (rare, but possible)
				if isinstance(home_val, dict):
					home_val = home_val.get("value", "")
				if isinstance(away_val, dict):
					away_val = away_val.get("value", "")
					
				items.append({
					"name": str(item_title),
					"home": str(home_val),
					"away": str(away_val)
				})
				
			if items:
				stats_groups.append({
					"groupName": str(group_name),
					"statisticsItems": items
				})

		stats_json = {
			"statistics": [{
				"period": "ALL",
				"groups": stats_groups,
			}]
		}
		self.screen.process_stats(stats_json)


class LivescoreMatchStatistics(MatchStatisticsFetcherBase):
	GROUP_ORDER = [
		"Match overview",
		"Shots",
		"Attack",
		"Passes",
		"Duels",
		"Defending",
		"Goalkeeping",
	]

	STAT_MAP = {
		"possession": ("Match overview", "Ball possession"),
		"ballPossession": ("Match overview", "Ball possession"),
		"expectedGoals": ("Match overview", "Expected goals"),
		"xG": ("Match overview", "Expected goals"),
		"bigChances": ("Attack", "Big chances"),
		"shots": ("Match overview", "Total shots"),
		"totalShots": ("Match overview", "Total shots"),
		"shotsTotal": ("Match overview", "Total shots"),
		"shotsOnTarget": ("Shots", "Shots on target"),
		"shotsOffTarget": ("Shots", "Shots off target"),
		"blockedShots": ("Shots", "Blocked shots"),
		"hitWoodwork": ("Shots", "Hit woodwork"),
		"shotsInsideBox": ("Shots", "Shots inside box"),
		"shotsInsideTheBox": ("Shots", "Shots inside box"),
		"shotsOutsideBox": ("Shots", "Shots outside box"),
		"shotsOutsideTheBox": ("Shots", "Shots outside box"),
		"bigChancesScored": ("Attack", "Big chances scored"),
		"bigChancesMissed": ("Attack", "Big chances missed"),
		"touchesInPenaltyArea": ("Attack", "Touches in penalty area"),
		"touchesInOppositionBox": ("Attack", "Touches in penalty area"),
		"fouledInFinalThird": ("Attack", "Fouled in final third"),
		"corners": ("Match overview", "Corner kicks"),
		"cornerKicks": ("Match overview", "Corner kicks"),
		"fouls": ("Match overview", "Fouls"),
		"offsides": ("Match overview", "Offsides"),
		"goalkeeperSaves": ("Match overview", "Goalkeeper saves"),
		"saves": ("Match overview", "Goalkeeper saves"),
		"yellowCards": ("Match overview", "Yellow cards"),
		"redCards": ("Match overview", "Red cards"),
		"freeKicks": ("Match overview", "Free kicks"),
		"throwIns": ("Passes", "Throw-ins"),
		"passes": ("Passes", "Accurate passes"),
		"accuratePasses": ("Passes", "Accurate passes"),
		"finalThirdEntries": ("Passes", "Final third entries"),
		"finalThirdPhase": ("Passes", "Final third phase"),
		"longBalls": ("Passes", "Long balls"),
		"crosses": ("Passes", "Crosses"),
		"duels": ("Duels", "Duels"),
		"duelsWon": ("Duels", "Duels"),
		"possessionLost": ("Duels", "Dispossessed"),
		"groundDuels": ("Duels", "Ground duels"),
		"groundDuelsWon": ("Duels", "Ground duels"),
		"aerialDuels": ("Duels", "Aerial duels"),
		"aerialDuelsWon": ("Duels", "Aerial duels"),
		"dribbles": ("Duels", "Dribbles"),
		"successfulDribbles": ("Duels", "Dribbles"),
		"tackles": ("Defending", "Total tackles"),
		"totalTackles": ("Defending", "Total tackles"),
		"tacklesWon": ("Defending", "Tackles won"),
		"interceptions": ("Defending", "Interceptions"),
		"clearances": ("Defending", "Clearances"),
		"recoveries": ("Defending", "Recoveries"),
		"errorsLeadingToGoal": ("Defending", "Errors lead to a goal"),
		"goalKicks": ("Goalkeeping", "Goal kicks"),
		"punches": ("Goalkeeping", "Punches"),
		"highClaims": ("Goalkeeping", "High claims"),
		"penaltySaves": ("Goalkeeping", "Penalty saves"),
		"errorsLeadingToShot": ("Goalkeeping", "Errors lead to a shot"),
		"totalSaves": ("Goalkeeping", "Total saves"),
		"goalsPrevented": ("Goalkeeping", "Goals prevented"),
		"distanceCovered": ("Match overview", "Distance covered"),
		"sprints": ("Match overview", "Number of sprints"),
		"throughBalls": ("Passes", "Through balls"),
		"bigSaves": ("Goalkeeping", "Big saves"),
	}

	def fetch(self):
		if debug_MatchStatistics:
			logdata("MatchStatistics", "LiveScore.fetch started | event_id=%s" % self.event_id)

		scoreboard_url = "https://prod-cdn-public-api.livescore.com/v1/api/app/scoreboard/soccer/{}?locale=en".format(self.event_id)

		def _fetch():
			headers = {
				"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36",
				"Accept": "application/json, text/plain, */*",
				"Referer": "https://www.livescore.com/",
			}

			try:
				score_response = requests.get(scoreboard_url, headers=headers, timeout=20, verify=False)

				if debug_MatchStatistics:
					logdata("MatchStatistics", "LiveScore scoreboard HTTP=%d len=%d" % (
						score_response.status_code,
						len(score_response.content) if score_response.content else 0
					))

				if score_response.status_code != 200:
					return None

				score_data = score_response.json()
				event = score_data.get("Event") or score_data.get("event") or score_data

				if not isinstance(event, dict):
					return None

				stage = event.get("Stg") or event.get("stage") or {}

				if not isinstance(stage, dict):
					stage = {}

				ccd = event.get("Ccd") or stage.get("Ccd") or stage.get("Cnm")
				scd = event.get("Scd") or stage.get("Scd") or stage.get("CompUrlName") or stage.get("Snm")

				home_team = event.get("T1") or event.get("homeTeam") or {}
				away_team = event.get("T2") or event.get("awayTeam") or {}

				if isinstance(home_team, (list, tuple)):
					home_team = home_team[0] if home_team else {}

				if isinstance(away_team, (list, tuple)):
					away_team = away_team[0] if away_team else {}

				if isinstance(home_team, dict):
					home_name = home_team.get("Nm") or home_team.get("name") or ""
				else:
					home_name = str(home_team)

				if isinstance(away_team, dict):
					away_name = away_team.get("Nm") or away_team.get("name") or ""
				else:
					away_name = str(away_team)

				home_name = home_name or getattr(self.screen, "home_name", "")
				away_name = away_name or getattr(self.screen, "away_name", "")

				if not ccd or not scd or not home_name or not away_name:
					if debug_MatchStatistics:
						logdata("MatchStatistics", "LiveScore match URL fields missing | Ccd=%s Scd=%s Home=%s Away=%s" % (
							ccd, scd, home_name, away_name
						))
					return None

				def _slug(value):
					try:
						if isinstance(value, bytes):
							value = value.decode("utf-8", "ignore")

						value = unicodedata.normalize("NFKD", value)
						value = value.encode("ascii", "ignore")

						if PY3:
							value = value.decode("ascii")

					except Exception:
						value = str(value)

					return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")

				match_path = "football/{}/{}/{}-vs-{}/{}".format(
					_slug(ccd),
					_slug(scd),
					_slug(home_name),
					_slug(away_name),
					self.event_id
				)

				match_url = "https://www.livescore.com/en/{}/".format(match_path)

				if debug_MatchStatistics:
					logdata("MatchStatistics", "LiveScore match URL=%s" % match_url)

				page_response = requests.get(match_url, headers=headers, timeout=20, verify=False)

				if debug_MatchStatistics:
					logdata("MatchStatistics", "LiveScore page HTTP=%d len=%d" % (
						page_response.status_code,
						len(page_response.content) if page_response.content else 0
					))

				if page_response.status_code != 200:
					return None

				build_match = re.search(r'"buildId"\s*:\s*"([^"]+)"', page_response.text)

				if not build_match:
					if debug_MatchStatistics:
						logdata("MatchStatistics", "LiveScore buildId not found")
					return None

				build_id = build_match.group(1)

				stats_url = "https://www.livescore.com/_next/data/{}/en/{}/stats.json".format(
					build_id,
					match_path
				)

				if debug_MatchStatistics:
					logdata("MatchStatistics", "LiveScore stats URL=%s" % stats_url)

				stats_response = requests.get(stats_url, headers=headers, timeout=20, verify=False)

				if debug_MatchStatistics:
					logdata("MatchStatistics", "LiveScore stats HTTP=%d len=%d" % (
						stats_response.status_code,
						len(stats_response.content) if stats_response.content else 0
					))

				if stats_response.status_code == 200:
					return stats_response.content

			except Exception as e:
				if debug_MatchStatistics:
					logdata("MatchStatistics", "LiveScore fetch error: %s" % str(e)[:200])

			return None

		d = deferToThread(_fetch)
		d.addCallback(self._convert_stats)
		d.addErrback(self._err)

	def _err(self, failure):
		if debug_MatchStatistics:
			logdata("MatchStatistics", "LiveScore deferred error: %s" % failure.getErrorMessage())

		self.screen.process_stats(None)

	def _convert_stats(self, raw):
		if not raw:
			if debug_MatchStatistics:
				logdata("MatchStatistics", "LiveScore statistics response is empty")

			self.screen.process_stats(None)
			return

		try:
			if isinstance(raw, dict):
				data = raw
			else:
				try:
					data = json.loads(raw.decode("utf-8", "ignore"))
				except AttributeError:
					data = json.loads(raw)

		except Exception as e:
			if debug_MatchStatistics:
				logdata("MatchStatistics", "LiveScore JSON error: %s" % str(e))

			self.screen.process_stats(None)
			return

		page_props = data.get("pageProps", {}) or {}
		initial_data = page_props.get("initialEventData", {}) or data.get("initialEventData", {}) or {}

		event = initial_data.get("event", {}) if isinstance(initial_data, dict) else {}

		if not event:
			event = page_props.get("event", {}) or data.get("event", {}) or {}

		statistics = event.get("statistics", {}) if isinstance(event, dict) else {}

		if isinstance(statistics, list):
			converted = {}

			for item in statistics:
				if not isinstance(item, dict):
					continue

				stat_key = item.get("name") or item.get("id") or item.get("type")

				if stat_key:
					converted[stat_key] = [
						item.get("home"),
						item.get("away")
					]

			statistics = converted

		if not isinstance(statistics, dict) or not statistics:
			if debug_MatchStatistics:
				logdata("MatchStatistics", "LiveScore event.statistics is empty")

			self.screen.process_stats(None)
			return

		groups = {}
		unknown = []

		for stat_key, stat_value in statistics.items():
			stat_info = self.STAT_MAP.get(stat_key)

			if not stat_info:
				unknown.append(stat_key)
				continue

			if isinstance(stat_value, (list, tuple)):
				if len(stat_value) < 2:
					continue

				home_value = stat_value[0]
				away_value = stat_value[1]

			elif isinstance(stat_value, dict):
				home_value = stat_value.get("home", stat_value.get("1", stat_value.get("team1")))
				away_value = stat_value.get("away", stat_value.get("2", stat_value.get("team2")))

			else:
				continue

			if isinstance(home_value, dict):
				home_value = home_value.get("value", home_value.get("display", ""))

			if isinstance(away_value, dict):
				away_value = away_value.get("value", away_value.get("display", ""))

			if home_value is None and away_value is None:
				continue

			group_name, display_name = stat_info

			groups.setdefault(group_name, []).append({
				"name": display_name,
				"home": str(home_value if home_value is not None else "-"),
				"away": str(away_value if away_value is not None else "-"),
			})

		stats_groups = []

		for group_name in self.GROUP_ORDER:
			items = groups.get(group_name, [])

			if items:
				stats_groups.append({
					"groupName": group_name,
					"statisticsItems": items,
				})

		if debug_MatchStatistics:
			logdata("MatchStatistics", "LiveScore statistics keys=%s" % list(statistics.keys()))
			logdata("MatchStatistics", "LiveScore groups=%d items=%d" % (
				len(stats_groups),
				sum(len(group["statisticsItems"]) for group in stats_groups)
			))

			if unknown:
				logdata("MatchStatistics", "LiveScore unmapped statistics=%s" % unknown)

		if not stats_groups:
			self.screen.process_stats(None)
			return

		self.screen.process_stats({
			"statistics": [{
				"period": "ALL",
				"groups": stats_groups,
			}]
		})


class SportScoreMatchStatistics(MatchStatisticsFetcherBase):
	def fetch(self):
		if debug_MatchStatistics:
			logdata("MatchStatistics", "SportScore statistics not implemented")
		self.screen.process_stats(None)


def get_match_statistics_fetcher(source, screen, event_id):
	if source == "espn":
		return ESPNMatchStatistics(screen, event_id)
	if source == "sportscore":
		return SportScoreMatchStatistics(screen, event_id)
	if source == "flashscore":
		return FlashscoreMatchStatistics(screen, event_id)
	if source == "livescore":
		return LivescoreMatchStatistics(screen, event_id)
	if source == "fotmob":
		return FotMobMatchStatistics(screen, event_id)
	return SofaScoreMatchStatistics(screen, event_id)


# =========================================================
# Match Media
# =========================================================

class MatchMediaFetcherBase(object):
	def __init__(self, screen, event_id):
		self.screen = screen
		self.event_id = event_id

	def fetch(self):
		raise NotImplementedError


class SofaScoreMatchMedia(MatchMediaFetcherBase):
	def _search_youtube(self, query, max_results=3):
		if not PY3 and isinstance(query, unicode):
			query = query.encode('utf-8', 'ignore')
		search_url = "https://www.youtube.com/results?search_query=" + compat_quote(query) + "&sp=EgQIBRAB"
		try:
			r = requests.get(search_url, timeout=15, verify=False, headers={
				'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36',
				'Accept-Language': 'en-US,en;q=0.9',
			})
			if r.status_code != 200:
				if debug_MatchMedia:
					logdata("MatchMedia", "SofaScore YouTube search HTTP %d" % r.status_code)
				return []
			html = r.text
			media = []
			seen_vids = set()
			
			chunks = html.split('"videoRenderer":')
			for chunk in chunks[1:]:
				vid_match = re.search(r'"videoId":"([a-zA-Z0-9_-]{11})"', chunk[:2000])
				if not vid_match:
					continue
				vid = vid_match.group(1)
				if vid in seen_vids:
					continue
				seen_vids.add(vid)
				
				pub_text = ''
				pub_match = re.search(r'"publishedTimeText":\s*\{\s*"simpleText":\s*"([^"]+)"', chunk[:10000])
				if not pub_match:
					pub_match = re.search(r'"publishedTimeText":\s*\{\s*"runs":\s*\[\s*\{\s*"text":\s*"([^"]+)"', chunk[:10000])
					
				if pub_match:
					pub_text = pub_match.group(1)
					pub_text_lower = pub_text.lower()
					if debug_MatchMedia:
						logdata("MatchMedia", "SofaScore Checking video %s | Date: %s" % (vid, pub_text))
						
					if any(x in pub_text_lower for x in ['streamed', 'live', 'premiered']):
						continue
						
					time_match = re.search(r'(\d+)\s*([a-z]+)\s*ago', pub_text_lower)
					if time_match:
						num = int(time_match.group(1))
						unit = time_match.group(2)
						if unit.startswith('y') or unit.startswith('mo') or unit.startswith('w'):
							continue
						if unit.startswith('d') and num > 2:
							continue
					else:
						if any(x in pub_text_lower for x in ['year', 'month', 'week']):
							continue
				else:
					if debug_MatchMedia:
						logdata("MatchMedia", "SofaScore Skipping video %s: No date found." % vid)
					continue
					
				media.append({
					'url': "https://www.youtube.com/watch?v=" + vid,
					'title': query,
					'subtitle': pub_text if pub_text else "Recent",
				})
				if len(media) >= max_results:
					break
					
			if debug_MatchMedia:
				logdata("MatchMedia", "SofaScore YouTube search found %d videos" % len(media))
			return media
		except Exception as e:
			if debug_MatchMedia:
				logdata("MatchMedia", "SofaScore YouTube search error: %s" % str(e)[:150])
			return []

	def fetch(self):
		if debug_MatchMedia:
			logdata("MatchMedia", "SofaScore.fetch started | event_id=%s" % self.event_id)
		url = "https://www.sofascore.com/api/v1/event/{}/media".format(self.event_id)
		
		if debug_MatchMedia:
			logdata("MatchMedia", "URL=%s" % url)

		home_team = getattr(self.screen, 'home_name', '') or ''
		away_team = getattr(self.screen, 'away_name', '') or ''

		def _fetch_media():
			sofa_media = []
			headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36', 'Referer': 'https://www.sofascore.com/', 'Origin': 'https://www.sofascore.com', 'Accept': 'application/json'}
			try:
				r = requests.get(url, headers=headers, timeout=25, verify=False)
				if r.status_code == 200:
					data = r.json()
					sofa_media = data.get("media", [])
			except Exception:
				pass
			
			yt_media = []
			if home_team and away_team:
				query = "%s vs %s highlights" % (home_team, away_team)
				if debug_MatchMedia:
					logdata("MatchMedia", "SofaScore YouTube query: %s" % query)
				yt_media = self._search_youtube(query)
				
			return {"media": sofa_media + yt_media}
			
		d = deferToThread(_fetch_media)
		d.addCallback(self.screen.process_media)
		d.addErrback(lambda f: self._err(f))

	def _err(self, failure):
		if debug_MatchMedia:
			logdata("MatchMedia", "SofaScore deferred errback: %s" % failure.getErrorMessage())
		self.screen.process_media(None)


class FlashscoreMatchMedia(MatchMediaFetcherBase):
	def _search_youtube(self, query, max_results=3):
		if not PY3 and isinstance(query, unicode):
			query = query.encode('utf-8', 'ignore')
		search_url = "https://www.youtube.com/results?search_query=" + compat_quote(query) + "&sp=EgQIBRAB"
		try:
			r = requests.get(search_url, timeout=15, verify=False, headers={
				'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36',
				'Accept-Language': 'en-US,en;q=0.9',
			})
			if r.status_code != 200:
				if debug_MatchMedia:
					logdata("MatchMedia", "Flashscore YouTube search HTTP %d" % r.status_code)
				return []
			html = r.text
			media = []
			seen_vids = set()
			
			chunks = html.split('"videoRenderer":')
			for chunk in chunks[1:]:
				vid_match = re.search(r'"videoId":"([a-zA-Z0-9_-]{11})"', chunk[:2000])
				if not vid_match:
					continue
				vid = vid_match.group(1)
				if vid in seen_vids:
					continue
				seen_vids.add(vid)
				
				pub_text = ''
				pub_match = re.search(r'"publishedTimeText":\s*\{\s*"simpleText":\s*"([^"]+)"', chunk[:10000])
				if not pub_match:
					pub_match = re.search(r'"publishedTimeText":\s*\{\s*"runs":\s*\[\s*\{\s*"text":\s*"([^"]+)"', chunk[:10000])
					
				if pub_match:
					pub_text = pub_match.group(1)
					pub_text_lower = pub_text.lower()
					if debug_MatchMedia:
						logdata("MatchMedia", "Flashscore Checking video %s | Date: %s" % (vid, pub_text))
						
					if any(x in pub_text_lower for x in ['streamed', 'live', 'premiered']):
						continue
						
					time_match = re.search(r'(\d+)\s*([a-z]+)\s*ago', pub_text_lower)
					if time_match:
						num = int(time_match.group(1))
						unit = time_match.group(2)
						if unit.startswith('y') or unit.startswith('mo') or unit.startswith('w'):
							continue
						if unit.startswith('d') and num > 2:
							continue
					else:
						if any(x in pub_text_lower for x in ['year', 'month', 'week']):
							continue
				else:
					if debug_MatchMedia:
						logdata("MatchMedia", "Flashscore Skipping video %s: No date found." % vid)
					continue
					
				media.append({
					'url': "https://www.youtube.com/watch?v=" + vid,
					'title': query,
					'subtitle': pub_text if pub_text else "Recent",
				})
				if len(media) >= max_results:
					break
					
			if debug_MatchMedia:
				logdata("MatchMedia", "Flashscore YouTube search found %d videos" % len(media))
			return media
		except Exception as e:
			if debug_MatchMedia:
				logdata("MatchMedia", "Flashscore YouTube search error: %s" % str(e)[:150])
			return []

	def fetch(self):
		if debug_MatchMedia:
			logdata("MatchMedia", "Flashscore.fetch started | event_id=%s" % self.event_id)
		home_team = getattr(self.screen, 'home_name', '') or ''
		away_team = getattr(self.screen, 'away_name', '') or ''
		if not home_team or not away_team:
			if debug_MatchMedia:
				logdata("MatchMedia", "Flashscore: missing team names, cannot search YouTube")
			try:
				self.screen.process_media({"media": []})
			except Exception:
				self.screen.process_media(None)
			return
		query = "%s vs %s highlights" % (home_team, away_team)
		if debug_MatchMedia:
			logdata("MatchMedia", "Flashscore YouTube query: %s" % query)
		media = self._search_youtube(query)
		self.screen.process_media({"media": media})


class ESPNMatchMedia(MatchMediaFetcherBase):
	def _search_youtube(self, query, max_results=3):
		if not PY3 and isinstance(query, unicode):
			query = query.encode('utf-8', 'ignore')
		search_url = "https://www.youtube.com/results?search_query=" + compat_quote(query) + "&sp=EgQIBRAB"
		try:
			r = requests.get(search_url, timeout=15, verify=False, headers={
				'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36',
				'Accept-Language': 'en-US,en;q=0.9',
			})
			if r.status_code != 200:
				if debug_MatchMedia:
					logdata("MatchMedia", "YouTube search HTTP %d" % r.status_code)
				return []
			html = r.text
			media = []
			seen_vids = set()
			
			chunks = html.split('"videoRenderer":')
			for chunk in chunks[1:]:
				vid_match = re.search(r'"videoId":"([a-zA-Z0-9_-]{11})"', chunk[:2000])
				if not vid_match:
					continue
				vid = vid_match.group(1)
				if vid in seen_vids:
					continue
				seen_vids.add(vid)
				
				pub_text = ''
				pub_match = re.search(r'"publishedTimeText":\s*\{\s*"simpleText":\s*"([^"]+)"', chunk[:10000])
				if not pub_match:
					pub_match = re.search(r'"publishedTimeText":\s*\{\s*"runs":\s*\[\s*\{\s*"text":\s*"([^"]+)"', chunk[:10000])
					
				if pub_match:
					pub_text = pub_match.group(1)
					pub_text_lower = pub_text.lower()
					if debug_MatchMedia:
						logdata("MatchMedia", "Checking video %s | Date: %s" % (vid, pub_text))
						
					if any(x in pub_text_lower for x in ['streamed', 'live', 'premiered']):
						continue
						
					time_match = re.search(r'(\d+)\s*([a-z]+)\s*ago', pub_text_lower)
					if time_match:
						num = int(time_match.group(1))
						unit = time_match.group(2)
						if unit.startswith('y') or unit.startswith('mo') or unit.startswith('w'):
							continue
						if unit.startswith('d') and num > 2:
							continue
					else:
						if any(x in pub_text_lower for x in ['year', 'month', 'week']):
							continue
				else:
					if debug_MatchMedia:
						logdata("MatchMedia", "Skipping video %s: No date found." % vid)
					continue
					
				media.append({
					'url': "https://www.youtube.com/watch?v=" + vid,
					'title': query,
					'subtitle': pub_text if pub_text else "Recent",
				})
				if len(media) >= max_results:
					break
					
			if debug_MatchMedia:
				logdata("MatchMedia", "YouTube search found %d videos" % len(media))
			return media
		except Exception as e:
			if debug_MatchMedia:
				logdata("MatchMedia", "YouTube search error: %s" % str(e)[:150])
			return []

	def fetch(self):
		if debug_MatchMedia:
			logdata("MatchMedia", "ESPN.fetch started | event_id=%s" % self.event_id)
		raw_eid = str(self.event_id or "").strip()
		if not raw_eid:
			if debug_MatchMedia:
				logdata("MatchMedia", "ESPN: empty event_id")
			self.screen.process_media(None)
			return
		if "|" in raw_eid:
			league_slug, ev_id = raw_eid.split("|", 1)
			slug = league_slug.strip() if league_slug and league_slug.strip().lower() not in ("", "none", "null") else "all"
			ev_id = ev_id.strip()
		else:
			slug = "all"
			ev_id = raw_eid

		def _resolve_espn_event_id(cur_slug, cur_ev_id):
			if cur_ev_id and cur_ev_id.isdigit():
				return cur_slug, cur_ev_id
			h_name = (getattr(self.screen, "home_name", "") or "").lower().strip()
			a_name = (getattr(self.screen, "away_name", "") or "").lower().strip()
			if not h_name or not a_name:
				return cur_slug, cur_ev_id
			try:
				sb_url = "https://site.api.espn.com/apis/site/v2/sports/soccer/all/scoreboard"
				r = requests.get(sb_url, timeout=12, verify=False, headers={
					'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
					'Accept': 'application/json',
				})
				if r.status_code == 200:
					sdata = r.json()
					for ev in sdata.get("events", []) or []:
						comps = (ev.get("competitions") or [{}])[0]
						competitors = comps.get("competitors") or []
						names = " ".join(
							(c.get("team", {}).get("displayName", "") + " " + c.get("team", {}).get("shortName", ""))
							for c in competitors
						).lower()
						if any(w in names for w in h_name.split() if len(w) > 3) and any(w in names for w in a_name.split() if len(w) > 3):
							lg_slug = ((ev.get("league") or {}).get("slug") or cur_slug or "all").strip()
							return lg_slug, str(ev.get("id") or "")
			except Exception:
				pass
			return cur_slug, cur_ev_id

		def _fetch():
			res_slug, res_ev_id = _resolve_espn_event_id(slug, ev_id)
			url = "https://site.api.espn.com/apis/site/v2/sports/soccer/{}/summary?event={}".format(res_slug, res_ev_id)
			if debug_MatchMedia:
				logdata("MatchMedia", "ESPN URL=%s" % url)
			try:
				r = requests.get(url, timeout=15, verify=False, headers={
					'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
					'Accept': 'application/json',
				})
				if debug_MatchMedia:
					logdata("MatchMedia", "ESPN HTTP status=%d len=%d" % (r.status_code, len(r.content) if r.content else 0))
				if r.status_code == 200:
					return r.content
				return None
			except Exception as e:
				if debug_MatchMedia:
					logdata("MatchMedia", "ESPN fetch error: %s" % str(e)[:200])
				return None

		d = deferToThread(_fetch)
		d.addCallback(self._convert)
		d.addErrback(self._err)

	def _err(self, failure):
		if debug_MatchMedia:
			logdata("MatchMedia", "ESPN deferred errback: %s" % failure.getErrorMessage())
		self.screen.process_media(None)

	def _convert(self, raw):
		if debug_MatchMedia:
			logdata("MatchMedia", "ESPN._convert started | raw_len=%d" % (len(raw) if raw else 0))
		if not raw:
			if debug_MatchMedia:
				logdata("MatchMedia", "ESPN._convert: no raw data")
			self.screen.process_media(None)
			return
		try:
			data = json.loads(raw.decode('utf-8', 'ignore'))
		except Exception as e:
			if debug_MatchMedia:
				logdata("MatchMedia", "ESPN._convert JSON error: %s" % str(e))
			self.screen.process_media(None)
			return

		media = []
		videos = data.get("videos") or []
		if not videos:
			header = data.get("header", {})
			comps = header.get("competitions", [{}])
			if comps:
				videos = comps[0].get("videos") or []

		for v in videos:
			try:
				links = v.get("links", {})
				web_href = ""
				source_href = ""
				if isinstance(links, dict):
					web_href = links.get("web", {}).get("href", "")
					source_href = links.get("source", {}).get("href", "")
				video_url = web_href or source_href
				if not video_url:
					continue
				media.append({
					"url": video_url,
					"title": v.get("headline", v.get("description", "")),
					"subtitle": v.get("duration", ""),
				})
			except Exception:
				continue

		if not media:
			home_team = ""
			away_team = ""
			competitions = data.get("header", {}).get("competitions", [])
			if competitions:
				competitors = competitions[0].get("competitors", [])
				for c in competitors:
					if c.get("homeAway") == "home":
						home_team = c.get("team", {}).get("displayName", "")
					elif c.get("homeAway") == "away":
						away_team = c.get("team", {}).get("displayName", "")
			if not home_team:
				home_team = getattr(self.screen, 'home_name', '') or ''
			if not away_team:
				away_team = getattr(self.screen, 'away_name', '') or ''
			if home_team and away_team:
				query = "%s vs %s highlights" % (home_team, away_team)
				if debug_MatchMedia:
					logdata("MatchMedia", "ESPN no videos, searching YouTube: %s" % query)
				media = self._search_youtube(query)

		if debug_MatchMedia:
			logdata("MatchMedia", "ESPN._convert produced media=%d" % len(media))
		self.screen.process_media({"media": media})


class FotMobMatchMedia(MatchMediaFetcherBase):
	def _search_youtube(self, query, max_results=3):
		if not PY3 and isinstance(query, unicode):
			query = query.encode('utf-8', 'ignore')
		search_url = "https://www.youtube.com/results?search_query=" + compat_quote(query) + "&sp=EgQIBRAB"
		try:
			r = requests.get(search_url, timeout=15, verify=False, headers={
				'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36',
				'Accept-Language': 'en-US,en;q=0.9',
			})
			if r.status_code != 200:
				if debug_MatchMedia:
					logdata("MatchMedia", "FotMob YouTube search HTTP %d" % r.status_code)
				return []
			html = r.text
			media = []
			seen_vids = set()
			
			chunks = html.split('"videoRenderer":')
			for chunk in chunks[1:]:
				vid_match = re.search(r'"videoId":"([a-zA-Z0-9_-]{11})"', chunk[:2000])
				if not vid_match:
					continue
				vid = vid_match.group(1)
				if vid in seen_vids:
					continue
				seen_vids.add(vid)
				
				pub_text = ''
				pub_match = re.search(r'"publishedTimeText":\s*\{\s*"simpleText":\s*"([^"]+)"', chunk[:10000])
				if not pub_match:
					pub_match = re.search(r'"publishedTimeText":\s*\{\s*"runs":\s*\[\s*\{\s*"text":\s*"([^"]+)"', chunk[:10000])
					
				if pub_match:
					pub_text = pub_match.group(1)
					pub_text_lower = pub_text.lower()
					if debug_MatchMedia:
						logdata("MatchMedia", "FotMob Checking video %s | Date: %s" % (vid, pub_text))
						
					if any(x in pub_text_lower for x in ['streamed', 'live', 'premiered']):
						continue
						
					time_match = re.search(r'(\d+)\s*([a-z]+)\s*ago', pub_text_lower)
					if time_match:
						num = int(time_match.group(1))
						unit = time_match.group(2)
						if unit.startswith('y') or unit.startswith('mo') or unit.startswith('w'):
							continue
						if unit.startswith('d') and num > 2:
							continue
					else:
						if any(x in pub_text_lower for x in ['year', 'month', 'week']):
							continue
				else:
					if debug_MatchMedia:
						logdata("MatchMedia", "FotMob Skipping video %s: No date found." % vid)
					continue
					
				media.append({
					'url': "https://www.youtube.com/watch?v=" + vid,
					'title': query,
					'subtitle': pub_text if pub_text else "Recent",
				})
				if len(media) >= max_results:
					break
					
			if debug_MatchMedia:
				logdata("MatchMedia", "FotMob YouTube search found %d videos" % len(media))
			return media
		except Exception as e:
			if debug_MatchMedia:
				logdata("MatchMedia", "FotMob YouTube search error: %s" % str(e)[:150])
			return []

	def fetch(self):
		if debug_MatchMedia:
			logdata("MatchMedia", "FotMob.fetch started | event_id=%s" % self.event_id)
		home_team = getattr(self.screen, 'home_name', '') or ''
		away_team = getattr(self.screen, 'away_name', '') or ''
		if not home_team or not away_team:
			if debug_MatchMedia:
				logdata("MatchMedia", "FotMob: missing team names, cannot search YouTube")
			try:
				self.screen.process_media({"media": []})
			except Exception:
				self.screen.process_media(None)
			return
		query = "%s vs %s highlights" % (home_team, away_team)
		if debug_MatchMedia:
			logdata("MatchMedia", "FotMob YouTube query: %s" % query)
		media = self._search_youtube(query)
		self.screen.process_media({"media": media})


class SportScoreMatchMedia(MatchMediaFetcherBase):
	def fetch(self):
		if debug_MatchMedia:
			logdata("MatchMedia", "SportScore media not implemented")
		try:
			self.screen.process_media({"media": []})
		except Exception:
			try:
				self.screen.process_media(None)
			except Exception:
				pass


def get_match_media_fetcher(source, screen, event_id):
	if source == "espn":
		return ESPNMatchMedia(screen, event_id)
	if source == "sportscore":
		return SportScoreMatchMedia(screen, event_id)
	if source == "flashscore":
		return FlashscoreMatchMedia(screen, event_id)
	if source == "fotmob":
		return FotMobMatchMedia(screen, event_id)
	return SofaScoreMatchMedia(screen, event_id)
