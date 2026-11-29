"""Read Greater Anglia's published JourneyCheck RSS as factual headings and links.

The feed is advertised by the operator's JourneyCheck service at
https://www.journeycheck.com/greateranglia/help/home ("RSS Feed"). It is a
public syndication endpoint, not an Open Government Licence data set. Preserve
the provider credit and source links, respect its 10-minute TTL, and do not
copy descriptions, images, or the underlying web pages. The separately licensed
National Rail Knowledgebase API requires a Rail Data Marketplace account.
"""

from __future__ import annotations

import hashlib
import html
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlsplit, urlunsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET
from zoneinfo import ZoneInfo


FEED_URL = "https://rss.journeycheck.com/greateranglia/"
SOURCE_URL = "https://www.journeycheck.com/greateranglia/"
MAX_BYTES = 2_000_000
MAX_ITEMS = 100


class _TextOnly(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def _plain(value):
    parser = _TextOnly()
    parser.feed(html.unescape(value or ""))
    return " ".join(" ".join(parser.parts).split())


def _date(value):
    """Channel dates are RFC2822; item dates are UK-local HH:MM:SS DD/MM/YYYY."""
    value = (value or "").strip()
    if not value:
        return None
    try:
        parsed = parsedate_to_datetime(value)
    except (ValueError, TypeError, IndexError):
        parsed = None
    if parsed is None:
        for pattern in ("%H:%M:%S %d/%m/%Y", "%H:%M %d/%m/%Y"):
            try:
                parsed = datetime.strptime(value, pattern)
                break
            except ValueError:
                pass
    if parsed is None:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=ZoneInfo("Europe/London"))
    return parsed.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _source_link(value):
    """Only link back to this operator's official JourneyCheck pages."""
    try:
        parts = urlsplit((value or "").strip())
        if (
            parts.scheme not in ("http", "https")
            or parts.hostname not in ("www.journeycheck.com", "journeycheck.com")
            or parts.username is not None
            or parts.password is not None
            or parts.port not in (None, 80, 443)
            or not parts.path.startswith("/greateranglia/")
        ):
            return None
        return urlunsplit(("https", "www.journeycheck.com", parts.path, parts.query, parts.fragment))
    except ValueError:
        return None


def _status(value):
    """Extract a small factual category; never republish the source description."""
    text = _plain(value).lower()
    # Avoid inferring an active disruption from an old, negated or resolved
    # clause. An uncertain update keeps its source link and generic category.
    if re.search(
        r"\b(?:no longer|not (?:cancelled|delayed)|reinstated|resolved|cleared|"
        r"now running (?:normally|on time)|no (?:further )?(?:delays|cancellations)|"
        r"no (?:rail )?replacement (?:bus|buses|coach|coaches))\b", text
    ):
        return "service-update"
    if re.search(r"\b(?:has been|is|will be) cancelled\b", text):
        return "cancelled"
    if re.search(r"\b(?:is being|has been|is|will be) delayed\b", text):
        return "delayed"
    if re.search(
        r"\b(?:buses|coaches) (?:will replace|are replacing|replace) trains\b|"
        r"\brail replacement (?:buses|coaches) (?:are operating|are running|"
        r"are in operation|will operate)\b", text
    ):
        return "replacement-transport"
    if text.startswith("facilities on "):
        return "facilities"
    return "service-update"


def _delay_minutes(value, status):
    if status != "delayed":
        return None
    text = _plain(value).lower()
    # Only an explicit current/exact lateness is returned. Ranges, forecasts
    # qualified by "up to"/"approximately", and multiple figures are omitted.
    if re.search(r"\b(?:up to|about|approximately|between|earlier|previously)\b", text):
        return None
    values = re.findall(r"\b(?:is (?:currently )?|will be )(\d{1,3}) minutes? late\b", text)
    if len(values) == 1 and 0 < int(values[0]) < 240:
        return int(values[0])
    return None


def parse_rail(payload):
    """Parse RSS bytes without losing its declared ISO-8859-1 encoding."""
    if not isinstance(payload, bytes) or not payload or len(payload) > MAX_BYTES:
        raise ValueError("JourneyCheck returned an empty or oversized feed")
    if b"<!DOCTYPE" in payload.upper() or b"<!ENTITY" in payload.upper():
        raise ValueError("JourneyCheck returned unsupported XML declarations")
    try:
        root = ET.fromstring(payload)
    except ET.ParseError as exc:
        raise ValueError("JourneyCheck returned invalid RSS") from exc
    channel = root.find("channel")
    if root.tag != "rss" or channel is None:
        raise ValueError("JourneyCheck returned a non-RSS response")
    if "greater anglia" not in (channel.findtext("title") or "").lower():
        raise ValueError("JourneyCheck returned an unexpected operator feed")
    items = []
    seen = set()
    for item in channel.findall("item"):
        title = _plain(item.findtext("title"))
        link = _source_link(item.findtext("link"))
        if not title or not link:
            continue
        parts = urlsplit(link)
        source_id = parse_qs(parts.query).get("id", [None])[0] or parts.fragment
        source_id = source_id or hashlib.sha256(link.encode("utf-8")).hexdigest()[:24]
        item_id = "journeycheck-" + source_id
        if item_id in seen:
            continue
        seen.add(item_id)
        description = item.findtext("description")
        status = _status(description)
        result = {
            "id": item_id,
            "title": title,
            "status": status,
            "url": link,
            "published_at": _date(item.findtext("pubDate")),
        }
        minutes = _delay_minutes(description, status)
        if minutes is not None:
            result["delay_minutes"] = minutes
        items.append(result)
        if len(items) == MAX_ITEMS:
            break
    # A successful empty RSS channel is different from a failed retrieval.
    if channel.findall("item") and not items:
        raise ValueError("JourneyCheck supplied items without valid source links")
    return {
        "name": "Greater Anglia / JourneyCheck",
        "url": SOURCE_URL,
        "feed_url": FEED_URL,
        "scope": "Greater Anglia network",
        "source_updated_at": _date(channel.findtext("pubDate")),
        "items": items,
    }


def fetch_rail():
    request = Request(FEED_URL, headers={
        "User-Agent": "EastAngliaBrief/1.0 (+https://scarab0793.github.io/eastangliabrief/)",
        "Accept": "application/rss+xml, application/xml;q=0.9, text/xml;q=0.8",
    })
    with urlopen(request, timeout=12) as response:
        if response.status != 200:
            raise ValueError("JourneyCheck returned HTTP " + str(response.status))
        payload = response.read(MAX_BYTES + 1)
    return parse_rail(payload)


if __name__ == "__main__":
    import json
    print(json.dumps(fetch_rail(), ensure_ascii=False, indent=2))
