# Phase 10 — SEO and Google integration

## Implemented site-side features

- Each permanent article has its own HTML page, unique title and description,
  self-referencing HTTPS canonical URL, crawlable content and a `NewsArticle`
  JSON-LD object. These fields are in the HTML response, not injected by the app.
- The visible organisational byline links to the publisher information page.
  The summary's publisher/author is East Anglia Brief; an original source's
  reporter is not falsely credited as the author of our summary.
- Open Graph and Twitter/X cards use each page's actual title, summary and URL.
  When no licensed article photograph exists, the preview uses the site's real
  1200×630 branded card. That logo/card is not described as an event photograph
  in `NewsArticle.image`. No source photos were copied or invented.
- The normal XML sitemap index covers all permanent articles, archive pages and
  the About, Editorial policy and Contact pages. All 75 existing article pages
  were checked for ordinary HTML-link discovery from the homepage and archive,
  without JavaScript, login or a hash route.
- `/feed.xml` remains the RSS feed. Every generated HTML page advertises it.
- `/news-sitemap.xml` lists only articles with a known publication time on this
  site in the previous 48 hours. Above 1,000 entries it becomes a sitemap index
  pointing to bounded files under `/news/`. Empty periods produce a valid empty
  sitemap. `robots.txt` advertises both sitemap entry points.
- `/about/`, `/editorial-policy/` and `/contact/` explain the publication,
  organisational authorship, source attribution, automation, exclusions and
  correction reporting. The initial public contact channel is the existing
  GitHub project issue form; no unconfirmed email address or journalist identity
  is invented. A public editorial email can be added when supplied by the owner.

## Dates and existing articles

Article records and original dates remain unchanged during the template upgrade.
Legacy labels marked unverified stay unverified. Unknown publication times are
not inferred from archive grouping, an importer run or a source's update time.
Those articles remain in normal sitemaps and have structured data without an
invented `datePublished`; they are omitted from the News sitemap.

New automatic official briefings now separately record `site_published_at` and
the original source timestamp. Existing manually verified and regional factual
briefings already record our own publication time in `published_at`. Source
subscription flags do not mark our freely accessible summary as paywalled.
`dateModified` is emitted only if an explicit valid local modification time is
recorded. Routine collection, SEO rebuilds and sitemap refreshes do not freshen
an article's publication timestamp.

At implementation there were 75 permanent pages and three records with a
reliable, recent local publication time. This is a point-in-time count, not an
ongoing fixed expectation.

## Generation and unattended maintenance

`node scripts/archive-news.cjs` generates the archive and then runs the SEO
builder. Its render-version migration refreshes all historical article HTML,
including records outside the bounded current snapshot, without editing their
stored article objects. Subsequent publication remains incremental.

Both news-publication workflows commit their matching News sitemap and SEO state
with the article changes. `.github/workflows/seo.yml` refreshes the time-limited
News sitemap hourly at minute 17 UTC even when no article is published. GitHub
schedules may be delayed. Its checks cover metadata, structured data, source
date uncertainty, hostile text escaping, complete HTML discovery, the normal
sitemap, the 48-hour window and the 1,000-entry split.

Commands:

```sh
node scripts/archive-news.cjs --check
node scripts/seo.cjs
node --test scripts/test-seo.cjs scripts/test-archive.cjs
```

The normal archive consistency check is time-independent. SEO state records the
generation clock for reproducible News sitemap validation. No AI, Google API
credential or paid dependency is needed to build or maintain these files.

## Confirmed Search Console setup — 30 November 2026

The owner signed in and explicitly approved verification for this website.
Google confirmed ownership of the URL-prefix property
`https://eastangliabrief.co.uk/` using the published HTML meta tag.
Both `/sitemap.xml` and `/news-sitemap.xml` were submitted in that property and
subsequently displayed **Success** in Google's sitemap report. The News sitemap
report identified three recent article URLs at the time of submission.
The permanent verification tag is stored in `data/search-console.json` and
rendered into the homepage by the SEO builder; retain it to preserve ownership.
Google's live URL inspection of the newly published council-leadership briefing
returned “URL is available to Google” and “Page can be indexed”. Its stored
Google Index record was not yet known at the time of setup; no indexing success
was claimed from the live test. Submission and successful parsing do not
establish that all articles are indexed or that Google News will display them.

## Search Console: account-side work

Generating a sitemap does not verify ownership or prove that Google indexed it.
Search Console access and any existing property must be checked in the owner's
Google account. No verification or sitemap submission is claimed from the
presence of public HTML alone.

Use the URL-prefix property `https://eastangliabrief.co.uk/` for HTML-tag/file
verification. A Domain property requires DNS verification. When Google provides
an HTML-tag token, store only its actual value in
`data/search-console.json: verification_token`, run the builder and publish.
Existing owners' verification tags and files are preserved. A null token emits
no placeholder verification tag. The account-side verification must actually
succeed before being recorded as complete.

Submit the two actual sitemap URLs in the verified property:

- `https://eastangliabrief.co.uk/sitemap.xml`
- `https://eastangliabrief.co.uk/news-sitemap.xml`

Then inspect a current article and an older archive article through URL
Inspection. Record Google's actual result; do not equate a local crawl test or
HTTP 200 response with Google indexing. Google's Rich Results Test may show
optional image/date recommendations on records lacking verified images/dates;
do not invent these fields to suppress a warning.

## Google News expectations

Google automatically considers eligible web content; creating a Publisher
Center publication is not a required manual application for inclusion. Technical
markup and sitemaps assist discovery but do not guarantee indexing, ranking,
News inclusion or full policy compliance. Clear ownership, contact details,
attribution, dates and useful original content remain editorial requirements.
The public policies provide transparency and a working correction channel;
they are not evidence of approval by Google.

## Primary references

- [Article structured data](https://developers.google.com/search/docs/appearance/structured-data/article)
- [News sitemaps and publication dates](https://developers.google.com/search/docs/crawling-indexing/sitemaps/news-sitemap)
- [Search Console ownership verification](https://support.google.com/webmasters/answer/9008080?hl=en)
- [Google News policies and transparency](https://support.google.com/news/publisher-center/answer/6204050)
- [Automatic discovery of web-crawled news](https://support.google.com/news/publisher-center/answer/9606634?hl=en)
