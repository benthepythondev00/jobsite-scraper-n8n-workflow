#!/usr/bin/env python3
"""Offline tests for the n8n workflow, GitHub Action runner and published bundle."""
from __future__ import annotations

import importlib.util
import json
import pathlib
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORKFLOW_PATH = ROOT / "workflows" / "jobsite-job-watch.json"
ACTOR_URL = "https://apify.com/benthepythondev/jobsite-scraper"
RUNNER_PATH = ROOT / "scripts" / "run_jobsite_jobs.py"


def load_runner():
    spec = importlib.util.spec_from_file_location("run_jobsite_jobs", RUNNER_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


class WorkflowBundleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = json.loads(WORKFLOW_PATH.read_text(encoding="utf-8"))
        cls.nodes = {node["name"]: node for node in cls.workflow["nodes"]}
        cls.runner = load_runner()
        cls.real_rows = json.loads((ROOT / "examples" / "real-run.json").read_text(encoding="utf-8"))

    def test_workflow_shape(self):
        self.assertEqual(self.workflow["name"], "Watch Jobsite UK jobs with Slack and Google Sheets")
        self.assertFalse(self.workflow["active"])
        self.assertEqual(self.workflow["settings"]["executionOrder"], "v1")
        self.assertEqual(self.workflow["versionId"], "jobsite-job-watch-v1")
        expected = {
            "Daily schedule",
            "Set watch settings",
            "Run Jobsite Scraper",
            "Filter new jobs and build digest",
            "Send Slack digest",
            "Split job rows",
            "Append to Google Sheets",
        }
        self.assertTrue(expected.issubset(self.nodes))
        self.assertEqual(self.workflow["connections"]["Daily schedule"]["main"][0][0]["node"], "Set watch settings")
        self.assertEqual(self.workflow["connections"]["Set watch settings"]["main"][0][0]["node"], "Run Jobsite Scraper")
        self.assertEqual(self.workflow["connections"]["Run Jobsite Scraper"]["main"][0][0]["node"], "Filter new jobs and build digest")
        targets = [row["node"] for row in self.workflow["connections"]["Filter new jobs and build digest"]["main"][0]]
        self.assertEqual(targets, ["Send Slack digest", "Split job rows"])
        self.assertEqual(self.workflow["connections"]["Split job rows"]["main"][0][0]["node"], "Append to Google Sheets")

    def test_notes_and_no_embedded_credentials(self):
        notes = [node for node in self.workflow["nodes"] if node["type"] == "n8n-nodes-base.stickyNote"]
        self.assertGreaterEqual(len(notes), 4)
        all_text = json.dumps(self.workflow)
        self.assertIn(ACTOR_URL, all_text)
        self.assertNotIn('"credentials"', all_text)
        self.assertNotIn("apify_api_", all_text)
        self.assertIn("Authorization: Bearer YOUR_APIFY_TOKEN", all_text)
        self.assertIn("jobsiteJobsSeen", all_text)
        for node in self.workflow["nodes"]:
            self.assertIn("position", node)
            self.assertIn("typeVersion", node)

    def test_set_node_matches_actor_inputs(self):
        assignments = {
            row["name"]: row
            for row in self.nodes["Set watch settings"]["parameters"]["assignments"]["assignments"]
        }
        expected = {
            "keyword": "string",
            "location": "string",
            "searchUrls": "string",
            "domain": "string",
            "maxResults": "number",
            "useResidentialProxy": "boolean",
            "proxyCountry": "string",
            "titleFilter": "string",
            "locationFilter": "string",
            "excludeKeyword": "string",
            "workFromHomeOnly": "boolean",
            "minSalary": "number",
            "stateDays": "number",
            "slackWebhookUrl": "string",
        }
        for name, value_type in expected.items():
            self.assertIn(name, assignments)
            self.assertEqual(assignments[name]["type"], value_type)
        self.assertEqual(assignments["keyword"]["value"], "python")
        self.assertEqual(assignments["location"]["value"], "London")
        self.assertEqual(assignments["searchUrls"]["value"], "")
        self.assertEqual(assignments["domain"]["value"], "www.jobsite.co.uk")
        self.assertEqual(assignments["maxResults"]["value"], 10)
        self.assertEqual(assignments["useResidentialProxy"]["value"], True)
        self.assertEqual(assignments["proxyCountry"]["value"], "GB")
        self.assertEqual(assignments["minSalary"]["value"], 0)
        self.assertEqual(assignments["stateDays"]["value"], 30)
        self.assertEqual(assignments["workFromHomeOnly"]["value"], False)

    def test_http_node_maps_inputs_to_actor(self):
        params = self.nodes["Run Jobsite Scraper"]["parameters"]
        self.assertEqual(
            params["url"],
            "https://api.apify.com/v2/acts/benthepythondev~jobsite-scraper/run-sync-get-dataset-items",
        )
        self.assertEqual(params["method"], "POST")
        self.assertEqual(params["authentication"], "genericCredentialType")
        self.assertEqual(params["genericAuthType"], "httpHeaderAuth")
        body = params["body"]
        self.assertTrue(body.startswith("={{ JSON.stringify("))
        for field in ("searchUrls", "keyword", "location", "domain", "useResidentialProxy", "proxyCountry", "maxResults"):
            self.assertIn(field, body)

    def test_code_node_harness(self):
        proc = subprocess.run(
            ["node", str(ROOT / "tests" / "workflow_code_harness.mjs")],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        self.assertIn("all checks passed", proc.stdout)

    def test_runner_build_input(self):
        self.assertEqual(
            self.runner.build_input(keyword="data analyst", location="Manchester", max_results=25),
            {
                "searchUrls": [],
                "keyword": "data analyst",
                "location": "Manchester",
                "domain": "www.jobsite.co.uk",
                "useResidentialProxy": True,
                "proxyCountry": "GB",
                "maxResults": 25,
            },
        )
        self.assertEqual(
            self.runner.build_input(keyword="", location="", search_urls="https://www.jobsite.co.uk/jobs/python/in-london", max_results=5),
            {
                "searchUrls": ["https://www.jobsite.co.uk/jobs/python/in-london"],
                "keyword": "",
                "location": "",
                "domain": "www.jobsite.co.uk",
                "useResidentialProxy": True,
                "proxyCountry": "GB",
                "maxResults": 5,
            },
        )
        self.assertEqual(self.runner.build_input()["keyword"], "python")
        self.assertEqual(self.runner.build_input()["maxResults"], 10)
        for bad in (
            {"keyword": "", "search_urls": ""},
            {"search_urls": "www.jobsite.co.uk/jobs/python"},
            {"search_urls": ",".join(f"https://www.jobsite.co.uk/jobs/x{i}" for i in range(21))},
            {"keyword": "x" * 201},
            {"max_results": 0},
            {"max_results": 2001},
            {"max_results": "abc"},
            {"proxy_country": "GBR"},
            {"use_residential_proxy": "maybe"},
        ):
            with self.assertRaises(ValueError):
                self.runner.build_input(**bad)

    def test_runner_parse_jobs(self):
        jobs = self.runner.parse_jobs(self.real_rows)
        self.assertEqual([row["job_id"] for row in jobs], ["108476205", "108475839", "108475328", "108471837", "108466793"])
        lead = jobs[2]
        self.assertEqual(lead["title"], "Lead Software Engineer Python API - FinTech")
        self.assertEqual(lead["company"], "Client Server")
        self.assertEqual(lead["location"], "Soho, Central London (W1), W1D")
        self.assertEqual(lead["url"], "https://www.jobsite.co.uk/job/lead-software-engineer-python-api-fintech/client-server-job108475328")
        self.assertEqual(lead["posted"], "2026-12-17T09:11:10.24Z")
        self.assertEqual(lead["posted_date"], "2026-12-17")
        self.assertFalse(lead["work_from_home"])
        self.assertEqual(lead["salary"], "£120000 - £140000 per annum + benefits")
        self.assertEqual(lead["salary_min"], 120000)
        self.assertEqual(lead["salary_max"], 140000)
        self.assertEqual(lead["salary_period"], "year")
        self.assertEqual(lead["salary_currency"], "GBP")
        self.assertEqual(lead["salary_annual_min"], 120000)
        self.assertEqual(lead["salary_annual_max"], 140000)
        self.assertEqual(lead["company_logo"], "https://www.totaljobs.com/CompanyLogos/0121bf260b964108866f00d1d5d91ae1.png")
        self.assertEqual(lead["company_url"], "https://www.jobsite.co.uk/jobs/client-server?cmpId=1375834&cmp=1")
        self.assertEqual(lead["search"], "https://www.jobsite.co.uk/jobs/python/in-London")
        self.assertEqual(lead["source"], "jobsite")
        mixed = self.runner.parse_jobs([
            {"status": "no_results"},
            {"title": "", "url": ""},
            {"job_id": "1", "title": "Remote Role", "company": "A", "location": "Remote", "url": "https://www.jobsite.co.uk/job/x/a-job1", "posted": "", "work_from_home": True, "salary": "Up to £450 per day"},
            {"job_id": "1", "title": "Duplicate", "company": "A", "location": "Remote", "url": "https://www.jobsite.co.uk/job/x/a-job1"},
            {"job_id": "2", "title": "Old Role", "company": "B", "location": "London", "url": "https://www.jobsite.co.uk/job/y/b-job2", "posted": "2026-12-01T10:00:00Z", "salary": "Negotiable"},
        ])
        self.assertEqual([row["job_id"] for row in mixed], ["2", "1"])
        self.assertEqual(mixed[0]["posted_date"], "2026-12-01")
        self.assertIsNone(mixed[0]["salary_min"])
        self.assertEqual(mixed[1]["posted_date"], "")
        self.assertTrue(mixed[1]["work_from_home"])
        self.assertEqual(mixed[1]["salary_max"], 450)
        self.assertEqual(mixed[1]["salary_annual_max"], 99000)
        self.assertEqual(len(self.runner.parse_jobs({"data": [self.real_rows[0]]})), 1)
        self.assertEqual(len(self.runner.parse_jobs({"items": [self.real_rows[0]]})), 1)
        self.assertEqual(len(self.runner.parse_jobs(self.real_rows[0])), 1)
        self.assertEqual(self.runner.parse_jobs("bad"), [])

    def test_runner_salary_parser(self):
        cases = {
            "Negotiable": (None, None, "", "", None, None),
            "Unspecified": (None, None, "", "", None, None),
            "Competitive": (None, None, "", "", None, None),
            "£120000 - £140000 per annum + benefits": (120000, 140000, "year", "GBP", 120000, 140000),
            "£50k - 70k per year": (50000, 70000, "year", "GBP", 50000, 70000),
            "£90000 - £120000 per annum + benefits": (90000, 120000, "year", "GBP", 90000, 120000),
            "From £50,000 to £55,000 per annum": (50000, 55000, "year", "GBP", 50000, 55000),
            "From £68,000 to £70,000 per annum + excellent benefits": (68000, 70000, "year", "GBP", 68000, 70000),
            "£55000 - £60000 per annum": (55000, 60000, "year", "GBP", 55000, 60000),
            "Up to £450 per day": (None, 450, "day", "GBP", None, 99000),
            "£900 - £1000 per day": (900, 1000, "day", "GBP", 198000, 220000),
            "Up to £848.0 per day + £848/Day Inside": (None, 848, "day", "GBP", None, 186560),
            "£90,000 Basic +10% Bonus + Benefits package": (90000, 90000, "year", "GBP", 90000, 90000),
            "£70k - 90k per year + Benefits": (70000, 90000, "year", "GBP", 70000, 90000),
            "£650 - 675 per day + Inside IR35": (650, 675, "day", "GBP", 143000, 148500),
            "£75,000 to £90,000 per annum + private medical insurance, dental cover": (75000, 90000, "year", "GBP", 75000, 90000),
            "From £80,000 to £110,000 per annum Bonus, 5% pension, 25 days' leave, ": (80000, 110000, "year", "GBP", 80000, 110000),
            "£500-700 per day": (500, 700, "day", "GBP", 110000, 154000),
            "$40 per hour": (40, 40, "hour", "USD", 70400, 70400),
            "": (None, None, "", "", None, None),
        }
        for raw, expected in cases.items():
            with self.subTest(raw=raw):
                parsed = self.runner.parse_salary(raw)
                self.assertEqual(
                    (
                        parsed["salary_min"], parsed["salary_max"], parsed["salary_period"],
                        parsed["salary_currency"], parsed["salary_annual_min"], parsed["salary_annual_max"],
                    ),
                    expected,
                )

    def test_runner_filters(self):
        jobs = self.runner.parse_jobs(self.real_rows)
        self.assertEqual([j["job_id"] for j in self.runner.filter_jobs(jobs, title_filter="SOFTWARE")], ["108475328", "108466793"])
        self.assertEqual([j["job_id"] for j in self.runner.filter_jobs(jobs, location_filter="soho")], ["108475328"])
        self.assertEqual([j["job_id"] for j in self.runner.filter_jobs(jobs, exclude_keyword="Client Server, TALENT")], ["108475839", "108471837"])
        self.assertEqual([j["job_id"] for j in self.runner.filter_jobs(jobs, min_salary=100000)], ["108475328", "108466793"])
        self.assertEqual([j["job_id"] for j in self.runner.filter_jobs(jobs, min_salary=55001)], ["108475328", "108471837", "108466793"])
        self.assertEqual([j["job_id"] for j in self.runner.filter_jobs(jobs, min_salary=70001)], ["108475328", "108466793"])
        self.assertEqual(self.runner.filter_jobs(jobs, min_salary=600000), [])
        self.assertEqual(self.runner.filter_jobs(jobs, title_filter="software", location_filter="city", min_salary=100000)[0]["job_id"], "108466793")
        remote = dict(jobs[0], job_id="remote-1", work_from_home=True)
        self.assertEqual(self.runner.filter_jobs([jobs[0], remote], work_from_home_only=True)[0]["job_id"], "remote-1")
        self.assertEqual(self.runner.build_filters(title_filter="x", min_salary="60000"), {
            "title_filter": "x", "location_filter": "", "exclude_keyword": "", "work_from_home_only": False, "min_salary": 60000,
        })
        for bad in ({"min_salary": -1}, {"min_salary": "x"}, {"work_from_home_only": "maybe"}):
            with self.assertRaises(ValueError):
                self.runner.build_filters(**bad)

    def test_runner_filter_new(self):
        jobs = self.runner.parse_jobs(self.real_rows)
        now = int(datetime(2026, 12, 17, 12, 0).timestamp() * 1000)
        fresh, state = self.runner.filter_new(jobs, {"seen": {}}, now_ms=now, days=30)
        self.assertEqual(len(fresh), 5)
        self.assertEqual(len(state["seen"]), 5)
        self.assertEqual(state["seen"]["108475328"], now)
        again, state2 = self.runner.filter_new(jobs, state, now_ms=now + 1000, days=30)
        self.assertEqual(again, [])
        self.assertEqual(state2["seen"], state["seen"])
        stale = {"seen": {"108475328": now - 31 * 86400000, "old": now - 90 * 86400000, "bad": "x"}}
        fresh2, state3 = self.runner.filter_new([jobs[2]], stale, now_ms=now, days=30)
        self.assertEqual([j["job_id"] for j in fresh2], ["108475328"])
        self.assertEqual(set(state3["seen"]), {"108475328"})
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "nested" / "state.json"
            self.runner.save_state(path, state)
            roundtrip = self.runner.load_state(path)
            self.assertEqual(roundtrip, state)
            self.assertEqual(self.runner.load_state(pathlib.Path(tmp) / "missing.json"), {"seen": {}})
            bad = pathlib.Path(tmp) / "bad.json"
            bad.write_text("{not json", encoding="utf-8")
            self.assertEqual(self.runner.load_state(bad), {"seen": {}})

    def test_runner_format_digest(self):
        jobs = self.runner.parse_jobs(self.real_rows)
        digest = self.runner.format_digest(jobs)
        self.assertIn("Jobsite jobs: 5 new jobs", digest)
        self.assertIn("1. DevOps Engineer x2 - SC - Kubernetes - Neurodiverse - Python, Java, C++", digest)
        self.assertIn("TALENT LEADERS LTD | London | From £50,000 to £55,000 per annum", digest)
        self.assertIn("2. Python Engineer", digest)
        self.assertIn("Powered by https://apify.com/benthepythondev/jobsite-scraper", digest)
        self.assertEqual(self.runner.format_digest([]), "Jobsite jobs: 0 new jobs")
        one = self.runner.format_digest([dict(jobs[0], work_from_home=True)])
        self.assertIn("Jobsite jobs: 1 new job", one)
        self.assertIn("Remote", one)

    def test_cli_dry_run(self):
        proc = subprocess.run(
            [
                sys.executable, str(RUNNER_PATH), "--dry-run",
                "--keyword", "data analyst",
                "--location", "Manchester",
                "--search-urls", "https://www.jobsite.co.uk/jobs/data/in-manchester",
                "--max-results", "25",
                "--title-filter", "analyst",
                "--exclude-keyword", "graduate, intern",
                "--min-salary", "60000",
                "--state-days", "14",
                "--state-file", "state.json",
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["input"], {
            "searchUrls": ["https://www.jobsite.co.uk/jobs/data/in-manchester"],
            "keyword": "data analyst",
            "location": "Manchester",
            "domain": "www.jobsite.co.uk",
            "useResidentialProxy": True,
            "proxyCountry": "GB",
            "maxResults": 25,
        })
        self.assertEqual(data["state_file"], "state.json")
        self.assertEqual(data["state_days"], 14)
        self.assertEqual(data["filters"], {
            "title_filter": "analyst",
            "location_filter": "",
            "exclude_keyword": "graduate, intern",
            "work_from_home_only": False,
            "min_salary": 60000,
        })

    def _serve(self, handler_cls):
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        return server

    def test_cli_against_mock_apify_endpoint(self):
        captured = {}
        rows = self.real_rows

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                captured["path"] = self.path
                captured["auth"] = self.headers.get("Authorization")
                captured["probe"] = self.headers.get("X-IE-Probe")
                captured["body"] = json.loads(self.rfile.read(length).decode("utf-8"))
                payload = json.dumps(rows).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        server = self._serve(Handler)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                tmp_path = pathlib.Path(tmp)
                state_path = tmp_path / "state.json"
                out_path = tmp_path / "jobs.json"
                gh_out = tmp_path / "github_output.txt"
                cmd = [
                    sys.executable, str(RUNNER_PATH),
                    "--endpoint", f"http://127.0.0.1:{server.server_port}/run",
                    "--token", "test-token",
                    "--keyword", "python",
                    "--location", "London",
                    "--max-results", "5",
                    "--state-file", str(state_path),
                    "--output", str(out_path),
                    "--github-output", str(gh_out),
                    "--probe",
                ]
                first = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True, timeout=60)
                self.assertEqual(first.returncode, 0, first.stderr)
                self.assertIn("Jobsite jobs: 5 new jobs", first.stdout)
                self.assertEqual(captured["auth"], "Bearer test-token")
                self.assertEqual(captured["probe"], "1")
                self.assertIn("/run?timeout=300", captured["path"])
                self.assertEqual(captured["body"], {
                    "searchUrls": [],
                    "keyword": "python",
                    "location": "London",
                    "domain": "www.jobsite.co.uk",
                    "useResidentialProxy": True,
                    "proxyCountry": "GB",
                    "maxResults": 5,
                })
                saved = json.loads(out_path.read_text(encoding="utf-8"))
                self.assertEqual(len(saved), 5)
                self.assertEqual(saved[0]["salary_min"], 50000)
                state = json.loads(state_path.read_text(encoding="utf-8"))
                self.assertEqual(len(state["seen"]), 5)
                gh_text = gh_out.read_text(encoding="utf-8")
                self.assertIn("count=5\n", gh_text)
                self.assertIn("output_path=", gh_text)
                self.assertIn("digest<<JOBSITE_EOF", gh_text)
                second = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True, timeout=60)
                self.assertEqual(second.returncode, 0, second.stderr)
                self.assertIn("Jobsite jobs: 0 new jobs", second.stdout)
                self.assertEqual(json.loads(out_path.read_text(encoding="utf-8")), [])
        finally:
            server.shutdown()
            server.server_close()

    def test_cli_http_failure(self):
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                payload = b'{"error":"boom"}'
                self.send_response(500)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        server = self._serve(Handler)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                state_path = pathlib.Path(tmp) / "state.json"
                state_path.write_text('{"seen": {"keep": 1}}', encoding="utf-8")
                proc = subprocess.run(
                    [
                        sys.executable, str(RUNNER_PATH),
                        "--endpoint", f"http://127.0.0.1:{server.server_port}/run",
                        "--token", "test-token",
                        "--state-file", str(state_path),
                        "--output", str(pathlib.Path(tmp) / "jobs.json"),
                    ],
                    cwd=ROOT,
                    text=True,
                    capture_output=True,
                    timeout=60,
                )
                self.assertEqual(proc.returncode, 1)
                self.assertIn("HTTP 500", proc.stderr)
                self.assertEqual(state_path.read_text(encoding="utf-8"), '{"seen": {"keep": 1}}')
        finally:
            server.shutdown()
            server.server_close()

    def test_committed_real_run_and_snapshot(self):
        rows = self.real_rows
        self.assertEqual(len(rows), 5)
        self.assertEqual([row["job_id"] for row in rows], ["108475839", "108475328", "108471837", "108466793", "108476205"])
        self.assertEqual(rows[0]["salary"], "Negotiable")
        self.assertEqual(rows[1]["salary"], "£120000 - £140000 per annum + benefits")
        self.assertEqual(rows[1]["posted"], "2026-12-17T09:11:10.24Z")
        self.assertTrue(rows[1]["url"].startswith("https://www.jobsite.co.uk/job/"))
        self.assertEqual(rows[3]["salary"], "£90000 - £120000 per annum + benefits")
        inp = json.loads((ROOT / "examples" / "input-real-run.json").read_text(encoding="utf-8"))
        self.assertEqual(inp, {"keyword": "python", "location": "London", "maxResults": 5})
        snapshot = json.loads((ROOT / "data" / "actor.json").read_text(encoding="utf-8"))
        self.assertEqual(snapshot["actor"], "benthepythondev/jobsite-scraper")
        self.assertEqual(snapshot["actor_id"], "BxJ4F8cYdhlCbyhgu")
        self.assertEqual(snapshot["store_url"], ACTOR_URL)
        prices = {row["event"]: row["price_usd"] for row in snapshot["pricing_events"]}
        self.assertEqual(prices, {"apify-actor-start": 5e-05, "apify-default-dataset-item": 0.003})
        self.assertIsNone(snapshot["upcoming_pricing"])

    def test_docs_and_metadata(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for needle in (
            "Jobsite UK Job Watch", "Import from File", "Authorization: Bearer", "GitHub Action",
            "How salary parsing works", "How the 30-day dedupe works", "Cost", "Data source, terms",
            "Compared with other Jobsite tools", "FAQ", "Attribution", "Powered by https://apify.com/benthepythondev/jobsite-scraper",
            "220 working days", "robots.txt", "Terms and Conditions",
        ):
            self.assertIn(needle, readme)
        research = (ROOT / "docs" / "listing-research.md").read_text(encoding="utf-8")
        for needle in ("# Listing research:", "Date: 2026-12-17", "## Search terms", "## Rivals", "## Applied", "## Feature baseline", "## AI search (GEO/AEO)", "## Rank after live"):
            self.assertIn(needle, research)
        plan = (ROOT / "docs" / "launch-plan.md").read_text(encoding="utf-8")
        for needle in ("# Launch week:", "Date: 2026-12-17", "## Day 1", "## Day 2-3", "## Day 4-7", "## Measure"):
            self.assertIn(needle, plan)
        action = (ROOT / "action.yml").read_text(encoding="utf-8")
        for name in (
            "apify_token", "keyword", "location", "search_urls", "domain", "max_results", "title_filter",
            "location_filter", "exclude_keyword", "work_from_home_only", "min_salary", "state_days",
            "state_file", "output_path", "JOBSITE_KEYWORD", "JOBSITE_MIN_SALARY", "github.action_path",
            "using: composite",
        ):
            self.assertIn(name, action)
        llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
        self.assertIn("Jobsite UK Job Watch", llms)
        self.assertIn(ACTOR_URL, llms)
        self.assertIn("MIT License", (ROOT / "LICENSE").read_text(encoding="utf-8"))

    def test_prohibited_links_and_dashes(self):
        prohibited = ("github.io", "stripe.com", "gumroad.com", "rapidapi.com", "paypal.com", "lemonsqueezy", "apify_api_")
        for path in ROOT.rglob("*"):
            if not path.is_file() or ".git" in path.parts or "__pycache__" in path.parts or "tests" in path.parts:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for bad in prohibited:
                self.assertNotIn(bad, text.lower(), f"prohibited {bad!r} in {path.relative_to(ROOT)}")
            if path.suffix != ".json":
                self.assertNotIn("\u2014", text, f"em dash in {path.relative_to(ROOT)}")
                self.assertNotIn("\u2013", text, f"en dash in {path.relative_to(ROOT)}")


if __name__ == "__main__":
    unittest.main()
