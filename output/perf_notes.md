# Performance & Integration Notes — Sprint 6, Day 43

## Load test — 10 concurrent screener API calls

Command: 10 threads hitting `GET /api/v1/screener?min_roe=10` simultaneously
against a real `uvicorn` process (not TestClient).

**First run (before fix): 9/10 requests failed with HTTP 500.**

Root cause: `src/api/api_db.py`'s `get_db()` dependency opened each
SQLite connection with the default `check_same_thread=True`. FastAPI
runs sync dependencies and sync endpoint functions in a worker
threadpool, and a generator dependency's `__enter__` (where the
connection is created) is not guaranteed to run in the same
threadpool thread as the endpoint function that goes on to use it.
Under concurrency, sqlite3 raised
`ProgrammingError: SQLite objects created in a thread can only be
used in that same thread they were created in` almost every time.

**Fix:** `sqlite3.connect(DB_PATH, check_same_thread=False)`. Each
request still gets its own fresh connection, opened and closed within
that single request's lifecycle by `get_db()` — this doesn't
introduce cross-request connection sharing, it only relaxes sqlite3's
same-thread check for a connection's own request.

**After fix: 10/10 requests succeeded.** Total wall time for all 10
concurrent calls: ~1.4s (target: all 10 complete within 10 seconds —
met with large margin). Individual call latency: ~1.1-1.4s each
(screener is the heaviest endpoint — it builds the full 92-company
snapshot and recomputes the composite score on every call; see
"Future optimisation" below).

## Dashboard performance — Company Profile screen, 5 tickers

Re-verified from Sprint 4 (Day 27): still under 3 seconds per ticker
on this machine (Streamlit AppTest harness, `tests/dashboard/`).

## API — Company Profile-equivalent call pattern, 5 tickers

Simulated the profile screen's read pattern via 3 sequential API
calls per ticker (`GET /companies/{ticker}`, `GET /companies/{ticker}/ratios`,
`GET /companies/{ticker}/peers/compare`) across 5 tickers spanning
different sectors (TCS, RELIANCE, HDFCBANK, INFY, ICICIBANK):

| Ticker     | Total (3 calls) |
|------------|------------------|
| TCS        | 0.085s |
| RELIANCE   | 0.049s |
| HDFCBANK   | 0.047s |
| INFY       | 0.050s |
| ICICIBANK  | 0.046s |

All well under the 3-second Day 27/AC-08 target.

## End-to-end: Streamlit + FastAPI running simultaneously

Verified `streamlit run src/dashboard/app.py` (port 8501) and
`uvicorn src.api.main:app --port 8000` (port 8000) start without a
port conflict and both serve `200 OK` independently. The dashboard
does not currently call the API (it reads SQLite directly, per its
Sprint 4 design) — they coexist as two independent read paths onto
the same `nifty100.db` file, which SQLite supports for concurrent
readers without issue.

## SQLite indexing

Checked `sqlite_master` for existing indexes: `company_id`/`year`
composite indexes already exist on `profitandloss`, `balancesheet`,
`cashflow`, `financial_ratios`, `market_cap`, `stock_prices`, and
`documents` (added in earlier sprints — see `db/schema.sql`). No
further indexing was needed for Sprint 6's new query patterns; the
screener endpoint's latency is dominated by Python-side DataFrame
construction (loading ~1,155 `financial_ratios` rows + composite
score computation into pandas on every call), not SQLite reads.

## Future optimisation (not implemented — out of scope for Sprint 6)

The screener endpoint rebuilds the full company snapshot and
recomputes the composite score from scratch on every request
(~100-140ms per call even uncontended). For a production deployment
with higher request volume, this would benefit from an in-process
cache (e.g. recompute once per minute, or invalidate on `make ratios`
completion) rather than per-request computation. Not implemented here
since the 10-concurrent-calls-in-10-seconds gate (AC target) is met
by a wide margin as-is.
