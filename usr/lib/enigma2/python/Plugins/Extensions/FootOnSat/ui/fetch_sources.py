# -*- coding: utf-8 -*-
import os
import time
import json
import re
import random
import subprocess
import requests
from datetime import date, datetime, timedelta
from unicodedata import normalize
from difflib import SequenceMatcher
from twisted.internet import defer
from twisted.internet.threads import deferToThread
from twisted.internet.defer import DeferredSemaphore
from twisted.python.failure import Failure
from Components.config import config
from .compat import *
from .setup import *


# --- PY2 SSL fix: force weak ciphers globally (needed by SofaScore) ---
if not PY3:
	try:
		import ssl as _ssl_mod
		try:
			_sofa_ctx = _ssl_mod.create_default_context()
		except Exception:
			_sofa_ctx = _ssl_mod.SSLContext(_ssl_mod.PROTOCOL_TLSv1_2)
		_sofa_ctx.check_hostname = False
		_sofa_ctx.verify_mode = _ssl_mod.CERT_NONE
		for _cipher_str in ('DEFAULT@SECLEVEL=1',
		                    'ECDHE+AESGCM:ECDHE+CHACHA20:DHE+AESGCM:!aNULL:!MD5:!DSS'):
			try:
				_sofa_ctx.set_ciphers(_cipher_str)
				break
			except Exception:
				continue
		try:
			_sofa_ctx.set_alpn_protocols(['http/1.1'])
		except Exception:
			pass
		_ssl_mod._create_default_https_context = lambda: _sofa_ctx
		_ssl_mod._create_unverified_context = lambda: _sofa_ctx
	except Exception:
		pass


class TLSAdapter(requests.adapters.HTTPAdapter):
	def init_poolmanager(self, *args, **kwargs):
		import ssl
		if PY3:
			ctx = ssl.create_default_context()
			try:
				ctx.minimum_version = ssl.TLSVersion.TLSv1_2
			except AttributeError:
				pass
			ctx.set_ciphers('DEFAULT@SECLEVEL=1')
			kwargs['ssl_context'] = ctx
			return super(TLSAdapter, self).init_poolmanager(*args, **kwargs)
		else:
			# Python 2: old urllib3 does not accept ssl_context kwarg
			kwargs['cert_reqs'] = ssl.CERT_NONE
			kwargs['assert_hostname'] = False
			return super(TLSAdapter, self).init_poolmanager(*args, **kwargs)


def _get_fs_fsign():
	"""Fetch current x-fsign token from Flashscore homepage."""
	try:
		r = requests.get("https://www.flashscore.com/", timeout=10, verify=False, headers={
			'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0 Safari/537.36'
		})
		if r.status_code == 200:
			m = re.search(r'"feed_sign":"([^"]+)"', r.text)
			if m:
				return m.group(1)
	except Exception:
		pass
	return "SW9D1eZo"


class LiveFetchBase(object):
	def __init__(self, screen):
		self.screen = screen
		self.current_ts = 0

	def _clean_name(self, name):
		name = re.sub(r'\([^)]*\)', '', name)
		name = name.replace('ø', 'o').replace('æ', 'ae').replace('å', 'a').replace('Ø', 'O').replace('Æ', 'AE').replace('Å', 'A')
		if not PY3 and isinstance(name, str):
			name = name.decode('ascii', 'ignore')
		try:
			if PY3:
				name = normalize('NFKD', name).encode('ascii', 'ignore').decode('ascii')
			else:
				name = normalize('NFKD', name.decode('utf-8')).encode('ascii', 'ignore')
		except Exception:
			pass
		name = compat_str(name).strip().lower()
		name = name.replace('.', '')
		name = re.sub(r'[^a-z\s]', ' ', name, flags=re.IGNORECASE)
		NOISE = r'\b(nk|afc|fc|cf|as|ac|sk|fk|tsv|national|squad|sport|calcio|ploie[șs]ti|ploiești|ploieshti|aif|ifk|kf|ks|af|seinajoki|peshkopi|cd|real|nicosia)\b'
		name = re.sub(NOISE, ' ', name, flags=re.IGNORECASE)
		name = re.sub(r'\s+', ' ', name).strip()
		return name

	def _token_containment(self, a, b):
		wa = set(a.split())
		wb = set(b.split())
		if not wa or not wb:
			return 0.0
		overlap = len(wa & wb)
		return overlap / float(min(len(wa), len(wb)))

	def _do_fuzzy_matching(self, matches_list, live_matches, now_adj):
		match_perf_start = time.time()
		THRESHOLD = 0.30
		if getattr(self.screen, 'link', None):
			try:
				from Components.config import config as _cfg
				if _cfg.plugins.FootOnSat.source.value in ("sportscore", "espn"):
					THRESHOLD = 0.75
				elif _cfg.plugins.FootOnSat.source.value == "fotmob":
					THRESHOLD = 0.60
				elif _cfg.plugins.FootOnSat.source.value == "livescore":
					THRESHOLD = 0.20
			except Exception:
				pass
		TIME_WINDOW = timedelta(hours=24) if getattr(self.screen, 'link', None) in ("yesterday", "end") else timedelta(hours=6)

		live_clean_cache = {}
		for live in live_matches:
			s_t1 = compat_str(live["team1"]).strip()
			s_t2 = compat_str(live["team2"]).strip()
			if s_t1 not in live_clean_cache:
				live_clean_cache[s_t1] = self._clean_name(s_t1)
			if s_t2 not in live_clean_cache:
				live_clean_cache[s_t2] = self._clean_name(s_t2)

		def _country_key(s):
			return re.sub(r'[^a-z]', '', compat_str(s).strip().lower())

		def _canonical_key(raw):
			return _country_key(raw)

		live_by_country = {}
		for live in live_matches:
			ck = _canonical_key(live.get('country', ''))
			if ck:
				live_by_country.setdefault(ck, []).append(live)
		distinct_sofa_keys = list(live_by_country.keys())
		local_country_resolve_cache = {}

		def _resolve_country_bucket(raw_country):
			if raw_country in local_country_resolve_cache:
				return local_country_resolve_cache[raw_country]
			key = _canonical_key(raw_country)
			bucket = live_by_country.get(key)
			if bucket is None and key:
				sorted_key = sorted(key)
				for sofa_key in distinct_sofa_keys:
					if sorted(sofa_key) == sorted_key:
						bucket = live_by_country.get(sofa_key)
						break
			local_country_resolve_cache[raw_country] = bucket
			return bucket

		word_index_by_country = {}
		for ck, bucket in live_by_country.items():
			idx = {}
			for live in bucket:
				for nm in (live_clean_cache[compat_str(live["team1"]).strip()], live_clean_cache[compat_str(live["team2"]).strip()]):
					for w in nm.split():
						if len(w) < 3:
							continue
						idx.setdefault(w, []).append(live)
			word_index_by_country[ck] = idx

		schedule_clean_cache = {}
		for match in matches_list:
			if getattr(self.screen, 'is_closed', True):
				return
			try:
				local_name = compat_str(match[0])
				teams = re.split(r'\s+(?:vs\.|vs|v\.|v|VS|Vs|VS\.)\s+|\s+-\s+', local_name, flags=re.IGNORECASE)
				if len(teams) != 2:
					continue
				l_t1 = compat_str(teams[0]).strip()
				l_t2 = compat_str(teams[1]).strip()
				if l_t1 not in schedule_clean_cache:
					schedule_clean_cache[l_t1] = self._clean_name(l_t1)
				if l_t2 not in schedule_clean_cache:
					schedule_clean_cache[l_t2] = self._clean_name(l_t2)
			except Exception:
				continue

		for match_idx, match in enumerate(matches_list):
			if getattr(self.screen, 'is_closed', True):
				return
			try:
				if debug_Fetch_Live:
					_dbg_name = compat_str(match[0]).lower()
					if "new york" in _dbg_name or "red bull" in _dbg_name or "medellin" in _dbg_name or "millonarios" in _dbg_name:
						logdata("fetch_live_results", "NY_MED_DEBUG local_raw='%s' country1='%s' country2='%s'" % (compat_str(match[0]), compat_str(match[3]) if len(match) > 3 else '', compat_str(match[4]) if len(match) > 4 else ''))
				time_str = compat_str(match[1])
				try:
					time_str_local = self.screen.getTime(time_str)
					local_dt = datetime.strptime(time_str_local.split(' - ')[1] + ' ' + time_str_local.split(' - ')[0], "%Y-%m-%d %H:%M")
				except Exception:
					local_dt = now_adj

				local_name = compat_str(match[0])
				teams = re.split(r'\s+(?:vs\.|vs|v\.|v|VS|Vs|VS\.)\s+|\s+-\s+', local_name, flags=re.IGNORECASE)
				if len(teams) != 2:
					match[5] = match[6] = match[7] = ""
					continue

				l_t1 = compat_str(teams[0]).strip()
				l_t2 = compat_str(teams[1]).strip()

				l_t1_clean = schedule_clean_cache.get(l_t1, "")
				l_t2_clean = schedule_clean_cache.get(l_t2, "")
				_local_ctx = (compat_str(match[0]) + " " + (compat_str(match[2]) if len(match) > 2 else "")).lower()
				_local_is_women = bool(re.search(r'\b(women|w-league|wfc|ladies|u20|u19|u17|youth|reserve|ii|b)\b|(?:\s+w\b|\bw$)', _local_ctx))

				if debug_Fetch_Live:
					_dbg = compat_str(match[0]).lower()
					if "new york" in _dbg or "red bull" in _dbg or "medellin" in _dbg or "millonarios" in _dbg:
						logdata("fetch_live_results", "NY_MED_CLEANED l_t1='%s' l_t2='%s' local_dt=%s" % (l_t1_clean, l_t2_clean, local_dt))
				if not l_t1_clean or not l_t2_clean:
					match[5] = match[6] = match[7] = ""
					continue

				best_sim = 0.0
				best_live = None
				best_live_name_debug = None

				local_country1 = compat_str(match[3]) if len(match) > 3 else ''
				local_country2 = compat_str(match[4]) if len(match) > 4 else ''
				bucket1 = _resolve_country_bucket(local_country1) if local_country1 else None
				bucket2 = _resolve_country_bucket(local_country2) if local_country2 else None
				if bucket1 is not None and bucket2 is not None:
					search_pool = list(bucket1)
					if bucket2 is not bucket1:
						search_pool += bucket2
				else:
					search_pool = live_matches

				word_candidates = None
				seen_ids = set()
				for ck_try in filter(None, [
					_canonical_key(local_country1) if bucket1 is not None else None,
					_canonical_key(local_country2) if bucket2 is not None else None,
				]):
					idx = word_index_by_country.get(ck_try, {})
					for w in (l_t1_clean.split() + l_t2_clean.split()):
						if len(w) < 3:
							continue
						for live in idx.get(w, []):
							live_id = id(live)
							if live_id not in seen_ids:
								seen_ids.add(live_id)
								if word_candidates is None:
									word_candidates = []
								word_candidates.append(live)
				if word_candidates:
					search_pool = word_candidates

				if getattr(self.screen, 'link', None) in ("yesterday", "end"):
					relevant_live_events = [
						live for live in search_pool
						if live["match_dt"].date() == local_dt.date() or abs(live["match_dt"] - local_dt) <= timedelta(hours=36)
					]
				else:
					relevant_live_events = [
						live for live in search_pool
						if abs(live["match_dt"] - local_dt) <= TIME_WINDOW
					]

				# === FAST CANDIDATE SCORING ===
				wa1 = set(l_t1_clean.split())
				wa2 = set(l_t2_clean.split())
				
				scored_candidates = []
				for live in relevant_live_events:
					s_t1_clean = live_clean_cache[compat_str(live["team1"]).strip()]
					s_t2_clean = live_clean_cache[compat_str(live["team2"]).strip()]
					
					wb1 = set(s_t1_clean.split())
					wb2 = set(s_t2_clean.split())
					
					overlap_straight = len(wa1 & wb1) + len(wa2 & wb2)
					overlap_swap = len(wa1 & wb2) + len(wa2 & wb1)
					overlap_score = max(overlap_straight, overlap_swap)
					
					len_diff = abs(len(l_t1_clean) - len(s_t1_clean)) + abs(len(l_t2_clean) - len(s_t2_clean))
					
					scored_candidates.append((overlap_score, -len_diff, live))
					
				scored_candidates.sort(key=lambda x: (x[0], x[1]), reverse=True)
				
				positive_overlaps = [x[2] for x in scored_candidates if x[0] > 0]
				if positive_overlaps:
					top_candidates = positive_overlaps[:60]
				else:
					top_candidates = [x[2] for x in scored_candidates[:60]]
					
				sm1 = SequenceMatcher(None, l_t1_clean, "")
				sm2 = SequenceMatcher(None, l_t2_clean, "")

				for live in top_candidates:
					s_t1 = compat_str(live["team1"]).strip()
					s_t2 = compat_str(live["team2"]).strip()
					_live_ctx = (s_t1 + " " + s_t2 + " " + compat_str(live.get("tournament_name", ""))).lower()
					_live_is_women = bool(re.search(r'\b(women|w-league|wfc|ladies|u20|u19|u17|youth|reserve|ii|b)\b|(?:\s+w\b|\bw$)', _live_ctx))
					if _local_is_women != _live_is_women:
						continue
					s_t1_clean = live_clean_cache[s_t1]
					s_t2_clean = live_clean_cache[s_t2]

					len_l1 = len(l_t1_clean)
					len_s1 = len(s_t1_clean)
					len_l2 = len(l_t2_clean)
					len_s2 = len(s_t2_clean)

					straight_possible = (abs(len_l1 - len_s1) <= 30 and abs(len_l2 - len_s2) <= 30)
					swap_possible = (abs(len_l1 - len_s2) <= 30 and abs(len_l2 - len_s1) <= 30)
					if not (straight_possible or swap_possible):
						continue

					sm1.set_seq2(s_t1_clean)
					sim1 = max(sm1.ratio(), self._token_containment(l_t1_clean, s_t1_clean))
					sm2.set_seq2(s_t2_clean)
					sim2 = max(sm2.ratio(), self._token_containment(l_t2_clean, s_t2_clean))
					avg_straight = (sim1 + sim2) / 2.0 if min(sim1, sim2) >= THRESHOLD else 0.0

					sm1.set_seq2(s_t2_clean)
					sim1s = max(sm1.ratio(), self._token_containment(l_t1_clean, s_t2_clean))
					sm2.set_seq2(s_t1_clean)
					sim2s = max(sm2.ratio(), self._token_containment(l_t2_clean, s_t1_clean))
					avg_swap = (sim1s + sim2s) / 2.0 if min(sim1s, sim2s) >= THRESHOLD else 0.0

					cur_sim = max(avg_straight, avg_swap)

					if cur_sim > best_sim:
						best_sim = cur_sim
						best_live_name_debug = "%s vs %s" % (s_t1, s_t2)
						if avg_straight >= avg_swap:
							best_live = {
								"team1_score": live["team1_score"],
								"team2_score": live["team2_score"],
								"match_status": live["match_status"],
								"id": live.get("id", "")
							}
						else:
							best_live = {
								"team1_score": live["team2_score"],
								"team2_score": live["team1_score"],
								"match_status": live["match_status"],
								"id": live.get("id", "")
							}

				if best_sim >= THRESHOLD and best_live:
					if config.plugins.FootOnSat.livescore.value == "2":
						match[5] = compat_str(best_live["team1_score"]).strip()
						match[6] = compat_str(best_live["team2_score"]).strip()
						match[7] = compat_str(best_live["match_status"]).strip()
						if len(match) > 8:
							match[8] = str(best_live["id"])
						else:
							match.append(str(best_live["id"]))
					else:
						match[5] = match[6] = match[7] = ""
				else:
					if debug_Fetch_Live and best_sim > 0.30:
						best_name = best_live_name_debug if best_live_name_debug else 'N/A'
						logdata("fetch_live_results", "NO MATCH: local='%s' country=(%s,%s) candidates_checked=%d best_sim=%.2f (threshold=%.2f) closest_sofascore='%s'" % (local_name, compat_str(match[3]) if len(match) > 3 else 'N/A', compat_str(match[4]) if len(match) > 4 else 'N/A', len(relevant_live_events), best_sim, THRESHOLD, best_name))
					match[5] = match[6] = match[7] = ""
			except Exception:
				continue

		if debug_Fetch_Live:
			logdata("fetch_live_results", "FUZZY MATCH done in %.2fs for matches_list=%d against live_matches=%d" % (time.time() - match_perf_start, len(matches_list), len(live_matches)))
		return matches_list

	def _matching_complete(self, updated_matches_list):
		if self.screen.fetch_timestamp != self.current_ts:
			if debug_Fetch_Live:
				logdata("fetch_live_results", "DROP: Ignoring outdated results from previous session.")
			return
		if debug_Fetch_Live:
			logdata("fetch_live_results", "TOTAL fetch_live_results elapsed: %.2fs" % (time.time() - self.screen.fetch_timestamp))
		from .launcher import get_terminated_file
		cache_file, terminated_cache, changed, final_list = get_terminated_file(), {}, False, []
		try:
			if exists(cache_file):
				with open(cache_file, 'r') as f:
					data = json.load(f)
					terminated_cache = data if isinstance(data, dict) else {name: datetime.now().strftime("%H:%M - %Y-%m-%d") for name in data}
		except Exception:
			pass
		now_dt = datetime.now()
		cleaned_cache = {}
		for name, ts in terminated_cache.items():
			try:
				record_dt = datetime.strptime(ts, "%H:%M - %Y-%m-%d")
				if record_dt.date() == now_dt.date() or (now_dt - record_dt < timedelta(hours=4)):
					cleaned_cache[name] = ts
				else:
					changed = True
			except Exception:
				changed = True
		terminated_cache = cleaned_cache
		for m in updated_matches_list:
			m_name, m_status = str(m[0]), str(m[7]).upper()
			m_time_str = self.screen.getTime(str(m[1]))
			if 'DELAYED' in m_status:
				m_time_str = "%s - %s" % (title130, m_time_str.split(' - ')[1])
			
			# Time-based fallback exactly as in the old interface.py getData
			try:
				m_dt = datetime.strptime(m_time_str, "%H:%M - %Y-%m-%d")
				is_really_finished = datetime.now() > (m_dt + timedelta(minutes=180))
			except:
				is_really_finished = False
				
			is_term = any(x in m_status for x in ('FINISHED', 'CANCELED', 'POSTPONED'))
			in_cache = m_name in terminated_cache
			
			if getattr(self.screen, 'link', None) == "live":
				if is_term and not in_cache:
					terminated_cache[m_name] = m_time_str
					changed = True
				if is_term or in_cache or is_really_finished:
					continue
			elif getattr(self.screen, 'link', None) == "end":
				if not (is_term or in_cache or is_really_finished):
					continue
			final_list.append(m)
		if debug_Fetch_Live:
			logdata("fetch_live_results", "MATCHES AFTER: %d" % len(final_list))
		self.screen.matches = final_list
		if self.screen.link not in ("end", "today", "yesterday", "tomorrow"):
			try:
				from sqlite3 import connect
				from os.path import join
				PLUGINPATH = "/usr/lib/enigma2/python/Plugins/Extensions/FootOnSat"
				with connect(join(PLUGINPATH, "db/footonsat.db")) as conn:
					cur = conn.cursor()
					for m in final_list:
						eid = str(m[8]) if len(m) > 8 and m[8] else ""
						if not eid:
							continue
						m_name = compat_str(m[0]).replace(u'\xa0', u' ').strip()
						m_name = ' '.join(m_name.split())
						cur.execute("UPDATE LIVE_NOTIF SET EVENT_ID = ?, EVENT_SOURCE = ? WHERE MATCH = ? AND (EVENT_ID IS NULL OR EVENT_ID = '')", (eid, config.plugins.FootOnSat.source.value, m_name))
					conn.commit()
			except Exception as e:
				if debug_Fetch_Live:
					logdata("fetch_live_results", "EVENT_ID DB update error: %s" % str(e)[:150])
		if changed and self.screen.link == "live":
			try:
				with open(cache_file, 'w') as f:
					json.dump(terminated_cache, f, ensure_ascii=False)
			except Exception:
				pass
		try:
			self.screen.iniMenu()
		except Exception:
			pass

	def _handle_live_matches(self, live_matches):
		if self.screen.is_closed:
			return
		if live_matches is None:
			return
		if not live_matches:
			matches_list = [list(m) for m in self.screen.matches]
			for m in matches_list:
				m[5] = m[6] = m[7] = ""
			self.screen.matches = matches_list
			try:
				self.screen.iniMenu()
			except Exception:
				pass
			return
		matches_list = [list(m) for m in self.screen.matches]
		now_adj = datetime.now() - timedelta(minutes=3)
		d_match = deferToThread(self._do_fuzzy_matching, matches_list, live_matches, now_adj)
		d_match.addCallback(self._matching_complete)
		d_match.addErrback(lambda f: logdata("fetch_live_results", "Fuzzy matching thread failed: %s" % f.getErrorMessage()) if not getattr(self.screen, 'is_closed', True) else None)

	def _decode_and_build(self, raw_list):
		all_events = []
		for idx, raw in enumerate(raw_list):
			if self.screen.is_closed:
				return None
			if raw is None:
				continue
			try:
				data_str = raw.decode('utf-8', errors='ignore')
				data = json.loads(data_str)
				events = data.get('events', [])
				all_events.extend(events)
			except ValueError as e:
				if debug_Fetch_Live:
					logdata("fetch_live_results", "JSON parse error (ValueError): %s" % str(e))
					logdata("fetch_live_results", "Corrupt Data Snippet: %s..." % data_str[:256].replace('\n', ' '))
				continue
			except Exception as e:
				if debug_Fetch_Live:
					logdata("fetch_live_results", "Decode/General error: %s" % str(e))
				continue

		if debug_Fetch_Live:
			logdata("fetch_live_results", "JSON DECODE/EXTRACT done, total events=%d" % len(all_events))

		if not all_events:
			return []

		events = all_events
		now = datetime.now()
		now_adj = now - timedelta(minutes=3)
		live_matches = []
		build_start = time.time()
		for ev in events:
			if self.screen.is_closed:
				break
			try:
				try:
					home_team = ev.get('homeTeam') or {}
					away_team = ev.get('awayTeam') or {}
					home = compat_str(home_team.get('shortName') or home_team.get('name', 'Unknown Home'))
					away = compat_str(away_team.get('shortName') or away_team.get('name', 'Unknown Away'))
					if home == 'Unknown Home' or away == 'Unknown Away':
						continue
					tourn_cat = (ev.get('tournament') or {}).get('category', {}) or (ev.get('uniqueTournament') or {}).get('category', {})
					ev_country = tourn_cat.get('country', {}).get('name', '') or home_team.get('country', {}).get('name', '') or away_team.get('country', {}).get('name', '')
				except Exception as e:
					if debug_Fetch_Live:
						logdata("fetch_live_results", "Team name parse error: %s" % str(e))
					continue
				match_name = "{0} vs {1}".format(home, away)

				h_score_raw = compat_str(ev.get('homeScore', {}).get('current', '')) or ''
				a_score_raw = compat_str(ev.get('awayScore', {}).get('current', '')) or ''
				h_score = h_score_raw
				a_score = a_score_raw

				status_obj = ev.get('status', {})
				stype = status_obj.get('type', '')
				descr = status_obj.get('description', '')

				ts = ev.get('startTimestamp')
				match_dt = datetime.fromtimestamp(ts) if ts else now_adj

				status = ''
				if stype == 'canceled':
					status = title214
				elif stype == 'finished':
					status = title125
				elif stype == 'postponed':
					status = title152
					h_score = a_score = ''
				elif stype == 'interrupted':
					status = title299
				elif stype == 'inprogress':
					d_low = descr.lower()
					if d_low in ['extra time', 'et']:
						status = title216
					elif 'penalties' in d_low or d_low == 'pen':
						status = title217
					elif d_low in ['half time', 'halftime', 'ht']:
						status = title155
					elif 'delayed' in d_low:
						status = title156
					elif "'" in descr or 'min' in d_low or descr.isdigit():
						m = re.search(r'(\d{1,3}(?:\+\d+)?)', descr)
						if m:
							status = '{0} min'.format(m.group(1))
						else:
							status = descr
					else:
						try:
							status_time_ts = ev.get('statusTime', {}).get('timestamp')
							if status_time_ts:
								minutes_diff = int((datetime.now() - datetime.fromtimestamp(status_time_ts)).total_seconds() // 60)
								if '2nd half' in d_low:
									minutes_diff += 45
								status = '{0} min'.format(minutes_diff)
							else:
								status = descr
						except Exception:
							status = descr

				if match_dt > now + timedelta(minutes=10) and stype not in ['inprogress', 'canceled', 'postponed', 'afterextra', 'penaltyshootout', 'interrupted']:
					h_score = a_score = ''
					status = ''
				elif stype in ['notstarted', 'canceled']:
					h_score = a_score = ''
					if stype == 'canceled':
						status = '%s' % title124
					else:
						status = ''

				tournament_name = ev.get('tournament', {}).get('name', '') or ev.get('uniqueTournament', {}).get('name', '')

				live_matches.append({
					"match_name": match_name,
					"team1": home,
					"team2": away,
					"team1_score": h_score,
					"team2_score": a_score,
					"match_status": status,
					"match_dt": match_dt,
					"raw_descr": descr,
					"id": ev.get('id', ''),
					"tournament_name": tournament_name,
					"country": ev_country
				})
			except Exception as e:
				if debug_Fetch_Live:
					logdata("fetch_live_results", "Error building live_matches for an event: %s" % str(e))
				continue

		if debug_Fetch_Live:
			logdata("fetch_live_results", "EVENT BUILD done in %.2fs, live_matches=%d" % (time.time() - build_start, len(live_matches)))
		return live_matches

	def _process_response(self, raw_list):
		if self.screen.fetch_timestamp != self.current_ts:
			return
		if debug_Fetch_Live:
			logdata("fetch_live_results", "MATCHES BEFORE: %d" % len(self.screen.matches))
			logdata("fetch_live_results", "NETWORK FETCH done, %d responses" % len(raw_list))
			logdata("fetch_live_results", "DEBUG_RAW_LIST_TYPES: total=%d types=%s" % (len(raw_list), list(set(type(x).__name__ for x in raw_list))))
		for _i, _r in enumerate(raw_list):
			if debug_Fetch_Live:
				logdata("fetch_live_results", "DEBUG_RAW_LIST_%d: len=%s preview=%s" % (_i, len(_r) if _r else 0, (_r[:200] if _r else b'')))

		def _decode_wrapper(raw_list):
			if self.screen.is_closed:
				return None
			return self._decode_and_build(raw_list)

		def _done(live_matches):
			if self.screen.fetch_timestamp != self.current_ts:
				return
			self._handle_live_matches(live_matches)

		deferToThread(_decode_wrapper, raw_list).addCallback(_done).addErrback(lambda f: logdata("fetch_live_results", "Decode/build thread failed: %s" % f.getErrorMessage()) if not getattr(self.screen, 'is_closed', True) else None)


	def fetch(self):
		raise NotImplementedError


class SofaScoreFetcher(LiveFetchBase):
	def _ss_bootstrap(self, cookie_file):
		try:
			os.remove(cookie_file)
		except Exception:
			pass
		try:
			subprocess.call([
				"/usr/bin/curl_chrome150", "-s", "-L", "-k",
				"--max-time", "15",
				"-c", cookie_file,
				"https://www.sofascore.com/",
				"-o", "/dev/null"
			], stderr=subprocess.PIPE)
		except Exception:
			pass

	def _ss_get(self, url, cookie_file, timeout=20):
		url_str = url.decode('utf-8') if isinstance(url, bytes) else url
		def _worker():
			try:
				out = subprocess.check_output([
					"/usr/bin/curl_chrome150", "-s", "-L", "-k",
					"--max-time", str(timeout),
					"-b", cookie_file,
					"-H", "X-Requested-With: XMLHttpRequest",
					"-H", "Accept: application/json, text/plain, */*",
					"-H", "Referer: https://www.sofascore.com/",
					"-H", "Origin: https://www.sofascore.com",
					url_str
				], stderr=subprocess.PIPE)
				return out
			except Exception:
				return None
		d = defer.Deferred()
		deferToThread(_worker).addCallback(d.callback).addErrback(d.errback)
		return d

	def fetch(self):
		self.screen.fetch_timestamp = time.time()
		self.current_ts = self.screen.fetch_timestamp
		if not os.path.exists("/usr/bin/curl_chrome150"):
			if debug_Fetch_Live:
				logdata("fetch_live_results", "WARNING: curl-impersonate not installed, live data will be unavailable")
			return
		if not self.screen.matches:
			self.screen.onWindowShow()
			return
		if debug_Fetch_Live:
			logdata("fetch_live_results", "fetch_live_results initiated.")

		index = self.screen['list1'].getSelectionIndex()
		current_match = self.screen.matches[index]
		if self.screen.link == "yesterday":
			selected_date = current_match[1].split(' - ')[1]
		else:
			selected_date = date.today().isoformat()
		if debug_Fetch_Live:
			logdata("fetch_live_results", "Current Link: %s" % self.screen.link)
			logdata("fetch_live_results", "Selected Date: %s" % selected_date)

		cookie_file = "/tmp/ss_cf_cookies.txt"

		d = defer.Deferred()

		def _fetch_page(page, urls, d_final):
			url = 'https://www.sofascore.com/api/v1/sport/football/scheduled-tournaments/{0}/page/{1}'.format(selected_date, page)
			def _cb(raw):
				try:
					data = json.loads(raw.decode('utf-8', 'ignore'))
					scheduled = data.get("scheduled", [])
					for item in scheduled:
						t = item.get("tournament", {})
						ut = t.get("uniqueTournament")
						if ut and ut.get("id"):
							urls.append("https://www.sofascore.com/api/v1/unique-tournament/{0}/scheduled-events/{1}".format(ut["id"], selected_date))
						elif t.get("id"):
							urls.append("https://www.sofascore.com/api/v1/tournament/{0}/scheduled-events/{1}".format(t["id"], selected_date))
					if data.get("hasNextPage", False) and config.plugins.FootOnSat.livescoresearchlevel.value == "2":
						_fetch_page(page + 1, urls, d_final)
					else:
						urls_unique = list(set(urls))
						if debug_Fetch_Live:
							logdata("fetch_live_results", "DISCOVERY DONE: %d tournament URLs" % len(urls_unique))

						sem = DeferredSemaphore(10)
						
						def _ss_get_limited(u):
							return sem.run(self._ss_get, u, cookie_file, timeout=5)
							
						deferreds = [_ss_get_limited(u) for u in urls_unique]
						if not deferreds:
							d_final.callback([b'{"events":[]}'])
						else:
							def _unwrap(dl_results):
								out = []
								for ok, value in dl_results:
									if ok and value:
										out.append(value)
								return out or [b'{"events":[]}']
							defer.DeferredList(deferreds, consumeErrors=True).addCallback(_unwrap).chainDeferred(d_final)
				except Exception:
					d_final.callback([b'{"events":[]}'])
			def _eb(err):
				if debug_Fetch_Live:
					logdata("fetch_live_results", "DISCOVERY_ERR: %s" % str(err))
				d_final.callback([b'{"events":[]}'])
			self._ss_get(url, cookie_file, timeout=20).addCallback(_cb).addErrback(_eb)

		def _bootstrap_done(_):
			_fetch_page(1, [], d)

		deferToThread(self._ss_bootstrap, cookie_file).addCallback(_bootstrap_done)
		self.screen.fetch_deferred = d

		def process_results(results):
			valid = []
			for r in results:
				if r and not isinstance(r, Failure):
					valid.append(r)
			return valid or [b'{"events":[]}']

		d.addCallback(process_results)

		def _error(failure):
			if self.screen.is_closed:
				return
			if debug_Fetch_Live:
				logdata("fetch_live_results", "Twisted Request failed: %s" % failure.getErrorMessage())

		d.addCallback(self._process_response)
		d.addErrback(_error)


class SportScoreFetcher(LiveFetchBase):
	def _sportscore_get(self, endpoint, timeout=20):
		url = "https://sportscore.com/api/widget/" + endpoint
		headers = {
			'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
			'Accept': 'application/json',
		}
		try:
			r = requests.get(url, headers=headers, timeout=10, verify=False)
			if r.status_code == 200:
				return r.json()
			if debug_Fetch_Live:
				logdata("fetch_live_results", "SportScore HTTP %s" % r.status_code)
			return None
		except Exception as e:
			if debug_Fetch_Live:
				logdata("fetch_live_results", "SportScore exception: %s" % str(e)[:200])
			return None

	def _convert_match_to_event(self, m):
		if not isinstance(m, dict):
			return None
		home_name = m.get("home")
		away_name = m.get("away")
		if not home_name or not away_name:
			return None
		if not isinstance(home_name, str):
			home_name = str(home_name)
		if not isinstance(away_name, str):
			away_name = str(away_name)

		status_short = str(m.get("status", "")).strip().lower()
		status_long = str(m.get("status_text", ""))

		if status_short in ("finished", "ft", "aet", "pen"):
			ss_type = "finished"
			if status_short == "aet":
				status_long = "After Extra Time"
			elif status_short == "pen":
				status_long = "Penalties"
			else:
				status_long = "Ended"
		elif status_short == "ht":
			ss_type = "inprogress"
			status_long = "Halftime"
		elif status_short in ("live", "inprogress", "1h", "2h", "et", "p"):
			ss_type = "inprogress"
		elif status_short in ("postponed", "pst"):
			ss_type = "postponed"
			status_long = "Postponed"
		elif status_short in ("canceled", "canc", "abd", "awd", "wo"):
			ss_type = "canceled"
			status_long = "Canceled"
		elif status_short in ("susp", "interrupted", "int"):
			ss_type = "interrupted"
			status_long = "Interrupted"
		else:
			ss_type = "notstarted"

		home_score = m.get("home_score", "")
		away_score = m.get("away_score", "")
		if home_score is None:
			home_score = ""
		if away_score is None:
			away_score = ""

		ts = 0
		time_str = m.get("time")
		if time_str:
			ts = compat_parse_iso(time_str)

		competition = m.get("competition", "")
		if not isinstance(competition, str):
			competition = str(competition)

		return {
			"homeTeam": {"name": home_name, "shortName": home_name},
			"awayTeam": {"name": away_name, "shortName": away_name},
			"homeScore": {"current": str(home_score)},
			"awayScore": {"current": str(away_score)},
			"status": {"type": ss_type, "description": status_long},
			"startTimestamp": ts,
			"id": str(m.get("id", "")),
			"tournament": {"name": competition, "category": {"country": {"name": ""}}}
		}

	def fetch(self):
		self.screen.fetch_timestamp = time.time()
		self.current_ts = self.screen.fetch_timestamp
		if not self.screen.matches:
			self.screen.onWindowShow()
			return
		if debug_Fetch_Live:
			logdata("fetch_live_results", "SportScore fetch started")

		data = self._sportscore_get("matches/?sport=football&limit=50")
		if not data or not data.get("matches"):
			data = self._sportscore_get("matches/?sport=football&limit=500")
		if not data or not data.get("matches"):
			data = self._sportscore_get("matches/")
		if not data or not data.get("matches"):
			data = self._sportscore_get("matches/?sport=football&day=today")
		if not data or not data.get("matches"):
			data = self._sportscore_get("matches/?sport=football&type=top")
		if not data or not data.get("matches"):
			data = self._sportscore_get("matches/?sport=football&type=all")
		if not data or not data.get("matches"):
			if debug_Fetch_Live:
				logdata("fetch_live_results", "SportScore no data")
			try:
				self.screen.iniMenu()
			except Exception:
				pass
			return

		events = []
		for m in data["matches"]:
			ev = self._convert_match_to_event(m)
			if ev:
				events.append(ev)

		if debug_Fetch_Live:
			first = data["matches"][0] if data.get("matches") else {}
			logdata("fetch_live_results", "SportScore FIRST_MATCH_KEYS: %s" % list(first.keys()))
			logdata("fetch_live_results", "SportScore FIRST_MATCH: %s" % str(first)[:600])

		raw_json = json.dumps({"events": events}).encode('utf-8')
		raw_list = [raw_json]

		self._process_response(raw_list)


class SportsDBFetcher(LiveFetchBase):
	def _sportsdb_get(self, day, timeout=20):
		url = "https://www.thesportsdb.com/api/v1/json/3/eventsday.php?d={0}&s=Soccer".format(day)
		headers = {
			'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
			'Accept': 'application/json',
		}
		try:
			r = requests.get(url, headers=headers, timeout=timeout, verify=False)
			if r.status_code == 200:
				return r.json()
			if debug_Fetch_Live:
				logdata("fetch_live_results", "TheSportsDB HTTP %s" % r.status_code)
			return None
		except Exception as e:
			if debug_Fetch_Live:
				logdata("fetch_live_results", "TheSportsDB exception: %s" % str(e)[:200])
			return None

	def _convert_event(self, ev):
		if not isinstance(ev, dict):
			return None
		home_name = ev.get("strHomeTeam")
		away_name = ev.get("strAwayTeam")
		if not home_name or not away_name:
			return None
		if not isinstance(home_name, str):
			home_name = str(home_name)
		if not isinstance(away_name, str):
			away_name = str(away_name)

		status_raw = str(ev.get("strStatus", "")).strip()
		status_low = status_raw.lower()

		if status_low in ("ft", "aet", "pen", "ft_pen", "match finished"):
			ss_type = "finished"
			status_long = "Ended"
			if status_low == "aet":
				status_long = "After Extra Time"
			elif status_low in ("pen", "ft_pen"):
				status_long = "Penalties"
		elif status_low in ("1h", "2h", "ht", "et", "live", "inprogress"):
			ss_type = "inprogress"
			status_long = status_raw
		elif status_low in ("postponed", "pst"):
			ss_type = "postponed"
			status_long = "Postponed"
		elif status_low in ("canceled", "cancelled", "canc", "abd", "awd", "wo"):
			ss_type = "canceled"
			status_long = "Canceled"
		elif status_low in ("susp", "interrupted", "int"):
			ss_type = "interrupted"
			status_long = "Interrupted"
		else:
			ss_type = "notstarted"
			status_long = ""

		home_score = ev.get("intHomeScore")
		away_score = ev.get("intAwayScore")
		if home_score is None:
			home_score = ""
		if away_score is None:
			away_score = ""

		ts = 0
		time_str = ev.get("strTimestamp")
		if time_str:
			ts = compat_parse_iso(time_str)

		league = ev.get("strLeague", "")
		if not isinstance(league, str):
			league = str(league)
		country = ev.get("strCountry", "")
		if not isinstance(country, str):
			country = str(country)

		return {
			"homeTeam": {"name": home_name, "shortName": home_name},
			"awayTeam": {"name": away_name, "shortName": away_name},
			"homeScore": {"current": str(home_score)},
			"awayScore": {"current": str(away_score)},
			"status": {"type": ss_type, "description": status_long},
			"startTimestamp": ts,
			"id": str(ev.get("idEvent", "")),
			"tournament": {"name": league, "category": {"country": {"name": country}}}
		}

	def fetch(self):
		self.screen.fetch_timestamp = time.time()
		self.current_ts = self.screen.fetch_timestamp
		if not self.screen.matches:
			self.screen.onWindowShow()
			return
		if debug_Fetch_Live:
			logdata("fetch_live_results", "TheSportsDB fetch started")

		if self.screen.link == "yesterday":
			selected_date = date.today() - timedelta(days=1)
		else:
			selected_date = date.today()
		selected_date_str = selected_date.isoformat()

		if debug_Fetch_Live:
			logdata("fetch_live_results", "TheSportsDB date: %s" % selected_date_str)

		data = self._sportsdb_get(selected_date_str)
		raw_events = []
		if data and isinstance(data, dict):
			raw_events = data.get("events") or []

		if debug_Fetch_Live:
			logdata("fetch_live_results", "TheSportsDB raw events=%d" % len(raw_events))

		events = []
		for ev in raw_events:
			converted = self._convert_event(ev)
			if converted:
				events.append(converted)

		if debug_Fetch_Live:
			logdata("fetch_live_results", "TheSportsDB events=%d" % len(events))

		if not events:
			try:
				self.screen.iniMenu()
			except Exception:
				pass
			return

		raw_json = json.dumps({"events": events}).encode('utf-8')
		raw_list = [raw_json]

		self._process_response(raw_list)


class ESPNFetcher(LiveFetchBase):
	def _espn_get(self, url, timeout=20):
		headers = {
			'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
			'Accept': 'application/json',
		}
		try:
			r = requests.get(url, headers=headers, timeout=timeout, verify=False)
			if r.status_code == 200:
				return r.json()
			if debug_Fetch_Live:
				logdata("fetch_live_results", "ESPN HTTP %s" % r.status_code)
			return None
		except Exception as e:
			if debug_Fetch_Live:
				logdata("fetch_live_results", "ESPN exception: %s" % str(e)[:200])
			return None

	def _convert_event(self, ev, league_name, league_slug=""):
		if not isinstance(ev, dict):
			return None
		competitions = ev.get("competitions", [])
		if not competitions:
			return None
		comp = competitions[0]
		competitors = comp.get("competitors", [])
		if len(competitors) < 2:
			return None

		home = None
		away = None
		for c in competitors:
			if c.get("homeAway") == "home":
				home = c
			elif c.get("homeAway") == "away":
				away = c
		if not home or not away:
			return None

		home_team = home.get("team", {})
		away_team = away.get("team", {})
		home_name = home_team.get("displayName", "Unknown Home")
		away_name = away_team.get("displayName", "Unknown Away")
		if not isinstance(home_name, str):
			home_name = str(home_name)
		if not isinstance(away_name, str):
			away_name = str(away_name)

		home_abbrev = home_team.get("abbreviation", "")
		away_abbrev = away_team.get("abbreviation", "")
		if not isinstance(home_abbrev, str):
			home_abbrev = ""
		if not isinstance(away_abbrev, str):
			away_abbrev = ""
		home_abbrev = home_abbrev.strip()
		away_abbrev = away_abbrev.strip()
		if home_abbrev:
			home_short = home_name + " " + home_abbrev
		else:
			home_short = home_name
		if away_abbrev:
			away_short = away_name + " " + away_abbrev
		else:
			away_short = away_name

		status_obj = comp.get("status", {})
		status_type = status_obj.get("type", {})
		state = status_type.get("state", "pre")
		description = status_type.get("description", "")
		detail = status_type.get("detail", "")
		if not isinstance(detail, str):
			detail = ""
		if debug_Fetch_Live:
			logdata("fetch_live_results", "ESPN_STATUS: state=%s descr='%s' detail='%s'" % (state, description, detail))

		detail = status_type.get("detail", "")
		if not isinstance(detail, str):
			detail = ""

		if state == "post":
			ss_type = "finished"
			status_long = "Ended"
		elif state == "in":
			ss_type = "inprogress"
			if detail:
				status_long = detail
			else:
				status_long = description
		else:
			ss_type = "notstarted"
			status_long = ""

		home_score = home.get("score")
		away_score = away.get("score")
		if home_score is None:
			home_score = ""
		if away_score is None:
			away_score = ""

		ts = 0
		date_str = ev.get("date")
		if date_str:
			try:
				_c = date_str[:-1] if date_str.endswith("Z") else date_str
				_dt_utc = datetime.strptime(_c, "%Y-%m-%dT%H:%M")
				_match_date_str = _dt_utc.strftime("%H:%M - %Y-%m-%d")
				_local_str = self.screen.getTime(_match_date_str)
				_local_dt = datetime.strptime(_local_str, "%H:%M - %Y-%m-%d")
				ts = int(time.mktime(_local_dt.timetuple()))
			except Exception:
				ts = 0

		return {
			"homeTeam": {"name": home_name, "shortName": home_short},
			"awayTeam": {"name": away_name, "shortName": away_short},
			"homeScore": {"current": str(home_score)},
			"awayScore": {"current": str(away_score)},
			"status": {"type": ss_type, "description": status_long},
			"startTimestamp": ts,
			"id": ("%s|%s" % (league_slug, ev.get("id", ""))) if league_slug else str(ev.get("id", "")),
			"tournament": {"name": league_name, "category": {"country": {"name": ""}}}
		}

	def fetch(self):
		self.screen.fetch_timestamp = time.time()
		self.current_ts = self.screen.fetch_timestamp
		if not self.screen.matches:
			self.screen.onWindowShow()
			return
		if debug_Fetch_Live:
			logdata("fetch_live_results", "ESPN fetch started")

		dates_to_fetch = set()
		for m in self.screen.matches:
			try:
				date_part = str(m[1]).split(' - ')[-1]
				dates_to_fetch.add(date_part.replace('-', ''))
			except Exception:
				pass

		if not dates_to_fetch:
			if self.screen.link == "yesterday":
				dates_to_fetch.add((date.today() - timedelta(days=1)).strftime("%Y%m%d"))
			elif self.screen.link == "tomorrow":
				dates_to_fetch.add((date.today() + timedelta(days=1)).strftime("%Y%m%d"))
			else:
				dates_to_fetch.add(date.today().strftime("%Y%m%d"))

		def _fetch():
			all_events = []
			for date_str in dates_to_fetch:
				url = "https://site.api.espn.com/apis/site/v2/sports/soccer/all/scoreboard?dates={0}".format(date_str)
				if debug_Fetch_Live:
					logdata("fetch_live_results", "ESPN Fetching URL: %s" % url)
				data = self._espn_get(url, timeout=15)
				if not data:
					continue
				
				events = data.get("events", [])
				if debug_Fetch_Live:
					logdata("fetch_live_results", "ESPN Date %s events=%d" % (date_str, len(events)))
				
				for ev in events:
					league_data = ev.get("league", {})
					league_name = league_data.get("name", "")
					league_slug = league_data.get("slug", "")
					conv = self._convert_event(ev, league_name, league_slug)
					if conv:
						all_events.append(conv)
			return all_events

		def _done(events):
			if self.screen.fetch_timestamp != self.current_ts:
				return
			if debug_Fetch_Live:
				logdata("fetch_live_results", "ESPN total events=%d" % len(events))
			if not events:
				try:
					self.screen.iniMenu()
				except Exception:
					pass
				return
			raw_json = json.dumps({"events": events}).encode('utf-8')
			self._process_response([raw_json])

		d = deferToThread(_fetch)
		d.addCallback(_done)
		d.addErrback(lambda f: logdata("fetch_live_results", "ESPN fetch failed: %s" % f.getErrorMessage()))


class FlashscoreFetcher(LiveFetchBase):
	FS_BASE = "https://global.flashscore.ninja/2/x/feed/"
	FS_HEADERS = {
		'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
		'x-fsign': 'SW9D1eZo',
		'Referer': 'https://www.flashscore.com/',
		'Accept': '*/*',
	}

	def _fs_get(self, endpoint, timeout=20):
		url = self.FS_BASE + endpoint
		fsign = _get_fs_fsign()
		headers = dict(self.FS_HEADERS)
		headers['x-fsign'] = fsign
		try:
			r = requests.get(url, headers=headers, timeout=timeout, verify=False)
			if r.status_code == 200:
				return r.text
			if debug_Fetch_Live:
				logdata("fetch_live_results", "Flashscore HTTP %s (fsign=%s)" % (r.status_code, fsign))
			return None
		except Exception as e:
			if debug_Fetch_Live:
				logdata("fetch_live_results", "Flashscore exception: %s" % str(e)[:200])
			return None

	def _parse_feed(self, text):
		if not text:
			return []
		matches = []
		for block in text.split('~'):
			if not block or '÷' not in block:
				continue
			row = {}
			for f in block.split('¬'):
				if '÷' not in f:
					continue
				k, v = f.split('÷', 1)
				row[k] = v
			if 'AA' in row and ('CX' in row or 'AE' in row):
				matches.append(row)
		return matches

	def _status_from_fs(self, stage, txt):
		s = str(stage or '').strip()
		t = str(txt or '').strip().lower()
		if t == '4' or 'postpon' in t:
			return 'postponed', title152
		if t in ('5', '6') or 'cancel' in t or 'abandon' in t:
			return 'canceled', title124
		if t == '9' or 'delay' in t:
			return 'inprogress', title156
		if s == '2':
			return 'inprogress', txt or ''
		if s == '3' or 'finished' in t or t == 'ft':
			return 'finished', title125
		if "'" in t or 'half' in t or 'live' in t or t == 'ht' or t == 'et' or t == 'pen':
			return 'inprogress', txt or ''
		return 'notstarted', ''

	def _convert_event(self, m):
		try:
			home = m.get('CX') or m.get('AE') or 'Unknown Home'
			away = m.get('AF') or m.get('WU') or 'Unknown Away'
			if not isinstance(home, str): home = str(home)
			if not isinstance(away, str): away = str(away)
			home_score = m.get('AG', '') or m.get('AU', '') or ''
			away_score = m.get('AH', '') or m.get('BD', '') or ''
			pen_h = m.get('RPA', '')
			pen_a = m.get('RPB', '')
			if pen_h and pen_a:
				home_score = str(pen_h)
				away_score = str(pen_a)
			ts = 0
			try:
				_raw_ts = int(m.get('AD', 0) or 0)
				if _raw_ts > 0:
					_dt_utc = datetime.utcfromtimestamp(_raw_ts)
					_match_date_str = _dt_utc.strftime("%H:%M - %Y-%m-%d")
					_local_str = self.screen.getTime(_match_date_str)
					_local_dt = datetime.strptime(_local_str, "%H:%M - %Y-%m-%d")
					ts = int(time.mktime(_local_dt.timetuple()))
			except Exception:
				ts = 0
			stage = m.get('AB', '')
			status_txt = m.get('AC', '') or ''
			league = m.get('ZA', '') or m.get('ZY', '') or ''
			country = m.get('UY', '') or ''
			match_id = m.get('AA', '')

			ss_type, status_long = self._status_from_fs(stage, status_txt)
			return {
				"homeTeam": {"name": home, "shortName": home},
				"awayTeam": {"name": away, "shortName": away},
				"homeScore": {"current": str(home_score)},
				"awayScore": {"current": str(away_score)},
				"status": {"type": ss_type, "description": status_long},
				"startTimestamp": ts,
				"id": str(match_id),
				"tournament": {"name": league, "category": {"country": {"name": country}}}
			}
		except Exception as e:
			if debug_Fetch_Live:
				logdata("fetch_live_results", "Flashscore convert error: %s" % str(e)[:150])
			return None

	def _parse_mobile_live(self, html):
		result = {}
		if not html:
			return result
		pattern = re.compile(r'<span class="live">([^<]*)</span>(?:[^<]|<img[^>]*>)*<a href="/match/([^/]+)/[^"]*"\s+class="live">([^<]*)</a>')
		for mo in pattern.finditer(html):
			status_raw = mo.group(1).strip()
			match_id = mo.group(2).strip()
			score_raw = mo.group(3).replace('&nbsp;', '').strip()
			h_score, a_score = '', ''
			if '-' in score_raw:
				parts = score_raw.split('-', 1)
				h_score = parts[0].strip()
				a_score = parts[1].strip()
			result[match_id] = (status_raw, h_score, a_score)
		return result

	def fetch(self):
		self.screen.fetch_timestamp = time.time()
		self.current_ts = self.screen.fetch_timestamp
		if not self.screen.matches:
			self.screen.onWindowShow()
			return
		if self.screen.link in ("end", "yesterday"):
			if debug_Fetch_Live:
				logdata("fetch_live_results", "Flashscore (JSON) fetch started for %s" % self.screen.link)
			current_link = self.screen.link
			days_to_fetch = set()
			if current_link == "yesterday":
				today_dt = datetime.now().date()
				days_to_fetch.add(-1)
				for m in self.screen.matches:
					try:
						date_part = str(m[1]).split(' - ')[-1]
						m_date = datetime.strptime(date_part.replace('-', ''), "%Y%m%d").date()
						delta_days = (m_date - today_dt).days
						if -14 <= delta_days <= 0:
							days_to_fetch.add(delta_days)
					except Exception:
						pass
			else:
				days_to_fetch.add(0)
			def _fetch_old():
				if getattr(self.screen, 'is_closed', True):
					return []
				all_events = []
				seen_ids = set()
				for d_off in sorted(days_to_fetch):
					if getattr(self.screen, 'is_closed', True):
						break
					endpoint = "f_1_{0}_3_en_1".format(d_off)
					text = self._fs_get(endpoint, timeout=15)
					if text and len(text) > 50:
						parsed = self._parse_feed(text)
						for m in parsed:
							if getattr(self.screen, 'is_closed', True):
								break
							if current_link == "end" and m.get('AB') != '3':
								continue
							ev = self._convert_event(m)
							if ev:
								eid = ev.get('id', '')
								if eid and eid in seen_ids:
									continue
								if eid:
									seen_ids.add(eid)
								all_events.append(ev)
				return all_events
			def _done_old(events):
				if getattr(self.screen, 'fetch_timestamp', None) != self.current_ts:
					return
				if getattr(self.screen, 'is_closed', True):
					return
				if debug_Fetch_Live:
					logdata("fetch_live_results", "Flashscore JSON events=%d" % len(events))
				if not events:
					try:
						self.screen.iniMenu()
					except Exception:
						pass
					return
				raw_json = json.dumps({"events": events}).encode('utf-8')
				self._process_response([raw_json])
			def _err_old(failure):
				if getattr(self.screen, 'is_closed', True):
					return
				if debug_Fetch_Live:
					logdata("fetch_live_results", "Flashscore JSON error: %s" % failure.getErrorMessage())
				try:
					self.screen.iniMenu()
				except Exception:
					pass
			d = deferToThread(_fetch_old)
			d.addCallback(_done_old)
			d.addErrback(_err_old)
		else:
			if debug_Fetch_Live:
				logdata("fetch_live_results", "Flashscore (API+Mobile) fetch started for %s" % self.screen.link)
			day = 1 if self.screen.link == "tomorrow" else 0
			def _fetch_live():
				all_events = []
				endpoint = "f_1_{0}_3_en_1".format(day)
				text = self._fs_get(endpoint, timeout=15)
				if text and len(text) > 50:
					parsed = self._parse_feed(text)
					for m in parsed:
						ev = self._convert_event(m)
						if ev:
							all_events.append(ev)
				mobile_live = {}
				try:
					r = requests.get("https://www.flashscore.mobi/?d={0}".format(day),
						headers={'User-Agent': 'Mozilla/5.0 (Linux; Android 10; SM-G975F) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Mobile Safari/537.36'},
						timeout=15, verify=False)
					if r.status_code == 200:
						mobile_live = self._parse_mobile_live(r.text)
				except Exception as e:
					if debug_Fetch_Live:
						logdata("fetch_live_results", "Flashscore mobile exception: %s" % str(e)[:200])
				for ev in all_events:
					mid = ev.get('id', '')
					if mid in mobile_live:
						status_raw, h_score, a_score = mobile_live[mid]
						ev['status']['type'] = 'inprogress'
						ev['status']['description'] = status_raw
						if h_score != '':
							ev['homeScore']['current'] = h_score
						if a_score != '':
							ev['awayScore']['current'] = a_score
					elif debug_Fetch_Live and ev['status']['type'] == 'inprogress':
						logdata("fetch_live_results", "Flashscore JSON-fallback (not in mobile): %s vs %s id=%s desc=%s" % (ev['homeTeam']['name'], ev['awayTeam']['name'], mid, ev['status']['description']))
				return all_events
			def _done_live(events):
				if self.screen.fetch_timestamp != self.current_ts:
					return
				if debug_Fetch_Live:
					logdata("fetch_live_results", "Flashscore API+Mobile events=%d" % len(events))
				if not events:
					try:
						self.screen.iniMenu()
					except Exception:
						pass
					return
				raw_json = json.dumps({"events": events}).encode('utf-8')
				self._process_response([raw_json])
			def _err_live(failure):
				if debug_Fetch_Live:
					logdata("fetch_live_results", "Flashscore API+Mobile error: %s" % failure.getErrorMessage())
				try:
					self.screen.iniMenu()
				except Exception:
					pass
			d = deferToThread(_fetch_live)
			d.addCallback(_done_live)
			d.addErrback(_err_live)


class FotMobFetcher(LiveFetchBase):
	def _fotmob_get(self, endpoint, timeout=20):
		url = "https://www.fotmob.com/api/data/" + endpoint
		headers = {
			'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36',
			'Accept': 'application/json',
			'Referer': 'https://www.fotmob.com/',
		}
		try:
			r = requests.get(url, headers=headers, timeout=timeout, verify=False)
			if r.status_code == 200:
				return r.json()
			if debug_Fetch_Live:
				logdata("fetch_live_results", "FotMob HTTP %s" % r.status_code)
			return None
		except Exception as e:
			if debug_Fetch_Live:
				logdata("fetch_live_results", "FotMob exception: %s" % str(e)[:200])
			return None

	def _convert_match_to_event(self, m, league_data=None):
		if not isinstance(m, dict):
			return None
		try:
			home_name = m.get("home", {}).get("name")
			away_name = m.get("away", {}).get("name")
			if not home_name or not away_name:
				return None

			status_obj = m.get("status", {})
			is_live = status_obj.get("started") and not status_obj.get("finished")
			status_short = str(status_obj.get("short", "")).strip().lower()
			status_long = str(status_obj.get("long", ""))

			# Fix: Ensure finished matches are correctly identified for the 'end' section
			if status_short == "ft" or status_obj.get("finished"):
				ss_type = "finished"
				status_long = "FINISHED"  # Must match the keyword used in _matching_complete
			elif is_live:
				ss_type = "inprogress"
				live_time = status_obj.get("liveTime", {})
				short_time = str(live_time.get("short", ""))
				
				# Check for Half Time before stripping non-numeric characters
				if status_short == "ht" or "half" in status_long.lower() or "ht" in short_time.lower():
					status_long = "HALFTIME"
				elif short_time:
					short_time = re.sub(r'[^0-9+]', '', short_time)
					status_long = short_time + "'" if short_time else "LIVE"
				else:
					status_long = "LIVE"
			elif status_short == "postponed":
				ss_type = "postponed"
				status_long = "POSTPONED"
			elif status_short == "canceled" or status_obj.get("cancelled"):
				ss_type = "canceled"
				status_long = "CANCELED"
			else:
				ss_type = "notstarted"
				status_long = ""

			home_score = m.get("home", {}).get("score")
			away_score = m.get("away", {}).get("score")
			if home_score is None: home_score = ""
			if away_score is None: away_score = ""

			ts = 0
			time_str = m.get("time")
			if time_str:
				try:
					time_clean = time_str.replace("Z", "")
					if "." in time_clean:
						dt_utc = datetime.strptime(time_clean, "%Y-%m-%dT%H:%M:%S.%f")
					else:
						dt_utc = datetime.strptime(time_clean, "%Y-%m-%dT%H:%M:%S")
					import calendar
					ts = calendar.timegm(dt_utc.timetuple())
				except Exception:
					ts = 0

			league_name = league_data.get("name", "") if league_data else ""
			country = league_data.get("ccode", "").lower() if league_data else ""

			return {
				"homeTeam": {"name": home_name, "shortName": home_name},
				"awayTeam": {"name": away_name, "shortName": away_name},
				"homeScore": {"current": str(home_score)},
				"awayScore": {"current": str(away_score)},
				"status": {"type": ss_type, "description": status_long},
				"startTimestamp": ts,
				"id": str(m.get("id", "")),
				"tournament": {"name": league_name, "category": {"country": {"name": country}}}
			}
		except Exception as e:
			if debug_Fetch_Live:
				logdata("fetch_live_results", "FotMob convert error: %s" % str(e)[:150])
			return None

	def _token_containment(self, a, b):
		wa = set(a.split())
		wb = set(b.split())
		if not wa or not wb:
			return 0.0
		overlap = len(wa & wb)
		return overlap / float(min(len(wa), len(wb)))

	def _handle_live_matches(self, live_matches):
		if self.screen.is_closed or not live_matches:
			return

		matches_list = [list(m) for m in self.screen.matches]
		THRESHOLD = 0.60
		TIME_WINDOW = timedelta(hours=24)

		def _do_match():
			for match in matches_list:
				try:
					local_name = compat_str(match[0])
					teams = re.split(r'\s+(?:vs\.|vs|v\.|v|VS|Vs|VS\.)\s+|\s+-\s+', local_name, flags=re.IGNORECASE)
					if len(teams) != 2:
						continue
					
					l_t1 = self._clean_name(teams[0].strip())
					l_t2 = self._clean_name(teams[1].strip())

					time_str = compat_str(match[1])
					try:
						time_str_local = self.screen.getTime(time_str)
						local_dt = datetime.strptime(time_str_local.split(' - ')[1] + ' ' + time_str_local.split(' - ')[0], "%Y-%m-%d %H:%M")
					except Exception:
						local_dt = datetime.now()

					best_sim = 0.0
					best_live = None

					for live in live_matches:
						if abs(live["match_dt"] - local_dt) > TIME_WINDOW:
							continue

						s_t1 = self._clean_name(live["team1"])
						s_t2 = self._clean_name(live["team2"])

						sm1 = SequenceMatcher(None, l_t1, s_t1)
						sim1 = max(sm1.ratio(), self._token_containment(l_t1, s_t1))
						sm2 = SequenceMatcher(None, l_t2, s_t2)
						sim2 = max(sm2.ratio(), self._token_containment(l_t2, s_t2))
						avg_straight = (sim1 + sim2) / 2.0

						sm1s = SequenceMatcher(None, l_t1, s_t2)
						sim1s = max(sm1s.ratio(), self._token_containment(l_t1, s_t2))
						sm2s = SequenceMatcher(None, l_t2, s_t1)
						sim2s = max(sm2s.ratio(), self._token_containment(l_t2, s_t1))
						avg_swap = (sim1s + sim2s) / 2.0

						cur_sim = max(avg_straight, avg_swap)

						if cur_sim > best_sim:
							best_sim = cur_sim
							if avg_straight >= avg_swap:
								best_live = {
									"team1_score": live["team1_score"],
									"team2_score": live["team2_score"],
									"match_status": live["match_status"],
									"id": live["id"]
								}
							else:
								best_live = {
									"team1_score": live["team2_score"],
									"team2_score": live["team1_score"],
									"match_status": live["match_status"],
									"id": live["id"]
								}

					if best_sim >= THRESHOLD and best_live:
						match[5] = best_live["team1_score"]
						match[6] = best_live["team2_score"]
						match[7] = best_live["match_status"]
						if len(match) > 8:
							match[8] = best_live["id"]
						else:
							match.append(best_live["id"])
					else:
						match[5] = match[6] = match[7] = ""
				except Exception:
					continue
			
			return matches_list

		def _done(updated_list):
			self._matching_complete(updated_list)

		deferToThread(_do_match).addCallback(_done)

	def fetch(self):
		self.screen.fetch_timestamp = time.time()
		self.current_ts = self.screen.fetch_timestamp
		if not self.screen.matches:
			self.screen.onWindowShow()
			return
		if debug_Fetch_Live:
			logdata("fetch_live_results", "FotMob fetch started")

		dates_to_fetch = set()
		for m in self.screen.matches:
			try:
				date_part = str(m[1]).split(' - ')[-1]
				dates_to_fetch.add(date_part.replace('-', ''))
			except Exception:
				pass
				
		if not dates_to_fetch:
			if self.screen.link == "yesterday":
				dates_to_fetch.add((date.today() - timedelta(days=1)).strftime("%Y%m%d"))
			elif self.screen.link == "tomorrow":
				dates_to_fetch.add((date.today() + timedelta(days=1)).strftime("%Y%m%d"))
			else:
				dates_to_fetch.add(date.today().strftime("%Y%m%d"))

		def _fetch():
			all_events = []
			
			# Build a word index from the local matches to filter smartly
			screen_words = set()
			for match in self.screen.matches:
				try:
					local_name = compat_str(match[0])
					teams = re.split(r'\s+(?:vs\.|vs|v\.|v|VS|Vs|VS\.)\s+|\s+-\s+', local_name, flags=re.IGNORECASE)
					if len(teams) == 2:
						screen_words.update(self._clean_name(teams[0].strip()).split())
						screen_words.update(self._clean_name(teams[1].strip()).split())
				except Exception:
					pass

			for date_str in dates_to_fetch:
				data = self._fotmob_get("matches?date=" + date_str)
				if not data:
					continue
				
				leagues = data.get("leagues", [])
				for league in leagues:
					matches = league.get("matches", [])
					for m in matches:
						ev = self._convert_match_to_event(m, league)
						if ev:
							h_words = set(self._clean_name(ev['homeTeam']['name']).split())
							a_words = set(self._clean_name(ev['awayTeam']['name']).split())
							
							# Keep event if there's a word intersection (length > 2)
							h_intersect = h_words.intersection(screen_words)
							a_intersect = a_words.intersection(screen_words)
							
							if any(len(w) > 2 for w in h_intersect) or any(len(w) > 2 for w in a_intersect):
								# Prevent duplicates if a match appears in multiple dates
								if not any(e['id'] == ev['id'] for e in all_events):
									all_events.append(ev)
			return all_events

		def _done(events):
			if self.screen.fetch_timestamp != self.current_ts:
				return
			if debug_Fetch_Live:
				logdata("fetch_live_results", "FotMob events=%d" % len(events))
			if not events:
				try:
					self.screen.iniMenu()
				except Exception:
					pass
				return
			raw_json = json.dumps({"events": events}).encode('utf-8')
			self._process_response([raw_json])

		def _err(failure):
			if debug_Fetch_Live:
				logdata("fetch_live_results", "FotMob fetch error: %s" % failure.getErrorMessage())
			try:
				self.screen.iniMenu()
			except Exception:
				pass

		d = deferToThread(_fetch)
		d.addCallback(_done)
		d.addErrback(_err)


class LiveScoreFetcher(LiveFetchBase):
	def _handle_live_matches(self, live_matches):
		if live_matches:
			live_matches = [dict(live, country='') for live in live_matches]

		return LiveFetchBase._handle_live_matches(self, live_matches)

	def _ls_get(self, endpoint, offset="0", page=0, timeout=15, cursor=None):
		url = "https://prod-cdn-mev-api.livescore.com/api/v2/date/soccer/{0}/0?countryCode=US&locale=en&paging=true&direction=down".format(offset)
		if cursor:
			url += "&cursor={0}".format(cursor)

		for attempt in range(2):
			try:
				if not hasattr(self, '_ls_session'):
					self._ls_session = requests.Session()
					self._ls_session.headers.update({'User-Agent': 'Mozilla/5.0'})
				r = self._ls_session.get(url, timeout=8, verify=False)
				if r.status_code == 200:
					raw_data = r.text
					if debug_Fetch_Live:
						logdata("fetch_live_results", "LiveScore URL: %s" % url)
						logdata("fetch_live_results", "LiveScore RAW len: %s" % len(raw_data))
					return json.loads(raw_data)
			except Exception as e:
				if debug_Fetch_Live:
					logdata("fetch_live_results", "LiveScore exception (attempt %d): %s" % (attempt+1, str(e)))
				time.sleep(0.5)
		return None

	def _convert_event(self, ev):
		try:
			home = ev.get('T1', [{}])[0].get('Nm', 'Home')
			away = ev.get('T2', [{}])[0].get('Nm', 'Away')
			home_score = str(ev.get('Tr1', '0'))
			away_score = str(ev.get('Tr2', '0'))
			
			eps = str(ev.get('Eps', ''))
			esid = ev.get('Esid', 0)

			status_type = 'inprogress'
			status_desc = eps

			if esid == 6 or eps == "FT" or eps == "Finished":
				status_type = 'finished'
				status_desc = title125
			elif esid in (4, 5):
				status_type = 'postponed'
				status_desc = title152
			elif esid == 7:
				status_type = 'canceled'
				status_desc = title124
			elif esid == 10:
				status_type = 'inprogress'
				status_desc = title129
			elif esid == 13:
				status_type = 'inprogress'
				status_desc = title217
			elif esid == 14:
				status_type = 'inprogress'
				status_desc = title216
			elif esid == 1:
				status_type = 'notstarted'
				status_desc = ''
			else:
				if eps and eps != '-' and eps != 'NS':
					status_desc = eps
					if eps.isdigit():
						status_desc = "%s %s" % (eps, title131)
				else:
					status_type = 'notstarted'
					status_desc = ''

			ts = ev.get('Est') or ev.get('Esd', 0)
			start_timestamp = int(time.time())
			if ts:
				try:
					if str(ts).isdigit() and len(str(ts)) == 10:
						start_timestamp = int(ts)
					else:
						match_dt = datetime.strptime(str(ts), "%Y%m%d%H%M%S")
						start_timestamp = int(time.mktime(match_dt.timetuple()))
				except Exception:
					pass

			if start_timestamp and status_type != 'finished':
				if (time.time() - start_timestamp) / 60 > 135:
					status_type = 'finished'
					status_desc = title125

			stg = ev.get('Stg', {})
			league = stg.get('Snm', '')
			#if str(ev.get('Eid', '')) == '1804128':
			#    logdata("fetch_live_results", "LiveScore TARGET EVENT: %s" % str(ev)[:2000])
			#    logdata("fetch_live_results", "LiveScore TARGET STG: %s" % str(stg)[:1500])
			country = stg.get('Cnm', '')
			
			if not league:
				league = stg.get('CompN', '')
				country = stg.get('Cnm', '')

			return {
				"homeTeam": {"name": home, "shortName": home},
				"awayTeam": {"name": away, "shortName": away},
				"homeScore": {"current": home_score},
				"awayScore": {"current": away_score},
				"status": {"type": status_type, "description": status_desc},
				"startTimestamp": start_timestamp,
				"id": str(ev.get('Eid', '')),
				"tournament": {"name": league, "category": {"country": {"name": country}}}
			}
		except Exception as e:
			if debug_Fetch_Live:
				logdata("fetch_live_results", "LiveScore convert error: %s" % str(e))
			return None

	def fetch(self):
		self.screen.fetch_timestamp = time.time()
		self.current_ts = self.screen.fetch_timestamp
		if not self.screen.matches:
			self.screen.onWindowShow()
			return

		if debug_Fetch_Live:
			logdata("fetch_live_results", "LiveScore fetch() called with screen.link=%s" % str(self.screen.link))

		dates_to_fetch = set()
		for m in self.screen.matches:
			try:
				date_part = str(m[1]).split(' - ')[-1]
				date_str = date_part.replace('-', '')
				datetime.strptime(date_str, "%Y%m%d")
				dates_to_fetch.add(date_str)
			except Exception:
				pass

		if self.screen.link in ("yesterday", "end"):
			dates_to_fetch.add((datetime.now() - timedelta(days=1)).strftime("%Y%m%d"))
			dates_to_fetch.add(datetime.now().strftime("%Y%m%d"))

		if not dates_to_fetch:
			if self.screen.link == "yesterday":
				dates_to_fetch.add((datetime.now() - timedelta(days=1)).strftime("%Y%m%d"))
			elif self.screen.link == "tomorrow":
				dates_to_fetch.add((datetime.now() + timedelta(days=1)).strftime("%Y%m%d"))
			else:
				dates_to_fetch.add(datetime.now().strftime("%Y%m%d"))

		def _fetch():
			all_events = []
			try:
				max_pages = int(config.plugins.FootOnSat.livescore_pages.value)
			except Exception:
				max_pages = 15

			for date_offset in dates_to_fetch:
				page = 0
				cursor = None
				has_next = False
				while page < max_pages:
					data = self._ls_get("date", date_offset, page, cursor=cursor)
					if not data:
						break
						
					page_events = 0
					if 'Sctns' in data:
						for sctn in data['Sctns']:
							ts = sctn.get('Ts', {})
							for ev in ts.get('Evs', []) or []:
								ev['Stg'] = ts
								conv = self._convert_event(ev)
								if conv:
									all_events.append(conv)
									page_events += 1
									
					has_next = data.get('Nav', {}).get('Hn', False)
					sections = data.get('Sctns', [])
					next_cursor = sections[-1].get('Id') if sections else None

					if not has_next or not next_cursor or next_cursor == cursor:
						break

					cursor = next_cursor
					page += 1
				if debug_Fetch_Live:
					logdata("fetch_live_results", "LiveScore date=%s STOPPED at page=%d has_next=%s (max_pages=%d)" % (date_offset, page, has_next, max_pages))

			live_ids = set(ev['id'] for ev in all_events)
			tracked_ids = set(str(m[8]) for m in self.screen.matches if len(m) > 8 and m[8])
			missing_ids = tracked_ids - live_ids
			
			if missing_ids:
				if debug_Fetch_Live:
					logdata("fetch_live_results", "LiveScore: searching date feed for %d missing matches..." % len(missing_ids))
				recover_dates = list(dates_to_fetch)
				for m in self.screen.matches:
					try:
						m_d = str(m[1]).split(' - ')[-1].replace('-', '')
						if m_d and m_d not in recover_dates:
							recover_dates.append(m_d)
					except Exception:
						pass
				
				yest = (datetime.now() - timedelta(days=1)).strftime("%Y%m%d")
				if yest not in recover_dates:
					recover_dates.append(yest)
				today = datetime.now().strftime("%Y%m%d")
				if today not in recover_dates:
					recover_dates.append(today)

				for search_date in recover_dates:
					if not missing_ids: break
					dpage = 0
					dcursor = None
					found = set()
					
					while dpage < max_pages and (missing_ids - found):
						ddata = self._ls_get("date", search_date, dpage, cursor=dcursor)
						if not ddata:
							break
						sections = ddata.get('Sctns', [])
						for sctn in sections:
							ts = sctn.get('Ts', {})
							for ev in ts.get('Evs', []) or []:
								eid = str(ev.get('Eid', ''))
								if eid in missing_ids and eid not in found:
									ev['Stg'] = ts
									conv = self._convert_event(ev)
									if conv:
										all_events.append(conv)
										found.add(eid)
						has_next = ddata.get('Nav', {}).get('Hn', False)
						next_cursor = sections[-1].get('Id') if sections else None
						if not has_next or not next_cursor or next_cursor == dcursor:
							break
						dcursor = next_cursor
						dpage += 1
						
					missing_ids = missing_ids - found
					if debug_Fetch_Live:
						logdata("fetch_live_results", "LiveScore recovered %d matches from date %s" % (len(found), search_date))

			if debug_Fetch_Live:
				logdata("fetch_live_results", "LiveScore total events built: %d" % len(all_events))
			return all_events

		def _done(events):
			if self.screen.fetch_timestamp != self.current_ts:
				return
			if not events:
				try:
					self.screen.iniMenu()
				except Exception:
					pass
				return
			raw_json = json.dumps({"events": events}).encode('utf-8')
			self._process_response([raw_json])

		def _err(failure):
			if debug_Fetch_Live:
				logdata("fetch_live_results", "LiveScore fetch failed: %s" % failure.getErrorMessage())
			try:
				self.screen.iniMenu()
			except Exception:
				pass

		d = deferToThread(_fetch)
		d.addCallback(_done)
		d.addErrback(_err)


def get_live_fetcher(source, screen):
	if source == "sportscore":
		return SportScoreFetcher(screen)
	if source == "espn":
		return ESPNFetcher(screen)
	if source == "flashscore":
		return FlashscoreFetcher(screen)
	if source == "livescore":
		return LiveScoreFetcher(screen)
	if source == "fotmob":
		return FotMobFetcher(screen)
	return SofaScoreFetcher(screen)
