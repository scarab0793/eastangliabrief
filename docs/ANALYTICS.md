# Readership measurement (phase 11)

Status: activated on 30 November 2026 after explicit owner approval of anonymous ingestion. The public collection and thresholded Most Read endpoints are enabled; the dashboard and report API still authorize only the owner. No historical traffic has been backfilled or invented.

Service: https://east-anglia-brief-analytics.mr-mrs-digit-1751.chatgpt.site/ — dashboard requires owner ChatGPT sign-in even after collection access is public. Source is retained in the service’s managed Git repository. D1 stores the aggregate data; the public news publication remains on GitHub Pages.

Metrics: daily measured browsers, page views, returning browsers (seen on an earlier day within the retention window), town/county and category views, grouped traffic sources, device type, and most opened articles. 7/30/90-day report selector. Daily browser totals summed across a period are not whole-period unique people. Multi-category articles contribute to each applicable category, so category totals may exceed page views. Town counters include both town-list visits and article views; county-wide articles do not inflate the Norwich town figure.

Collection requires affirmative reader consent, uses a random local-storage ID with fixed 90-day expiry, and respects DNT/GPC. No tracking cookies, IP-derived IDs, raw UA storage or search queries. Preference remains 90 days, withdrawal deletes the local ID. Local settings are distinct from third-party hosting logs. The public notice is `/privacy/`, included in all page templates. Consent-dependent sample limitations are explicit. The implementation chooses opt-in rather than claiming an automatic statistical-consent exemption; reference: https://ico.org.uk/for-organisations/direct-marketing-and-privacy-and-electronic-communications/guidance-on-the-use-of-storage-and-access-technologies/what-are-the-exceptions/ .

Public Most Read: actual measured article loads, last seven London dates, at least three distinct consenting browsers per article. No local-device fallbacks, random rankings or seeded traffic. Empty, disabled and unavailable states are separate.

Service checks: strict allowlisted origin and routes, server-verified immutable article metadata, owner-only reports, transactionally deduplicated event UUIDs, 500 views/browser/day cap, coarse dimensions only, daily retention cleanup, server-side HMAC secret. CORS reduces browser misuse but cannot authenticate an anonymous event or prevent forged visitor IDs; do not use these figures for billing.

Retention: receipts 2 days; daily browser/article pseudonyms 31 days; first/last browser dates 90 inactive days; aggregate daily/dimension totals 400 days. Cleanup runs when traffic resumes. No individual event log is stored. Most opened article reports beyond 31 days use retained aggregate counts.

Verification: 8 backend SQLite tests and 6 frontend consent tests pass, alongside 14 archive/SEO tests. Live API checks confirm public Most Read, allowed-origin preflight, rejected malformed/off-origin ingestion, and denied unauthenticated summary access. Browser QA covers opt-in, withdrawal and public page controls. Synthetic tests use in-memory SQLite only and are never seeded into production.

Live acceptance, 30 November 2026: the public site successfully fetched the anonymous Most Read API and displayed the below-threshold empty state. An actual maintainer browser visit, recorded after affirmative consent, produced `views=1`, `visitors=1`, `returning=0` in D1 for the London date. Consent was then withdrawn in that browser. This first row is verification browsing and must not be described as organic audience growth. No synthetic article popularity or returning readership was seeded.
