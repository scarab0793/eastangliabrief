# Phase 03 — weather and travel services

Implemented 29 November 2026. Public routes: `#weather` and `#travel`.
The website remains a buildless GitHub Pages site, with its existing domain and
article routes. News remains in `data/news.json` and is not edited by service
refreshes.

## What readers get

| Service | Source and coverage | Refresh behaviour |
| --- | --- | --- |
| Weather | Open-Meteo, six town coordinates; current conditions, 48 hourly forecast periods from the current forecast hour and five daily forecasts | Browser request; ten-minute session cache; manual refresh; retry while the section is visible |
| Official warnings | Met Office East of England RSS; a wider region than Norfolk and Suffolk | Server-side snapshot scheduled every 15 minutes; actual successful check time displayed |
| Road traffic | Waze's officially supported live-map iframe; region overview and six town centres | Waze controls the live map; no invented refresh timestamp |
| Rail notices | Greater Anglia's published JourneyCheck RSS, across its network | Same 15-minute snapshot; cancellations/delays shown before facilities notices |
| Other rail information | Great Northern, East Midlands Railway, National Rail departure boards for six local stations | Direct official links |
| Bus information | Seven operators, filtered by the six towns, with timetables, service updates and operator live-tracking links where published | Maintained directory; no claim of embedded live bus arrivals |

Weather uses °C, mph and UK local time. Epoch timestamps are formatted with
`Europe/London`, including distinct BST/GMT labels at the autumn repeated hour.
Daily dates are decoded using the provider's fixed `utc_offset_seconds` before
formatting, so a clock change cannot shift a daily label onto the previous day.
Missing measurements are displayed as an em dash, never as zero.

## Sources and permitted integration

### Open-Meteo

- [Forecast API documentation](https://open-meteo.com/en/docs)
- [Terms](https://open-meteo.com/en/terms)
- [Pricing and licence guidance](https://open-meteo.com/en/pricing)
- [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

The existing free endpoint supports browser CORS. The page attributes Open-Meteo,
links its data licence and states that values are rounded. The free API is for
noncommercial use. **Review the API plan before adding advertising or paid
subscriptions to this site.** No paid plan or account has been created.

One request covers Norwich (52.6309, 1.2974), Great Yarmouth (52.6083, 1.7305),
King's Lynn (52.7517, 0.3952), Lowestoft (52.4752, 1.7517), Ipswich (52.0567,
1.1482) and Bury St Edmunds (52.2463, 0.7111). The API URL is assembled in
`assets/services.js`. It requests `timeformat=unixtime`,
`timezone=Europe/London`, `forecast_hours=48`, `forecast_days=5` and
`wind_speed_unit=mph`.

### Met Office

- [Official RSS directory](https://weather.metoffice.gov.uk/guides/rss)
- [East of England RSS](https://www.metoffice.gov.uk/public/data/PWSCache/WarningsRSS/Region/ee)
- [Warnings](https://www.metoffice.gov.uk/weather/warnings-and-advice/uk-warnings)
- [RSS terms, under Weather gadgets and RSS feeds](https://www.metoffice.gov.uk/policies/tandc)

The Met Office permits RSS use for any purpose with attribution and direct links,
and requires its content and supplied links to remain unchanged. The parser
preserves each official title, description and link. The UI inserts text safely,
not source HTML. It does not guess county boundaries or validity times from prose.
An empty feed counts as empty only after the RSS channel and region are validated.
The channel publication time marks changes to the warning list, and is not used
as a substitute for the time of our successful check.

### Waze

- [Supported iframe documentation](https://developers.google.com/waze/iframe)
- The iframe uses `https://embed.waze.com/iframe` with documented `lat`, `lon`
  and `zoom` parameters, retaining Waze's native map and attribution.

This supplies actual provider-controlled traffic information without an API key.
It does not independently monitor every road. The site does not fetch undocumented
raw Waze endpoints, reproduce Waze data outside its map or claim complete incident
coverage. A direct map link remains available when third-party embedding is blocked.

The old one.network iframe and Traffic England link were removed. National
Highways officially says [Traffic England is closed](https://nationalhighways.co.uk/about-us/our-responsibilities/keeping-you-informed-about-your-journey/).
Current [incidents](https://nationalhighways.co.uk/roads-and-travel/live-travel-updates/current-incidents-disruptions-and-delays/)
and [planned closures](https://nationalhighways.co.uk/roads-and-travel/live-travel-updates/road-closure-report/)
are linked instead. Old National Highways RSS endpoints failed during the
implementation check; the responding travel-alert RSS contained a 2024 item,
so it was not used as current traffic data.

### Rail and buses

- [Greater Anglia JourneyCheck, including its published RSS link](https://www.journeycheck.com/greateranglia/help/home)
- [JourneyCheck RSS](https://rss.journeycheck.com/greateranglia/)
- [National Rail Knowledgebase API](https://www.nationalrail.co.uk/developers/knowledgebase-data-feeds/)

JourneyCheck publishes this public RSS for syndication; it is **not described as
an open-licence dataset**. The page shows factual train headings, a conservative
status category, publication time and an attributed direct operator link. It does
not copy the description or scrape/reproduce the main Greater Anglia website.
The feed's ten-minute TTL is respected by the 15-minute schedule. Ambiguous or
resolved text is categorised as a generic service update. The separate National
Rail API requires registration and is not used without credentials.

`data/transport-links.json` is the maintained transport directory. It includes
First Bus, Lynx, Central Connect, Sanders, Ipswich Buses, Borderbus and Stephensons.
Former Konectbus Norfolk services link to the current
[Central Connect routes](https://www.central-connect.co.uk/services), corroborated
by its [August 2026 changes](https://www.central-connect.co.uk/servicechanges-aug26).
Check operator destinations and coverage when updating the directory. Some
operator servers restrict automated link checkers; an HTTP denial is not treated
as verified arrival data or evidence that the operator's site is down.

## Data freshness and failures

The JSON schema is `schema_version: 1`, `generated_at` and `sources`. Each source
has `status`, `last_attempt_at`, `last_success_at`, `source_updated_at`, `items`
and source/coverage metadata. Only a successful, validated fetch advances
`last_success_at`. On failure, the last good data and its timestamp are retained
for diagnosis, but the UI does not present them as a current status.

The browser considers a source unavailable when its latest fetch failed, its
timestamp is invalid, or it is more than five minutes in the future. After
45 minutes without success it shows a delayed-update message. In either case
it suppresses the old notices and any no-warning/no-notice claim, while keeping
official links available. Warnings and rail fail independently.

Forecast requests time out after 15 seconds. Incomplete/malformed six-town data,
old/future provider times and incorrect hourly ranges are rejected. A failed
refresh may show an explicitly labelled saved forecast for at most two hours;
it never advances the retrieval time. Beyond that, only the unavailable state
and the Met Office fallback are shown. Providers and GitHub schedules can be
delayed; this site is an information aid, not an emergency alert delivery system.

## Automatic publishing

`.github/workflows/service-refresh.yml` runs at minutes 07, 22, 37 and 52 of each
hour (UTC), on relevant source changes, and manually via Actions. Quarter-hour
cadence is unchanged by UK daylight saving. It requires only repository contents
write and Pages write; no external secrets or AI calls are needed.

The workflow fetches the two feeds concurrently, writes JSON atomically, commits
only `data/services.json`, rebases on the current `main` branch, pushes and
explicitly requests a Pages build. This last step ensures a bot-authored snapshot
is published without relying on a push to trigger another workflow. The workflow
summary records each source's actual health. Scheduled Actions may be delayed or
disabled by GitHub after repository inactivity; the UI's freshness guard handles
missed runs visibly. Check the Actions page if updates become delayed.

For an explicit integration check:

```sh
python3 scripts/update-services.py --strict
```

Scheduled runs omit `--strict` so a truthful failure snapshot can still publish.
No news item or stable article ID is changed by either command.

## Verification

```sh
node --check assets/site.js
node --check assets/services.js
node --check assets/travel.js
node --test scripts/services-unit.cjs
python3 scripts/test-services.py
python3 scripts/test-rail.py
```

The `Services verification` workflow additionally runs
`scripts/services-browser.cjs` using Chromium at 390, 768 and 1440 pixels in both
themes. Deterministic network fixtures cover the hourly selector, six forecasts,
stale/failed/empty feeds, API errors, saved-forecast fallback, map town selection,
bus filtering, old article links and overflow/page errors. Fixtures exist only
inside tests. The live data file is populated from the real provider feeds.
Screenshots and the test report are uploaded as the `services-verification`
Actions artifact. Real Open-Meteo, Met Office, JourneyCheck and Waze access are
also checked separately during release, since fixtures cannot prove availability.

The general technical audit captures each frame's origin and error details.
Exceptions in the site or its own frames fail the check. Cross-origin provider
frame errors remain visible in `report.externalErrors` and the run summary;
they are not attributed to unrelated article routes or hidden by message filters.
External news-link HTTP results are recorded separately from application checks.

## Restore point

`backup/pre-services-2026-11-29` preserves commit
`24a3349475198d76046341106673b41cfbc61f9e`, before this phase. To undo the service
release, revert its feature commit rather than replacing newer news commits.
Disable `Refresh weather warnings and rail` if removing the service integration.
