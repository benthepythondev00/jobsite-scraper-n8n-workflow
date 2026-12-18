# Jobsite UK Job Watch with n8n, Slack and Google Sheets

An importable **n8n workflow** and matching **GitHub Action** that run the [Jobsite Scraper](https://apify.com/benthepythondev/jobsite-scraper) Apify Actor on a schedule, parse UK salary text into numbers, skip jobs already seen in the last 30 days, and send new UK roles to Slack plus Google Sheets rows.

It is built for UK recruiters, talent-sourcing teams, job seekers, sales teams and market researchers who watch Jobsite for new roles, hiring companies and advertised pay. The workflow needs one Apify API token and n8n workflow static data. It needs no database, no LLM key and no separate scraping code. Jobsite.co.uk needs no login or API key because the Actor reads public search-result pages.

On 17 December 2026 the wrapped Actor was updated to build 1.0.3 to use curl_cffi Chrome TLS impersonation through the Apify Residential GB proxy after plain Python HTTP clients received HTTP 403. The same build adds a `{"status": "no_results"}` marker row for empty searches and passes the Actor input schema defaults to AI agents.

## What is in this repository

- `workflows/jobsite-job-watch.json`: importable n8n workflow with sticky notes, a Set node for every watch setting, an HTTP Request node for the Actor, a Code node that normalizes rows, parses salaries, filters locally and keeps a 30-day seen-job state, a Slack digest, a Split Out node and a Google Sheets append.
- `action.yml` and `scripts/run_jobsite_jobs.py`: composite GitHub Action and standard-library Python CLI that run the same Actor, write a JSON array of new normalized job rows plus a plain-text digest, and keep state in an optional JSON file.
- `examples/real-run.json`: five real rows from the live Actor run on 17 December 2026 (build 1.0.3, run `rXvy1ArtWcyznyvb0`, dataset `mL5JkYLvAXuTc2HTD`).
- `examples/input-real-run.json`: the input used for that run (`keyword: "python"`, `location: "London"`, `maxResults: 5`).
- `data/actor.json`: snapshot of the public Apify Store metadata and pricing events, checked by `scripts/generate_snapshot.py --check`.
- `tests/`: offline tests for the workflow JSON, the Code node logic, the runner CLI, the committed real run and the published bundle.
- `docs/listing-research.md` and `docs/launch-plan.md`: listing research and launch notes.

## Quick start in n8n

1. Create an n8n **HTTP Request** credential of type **Header Auth**. Set the header name to `Authorization` and the value to `Bearer YOUR_APIFY_TOKEN` (the full header looks like `Authorization: Bearer YOUR_APIFY_TOKEN`). Never paste a token into the workflow JSON.
2. In n8n create a new workflow, choose **Import from File** and select `workflows/jobsite-job-watch.json`.
3. Open **Set watch settings** and edit the watch values. The default watches `python` jobs in `London` with `maxResults` 10 and leaves the Slack webhook placeholder to replace.
4. Select your Header Auth credential on **Run Jobsite Scraper**.
5. Replace the Slack webhook URL in **Set watch settings** and the Google Sheet ID on **Append to Google Sheets**. Disable either destination node if you only need one.
6. Click **Execute workflow** once, then activate **Daily schedule**. The first run reports every returned job as new. Later runs report only job IDs not seen in the last `stateDays` days.

If the Actor returns only the `no_results` marker, or every returned job is already in the seen state, the Code node returns no items and the Slack and Sheets nodes are skipped.

## Watch settings

| Setting | Default | What it does |
|---|---|---|
| `keyword` | `python` | Job title, skill or role keyword passed to the Actor as `keyword`. |
| `location` | `London` | UK city or region combined with `keyword` in the Actor search URL. |
| `searchUrls` | empty | Comma-separated Jobsite.co.uk search URLs passed to the Actor. When both `keyword` and `searchUrls` are set, the Actor runs both. |
| `domain` | `www.jobsite.co.uk` | Jobsite domain used for keyword searches. |
| `maxResults` | `10` | Maximum jobs returned by the Actor, 1 to 2000. |
| `useResidentialProxy` | `true` | Passed to the Actor. Keep true: Jobsite returns HTTP 403 to plain HTTP clients and datacenter IPs. |
| `proxyCountry` | `GB` | Apify Residential proxy country passed to the Actor. |
| `titleFilter` | empty | Case-insensitive substring kept against the job title. |
| `locationFilter` | empty | Case-insensitive substring kept against the job location. |
| `excludeKeyword` | empty | Comma-separated local exclude terms matched against title, company and location. |
| `workFromHomeOnly` | `false` | Keep only listings where the Actor sets `work_from_home` to true. |
| `minSalary` | `0` | Minimum annual salary in GBP. Compares the annualized top of the advertised range; when `minSalary` is above 0, rows without a numeric salary are dropped. |
| `stateDays` | `30` | Days a seen job ID stays in the dedupe state, 1 to 3650. |
| `slackWebhookUrl` | placeholder | Slack incoming webhook used by **Send Slack digest**. |

The HTTP Request node sends the Actor input fields `searchUrls`, `keyword`, `location`, `domain`, `useResidentialProxy`, `proxyCountry` and `maxResults`. Every other setting is applied locally in the Code node or the Python runner after the Actor returns rows.

## How salary parsing works

The Jobsite Actor returns the salary label as text. Both the Code node and the Python runner parse it into numeric fields so you can filter and sort without regex work of your own:

| Actor `salary` text | `salary_min` | `salary_max` | `salary_period` | `salary_currency` | `salary_annual_min` | `salary_annual_max` |
|---|---|---|---|---|---|---|
| `£120000 - £140000 per annum + benefits` | 120000 | 140000 | `year` | `GBP` | 120000 | 140000 |
| `£50k - 70k per year` | 50000 | 70000 | `year` | `GBP` | 50000 | 70000 |
| `From £50,000 to £55,000 per annum` | 50000 | 55000 | `year` | `GBP` | 50000 | 55000 |
| `Up to £450 per day` | null | 450 | `day` | `GBP` | null | 99000 |
| `Negotiable` or `Unspecified` or `Competitive` | null | null | empty | empty | null | null |

Annualized estimates use 220 working days a year and 1760 working hours a year. They are filtering aids, not a promise of take-home pay. A value after `Up to` fills only `salary_max`; a value after `From ... to ...` fills both ends; a single value fills both `salary_min` and `salary_max`. Local filter `minSalary` keeps a job when its annualized maximum (or annualized minimum when no maximum exists) is at least the threshold.

## How the 30-day dedupe works

The Code node keeps a map of seen job IDs in n8n workflow static data under `jobsiteJobsSeen`. The runner keeps the same map under `seen` in its JSON state file. Keys are lowercased Jobsite `job_id` values and values are epoch milliseconds.

- On each run, entries older than `stateDays` are removed, then each filtered job not already in the map is returned as new and stamped with the current time.
- Sorting is newest `posted` timestamp first, then title, then `job_id`.
- Empty responses and `no_results` marker rows return no items and do not create a Slack or Sheets call.
- Local filters run before dedupe, so a job hidden by an earlier filter is not marked seen until it passes the filters.

The first run reports every returned job as new. Run once to seed the state, then activate the schedule.

## Output fields

Each new job becomes one row with these fields:

| Field | Example from the live run |
|---|---|
| `job_id` | `108475328` |
| `title` | `Lead Software Engineer Python API - FinTech` |
| `company` | `Client Server` |
| `location` | `Soho, Central London (W1), W1D` |
| `url` | `https://www.jobsite.co.uk/job/lead-software-engineer-python-api-fintech/client-server-job108475328` |
| `posted` | `2026-12-17T09:11:10.24Z` |
| `posted_date` | `2026-12-17` |
| `work_from_home` | `false` |
| `salary` | `£120000 - £140000 per annum + benefits` |
| `salary_min` | `120000` |
| `salary_max` | `140000` |
| `salary_period` | `year` |
| `salary_currency` | `GBP` |
| `salary_annual_min` | `120000` |
| `salary_annual_max` | `140000` |
| `company_logo` | `https://www.totaljobs.com/CompanyLogos/0121bf260b964108866f00d1d5d91ae1.png` |
| `company_url` | `https://www.jobsite.co.uk/jobs/client-server?cmpId=1375834&cmp=1` |
| `search` | `https://www.jobsite.co.uk/jobs/python/in-London` |
| `source` | `jobsite` |

The Actor returns listing-level fields only. It does not return full job descriptions, contact emails, GPS coordinates or salary fields parsed server side; those live in other Jobsite Actors listed in the comparison below. The workflow does not invent values the Actor did not return.

## GitHub Action

The same repository ships a composite GitHub Action for scheduled or CI runs without n8n:

```yaml
name: Jobsite job digest

on:
  schedule:
    - cron: "0 8 * * *"
  workflow_dispatch:

jobs:
  jobsite-jobs:
    runs-on: ubuntu-latest
    steps:
      - uses: benthepythondev00/jobsite-scraper-n8n-workflow@v1.0.0
        with:
          apify_token: ${{ secrets.APIFY_TOKEN }}
          keyword: "python"
          location: "London"
          search_urls: ""
          domain: "www.jobsite.co.uk"
          max_results: "10"
          title_filter: ""
          location_filter: ""
          exclude_keyword: ""
          work_from_home_only: "false"
          min_salary: "0"
          state_days: "30"
          state_file: "jobsite-jobs-state.json"
          output_path: "jobsite-jobs.json"
```

The Action writes the JSON array to `output_path`, updates the optional `state_file` so later runs report only new job IDs, and exposes three outputs: `count`, `digest` and `output_path`. Use the digest in a Slack or email step. Commit or cache the state file if you want dedupe across workflow runs. Leave `state_file` empty to report every returned job as new.

Run the same runner locally with Python 3.9 or newer:

```bash
APIFY_TOKEN=your_token python3 scripts/run_jobsite_jobs.py \
  --keyword "python" \
  --location "London" \
  --max-results 10 \
  --title-filter "" \
  --location-filter "london" \
  --exclude-keyword "graduate, intern" \
  --min-salary 60000 \
  --state-days 30 \
  --state-file jobsite-jobs-state.json \
  --output jobsite-jobs.json
```

Add `--dry-run` to print the Actor input, state settings and filters without making a request.

## Cost

The workflow and runner code are MIT licensed and free. Apify bills the Actor separately under pay-per-event pricing. Every run charges a start event plus the per-result event for each job the Actor saves to its dataset.

As of 17 December 2026, the Apify Store page listed the Actor from $2.40 per 1,000 results, and the Free plan event prices were $0.00005 per run start and $0.003 per saved job (about $3.00 per 1,000 jobs plus the start event). Bronze is $0.000045 per start and $0.0027 per job, Silver $0.0000425 and $0.00255, Gold $0.00004 and $0.0024. A run saving 10 jobs costs about $0.03 in event charges plus the start event and platform usage; a 100-job run costs about $0.30. The live 5-job sample run on 17 December 2026 took 6.5 seconds and reported $0.00124 in platform and proxy usage, with $0.01505 in event charges on the Free plan. Check the [Actor page](https://apify.com/benthepythondev/jobsite-scraper) for current rates before your first paid run.

Salary parsing, local filters and the 30-day dedupe run after the Actor returns rows, so a scheduled run still pays per job for rows that are later filtered out or already seen. Keep `maxResults` small, choose the keyword and location you actually watch, and use a less frequent schedule if daily runs cost more than the watch is worth.

## Data source, terms and responsible use

The Actor reads public search-result pages from Jobsite.co.uk, owned and operated by The Stepstone Group UK Limited. Jobsite's [Terms and Conditions](https://www.jobsite.co.uk/about/terms-and-conditions), effective 31 October 2025, state in clause 1.1: "The information and services available on the site are provided for the sole purpose of individuals looking for employment opportunities and career information. You may use, print and download information from the site for these purposes only. You may not otherwise copy, display, transmit or distribute any material from the site and if you do or if you perform any other unauthorised processing of information on the site it shall be deemed a material breach of these terms and conditions." Jobsite's [robots.txt](https://www.jobsite.co.uk/robots.txt) disallows `/job/` detail pages and `/*?page=*` result pages; the Actor reads search-result pages and returns direct links to job pages without fetching them.

This repository wraps the already-listed Apify Actor and adds no new scraping code. Jobsite's pages are behind bot protection: plain Python HTTP clients receive HTTP 403 even through some proxies, which is why build 1.0.3 uses curl_cffi Chrome TLS impersonation with the Apify Residential GB proxy. Review the Terms and Conditions and robots.txt for your own use case, and obtain permission where it is required. Job titles, company names, logos, URLs and marks belong to Jobsite and the hiring companies. This repository is an independent automation package and is not affiliated with or endorsed by Jobsite or The Stepstone Group.

## Compared with other Jobsite tools

| Option | What it offers | How this repository differs |
|---|---|---|
| [memo23/jobsite-scraper](https://apify.com/memo23/jobsite-scraper) | 25 total users, 2 monthly users; pay-per-event $0.001 run start, $0.0009 per result, optional additional data and $0.05 contact email; 5.0 stars from 1 rating, no written review text; server-side filters for posted-within, employer type, minimum salary and job type, structured salary min/max/currency/period, geo latitude and longitude, apply URL and optional emails; no n8n workflow or GitHub Action. | Ships an importable n8n workflow and GitHub Action with salary text parsing, local filters, 30-day dedupe, Slack digest and Google Sheets rows; memo23 returns structured salary, geo and email fields that this Actor does not. |
| [shahidirfan/Jobsite-co-uk-Jobs-Scraper](https://apify.com/shahidirfan/jobsite-co-uk-jobs-scraper) | 7 total users, 3 monthly users; $0.0005 run start plus $0.001 per result; no ratings; job descriptions, employment types, salary, posting dates and application URLs from keywords or search URLs; no n8n workflow or GitHub Action. | Adds a scheduled watch with parsed salary fields, local filters, dedupe and Slack plus Sheets delivery; shahidirfan returns descriptions and employment types, which our Actor does not return. |
| [abotapi/jobsite-co-uk-scraper](https://apify.com/abotapi/jobsite-co-uk-scraper) | 3 total users, 1 monthly user; $0.02 run start, $0.0018 per result and $0.0008 optional detail enrichment; no ratings; 35+ fields, parsed salary, skills, sponsorship flags, incremental mode and optional full descriptions, GPS and company profile; no n8n workflow or GitHub Action. | Wraps a simpler, lower-start-price Actor with an n8n workflow, GitHub Action, Slack digest and Sheets rows; abotapi has more fields, detail enrichment and built-in incremental state that this package does not. |
| [piotrv1001/jobsite-jobs-scraper](https://apify.com/piotrv1001/jobsite-jobs-scraper) | 1 total user, 0 monthly users; $0.00005 run start, $0.0015 per listing and $0.004 per job detail; no ratings; salaries as advertised plus parsed min/max/period, posting and expiry dates, new jobs since the last run and optional descriptions; no n8n workflow or GitHub Action. | Adds workflow and GitHub Action delivery, local filters and 30-day dedupe across runs; piotrv1001 parses salaries server side and returns expiry dates and optional descriptions that our Actor does not. |
| [studio-amba/jobsite-scraper](https://apify.com/studio-amba/jobsite-scraper) | 2 total users, 1 monthly user; $0.005 run start plus $0.002 per result; no ratings; keyword and location searches with salaries, location, postcode, posted date, expiry date and apply URL; no n8n workflow or GitHub Action. | Ships the workflow and Action layer around the Jobsite Scraper Actor; studio-amba returns postcode and expiry date, which our Actor does not. |
| [n8n template search](https://api.n8n.io/api/templates/search?search=jobsite) and [GitHub search](https://api.github.com/search/repositories?q=jobsite+n8n) | On 17 December 2026 the n8n template search returned only unrelated workflows, and GitHub repository search for `jobsite n8n` returned one unrelated repository (Mouchied/Mouchied-Workflows). | Provides the first Jobsite-focused n8n workflow, GitHub Action and Python runner package found for the `jobsite-scraper` Actor. |

## FAQ

### What does the workflow return?
One row per new Jobsite listing with job ID, title, company, location, direct Jobsite URL, posted timestamp and date, work-from-home flag, raw salary text, parsed salary min and max, pay period, currency, annualized salary estimates, company logo and profile URL, source search URL and source name.

### Is there an n8n workflow for the Jobsite Scraper?
Yes. `workflows/jobsite-job-watch.json` is an importable n8n workflow built around the `benthepythondev/jobsite-scraper` Apify Actor. Import it with **Import from File**, attach one Header Auth credential with `Authorization: Bearer YOUR_APIFY_TOKEN`, and edit the watch settings. A composite GitHub Action does the same without n8n.

### How much does a Jobsite job watch run cost?
The workflow and runner are free under the MIT license. Apify bills the Actor at $0.00005 per run start plus $0.003 per saved job on the Free plan as of 17 December 2026. A 10-job daily run costs about $0.03 in event charges per day, or about $0.90 over 30 days, plus the start event and platform and proxy usage. Paid plan rates are lower and the [Actor page](https://apify.com/benthepythondev/jobsite-scraper) lists current prices.

### Does it need a Jobsite account or API key?
No. The Actor reads public Jobsite search-result pages without a Jobsite login or API key. Only your Apify API token is needed to run the Actor. Review Jobsite's terms and robots.txt for your use case before scheduling runs.

### Why does the Actor need a residential proxy?
Jobsite answers plain Python HTTP clients with HTTP 403 from datacenter IPs and from some residential combinations. Build 1.0.3 fetches with curl_cffi Chrome TLS impersonation through the Apify Residential GB proxy by default, which returned HTTP 200 with 25 parsed rows per search page during testing. Keep `useResidentialProxy` true for reliable scheduled runs.

### Does it return full job descriptions, emails or coordinates?
No. This Actor returns listing-level fields: job ID, title, company, location, salary text, posted timestamp, work-from-home flag, company logo, company URL, direct job URL and search URL. It does not return full descriptions, contact emails, latitude or longitude, expiry dates or postcodes. The other Jobsite Actors in the comparison table return some of those fields.

### How are salaries parsed?
The parser turns salary strings such as `£50k - 70k per year`, `Up to £450 per day` and `From £50,000 to £55,000 per annum` into numeric minimum and maximum values, a pay period and a currency. Annualized estimates use 220 working days a year and 1760 working hours a year. Strings such as `Negotiable`, `Unspecified` or `Competitive` leave numeric fields null. The workflow and runner use the same rules and are tested on the 25 live salary strings seen on 17 December 2026.

### Why did a job not appear in Slack or Sheets?
It was either already seen within `stateDays`, removed by a local filter, or has no numeric salary when `minSalary` is above 0. Sorting, filters and dedupe all run in the Code node after the Actor returns rows; nothing is sent when no new job remains.

### What happens when no jobs match or the request fails?
The Actor returns one `{"status": "no_results"}` marker row when a search finds nothing. The Code node and runner ignore that marker and return no rows, so Slack and Sheets are skipped and the state is kept. An HTTP request error stops the GitHub Action with a non-zero exit code and keeps the previous state file. In n8n a failed HTTP Request node marks the execution failed and stops before the digest nodes.

### Can I watch several keywords or locations?
One watch per workflow execution or Action step. Duplicate the workflow or add another Action step with a different `keyword`, `location` or `searchUrls` value; each copy keeps its own static data or state file.

### Can I run it without n8n?
Yes. The composite GitHub Action or `scripts/run_jobsite_jobs.py` runs the same Actor from any GitHub Actions workflow or Python 3.9+ environment, writes the new normalized rows to JSON and prints the same digest.

### Does it send a Slack message when nothing is new?
No. When there are no new job rows, the Code node returns no items, so the Slack and Google Sheets nodes are skipped.

## Development

```bash
python3 -m unittest discover -s tests -v
node tests/workflow_code_harness.mjs
python3 scripts/generate_snapshot.py --check
```

The test suite validates the workflow structure, input mapping, empty-result and HTTP-failure handling, salary parsing on real rows, local filters, 30-day dedupe and state pruning, digest format, mock HTTP requests, the committed real run, the listing research and launch plan, prohibited links and the live Actor snapshot.

## Attribution

Built on the **Jobsite Scraper** Actor by benthepythondev on Apify: [https://apify.com/benthepythondev/jobsite-scraper](https://apify.com/benthepythondev/jobsite-scraper). Use the Actor page for the live input schema, output schema and pricing. Every digest ends with `Powered by https://apify.com/benthepythondev/jobsite-scraper`.

## License

MIT. See `LICENSE`.
