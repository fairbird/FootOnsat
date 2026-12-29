# -*- coding: utf-8 -*-
import io
import os
import re
from datetime import datetime
from unicodedata import normalize
from Components.config import config
from .compat import PY3, compat_str


def _to_text(value):
	if isinstance(value, compat_str):
		return value
	if not PY3 and isinstance(value, str):
		return value.decode("utf-8", "replace")
	try:
		return compat_str(value)
	except Exception:
		return compat_str(repr(value))


def _get_log_path(match):
	if not config.plugins.FootOnSat.debug_Notif.value:
		return None

	match_text = _to_text(match)
	slug = normalize("NFKD", match_text).encode("ascii", "ignore").decode("ascii")
	slug = re.sub(r"[^A-Za-z0-9]+", "-", slug).strip("-").lower()

	if not slug:
		slug = "match"

	return os.path.join("/tmp", "FootOnSat_%s.log" % slug)


def start_match_log(match, compet, match_date, source, event_id=""):
	try:
		path = _get_log_path(match)
		if not path:
			return

		with io.open(path, "a", encoding="utf-8") as fp:
			fp.write(u"\n" + u"=" * 72 + u"\n")
			fp.write(u"FootOnSat Notification Debug\n")
			fp.write(u"Match: %s\n" % _to_text(match))
			fp.write(u"Competition: %s\n" % _to_text(compet))
			fp.write(u"Kickoff: %s\n" % _to_text(match_date))
			fp.write(u"Source: %s\n" % _to_text(source))
			fp.write(u"Event ID: %s\n" % _to_text(event_id))
			fp.write(u"Session started: %s\n" % datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
			fp.write(u"=" * 72 + u"\n")

	except Exception:
		pass


def write_match_log(match, category, message):
	try:
		path = _get_log_path(match)
		if not path:
			return

		if not os.path.exists(path):
			start_match_log(match, "", "", "", "")

		with io.open(path, "a", encoding="utf-8") as fp:
			timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
			fp.write(u"[%s] [%s] %s\n" % (
				_to_text(timestamp),
				_to_text(category),
				_to_text(message)
			))

	except Exception:
		pass
