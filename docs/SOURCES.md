# Regional source registry — Phase 04

## Files and scope
`data/sources.json` is the canonical register: 142 records, 28 prospective towns, 12 source groups and 14 thematic categories. Six existing news routes stay unchanged. `data/source-checks.json` is the separate timestamped technical audit. No news article is copied into either file.

### Contract
Each source has a stable ID, publisher/organisation name, source type, homepage, news URL, county and town IDs, categories, access/paywall status, terms URL/status/notes/review date, endpoints with permissions, collection mode and review evidence. Coverage is an editorial routing hint, not proof of relevance. Use the provider's original page to establish relevance, date and facts.

Review states:
- page_reviewed: editorial review of a provider page (which may be cached).
- identity_confirmed: evidence of identity; not necessarily the exact destination or current activity.
- needs_review: not verified. Keep on hold.

The technical report separately records HTTP status, destination, page title, discovered feed and terms links, and time of the attempt. Successful HTTP is not permission, freshness or proof of editorial trust. Robots restrictions are respected. Missing/unavailable metadata remains unknown. A newly discovered feed is not authorised by discovery. Do not use a mismatched or superseded audit.

### Phase 05 integration gate
Phase 05 may enable individually reviewed endpoints. See docs/COLLECTOR.md for the authoritative allowlist and publication gates. No news source may be enabled until its specific licence/terms, robots rules, access model, actual feed contents, date and local relevance are verified. Manual review, discovery-only, service-only and hold are not automatic article collection authorisations. Do not bypass a paywall, copy publisher articles/photos, use an unverified domain, or publish prohibited topics. The existing weather/travel services are separate. No AI API is used by this audit.

Examples of conditions:
- Newsquest group terms restrict copying, storage and reuse; title-specific permission must be established (https://www.newsquest.co.uk/legal/terms-conditions/).
- Eligible GOV.UK content is covered by OGL subject to exceptions (https://www.gov.uk/help/terms-conditions).
- Environment Agency flood API uses OGL with attribution, distinct from news collection (https://environment.data.gov.uk/flood-monitoring/doc/reference).
- Met Office RSS must retain supplied content, links and attribution (https://www.metoffice.gov.uk/policies/tandc).
- Open-Meteo free endpoint is non-commercial only and requires attribution (https://open-meteo.com/).

### Maintenance
Run `python scripts/test-source-registry.py` for offline tests, or `python scripts/audit-sources.py` for network metadata checks. Weekly checks on main (Monday 04:23 UTC, GitHub scheduling may be delayed). Check errors and changed titles manually; keep suspect or held destinations out of public links. Do not treat a technical audit as legal advice or comprehensive publisher permission. Unknown terms and paywalls remain explicit, not inferred. The register is a regional baseline, not an exhaustive inventory of every parish, organisation or event in both counties.
