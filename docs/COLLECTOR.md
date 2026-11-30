# Phase 05 — autonomous collector

Runs on GitHub Actions at UTC minutes 13 and 43. Schedule delays are possible. GOV.UK is the only enabled provider; NHS RSS is disabled pending access validation. The collector uses approved organisations, first publication dates, bounded source requests, original links, attribution and conservative fact templates. Uncertain stories are held in run artifacts. No AI calls or copied article bodies. On failure, existing news remains unchanged. All old IDs are preserved. Tests include synthetic fixtures and an independent live control, which is never published. Run `python scripts/test-collector.py` and `python scripts/collect-news.py --probe` to test. Reports are retained for 14 days. Disable the workflow to stop collection. Only explicitly licensed sources may be added.

## Local coverage

The separate regional workflow runs at minutes 21 and 51 UTC. It monitors five reviewed local endpoints and persists discovery, review and publication evidence. BBC and restricted council feeds are discovery-only; Norwich supports separately verified factual templates. See [REGIONAL_NEWS.md](REGIONAL_NEWS.md). Complex and county-wide GOV.UK candidates are now retained in the review report instead of being silently dropped. Prohibited topics remain excluded.
