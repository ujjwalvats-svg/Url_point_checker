# URL Endpoint Parity Checker

Check whether a list of live source URLs (e.g. a competitor or legacy site)
have equivalent endpoints on your own site. Produces a self-contained
HTML report with PASS/FAIL status per URL.

## How it works

1. Reads source URLs from a `.txt` (one URL per line) or `.csv` (with a
   `url` column) file.
2. For each source URL, swaps the scheme+host for the value of
   `TARGET_BASE_URL`, keeping the path, query, and fragment identical.
   - Example: `https://bblunt.com/collections/shampoo` →
     `https://oursite.com/collections/shampoo`
3. Fetches the derived target URL concurrently via a thread pool.
4. Marks each URL **PASS** only if:
   - HTTP status is `200`, **and**
   - No soft-404 keyword is found in `<title>` or `<h1>` of an HTML
     response.
5. Writes an HTML report (`report.html`) with summary counts, a filter
   toggle (All / Pass / Fail), and color-coded rows.

## Install

```bash
cd url-endpoint-checker
pip install -r requirements.txt
```

Python 3.10+ recommended.

## Usage

```bash
TARGET_BASE_URL=https://oursite.com \
python checker.py --input sample_urls.txt --output report.html
```

### Flags

| Flag | Default | Description |
|------|---------|-------------|
| `--input`, `-i` | required | Path to `.txt` or `.csv` input. |
| `--output`, `-o` | `report.html` | HTML report destination. |
| `--workers`, `-w` | `10` | Concurrent request workers. |
| `--timeout`, `-t` | `15` | Per-request timeout in seconds. |

### Environment variables

| Variable | Required | Description |
|----------|----------|-------------|
| `TARGET_BASE_URL` | yes | Base URL of your site (e.g. `https://oursite.com`). |
| `SOFT_404_KEYWORDS` | no | Comma-separated phrases used to detect soft-404s. Defaults: `page not found, not found, 404, does not exist, sorry, this page`. |

### Exit codes

| Code | Meaning |
|------|---------|
| `0` | All URLs passed. |
| `1` | At least one URL failed. |
| `2` | Configuration error (missing env var, bad input file, etc.). |

## Input formats

**`.txt`** (one URL per line, `#` comments and blank lines ignored):
```
# Product category pages
https://bblunt.com/collections/shampoo
https://bblunt.com/collections/conditioner
```

**`.csv`** (must have a `url` column; other columns are ignored):
```csv
url,notes
https://bblunt.com/collections/shampoo,category
https://bblunt.com/products/hair-serum,pdp
```

## Example

```bash
TARGET_BASE_URL=https://example.com \
python checker.py -i sample_urls.txt -o report.html -w 20 -t 10
```

Open `report.html` in a browser to view results.

## Dashboard

A Flask web UI is also available as an alternative to the CLI. Instead of an
input file, you paste URLs into a form and watch the report render in-page.
Every run is persisted to a local SQLite database and listed under "Report
history" so you can revisit past results.

```bash
pip install -r requirements.txt
python app.py
```

Open <http://localhost:5000>. The dashboard binds to `0.0.0.0:5000`. Runs are
stored in `checker.db` in the project directory; the database and its tables
are created automatically on first launch.

### Starting a run

The dashboard form has three fields:

| Field | Description |
|-------|-------------|
| **Source URL** | Your site / origin base (e.g. `https://bblunt.com`). Recorded with the run and used to flag pasted URLs that don't belong to this origin. |
| **Target URL** | The site to check against (e.g. `https://oursite.com`). Each pasted URL's path/query/fragment is remapped onto this host. |
| **URLs to check** | One full URL per line. Blank lines and lines starting with `#` are ignored. |

Both base URLs must be valid `http(s)` URLs and at least one URL must be
pasted, or the form is re-rendered with validation errors.

### How a run progresses

1. Submitting the form creates a run and kicks off the checks in a **background
   thread**, then redirects you to the run page (`/runs/<id>`).
2. While the run is `pending` or `running`, the page **auto-refreshes every 3
   seconds** (via an HTML meta refresh) and shows a "checks are running" banner.
3. When the run finishes, the page shows the same PASS/FAIL summary cards and
   filterable, color-coded results table as the CLI report.

Runs use fixed settings: **10 workers**, a **15s timeout**, and the default
soft-404 keywords. (Use the CLI if you need to tune workers, timeout, or
keywords.)

### Run statuses

| Status | Meaning |
|--------|---------|
| `pending` | Created but not yet started. |
| `running` | Checks are in progress. |
| `done` | Completed; results and pass/fail counts are available. |
| `error` | The background job raised an exception; the run page shows the traceback. |

### Mismatch warning

If any pasted URL does not start with the run's **Source URL**, the completed
run page shows a note with the count. Those URLs are still checked against the
target host — the note is informational only.

### Report history

The dashboard home page lists recent runs (most recent first) with their
source → target, status, and pass/fail counts. Each run links to its full
report, and a **Delete** button removes a run and its stored results.

### Routes

| Route | Method | Purpose |
|-------|--------|---------|
| `/` | GET | Dashboard: new-run form + report history. |
| `/runs` | POST | Create and start a run. |
| `/runs/<id>` | GET | View a single run (auto-refreshes until done). |
| `/runs/<id>/delete` | POST | Delete a run and its results. |

## Project layout

```
url-endpoint-checker/
├── app.py                       # Flask dashboard entrypoint
├── checker.py                   # CLI entrypoint
├── core.py                      # parse, URL map, HTTP + soft-404 check
├── db.py                        # SQLite helpers (history)
├── jobs.py                      # background thread runner
├── report.py                    # HTML report rendering (CLI)
├── templates/
│   ├── base.html.j2             # dashboard layout
│   ├── dashboard.html.j2        # form + history list
│   ├── run.html.j2              # single-run page (auto-refresh + report)
│   ├── _report_partial.html.j2  # shared summary + table partial
│   └── report.html.j2           # self-contained CLI HTML report
├── requirements.txt
├── sample_urls.txt
├── checker.db                   # created on first dashboard run
└── README.md
```
