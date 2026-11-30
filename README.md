# East Anglia Brief

A regional news roundup for Norfolk and Suffolk, with 28 town routes (14 in each county). Editorial coverage is being expanded; a town route does not guarantee daily local stories.

Each story is a short summary in our own words with a link to the original
source (local papers via NewsNow, and official council releases).

## How it works

- `index.html`, `assets/site.css` and `assets/site.js` form a static site with no build step.
- Stories live in `data/news.json`. Update `updated`, `note`, and each town's
  `items` without replacing the presentation code. Preserve every existing
  article `id`; permanent article URLs are `#article/{town}/{id}`.
- Tabs use the URL hash: `#all`, `#norwich`, `#great-yarmouth`, `#kings-lynn`,
  `#lowestoft`, `#ipswich`, `#bury`.

## Weather and travel

- `#weather`: current conditions, 48 hourly forecast periods for supported
  towns, five-day outlooks and official Met Office warnings for East of England.
- `#travel`: the supported Waze live traffic map, Greater Anglia JourneyCheck
  notices, six official station departure links, other rail operators and a
  town-filterable bus information directory.
- `assets/services.js` and `assets/travel.js` render the services. The public
  snapshot `data/services.json` is separate from news and presentation code.
- `.github/workflows/service-refresh.yml` checks the official warning and rail
  feeds every 15 minutes, saves their genuine success/failure state, and requests
  a GitHub Pages build. GitHub schedules can be delayed. The UI hides any
  unverified or more-than-45-minute-old feed behind an explicit status and an
  official-source link.
- Forecasts use Open-Meteo directly, with a 10-minute browser cache and bounded
  requests. Waze refreshes its own map. These services use no AI calls or secret
  API keys.

Provider permissions, coverage, maintenance and test commands are documented in
[docs/SERVICES.md](docs/SERVICES.md).

## Hosting

Works on any static host. For GitHub Pages: Settings → Pages → deploy from the
`main` branch, root folder.

The existing custom domain is **https://eastangliabrief.co.uk/**. Keep `CNAME`
and the current GitHub Pages configuration when publishing.

## Notes

Summaries are paraphrased; read the full story at the publisher. Links to local
papers open via the NewsNow aggregator, and some articles are behind the
publisher's paywall.

## Regional source registry (Phase 04)

- [`data/sources.json`](data/sources.json): canonical machine-readable source register, including coverage, categories, paywall indicators, data endpoints, permission and identity evidence.
- [`data/source-checks.json`](data/source-checks.json): independent technical availability evidence with timestamps. A successful HTTP response is not editorial verification or reuse permission.
- [`docs/SOURCES.md`](docs/SOURCES.md): registry contract and safe Phase 05 integration.
- `#sources` provides filters and source details. Held or invalid destinations are not linked.
- `python scripts/test-source-registry.py` validates registry invariants; `python scripts/audit-sources.py` runs a bounded metadata-only audit. Weekly audit on main, no AI calls.

## Autonomous news collector (Phase 05)

See [docs/COLLECTOR.md](docs/COLLECTOR.md). Scheduled every 30 minutes (UTC minutes 13 and 43; GitHub delays are possible). Only individually authorised official endpoints may be enabled. The collector verifies first-publication dates and original source links, extracts narrowly scoped facts and preserves all existing stories. Uncertain material is not published. No AI API or paid service is required. Failure reports are in GitHub Actions artifacts and run summaries.

## Geography (Phase 07)

28 active towns (14 per county); county indexes at `#norfolk` and `#suffolk`, town routes and local forecast links at `#weather/<town-id>`. Existing article IDs and stories remain unchanged. New town pages show an explicit empty state until an approved local story is available. Source links are selected from the regional registry; automated news collection remains restricted to approved providers and editorial policy. Weather uses approximate town-centre coordinates. Traffic and operator-specific transport information retain Phase 03 coverage; regional transport links are not town-specific live feeds.

## Editorial coverage gap

The source directory is not an automatic publishing allowlist. The OGL publication pipeline uses GOV.UK. A separate regional coverage pipeline monitors BBC Norfolk, BBC Suffolk, Ipswich Borough Council, West Norfolk Council and Norwich City Council. See [docs/REGIONAL_NEWS.md](docs/REGIONAL_NEWS.md). Other local council and publisher articles may be reviewed manually and summarized as independently written facts with original links; automated extraction remains disabled until provider-specific permission and endpoint checks are documented. Empty town pages must not be populated with invented stories or generic county-wide announcements presented as town-specific news.

## SEO and Google integration (Phase 10)

Permanent articles include individual metadata, NewsArticle JSON-LD, visible publisher bylines, canonical URLs and Open Graph/Twitter cards. Every article is linked through the static archive and the regular sitemap. `/news-sitemap.xml` contains only known local publication dates in the last 48 hours and refreshes hourly. Public information is at `/about/`, `/editorial-policy/` and `/contact/`. See [docs/SEO.md](docs/SEO.md) for checks, date provenance and the account-side Search Console verification/submission steps. Search Console verification and Google News inclusion must not be inferred from successful builds.
