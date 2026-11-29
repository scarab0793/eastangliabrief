#!/usr/bin/env python3
"""Focused regression checks for feed trust, outages and snapshot freshness."""

from datetime import datetime, timezone
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch
from urllib.error import URLError

from fetch_rail import parse_rail


HERE = Path(__file__).resolve().parent
SPEC = spec_from_file_location("update_services", HERE / "update-services.py")
services = module_from_spec(SPEC)
SPEC.loader.exec_module(services)

NOW = datetime(2026, 11, 29, 21, 0, tzinfo=timezone.utc)
OLD_TIME = "2026-11-29T19:00:00Z"


def warnings_xml(items="", region="East of England"):
    return f'''<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0"><channel>
      <title>Met Office warnings for {region}</title>
      <link>https://www.metoffice.gov.uk/weather/warnings-and-advice/uk-warnings</link>
      <description>Weather warnings of severe and extreme weather from the Met Office</description>
      <pubDate>Sun, 29 Nov 2026 10:41:59 GMT</pubDate>
      {items}
    </channel></rss>'''.encode()


WARNING_ITEM = '''<item>
  <title>Yellow warning of wind affecting East of England</title>
  <description>Yellow warning of wind affecting East of England: Norfolk &amp; Suffolk valid from 1200 Mon 30 Nov to 0900 Tue 01 Dec</description>
  <link>https://www.metoffice.gov.uk/weather/warnings-and-advice/uk-warnings#?date=2026-11-30&amp;id=test&amp;referrer=rss</link>
  <guid isPermaLink="false">warning-test</guid>
</item>'''


def rail_xml(items=""):
    return f'''<?xml version="1.0" encoding="ISO-8859-1"?>
    <rss version="2.0"><channel>
      <title>Greater Anglia - All</title>
      <link>https://www.journeycheck.com/greateranglia/</link>
      <pubDate>Sun, 29 Nov 2026 20:00:00 GMT</pubDate>
      {items}
    </channel></rss>'''.encode("iso-8859-1")


def unavailable():
    raise TimeoutError("A provider-specific error should not leak into the public JSON")


def previous_snapshot():
    source = services.parse_warnings(warnings_xml(WARNING_ITEM))
    source.update(status="ok", last_success_at=OLD_TIME, last_attempt_at=OLD_TIME)
    return {"schema_version": 1, "generated_at": OLD_TIME, "sources": {"warnings": source}}


class WarningFeedTests(unittest.TestCase):
    def test_successful_empty_regional_feed_is_distinct_from_an_outage(self):
        result = services.parse_warnings(warnings_xml())
        self.assertEqual(result["items"], [])
        self.assertEqual(result["scope"], "East of England")
        self.assertEqual(result["source_updated_at"], "2026-11-29T10:41:59Z")

    def test_preserves_official_warning_wording_and_direct_link(self):
        result = services.parse_warnings(warnings_xml(WARNING_ITEM))["items"][0]
        self.assertIn("Norfolk & Suffolk valid from 1200 Mon 30 Nov", result["description"])
        self.assertEqual(result["title"], "Yellow warning of wind affecting East of England")
        self.assertEqual(result["url"], "https://www.metoffice.gov.uk/weather/warnings-and-advice/uk-warnings#?date=2026-11-30&id=test&referrer=rss")
        self.assertEqual(result["id"], "warning-test")

    def test_error_pages_wrong_regions_and_malformed_xml_never_become_clear(self):
        for payload in (b"<html><body>Service unavailable</body></html>", b"<rss", warnings_xml(region="UK"), b"<rss version='2.0'><channel/></rss>"):
            with self.subTest(payload=payload[:80]):
                with self.assertRaises(ValueError):
                    services.parse_warnings(payload)

    def test_invalid_warning_is_not_silently_discarded(self):
        for changed in (
            WARNING_ITEM.replace("<title>", "<missing>").replace("</title>", "</missing>"),
            WARNING_ITEM.replace("https://www.metoffice.gov.uk/weather/warnings-and-advice/uk-warnings#?", "https://example.org/?"),
        ):
            with self.subTest(changed=changed):
                with self.assertRaises(ValueError):
                    services.parse_warnings(warnings_xml(changed))

    def test_entity_declarations_and_oversized_documents_are_rejected(self):
        with self.assertRaises(ValueError):
            services.parse_warnings(b'<!DOCTYPE rss [<!ENTITY x "expanded">]>' + warnings_xml())
        with self.assertRaises(ValueError):
            services.parse_warnings(b" " * (services.MAX_RESPONSE_BYTES + 1))


class SnapshotTests(unittest.TestCase):
    def test_outage_preserves_last_good_items_and_last_good_time(self):
        previous = previous_snapshot()
        result = services.build_snapshot(previous, providers={"warnings": unavailable}, now=NOW)
        source = result["sources"]["warnings"]
        self.assertEqual(source["status"], "unavailable")
        self.assertEqual(source["last_success_at"], OLD_TIME)
        self.assertEqual(source["last_attempt_at"], "2026-11-29T21:00:00Z")
        self.assertEqual(source["items"], previous["sources"]["warnings"]["items"])
        self.assertEqual(source["source_updated_at"], "2026-11-29T10:41:59Z")
        self.assertNotIn("provider-specific", source["error"])

    def test_failed_first_run_has_no_fake_success_timestamp(self):
        source = services.build_snapshot(providers={"warnings": unavailable}, now=NOW)["sources"]["warnings"]
        self.assertEqual(source["status"], "unavailable")
        self.assertIsNone(source["last_success_at"])
        self.assertEqual(source["items"], [])

    def test_successful_empty_feed_removes_cancelled_warnings(self):
        result = services.build_snapshot(previous_snapshot(), providers={"warnings": lambda: services.parse_warnings(warnings_xml())}, now=NOW)
        source = result["sources"]["warnings"]
        self.assertEqual(source["status"], "ok")
        self.assertEqual(source["items"], [])
        self.assertEqual(source["last_success_at"], "2026-11-29T21:00:00Z")
        self.assertEqual(source["source_updated_at"], "2026-11-29T10:41:59Z")

    def test_one_provider_failure_does_not_block_the_other(self):
        result = services.build_snapshot(providers={"warnings": unavailable, "rail": lambda: parse_rail(rail_xml())}, now=NOW)
        self.assertEqual(result["sources"]["warnings"]["status"], "unavailable")
        self.assertEqual(result["sources"]["rail"]["status"], "ok")

    def test_invalid_provider_result_or_corrupt_previous_is_never_fresh(self):
        previous = previous_snapshot()
        previous["sources"]["warnings"]["last_success_at"] = "yesterday"
        source = services.build_snapshot(previous, providers={"warnings": lambda: {"items": "none"}}, now=NOW)["sources"]["warnings"]
        self.assertEqual(source["status"], "unavailable")
        self.assertIsNone(source["last_success_at"])

    def test_successful_recovery_drops_previous_error(self):
        previous = previous_snapshot()
        previous["sources"]["warnings"].update(status="unavailable", error="old failure")
        source = services.build_snapshot(previous, providers={"warnings": lambda: services.parse_warnings(warnings_xml())}, now=NOW)["sources"]["warnings"]
        self.assertEqual(source["status"], "ok")
        self.assertNotIn("error", source)

    def test_atomic_write_round_trips_and_leaves_no_partial_files(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "data" / "services.json"
            snapshot = services.build_snapshot(providers={"warnings": lambda: services.parse_warnings(warnings_xml(WARNING_ITEM))}, now=NOW)
            services.write_snapshot(path, snapshot)
            self.assertEqual(services.read_previous(path), snapshot)
            self.assertEqual(list(path.parent.iterdir()), [path])
            self.assertEqual(json.loads(path.read_text())["schema_version"], 1)


class RetrievalTests(unittest.TestCase):
    def test_transient_network_failure_retries_once_with_bounded_timeout(self):
        response = MagicMock()
        response.status = 200
        response.headers = {}
        response.read.return_value = warnings_xml()
        response.__enter__.return_value = response
        with patch.object(services, "urlopen", side_effect=[URLError("temporary"), response]) as open_mock:
            self.assertEqual(services.fetch_bytes(services.WARNINGS_FEED), warnings_xml())
            self.assertEqual(open_mock.call_count, 2)
            self.assertTrue(all(call.kwargs["timeout"] == 15 for call in open_mock.call_args_list))
            response.read.assert_called_once_with(services.MAX_RESPONSE_BYTES + 1)

    def test_persistent_network_failure_has_two_attempts_maximum(self):
        with patch.object(services, "urlopen", side_effect=URLError("offline")) as open_mock:
            with self.assertRaises(URLError):
                services.fetch_bytes(services.WARNINGS_FEED)
            self.assertEqual(open_mock.call_count, 2)


class RailFeedTests(unittest.TestCase):
    def test_nonstandard_time_and_iso_8859_1_feed_without_category(self):
        payload = rail_xml('''<item>
          <title>21:20 Ipswich to Norwich - café service unavailable</title>
          <link>http://www.journeycheck.com/greateranglia/route?id=123&amp;type=delay</link>
          <pubDate>20:35:00 29/11/2026</pubDate>
          <description>Do not republish this description.</description>
        </item>''')
        source = parse_rail(payload)
        item = source["items"][0]
        self.assertIn("café", item["title"])
        self.assertEqual(item["published_at"], "2026-11-29T20:35:00Z")
        self.assertTrue(item["url"].startswith("https://www.journeycheck.com/greateranglia/"))
        self.assertNotIn("description", item)
        self.assertEqual(source["source_updated_at"], "2026-11-29T20:00:00Z")

    def test_bst_item_time_is_converted_to_utc(self):
        payload = rail_xml('''<item><title>Train delayed</title>
          <link>https://www.journeycheck.com/greateranglia/route?id=321</link>
          <pubDate>13:35:00 01/07/2026</pubDate></item>''')
        self.assertEqual(parse_rail(payload)["items"][0]["published_at"], "2026-07-01T12:35:00Z")

    def test_rail_empty_verified_feed_is_valid_but_bad_links_are_not(self):
        self.assertEqual(parse_rail(rail_xml())["items"], [])
        for payload in (b"<html>Down</html>", rail_xml().replace(b"Greater Anglia", b"Another operator"), rail_xml('<item><title>Alert</title><link>https://example.com/</link></item>')):
            with self.subTest(payload=payload[:80]):
                with self.assertRaises(ValueError):
                    parse_rail(payload)


if __name__ == "__main__":
    unittest.main(verbosity=2)
