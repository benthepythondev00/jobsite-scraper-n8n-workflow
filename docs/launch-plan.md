# Launch week: Jobsite UK Job Watch with n8n, Slack and Google Sheets (github)

Date: 2026-12-17

## Day 1

- Run `python3 _marketing/ecosystem/jobsite-scraper-n8n/publish.py --publish` after the ship slot and merged PR to create `benthepythondev00/jobsite-scraper-n8n-workflow`, push the verified bundle, set topics and create the `v1.0.0` release for the GitHub Action.
- Read back the repository page, release page and raw README, workflow JSON, `action.yml`, runner, examples, listing research and `llms.txt`, then record the asset in `ecosystem_dist` and the route in `organic.record_route`.
- Promote the tested Actor build 1.0.3 to latest and confirm the live listing returns rows, with the new README links block and review status line.

## Day 2-3

- Read GitHub repository traffic (views, clones), stars, forks and release downloads for `jobsite-scraper-n8n-workflow`.
- Draft for Ben only: one short factual reply in an n8n community or Reddit thread where someone asks for UK job-board monitoring or a Jobsite workflow, disclosing authorship and linking the repository. No unsolicited posts and no n8n template submission, since n8n template submissions are skipped per Ben 2026-10-06.
- Watch Apify Actor runs for `jobsite-scraper` and refresh the real-run example and README run date after later successful runs.

## Day 4-7

- Compare the Apify Actor run count for `jobsite-scraper` with the day 1 baseline (154 total runs, 2 total users, 1 monthly user and 29 successful runs with zero rows in 30 days before the fix on 2026-12-17) to check for referral runs and real result rows.
- Refresh `data/actor.json` if Apify pricing or metadata drifts.
- Answer any GitHub issue with setup problems and fix the workflow JSON if a real import error is reported.

## Measure

- GitHub repository views: at least 50 by day 7
- GitHub clones and release downloads: at least 10 by day 7
- New Apify runs for `jobsite-scraper`: at least 1 attributable to the repository by day 7
- Workflow import or CLI failures reported: 0 unresolved by day 7
