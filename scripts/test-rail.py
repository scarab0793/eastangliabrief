"""Focused regression tests for provider encoding, status and source trust."""

import unittest
from xml.sax.saxutils import escape

from fetch_rail import parse_rail


def feed(description="", title="21:35 Lowestoft to Norwich", item_date="21:35:41 29/11/2026", link=None):
    link = link or "http://www.journeycheck.com/greateranglia/route?id=train-1"
    xml = (
        '<?xml version="1.0" encoding="ISO-8859-1"?><rss version="2.0"><channel>'
        '<title>Greater Anglia JourneyCheck Feeds</title>'
        '<pubDate>Sun, 29 Nov 2026 21:38:32 +0000</pubDate><ttl>10</ttl>'
        '<item><title>' + escape(title) + '</title><description>' + escape(description)
        + '</description><link>' + escape(link) + '</link><pubDate>' + escape(item_date)
        + '</pubDate><category/></item></channel></rss>'
    )
    return xml.encode("iso-8859-1")


class RailFeedTests(unittest.TestCase):
    def test_source_encoding_timestamps_and_minimal_content(self):
        result = parse_rail(feed("Private full source body", title="Café service update"))
        self.assertEqual(result["source_updated_at"], "2026-11-29T21:38:32Z")
        item = result["items"][0]
        self.assertEqual(item["title"], "Café service update")
        self.assertEqual(item["published_at"], "2026-11-29T21:35:41Z")
        self.assertTrue(item["url"].startswith("https://www.journeycheck.com/"))
        self.assertNotIn("description", item)
        summer = parse_rail(feed(item_date="21:35:41 29/07/2026"))["items"][0]
        self.assertEqual(summer["published_at"], "2026-07-29T20:35:41Z")

    def test_no_disruption_is_not_inferred_from_a_valid_empty_feed(self):
        result = parse_rail(b'<rss><channel><title>Greater Anglia JourneyCheck Feeds</title></channel></rss>')
        self.assertEqual(result["items"], [])
        self.assertIsNone(result["source_updated_at"])

    def test_invalid_responses_and_links_fail_closed(self):
        for payload in (b'', b'<html>Service blocked</html>', b'<rss/>',
                        b'<rss><channel><title>Other operator</title></channel></rss>',
                        b'<!DOCTYPE rss [<!ENTITY x "boom">]><rss/>',
                        feed(link="javascript:alert(1)"),
                        feed(link="https://www.journeycheck.com.evil.example/greateranglia/route"),
                        feed(link="https://www.journeycheck.com/otheroperator/route")):
            with self.subTest(payload=payload[:60]), self.assertRaises(ValueError):
                parse_rail(payload)

    def test_current_service_categories(self):
        descriptions = {
            "The 21:35 service has been cancelled.": "cancelled",
            "The 21:35 service is being delayed at Norwich.": "delayed",
            "Rail replacement buses are in operation.": "replacement-transport",
            "Buses will replace trains between Norwich and Lowestoft.": "replacement-transport",
            "Facilities on the 21:35 service.": "facilities",
            "Please check the latest operator advice.": "service-update",
        }
        for description, expected in descriptions.items():
            with self.subTest(description=description):
                self.assertEqual(parse_rail(feed(description))["items"][0]["status"], expected)

    def test_negated_or_resolved_updates_are_generic(self):
        for description in (
            "The service is not cancelled.",
            "The service is no longer delayed.",
            "The service has been cancelled but is now reinstated.",
            "CLEARED: The service is delayed.",
            "No rail replacement buses are operating.",
        ):
            with self.subTest(description=description):
                self.assertEqual(parse_rail(feed(description))["items"][0]["status"], "service-update")

    def test_only_exact_unambiguous_delay_minutes(self):
        exact = parse_rail(feed("The service is delayed and will be 15 minutes late."))["items"][0]
        self.assertEqual(exact["delay_minutes"], 15)
        for description in (
            "The service is delayed and will be up to 15 minutes late.",
            "The service is delayed and will be approximately 15 minutes late.",
            "The service is delayed and is 15 minutes late; a second train is 20 minutes late.",
            "Earlier the service was delayed and will be 15 minutes late.",
        ):
            with self.subTest(description=description):
                self.assertNotIn("delay_minutes", parse_rail(feed(description))["items"][0])


if __name__ == "__main__":
    unittest.main()
