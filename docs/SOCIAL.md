# Social distribution and newsletters — phase 12

Status: preparation and publication controls implemented. External publication is **not activated**: no East Anglia Brief profiles, API credentials or newsletter sender/subscriber service have been confirmed. Do not mark phase 12 complete until a real post is confirmed on the intended channel.

## What runs without AI

The GitHub Actions workflow checks every 30 minutes and after relevant code/config changes. It reads immutable first-party article records and accepts only recent articles with a supported approved editorial policy, a reliable publication time and an evidence hash. Older or undated legacy articles are never resurfaced as breaking news. Related story groups contribute one update, with the current update taking precedence over background.

`python scripts/social.py` produces:

- `data/social/queue.json`: distinct Facebook, X, Instagram, Bluesky and Threads copy, permanent own-site links, content hashes and review flags.
- `social/cards/`: 1080-square PNG text cards using our own words and original brand layout; these are illustrations, not source photographs or evidence of an event.
- `/briefings/`: permanent dated daily and week-to-date reading pages, source-linked article lists, daily/weekly RSS and plain text email issue drafts.
- `data/social/status.json`: explicitly disabled channels and preparation status.

Daily copy covers the preceding 24 hours. Weekly copy covers the current London calendar week. Daily RSS issues enter the feed after 18:00 London time; weekly RSS issues enter after 18:00 Sunday. The reading page may update before the issue is released. Historical issues remain discoverable after they leave the current queue. No external article text or photographs are copied. No messages are sent by the preparation step.

## Direct API publication

Facebook Pages and Bluesky have direct API adapters. The other networks currently have export drafts only. Metricool is another possible publishing route, but the connected account did not identify an East Anglia Brief brand, so its existing differently named profile was not reused.

Before enabling a channel in `data/social/config.json`, confirm its exact EAB profile URL and identity. Facebook requires the Page ID, current Graph version and a Page token in GitHub Actions secret `EAB_FACEBOOK_PAGE_TOKEN`. Bluesky requires the exact handle/DID and a dedicated app password in `EAB_BLUESKY_APP_PASSWORD`; the initial adapter supports `https://bsky.social` only. Tokens/passwords never belong in source, artifacts, workflow inputs or chat. The adapters check remote identity and the East Anglia Brief display name before writing. Platform permissions, reviews, limits and charges remain the provider's requirements; no paid subscription is activated here.

`python scripts/social_publish.py dry-run --channel facebook` shows readiness and makes zero requests. All channels initially remain disabled. Once explicitly enabled with their credentials, scheduled runs can publish up to three article updates plus one daily digest per channel per London day. Weekly posts are limited to Sunday after 18:00. A manual workflow run prepares material by default; its publish checkbox must be selected for a manual send.

Social copy mentioning allegations, suspension, investigations or similar sensitive claims is held unless its exact current content hash is present in `data/social/approvals.json`. This does not infer guilt or republish a source's claim in stronger words. A copy change invalidates the approval. Empty periods do not generate invented news.

## Delivery receipts and duplicate protection

Publication has three steps: reserve each logical channel/post key, commit and push that intent **before** calling a remote API, then record a confirmed remote post ID. The send command verifies that the local ledger is the committed current remote main state. `scripts/social_commit.py` serializes Git state updates and stops if relevant upstream inputs change. Existing ledger keys are not sent again, even if a later digest or card changes. Bluesky also uses a deterministic record key and proper UTF-8 link facets.

A timeout or ambiguous response becomes `unconfirmed`; it is never blindly retried. Inspect the remote profile before manually reconciling its ledger entry. A failed receipt push leaves the already-persisted reservation in place, preventing a duplicate on the next run. Logs omit credentials and remote error bodies. The ledger is operational metadata, not a readership metric.

## Newsletter delivery

The daily and weekly RSS feeds and `newsletter.txt` files are ready for a selected mailing provider. No email list has been created, imported or mailed. A verified sender, confirmed opt-in recipients and a provider-managed unsubscribe mechanism are required before activating delivery. This is deliberately shown as `not_configured`, not as a working mailing service.

## Verification and activation checklist

Run `python scripts/test-social.py`. Tests cover freshness, editorial holds, story grouping, copy length, intact links, content hashes, daily quotas, wrong-account rejection, UTF-8 facets, confirmed responses and uncertain outcomes. The network is mocked in tests; they do not create real posts.

The next missing input is the URL of the EAB Facebook Page and any other EAB profiles. If none exist, use the existing brand files and `data/social/channel-kit.json` when registering them. Do not associate this news project with unrelated connected accounts. Activate and confirm one real post first; only then describe the external publication process as live.

Primary API references checked 30 November 2026:

- https://developers.facebook.com/docs/graph-api/reference/page/feed/
- https://docs.bsky.app/docs/tutorials/creating-a-post
- https://docs.bsky.app/docs/api/com-atproto-repo-create-record
