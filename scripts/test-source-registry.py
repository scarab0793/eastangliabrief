import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch
spec=importlib.util.spec_from_file_location("audit",Path(__file__).with_name("audit-sources.py"))
a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)
class Tests(unittest.TestCase):
    def test_registry(self):
        result=a.validate(json.loads((a.ROOT/"data/sources.json").read_text()))
        self.assertGreaterEqual(result["sources"],100)
        self.assertEqual(result["towns"],28)
    def test_safe_urls(self):
        for bad in ("http://example.org","javascript:alert(1)","https://127.0.0.1","https://user:pass@example.com","https://example.local"):
            self.assertFalse(a.valid_url(bad))
    def test_robots_no_request(self):
        with patch.object(a,"robot_state",return_value="robots_disallowed"),patch.object(a,"request") as req:
            self.assertEqual(a.audit_url("https://example.org/")["status"],"robots_disallowed");req.assert_not_called()
    def test_metadata_no_content(self):
        html=b'<html><head><title>Example Council</title><link rel="alternate" type="application/rss+xml" href="/feed"/></head><body><a href="/terms">Terms</a>Copyrighted news story</body></html>'
        with patch.object(a,"robot_state",return_value="allowed"),patch.object(a,"request",return_value=(200,{"Content-Type":"text/html"},html,"")):
            r=a.audit_url("https://example.org/")
            self.assertEqual(r["status"],"reachable");self.assertEqual(r["title"],"Example Council")
            self.assertEqual(r["discovered_rss"],["https://example.org/feed"])
            self.assertNotIn("Copyrighted news story",json.dumps(r))
    def test_cross_domain_redirect_not_followed(self):
        with patch.object(a,"robot_state",return_value="allowed"),patch.object(a,"request",return_value=(302,{"Location":"https://other.org/"},b"","")) as req:
            self.assertEqual(a.audit_url("https://example.org/")["status"],"redirect_review");self.assertEqual(req.call_count,1)
    def test_access_denial_not_reachable(self):
        with patch.object(a,"robot_state",return_value="allowed"),patch.object(a,"request",return_value=(403,{},b"","http_error")):
            self.assertEqual(a.audit_url("https://example.org/")["status"],"restricted")
    def test_repurposed_domain_is_not_reachable(self):
        html=b'<html><title>Best Online Non GamStop Casinos UK</title></html>'
        with patch.object(a,"robot_state",return_value="allowed"),patch.object(a,"request",return_value=(200,{"Content-Type":"text/html"},html,"")):
            self.assertEqual(a.audit_url("https://example.org/")["status"],"restricted_or_error_page")
    def test_valid_rss(self):
        with patch.object(a,"robot_state",return_value="allowed"),patch.object(a,"request",return_value=(200,{},b"<rss version='2.0'><channel/></rss>","")):
            self.assertEqual(a.audit_url("https://example.org/feed","rss")["status"],"feed_valid")
    def test_invalid_feed(self):
        with patch.object(a,"robot_state",return_value="allowed"),patch.object(a,"request",return_value=(200,{},b"<html>login</html>","")):
            self.assertEqual(a.audit_url("https://example.org/feed","rss")["status"],"unexpected_feed_format")
if __name__=="__main__":unittest.main()
