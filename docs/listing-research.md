# Listing research: Jobsite UK Job Watch with n8n, Slack and Google Sheets (github)

Date: 2026-12-17
Store: github

## Search terms

- `jobsite`: our Actor `benthepythondev/jobsite-scraper` rank before: #6 of 16 (Apify Store API search, 2026-12-17)
- `jobsite scraper`: our Actor rank before: #3 of 100 (Apify Store API search, 2026-12-17)
- `jobsite jobs`: our Actor rank before: #12 of 100 (Apify Store API search, 2026-12-17)
- `jobsite uk`: our Actor rank before: #9 of 100 (Apify Store API search, 2026-12-17)
- `uk jobs scraper`: our Actor rank before: not found of 100 (Apify Store API search, 2026-12-17)
- `jobsite n8n`: rank before: not found of 1 (GitHub repository search 2026-12-17 found only Mouchied/Mouchied-Workflows, unrelated; n8n template search `https://api.n8n.io/api/templates/search?search=jobsite` returned 264 fuzzy matches, none mentioning Jobsite)

## Rivals

- [Jobsite Scraper (Jobsite.co.uk) - 45K+ UK Jobs, Pay & Emails](https://apify.com/memo23/jobsite-scraper): "Jobsite scraper for Jobsite.co.uk: scrape 45,000+ UK jobs filtered by keyword, location, posted-within, employer type, minimum salary and job type."; pay-per-event $0.001 run start, $0.0009 per result, optional $0.001 additional data and $0.05 contact email (Store page from $0.90 per 1,000 results, 17 December 2026); 25 total users, 2 monthly users, 5.0 stars from 1 rating with no written review text; leads with server-side posted-within, company-type, salary and job-type filters, structured salary min/max/currency/period, geo latitude and longitude, apply URL and optional emails.
- [Jobsite.co.uk Jobs Scraper](https://apify.com/shahidirfan/jobsite-co-uk-jobs-scraper): "Extract jobs from Jobsite.co.uk with ease. Scrape job titles, companies, locations, salaries, job descriptions, posting dates, employment types, and application URLs using keywords or search URLs."; $0.0005 run start plus $0.001 per result (17 December 2026); 7 total users, 3 monthly users, no ratings; leads with keyword or search URL input and job descriptions, employment types and application URLs.
- [Jobsite UK Scraper - Jobs, Salaries & Company Details](https://apify.com/abotapi/jobsite-co-uk-scraper): "Scrape Jobsite.co.uk jobs by keyword, location, filters or URL. Extract 35+ fields, including job titles, salaries and company details."; $0.02 run start, $0.0018 per result and $0.0008 optional detail enrichment (17 December 2026); 3 total users, 1 monthly user, no ratings; leads with 35+ listing fields, parsed salary, skills, sponsorship flags, incremental mode and optional full descriptions, GPS and company profiles.
- [Jobsite Jobs Scraper](https://apify.com/piotrv1001/jobsite-jobs-scraper): "Jobsite Jobs Scraper extracts UK job listings from Jobsite.co.uk by keyword, location or URL: titles, companies, locations, salaries as advertised plus parsed min/max/period, posting and expiry dates, and optional full descriptions and employer profiles."; $0.00005 run start, $0.0015 per job listing and $0.004 per job detail (17 December 2026); 1 total user, 0 monthly users, no ratings; leads with parsed salary, posting and expiry dates, new jobs since the previous run and optional descriptions.
- [Jobsite Scraper - UK Jobs, Salaries & Companies](https://apify.com/studio-amba/jobsite-scraper): "Scrape UK job listings from Jobsite.co.uk by keyword and location. Extract job titles, companies, salaries, locations, posted dates, and apply links. No login or cookies required."; $0.005 run start plus $0.002 per result (17 December 2026); 2 total users, 1 monthly user, no ratings; leads with keyword and location input, salary, location, postcode, posted date, expiry date and apply link.
- [Jobsite Jobs Search Scraper](https://apify.com/jobsapi/jobsite-jobs-search-scraper): "Scrape job listings from Jobsite.co.uk, a major UK job board and part of the StepStone Group. Extract job titles, companies, locations, salary ranges, job types, and descriptions for UK recruitment intelligence and market analysis."; $0.001 run start plus $0.00299 per result (17 December 2026); 1 total user, 1 monthly user, no ratings; leads with keyword search and salary ranges plus descriptions.
- [StepStone Group Job Scraper - 18 Portals: Totaljobs, CWJobs](https://apify.com/blackfalcondata/stepstone-jobs-feed): "Scrape all 18 StepStone Group portals ... jobsite.co.uk & 12 more UK & EU brands ... Incremental mode tracks new and changed jobs across scheduled runs."; $0.00005 run start plus $0.003 per result (17 December 2026); 229 total users, 40 monthly users, 5.0 stars from 1 rating, no written review text; leads with multi-portal UK and EU coverage and server-side incremental mode.

## Applied

- Title: `Jobsite UK Job Watch with n8n, Slack and Google Sheets`
- Repository: `benthepythondev00/jobsite-scraper-n8n-workflow` with tag `v1.0.0` so the GitHub Action is usable as `uses: benthepythondev00/jobsite-scraper-n8n-workflow@v1.0.0`
- Headline: Importable n8n workflow and GitHub Action that run the Jobsite Scraper Apify Actor, parse UK salary text into numbers, skip job IDs seen in the last 30 days, and send new roles to Slack plus Google Sheets rows.
- Description: Leads with the concrete output (job_id, title, company, location, url, posted, posted_date, work_from_home, salary, salary_min, salary_max, salary_period, salary_currency, salary_annual_min, salary_annual_max, company_logo, company_url, search, source), both delivery paths (n8n and GitHub Action), 30-day job ID dedupe in static data or a state file, local title, location, exclude, remote and minimum salary filters, salary text parsing with dated rules, and dated Apify Free plan cost facts. FAQ answers buyer questions about price, terms, empty runs, proxy use, missing descriptions, dedupe and running without n8n.
- Why: No n8n workflow or GitHub Action exists for `jobsite-scraper`. GitHub repository search for `jobsite n8n` returned 1 unrelated repository and the n8n template search returned no Jobsite scraper template on 2026-12-17. The closest Jobsite Actors return richer fields (structured salary, descriptions, geo, increments) but none ships a schedule-ready workflow with local salary parsing, 30-day dedupe, Slack digest and Sheets rows. The wrapped Actor was also returning HTTP 403 on every live run, so this change fixes its fetch path with curl_cffi Chrome TLS impersonation through the Apify Residential GB proxy and adds the agent-ready no_results marker.

## Feature baseline

- Keyword, location or search URL targeting: baseline (6 of 7 rivals support keyword, location or pasted search URL); ours: yes, tested by `test_input_schema_is_agent_ready`, `test_http_node_maps_inputs_to_actor` and `test_runner_build_input`
- Result cap per run: baseline (7 of 7 rivals cap results); ours: yes, tested by `test_runner_build_input` and the workflow Code node harness
- Job fields (title, company, location, salary text, posted date, direct URL): baseline (7 of 7 rivals); ours: yes, tested by `test_committed_real_run_and_snapshot` and `test_runner_parse_jobs_and_salary`
- Structured salary min/max/period: baseline (4 of 7 rivals: memo23, abotapi, piotrv1001, shahidirfan parse salary server side); ours: yes for text returned by our Actor, parsed locally into min/max/period/currency and annualized estimates, tested by `test_runner_parse_jobs_and_salary` and `test_code_node_harness`
- Local filters (title, location, exclude, remote, minimum salary): baseline (4 of 7 rivals offer server-side filters); ours: yes, applied locally before dedupe, tested by `test_runner_filter_jobs` and `test_code_node_harness`
- Cross-run dedupe in the workflow layer: differentiator (0 of 7 rivals ship state in an n8n workflow or GitHub Action; 3 of 7 offer server-side incremental mode: abotapi, piotrv1001 and blackfalcondata); ours: yes, 30-day seen job IDs in n8n static data or a JSON state file, tested by `test_runner_filter_new` and `test_code_node_harness`
- Importable n8n workflow JSON: differentiator (0 of 7 rivals); ours: yes, tested by `test_workflow_shape` and `test_code_node_harness`
- GitHub Action with state file and release in the same package: differentiator (0 of 7 rivals); ours: yes, tested by `test_cli_against_mock_apify_endpoint` and published as tag `v1.0.0`
- Slack digest plus Google Sheets rows: differentiator (0 of 7 rivals ship delivery nodes); ours: yes, configured in the workflow and digest tested by `test_runner_format_digest` and `test_code_node_harness`
- Full job descriptions, contact emails, GPS coordinates or postcode/expiry fields: baseline (5 of 7 rivals: memo23, shahidirfan, abotapi, piotrv1001, studio-amba); ours: missing (the Actor returns listing-level fields only; README states this plainly)

## AI search (GEO/AEO)

- "Is there an n8n workflow for the Jobsite Scraper?" answered by the README intro, FAQ "Is there an n8n workflow for the Jobsite Scraper?" and `workflows/jobsite-job-watch.json`.
- "How do I get alerts for new UK jobs on Jobsite.co.uk?" answered by README "How the 30-day dedupe works" and the workflow sticky notes.
- "Can I run the Jobsite Scraper from GitHub Actions?" answered by README "GitHub Action" and `action.yml`.
- "How much does the Jobsite Scraper cost per run?" answered by README "Cost" with dated Free plan event prices.
- "Does the Jobsite Scraper return full job descriptions or emails?" answered by README FAQ "Does it return full job descriptions, emails or coordinates?".
- "Why does the Jobsite Scraper need a residential proxy?" answered by README FAQ "Why does the Actor need a residential proxy?".
- "How does the workflow parse UK salary text like 50k or day rates?" answered by README "How salary parsing works".

## Rank after live

(day 7 and day 30 reads are appended here by the engine)
