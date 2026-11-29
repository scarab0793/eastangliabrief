#!/usr/bin/env python3
"""Refresh the public service snapshot without keys or third-party dependencies.

Each source is independent. A failed retrieval records the failed attempt while
preserving the last successful content and its original freshness timestamp.
The UI must use last_success_at, never generated_at, to assess freshness.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
import json
import os
from pathlib import Path
import tempfile
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET


WARNINGS_FEED = "https://www.metoffice.gov.uk/public/data/PWSCache/WarningsRSS/Region/ee"
WARNINGS_URL = "https://www.metoffice.gov.uk/weather/warnings-and-advice/uk-warnings"
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
REQUEST_TIMEOUT_SECONDS = 15
MAX_ATTEMPTS = 2
USER_AGENT = "EastAngliaBrief/1.0 (+https://scarab0793.github.io/eastangliabrief/)"
ERROR_MESSAGE = "The source could not be checked. Last successful information may be out of date."

SOURCE_DEFAULTS = {
    "warnings": {
        "name": "Met Office",
        "url": WARNINGS_URL,
        "feed_url": WARNINGS_FEED,
        "scope": "East of England",
    },
    "rail": {
        "name": "Greater Anglia / JourneyCheck",
        "url": "https://www.journeycheck.com/greateranglia/",
        "feed_url": "https://rss.journeycheck.com/greateranglia/",
        "scope": "Greater Anglia network",
    },
}


def iso_utc(value: datetime) -> str:
    """Return an explicit UTC timestamp, never a naive local timestamp."""
    if value.tzinfo is None:
        raise ValueError("A timezone-aware timestamp is required")
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def valid_timestamp(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.tzinfo is not None
    except ValueError:
        return False


def official_warning_url(value: str) -> bool:
    try:
        parsed = urlsplit(value)
        return (
            parsed.scheme == "https"
            and parsed.hostname in {"www.metoffice.gov.uk", "weather.metoffice.gov.uk"}
            and parsed.username is None
            and parsed.password is None
            and parsed.port in {None, 443}
        )
    except ValueError:
        return False


def xml_text(node: ET.Element, name: str, *, required: bool = True) -> str:
    element = node.find(name)
    if element is None or list(element):
        if required:
            raise ValueError("Missing or malformed RSS field")
        return ""
    value = element.text or ""
    # Strip XML indentation only; preserve the provider's actual wording.
    value = value.strip()
    if required and not value:
        raise ValueError("An RSS field is empty")
    if len(value) > 50000:
        raise ValueError("RSS field exceeds the accepted size")
    return value


def parse_warnings(payload: bytes) -> dict:
    """Validate the regional RSS before interpreting an empty list as clear."""
    if not payload or len(payload) > MAX_RESPONSE_BYTES:
        raise ValueError("Invalid feed size")
    lowered = payload.lower()
    if b"<!doctype" in lowered or b"<!entity" in lowered:
        raise ValueError("RSS declarations are not supported")
    try:
        root = ET.fromstring(payload)
    except ET.ParseError as exc:
        raise ValueError("Invalid warnings RSS") from exc
    if root.tag != "rss" or root.attrib.get("version") != "2.0":
        raise ValueError("Expected RSS 2.0")
    channels = root.findall("channel")
    if len(channels) != 1:
        raise ValueError("Expected one RSS channel")
    channel = channels[0]
    if xml_text(channel, "title") != "Met Office warnings for East of England":
        raise ValueError("Unexpected warning region or provider")
    if not official_warning_url(xml_text(channel, "link")):
        raise ValueError("Unexpected warnings channel URL")
    xml_text(channel, "description")
    published = xml_text(channel, "pubDate", required=False)
    source_updated_at = None
    if published:
        source_updated_at = iso_utc(parsedate_to_datetime(published))
    raw_items = channel.findall("item")
    if len(raw_items) > 200:
        raise ValueError("Unexpected number of warnings")
    items = []
    identifiers = set()
    for node in raw_items:
        title = xml_text(node, "title")
        description = xml_text(node, "description")
        url = xml_text(node, "link")
        if not official_warning_url(url):
            raise ValueError("Unexpected warning destination")
        identifier = xml_text(node, "guid", required=False) or hashlib.sha256(url.encode()).hexdigest()
        if identifier in identifiers:
            continue
        identifiers.add(identifier)
        items.append({"id": identifier, "title": title, "description": description, "url": url})
    return {**SOURCE_DEFAULTS["warnings"], "source_updated_at": source_updated_at, "items": items}


def fetch_bytes(url: str) -> bytes:
    """Bound network wait, response size and retries; do not bypass denials."""
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/rss+xml, application/xml, text/xml"})
    for attempt in range(MAX_ATTEMPTS):
        try:
            with urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
                if response.status != 200:
                    raise ValueError("Unexpected HTTP status")
                size = response.headers.get("Content-Length")
                if size and int(size) > MAX_RESPONSE_BYTES:
                    raise ValueError("Response exceeds the accepted size")
                payload = response.read(MAX_RESPONSE_BYTES + 1)
                if len(payload) > MAX_RESPONSE_BYTES:
                    raise ValueError("Response exceeds the accepted size")
                return payload
        except HTTPError as exc:
            if exc.code not in {408, 429, 500, 502, 503, 504} or attempt + 1 == MAX_ATTEMPTS:
                raise
        except (URLError, TimeoutError, OSError):
            if attempt + 1 == MAX_ATTEMPTS:
                raise
    raise RuntimeError("Feed retrieval failed")


def fetch_warnings() -> dict:
    return parse_warnings(fetch_bytes(WARNINGS_FEED))


def fetch_rail_source() -> dict:
    # Deferred import keeps warning updates independent if the rail adapter fails.
    from fetch_rail import fetch_rail
    return fetch_rail()


def validate_provider_result(result: object) -> dict:
    if not isinstance(result, dict) or not isinstance(result.get("items"), list):
        raise ValueError("Invalid source result")
    for field in ("name", "url", "feed_url", "scope"):
        if not isinstance(result.get(field), str) or not result[field]:
            raise ValueError("Missing source metadata")
    if result.get("source_updated_at") is not None and not valid_timestamp(result["source_updated_at"]):
        raise ValueError("Invalid source update time")
    for item in result["items"]:
        if not isinstance(item, dict) or any(not isinstance(item.get(key), str) or not item[key] for key in ("id", "title", "url")):
            raise ValueError("Invalid source item")
        url = urlsplit(item["url"])
        if url.scheme != "https" or not url.hostname or url.username is not None or url.password is not None:
            raise ValueError("Invalid source link")
        if "description" in item and not isinstance(item["description"], str):
            raise ValueError("Invalid description")
        if item.get("published_at") is not None and not valid_timestamp(item["published_at"]):
            raise ValueError("Invalid item publication time")
    return result


def previous_source(previous: dict, key: str) -> dict:
    if not isinstance(previous, dict) or previous.get("schema_version") != 1:
        return {}
    sources = previous.get("sources", {})
    if not isinstance(sources, dict) or not isinstance(sources.get(key), dict):
        return {}
    candidate = sources[key]
    # Only retain a structurally sound last-good snapshot with a real timestamp.
    if not valid_timestamp(candidate.get("last_success_at")):
        return {}
    try:
        validate_provider_result(candidate)
    except (ValueError, TypeError):
        return {}
    return candidate


def build_snapshot(previous: dict | None = None, *, providers: dict[str, Callable[[], dict]] | None = None, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    timestamp = iso_utc(now)
    previous = previous or {}
    providers = providers or {"warnings": fetch_warnings, "rail": fetch_rail_source}
    source_results = {}
    with ThreadPoolExecutor(max_workers=len(providers)) as executor:
        jobs = {executor.submit(provider): key for key, provider in providers.items()}
        for job in as_completed(jobs):
            key = jobs[job]
            try:
                result = validate_provider_result(job.result())
                source_results[key] = {
                    **SOURCE_DEFAULTS.get(key, {}),
                    **result,
                    "status": "ok",
                    "last_attempt_at": timestamp,
                    "last_success_at": timestamp,
                    "source_updated_at": result.get("source_updated_at"),
                }
                source_results[key].pop("error", None)
            except Exception:
                retained = previous_source(previous, key)
                source_results[key] = {
                    **SOURCE_DEFAULTS.get(key, {}),
                    "status": "unavailable",
                    "last_attempt_at": timestamp,
                    "last_success_at": retained.get("last_success_at"),
                    "source_updated_at": retained.get("source_updated_at"),
                    "items": retained.get("items", []),
                    "error": ERROR_MESSAGE,
                }
    return {"schema_version": 1, "generated_at": timestamp, "sources": {key: source_results[key] for key in providers}}


def read_previous(path: Path) -> dict:
    try:
        if path.stat().st_size > 5 * MAX_RESPONSE_BYTES:
            return {}
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def write_snapshot(path: Path, snapshot: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, prefix=".services-", suffix=".json", delete=False) as temporary:
            temporary_path = Path(temporary.name)
            json.dump(snapshot, temporary, ensure_ascii=False, indent=2)
            temporary.write("\n")
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent.parent / "data" / "services.json")
    parser.add_argument("--strict", action="store_true", help="Exit unsuccessfully if any source failed, after writing its honest failure state.")
    args = parser.parse_args()
    snapshot = build_snapshot(read_previous(args.output))
    write_snapshot(args.output, snapshot)
    statuses = {key: {"status": source["status"], "items": len(source["items"]), "last_success_at": source["last_success_at"]} for key, source in snapshot["sources"].items()}
    print(json.dumps({"output": str(args.output), "sources": statuses}, ensure_ascii=False))
    return int(args.strict and any(source["status"] != "ok" for source in snapshot["sources"].values()))


if __name__ == "__main__":
    raise SystemExit(main())
