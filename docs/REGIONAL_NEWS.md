# Regional coverage and editorial follow-up

The regional workflow is independent of the existing GOV.UK collector. It runs
every 30 minutes at UTC minutes 21 and 51, on relevant source changes and by manual
dispatch. GitHub may delay scheduled executions. No AI API, paid service or new
secret is used.

## Current source modes

| Source | Endpoint | Behaviour |
| --- | --- | --- |
| BBC News — Norfolk | BBC regional RSS | Discovery and review queue; no original article extraction or text republication |
| BBC News — Suffolk | BBC regional RSS | Discovery and review queue; no original article extraction or text republication |
| Ipswich Borough Council | Official newsroom RSS | Discovery and review queue; source restrictions retained |
| King's Lynn & West Norfolk | Official news RSS | Discovery and review queue; source restrictions retained |
| Norwich City Council | Public newsroom and original notices | Independent factual templates, with all unmatched items held for review |

EDP/Newsquest is **not** automatically scraped. Norfolk County Council currently
denies automated access from the execution environment; no bypass is attempted.
Police news is not enabled for automatic publication: prohibited topics and
complex criminal reporting need source-specific review. These coverage limits
must not be described as full regional automation.

RSS text is inspected in memory. Neither headlines, descriptions, full articles
nor photographs are copied into the public dataset or queue. A feed date can be
an update date: discovery records call it `feed_timestamp`, not first publication.

Norwich factual processing is not asserted to use an open-content licence. It
produces short independently written reports of narrowly evidenced current
events. The reviewed disclaimer, public newsroom, robots policy and bounded
original requests are documented in `data/regional-config.json`. The original
headline and early paragraphs must corroborate the same event and location.
The project grammar supports opening, commencement, completion, consultation and
delivery of explicitly named infrastructure subjects. Woodland proposals have a
separate narrow grammar that preserves their proposed status. Claims about
benefits, money, wrongdoing and completed works are not inferred. Original
identity, structured headline and first publication date must agree. A date-only
source remains date-only; `published_at` is our own briefing's publication time.

## Publication, reviews and failures

- `data/news-health.json`: provider status, discovered and recent candidate counts,
  approved additions, reviews, exclusions and the last check time. HTTP success
  alone is not publication success or proof of complete coverage.
- `data/editorial-queue.json`: persistent bounded queue of source URLs, source IDs,
  scope hints, timestamps and reason codes; no copied source text. Leadership and
  resignation coverage receives a high-priority flag. Reviewed stories disappear
  when their URLs are present as published stories or supporting sources.
- GitHub Actions emits warnings for high-priority pending items and runs with no
  new publications; its summary links to the queue. Reports remain in artifacts
  for 14 days. The queue and health snapshot persist in the repository.
- A failed provider does not suppress independent successful providers. Its
  failure is recorded as partial coverage. Failure of all providers fails the
  workflow and preserves committed data. Concurrent changes to news, source rules
  or archive cause publication to stop rather than overwrite newer work.
- Discovery-only items require editorial work. A queue is not an automatic
  summariser. Reporting must be completed and added through manual source review;
  it must not remain unnoticed behind a green workflow indicator.

`python scripts/regional_news.py` stages output. `--publish` saves locally;
`node scripts/archive-news.cjs` creates permanent pages, archive indexes and RSS.
The workflow saves only validated staging output and then runs archive consistency
checks. Use `python scripts/test-regional.py` for source identity, date, exclusion,
failure isolation, deduplication, geography and proposal-status tests.

## County coverage and story continuity

County stories carry `coverage.scope: county` and `coverage.counties`. They are
shown under “Across Norfolk” / “Across the counties”, not as city-specific news.
For compatibility with the existing snapshot contract their records are stored
in an existing town bucket, but labels, town listings, town filters, article
navigation and archive entries use the explicit scope. Related briefings share
`story_group` and link through `related_articles`; updates are not merged by a
similar headline alone.

On 30 November 2026, the leadership report and separate appointment background
were manually checked against the original BBC and Broadland Radio articles.
The linked EDP reaction report was included as an additional reading link, not
claimed to have been read. The copy distinguishes Reform group leadership from
council leadership and suspension from a finding of wrongdoing.

## Existing archive repair

At commit `614fc0580a7dc9f4aec30ce5da343a1ab080b99a`, the published snapshot
claimed 72 articles while the archive catalog held 62. Ten existing stories had
no permanent pages. They were imported unchanged using the exact committed
snapshot, without inventing retrospective editorial approval. Their records
retain `legacy_import` provenance. The explicit recovery command is
`node scripts/archive-news.cjs --import-existing-snapshot=<full-existing-commit-SHA>`;
new or altered unapproved stories do not match this historical snapshot. Normal
scheduled publication never passes this migration option.
