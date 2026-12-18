#!/usr/bin/env python3
"""Run the Jobsite Scraper Apify Actor and save new UK job rows plus a digest.

Standard library only. Used by the GitHub Action and usable as a CLI.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime

DEFAULT_ENDPOINT = (
    "https://api.apify.com/v2/acts/"
    "benthepythondev~jobsite-scraper/run-sync-get-dataset-items"
)
ACTOR_URL = "https://apify.com/benthepythondev/jobsite-scraper"
DEFAULT_KEYWORD = "python"
DEFAULT_LOCATION = "London"
DEFAULT_DOMAIN = "www.jobsite.co.uk"
DEFAULT_MAX_RESULTS = 10
DEFAULT_STATE_DAYS = 30
DAY_MS = 24 * 60 * 60 * 1000
ANNUAL_FACTORS = {"year": 1, "month": 12, "week": 52, "day": 220, "hour": 1760}
AMOUNT_RE = r"\d[\d,]*(?:\.\d+)?"
RANGE_RE = re.compile(
    rf"(?:(?:from|between)\s+)?(?:£|\$|€|gbp|usd|eur)?\s*({AMOUNT_RE})\s*(k)?\s*(?:-|to)\s*"
    rf"(?:£|\$|€|gbp|usd|eur)?\s*({AMOUNT_RE})\s*(k)?",
    re.I,
)
SINGLE_RE = re.compile(
    rf"(?:(up\s*to|from|around|circa|approx(?:\.|imately)?)\s+)?(?:£|\$|€|gbp|usd|eur)?\s*({AMOUNT_RE})\s*(k)?",
    re.I,
)
PERIOD_PATTERNS = (
    ("day", re.compile(r"\bper\s*day\b|/\s*day\b|\ba\s*day\b|\bdaily\b|\bday\s*rate\b", re.I)),
    ("year", re.compile(r"\bper\s*annum\b|\bper\s*year\b|/\s*year\b|\ba\s*year\b|\bannum\b|\byearly\b|\bannual(?:ly)?\b", re.I)),
    ("hour", re.compile(r"\bper\s*hour\b|/\s*hour\b|\ban?\s*hour\b|\bhourly\b", re.I)),
    ("month", re.compile(r"\bper\s*month\b|/\s*month\b|\ba\s*month\b|\bmonthly\b", re.I)),
    ("week", re.compile(r"\bper\s*week\b|/\s*week\b|\ba\s*week\b|\bweekly\b", re.I)),
)


def env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise SystemExit(f"{name} must be an integer, got {raw!r}") from exc


def clean(value: object) -> str:
    if value is None:
        return ""
    return str(value).strip()


def split_list(value: object, *, label: str, limit: int = 20) -> list[str]:
    if isinstance(value, (list, tuple)):
        parts = [clean(item) for item in value]
    else:
        parts = [part.strip() for part in str(value or "").split(",")]
    items: list[str] = []
    for part in parts:
        if not part:
            continue
        if part.lower() not in [item.lower() for item in items]:
            items.append(part)
    if len(items) > limit:
        raise ValueError(f"{label} accepts at most {limit} entries per run")
    return items


def parse_bool(value: object, name: str) -> bool:
    if isinstance(value, bool):
        return value
    text = clean(value).lower()
    if text in ("1", "true", "yes", "on"):
        return True
    if text in ("0", "false", "no", "off", ""):
        return False
    raise ValueError(f"{name} must be true or false")


def build_input(
    *,
    keyword: object = DEFAULT_KEYWORD,
    location: object = DEFAULT_LOCATION,
    search_urls: object = "",
    domain: object = DEFAULT_DOMAIN,
    max_results: object = DEFAULT_MAX_RESULTS,
    use_residential_proxy: object = True,
    proxy_country: object = "GB",
) -> dict:
    keyword_text = clean(keyword)
    location_text = clean(location)
    domain_text = clean(domain) or DEFAULT_DOMAIN
    url_list = split_list(search_urls, label="search_urls")
    for url in url_list:
        if not url.startswith(("http://", "https://")):
            raise ValueError("each search_urls entry must start with http:// or https://")
    if keyword_text and len(keyword_text) > 200:
        raise ValueError("keyword must be 200 characters or fewer")
    if len(location_text) > 120:
        raise ValueError("location must be 120 characters or fewer")
    if len(domain_text) > 120:
        raise ValueError("domain must be 120 characters or fewer")
    if not keyword_text and not url_list:
        raise ValueError("keyword or search_urls must contain at least one Jobsite target")
    if isinstance(max_results, bool):
        raise ValueError("max_results must be an integer between 1 and 2000")
    try:
        limit = int(max_results)
    except (TypeError, ValueError) as exc:
        raise ValueError("max_results must be an integer between 1 and 2000") from exc
    if not 1 <= limit <= 2000:
        raise ValueError("max_results must be between 1 and 2000")
    proxy = parse_bool(use_residential_proxy, "use_residential_proxy")
    country = clean(proxy_country).upper() or "GB"
    if len(country) != 2 or not country.isalpha():
        raise ValueError("proxy_country must be a two-letter country code such as GB")
    return {
        "searchUrls": url_list,
        "keyword": keyword_text,
        "location": location_text,
        "domain": domain_text,
        "useResidentialProxy": proxy,
        "proxyCountry": country,
        "maxResults": limit,
    }


def build_filters(
    *,
    title_filter: object = "",
    location_filter: object = "",
    exclude_keyword: object = "",
    work_from_home_only: object = False,
    min_salary: object = 0,
) -> dict:
    if isinstance(min_salary, bool):
        raise ValueError("min_salary must be a number of 0 or more")
    try:
        salary_floor = float(min_salary or 0)
    except (TypeError, ValueError) as exc:
        raise ValueError("min_salary must be a number of 0 or more") from exc
    if salary_floor < 0:
        raise ValueError("min_salary must be 0 or more")
    return {
        "title_filter": clean(title_filter),
        "location_filter": clean(location_filter),
        "exclude_keyword": ", ".join(split_list(exclude_keyword, label="exclude_keyword")),
        "work_from_home_only": parse_bool(work_from_home_only, "work_from_home_only"),
        "min_salary": int(salary_floor) if salary_floor.is_integer() else salary_floor,
    }


def _amount(number_text: str, thousands: str | None) -> int | None:
    try:
        value = float(number_text.replace(",", ""))
    except ValueError:
        return None
    if thousands:
        value *= 1000
    return int(round(value))


def parse_salary(raw: object) -> dict:
    """Parse a Jobsite salary string into numbers and an annualized estimate."""
    text = clean(raw)
    out = {
        "salary_min": None,
        "salary_max": None,
        "salary_period": "",
        "salary_currency": "",
        "salary_annual_min": None,
        "salary_annual_max": None,
    }
    if not text or not re.search(r"\d", text):
        return out
    normalised = text.replace("\u2013", "-").replace("\u2014", "-")
    low = normalised.lower()
    if "£" in normalised or re.search(r"\bgbp\b", low):
        currency = "GBP"
    elif "$" in normalised or re.search(r"\busd\b", low):
        currency = "USD"
    elif "€" in normalised or re.search(r"\beur\b", low):
        currency = "EUR"
    else:
        currency = ""
    period = "year"
    for name, pattern in PERIOD_PATTERNS:
        if pattern.search(low):
            period = name
            break
    low_floor = None
    high_floor = None
    range_match = RANGE_RE.search(low)
    if range_match:
        low_floor = _amount(range_match.group(1), range_match.group(2))
        high_floor = _amount(range_match.group(3), range_match.group(4))
        if range_match.group(2) and not range_match.group(4) and high_floor is not None and high_floor < 1000:
            high_floor *= 1000
    else:
        single = SINGLE_RE.search(low)
        if single:
            value = _amount(single.group(2), single.group(3))
            prefix = (single.group(1) or "").strip().lower()
            if prefix.startswith("up"):
                low_floor, high_floor = None, value
            elif prefix.startswith("from"):
                low_floor, high_floor = value, None
            else:
                low_floor = high_floor = value
    factor = ANNUAL_FACTORS.get(period, 1)
    out.update({
        "salary_min": low_floor,
        "salary_max": high_floor,
        "salary_period": period if (low_floor is not None or high_floor is not None) else "",
        "salary_currency": currency,
        "salary_annual_min": None if low_floor is None else int(round(low_floor * factor)),
        "salary_annual_max": None if high_floor is None else int(round(high_floor * factor)),
    })
    return out


def normalize_job(row: dict) -> dict:
    posted = clean(row.get("posted"))
    job_id = clean(row.get("job_id")) or clean(row.get("url")) or clean(row.get("title"))
    salary_text = clean(row.get("salary"))
    salary = parse_salary(salary_text)
    return {
        "job_id": job_id,
        "title": clean(row.get("title")) or "Untitled job",
        "company": clean(row.get("company")),
        "location": clean(row.get("location")),
        "url": clean(row.get("url")),
        "posted": posted,
        "posted_date": posted[:10] if re.match(r"^\d{4}-\d{2}-\d{2}", posted) else "",
        "work_from_home": row.get("work_from_home") is True or str(row.get("work_from_home")).lower() == "true",
        "salary": salary_text,
        "salary_min": salary["salary_min"],
        "salary_max": salary["salary_max"],
        "salary_period": salary["salary_period"],
        "salary_currency": salary["salary_currency"],
        "salary_annual_min": salary["salary_annual_min"],
        "salary_annual_max": salary["salary_annual_max"],
        "company_logo": clean(row.get("company_logo")),
        "company_url": clean(row.get("company_url")),
        "search": clean(row.get("search")),
        "source": "jobsite",
    }


def _posted_ms(value: object) -> int:
    text = clean(value)
    if not text:
        return 0
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return 0
    return int(parsed.timestamp() * 1000)


def job_sort_key(job: dict) -> tuple:
    return (-_posted_ms(job.get("posted")), job["title"].lower(), job["job_id"])


def parse_jobs(response: object) -> list[dict]:
    """Accept the dataset JSON array, a single item, or a wrapped data object."""
    rows: object = response
    if isinstance(response, dict) and isinstance(response.get("data"), list):
        rows = response["data"]
    if isinstance(response, dict) and isinstance(response.get("items"), list):
        rows = response["items"]
    if isinstance(rows, dict):
        rows = [rows]
    if not isinstance(rows, list):
        return []
    jobs: list[dict] = []
    seen: set[str] = set()
    for row in rows:
        if not isinstance(row, dict) or row.get("status") == "no_results":
            continue
        if not (row.get("job_id") or row.get("url") or row.get("title")):
            continue
        job = normalize_job(row)
        key = job["job_id"].lower()
        if not key or key in seen:
            continue
        seen.add(key)
        jobs.append(job)
    jobs.sort(key=job_sort_key)
    return jobs


def filter_jobs(
    jobs: list[dict],
    *,
    title_filter: object = "",
    location_filter: object = "",
    exclude_keyword: object = "",
    work_from_home_only: object = False,
    min_salary: object = 0,
) -> list[dict]:
    title = clean(title_filter).lower()
    location = clean(location_filter).lower()
    excludes = [term.lower() for term in split_list(exclude_keyword, label="exclude_keyword")]
    remote_only = parse_bool(work_from_home_only, "work_from_home_only")
    try:
        salary_floor = float(min_salary or 0)
    except (TypeError, ValueError) as exc:
        raise ValueError("min_salary must be a number of 0 or more") from exc
    if salary_floor < 0:
        raise ValueError("min_salary must be 0 or more")
    out = []
    for job in jobs:
        if title and title not in job["title"].lower():
            continue
        if location and location not in job["location"].lower():
            continue
        if remote_only and not job["work_from_home"]:
            continue
        if excludes:
            haystack = " ".join(job[key] for key in ("title", "company", "location")).lower()
            if any(term in haystack for term in excludes):
                continue
        if salary_floor > 0:
            top = job.get("salary_annual_max")
            if top is None:
                top = job.get("salary_annual_min")
            if top is None or top < salary_floor:
                continue
        out.append(job)
    return out


def load_state(path: object) -> dict:
    text = clean(path)
    if not text:
        return {"seen": {}}
    state_path = pathlib.Path(text)
    if not state_path.is_file():
        return {"seen": {}}
    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return {"seen": {}}
    seen = data.get("seen") if isinstance(data, dict) else None
    if not isinstance(seen, dict):
        return {"seen": {}}
    return {"seen": {str(key): value for key, value in seen.items() if isinstance(value, (int, float))}}


def filter_new(jobs: list[dict], state: dict, *, now_ms: int | None = None, days: int = DEFAULT_STATE_DAYS) -> tuple[list[dict], dict]:
    now = int(now_ms if now_ms is not None else datetime.now().timestamp() * 1000)
    cutoff = now - int(days) * DAY_MS
    seen = {
        str(key): int(value)
        for key, value in (state.get("seen") or {}).items()
        if isinstance(value, (int, float)) and value >= cutoff
    }
    fresh = []
    for job in jobs:
        key = job["job_id"].lower()
        if not key or key in seen:
            continue
        seen[key] = now
        fresh.append(job)
    return fresh, {"seen": seen}


def save_state(path: object, state: dict) -> None:
    text = clean(path)
    if not text:
        return
    state_path = pathlib.Path(text)
    if state_path.parent and not state_path.parent.exists():
        state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def format_digest(jobs: list[dict]) -> str:
    if not jobs:
        return "Jobsite jobs: 0 new jobs"
    lines = []
    for index, job in enumerate(jobs, start=1):
        meta = " | ".join(
            part
            for part in (
                job.get("company"),
                job.get("location"),
                job.get("salary"),
                "Remote" if job.get("work_from_home") else "",
            )
            if part
        )
        lines.append(f"{index}. {job.get('title') or 'Untitled job'}\n{meta}\n{job.get('url') or ''}")
    plural = "job" if len(jobs) == 1 else "jobs"
    return (
        f"Jobsite jobs: {len(jobs)} new {plural}\n\n"
        + "\n\n".join(lines)
        + f"\n\nPowered by {ACTOR_URL}"
    )


def request_jobs(endpoint: str, payload: dict, token: str, *, probe: bool = False, timeout: int = 300) -> object:
    url = f"{endpoint}?timeout={timeout}&format=json&clean=true"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "User-Agent": "jobsite-scraper-n8n-workflow/1.0",
    }
    if probe:
        headers["X-IE-Probe"] = "1"
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout + 30) as response:
            body = response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:500]
        raise RuntimeError(f"Apify Actor request failed with HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Apify Actor request failed: {exc.reason}") from exc
    try:
        return json.loads(body) if body.strip() else []
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Apify Actor returned non-JSON output: {body[:200]}") from exc


def write_github_output(path: str, outputs: dict[str, str]) -> None:
    with open(path, "a", encoding="utf-8") as handle:
        for key, value in outputs.items():
            if "\n" in value:
                handle.write(f"{key}<<JOBSITE_EOF\n{value}\nJOBSITE_EOF\n")
            else:
                handle.write(f"{key}={value}\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the Jobsite Scraper Actor and save new UK job rows.")
    parser.add_argument("--token", default=os.environ.get("APIFY_TOKEN") or os.environ.get("JOBSITE_APIFY_TOKEN"))
    parser.add_argument("--keyword", default=os.environ.get("JOBSITE_KEYWORD", DEFAULT_KEYWORD))
    parser.add_argument("--location", default=os.environ.get("JOBSITE_LOCATION", DEFAULT_LOCATION))
    parser.add_argument("--search-urls", default=os.environ.get("JOBSITE_SEARCH_URLS", ""))
    parser.add_argument("--domain", default=os.environ.get("JOBSITE_DOMAIN", DEFAULT_DOMAIN))
    parser.add_argument("--max-results", type=int, default=env_int("JOBSITE_MAX_RESULTS", DEFAULT_MAX_RESULTS))
    parser.add_argument("--title-filter", default=os.environ.get("JOBSITE_TITLE_FILTER", ""))
    parser.add_argument("--location-filter", default=os.environ.get("JOBSITE_LOCATION_FILTER", ""))
    parser.add_argument("--exclude-keyword", default=os.environ.get("JOBSITE_EXCLUDE_KEYWORD", ""))
    parser.add_argument(
        "--work-from-home-only",
        action="store_true",
        default=env_bool("JOBSITE_WORK_FROM_HOME_ONLY", False),
    )
    parser.add_argument("--min-salary", default=os.environ.get("JOBSITE_MIN_SALARY", "0"))
    parser.add_argument("--state-days", type=int, default=env_int("JOBSITE_STATE_DAYS", DEFAULT_STATE_DAYS))
    parser.add_argument("--state-file", default=os.environ.get("JOBSITE_STATE_FILE", ""))
    parser.add_argument("--output", default=os.environ.get("JOBSITE_OUTPUT_PATH", "jobsite-jobs.json"))
    parser.add_argument("--github-output", default="")
    parser.add_argument("--endpoint", default=os.environ.get("JOBSITE_ENDPOINT", DEFAULT_ENDPOINT))
    parser.add_argument("--probe", action="store_true", help="Add the X-IE-Probe header for live QA checks")
    parser.add_argument("--dry-run", action="store_true", help="Print the Actor input and exit without a request")
    args = parser.parse_args(argv)

    try:
        payload = build_input(
            keyword=args.keyword,
            location=args.location,
            search_urls=args.search_urls,
            domain=args.domain,
            max_results=args.max_results,
        )
        filters = build_filters(
            title_filter=args.title_filter,
            location_filter=args.location_filter,
            exclude_keyword=args.exclude_keyword,
            work_from_home_only=args.work_from_home_only,
            min_salary=args.min_salary,
        )
        if not 1 <= args.state_days <= 3650:
            raise ValueError("state_days must be between 1 and 3650")
    except ValueError as exc:
        print(f"Invalid input: {exc}", file=sys.stderr)
        return 2

    if args.dry_run:
        print(json.dumps({
            "endpoint": args.endpoint,
            "input": payload,
            "state_file": args.state_file,
            "state_days": args.state_days,
            "filters": filters,
        }, indent=2))
        return 0

    if not args.token:
        print("Set APIFY_TOKEN or pass --token", file=sys.stderr)
        return 2

    try:
        response = request_jobs(args.endpoint, payload, args.token, probe=args.probe)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    jobs = filter_jobs(parse_jobs(response), **filters)
    if args.state_file:
        jobs, state = filter_new(jobs, load_state(args.state_file), days=args.state_days)
        save_state(args.state_file, state)
    digest = format_digest(jobs)
    output_path = pathlib.Path(args.output)
    if output_path.parent and not output_path.parent.exists():
        output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(jobs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(digest)
    print(f"\nSaved {len(jobs)} job rows to {output_path}")
    if args.github_output:
        write_github_output(
            args.github_output,
            {"count": str(len(jobs)), "digest": digest, "output_path": str(output_path)},
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
