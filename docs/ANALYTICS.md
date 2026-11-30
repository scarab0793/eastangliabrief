# Readership measurement (phase 11)

Status: implemented; backend deployed owner-private for review. Public ingestion is not yet activated. `assets/analytics-config.js` remains disabled until the owner authorizes the collection service to accept anonymous visitors. No data has been backfilled or invented.

Service: https://east-anglia-brief-analytics.mr-mrs-digit-1751.chatgpt.site/ — dashboard requires owner ChatGPT sign-in even after collection access is public. Source is retained in the service’s managed Git repository. D1 stores the aggregate data; the public news publication remains on GitHub Pages.

Metrics: daily measured browsers, page views, returning browsers (seen on an earlier day within the retention window), town/county and category views, grouped traffic sources, device type, and most opened articles. 7/30/90-day report selector. Daily browser totals summed across a period are not whole-period unique people. Multi-category articles contribute to each applicable category, so category totals may exceed page views. Town counters include both town-list visits and article views; county-wide articles do not inflate the Norwich town figure.

Collection requires affirmative reader consent, uses a random local-storage ID with fixed 90-day expiry, and respects DNT/GPC. No tracking cookies, IP-derived IDs, raw UA storage or search queries. Preference remains90 days, withdrawal deletes the local ID. Local settings are distinct from third-party hosting logs. The public notice is `/privacy/`, included in all page templates. Consent-dependent sample limitations are explicit. The implementation chooses opt-in rather than claiming an automatic statistical-consent exemption; reference: https://ico.org.uk/for-organisations/direct-marketing-and-privacy-and-electronic-communications/guidance-on-the-use-of-storage-and-access-technologies/what-are-the-exceptions/ .

Public Most Read: actual measured article loads, last seven London dates, at least three distinct consenting browsers per article. No local-device fallbacks, random rankings or seeded traffic. Empty, disabled and unavailable states are separate.

Service checks: strict allowlisted origin and routes, server-verified immutable article metadata, owner-only reports, transactionally deduplicated event UUIDs, 500 views/browser/day cap, coarse dimensions only, daily retention cleanup, server-side HMAC secret. CORS reduces browser misuse but cannot authenticate an anonymous event or prevent forged visitor IDs; do not use these figures for billing.

Retention: receipts2 days; daily browser/article pseudonyms31 days; first/last browser dates90 inactive days; aggregate daily/dimension totals400 days. Cleanup runs when traffic resumes. No individual event log is stored. Most opened article reports beyond31 days use retained aggregate counts.

Activation: confirm service API access public; keep dashboard authorization; enable config; test opt-in and refusal on live origin without counting QA as genuine readership. Synthetic tests use in-memory SQLite only and are never seeded into production.
