# Nifty 100 Financial Intelligence Platform — Makefile
# Sprint 1, Day 01 deliverable.

.PHONY: load ratios test report nlp cashflow-intel tearsheets sector-reports portfolio dashboard valuation api clustering clean

# Run the ETL: loads all 12 source files into nifty100.db, then runs
# the 16 DQ rules and writes output/validation_failures.csv.
load:
	cd src/etl && python3 loader.py
	cd src/etl && python3 validator.py

# Sprint 2 — Ratio Engine: computes 45 KPI columns for all 92 companies,
# writes the financial_ratios table, capital_allocation.csv, and
# ratio_edge_cases.log. Requires `make load` to have been run first.
ratios:
	cd src/analytics && python3 populate_financial_ratios.py
	cd src/analytics && python3 day12_manual_spotcheck.py
	cd src/analytics && python3 day13_edge_case_log.py
	cd src/analytics && python3 day14_screener_preview.py

# Sprint 3 — Screener + Peer Engine: 6 preset screeners, peer percentile
# rankings for all 11 groups, radar charts, and both Excel exports.
# Requires `make load` and `make ratios` to have been run first.
screener:
	cd src/screener && python3 export_screener_xlsx.py
	cd src/analytics && python3 peer.py
	cd src/analytics && python3 radar_charts.py
	cd src/analytics && python3 export_peer_comparison_xlsx.py
	cd src/screener && python3 day21_review.py

# Run the full pytest suite with an HTML report.
test:
	python3 -m pytest tests/ --tb=short --html=output/pytest_report.html --self-contained-html -v
	@mkdir -p reports
	@cp output/pytest_report.html reports/pytest_report.html

# Sprint 5, Day 29-30 — NLP: parses analysis.xlsx text fields and
# auto-generates pros/cons for all 92 companies. Requires `make ratios`.
nlp:
	cd src/nlp && python3 parser.py
	cd src/nlp && python3 pros_cons_generator.py

# Sprint 5, Day 31-32 — Cash Flow Intelligence + Capital Allocation
# report. Requires `make ratios`.
cashflow-intel:
	cd src/analytics && python3 cashflow_intelligence.py

# Sprint 5, Day 33-34 — 91 company tearsheet PDFs (JIOFIN skipped —
# fewer than 3 years of P&L data; see output/skipped_tearsheets.csv).
# Requires `make ratios` and `make nlp` (pros/cons feed page 2).
tearsheets:
	cd src/reports && python3 tearsheet.py

# Sprint 5, Day 34 — 10 sector PDFs (broad_sector grouping — see
# src/reports/sector_report.py module docstring for why not 11).
sector-reports:
	cd src/reports && python3 sector_report.py

# Sprint 5, Day 35 — one-page-per-company portfolio summary PDF.
portfolio:
	cd src/reports && python3 portfolio_summary.py

# Sprint 5 — runs the full report pipeline: NLP, cash flow
# intelligence, tearsheets, sector reports, portfolio summary.
report: nlp cashflow-intel tearsheets sector-reports portfolio
	@echo "Sprint 5 report pipeline complete — see output/ and reports/."

# Sprint 4 — Valuation Module: FCF yield, sector median P/E, and
# overvaluation flags for all 92 companies. Requires `make ratios` first.
valuation:
	cd src/analytics && python3 valuation.py

# Sprint 4 — Streamlit dashboard. Runs in the foreground on
# localhost:8501 until you stop it (Ctrl+C). Requires `make load`,
# `make ratios`, `make screener`, and `make valuation` to have been
# run first (the dashboard reads their output, it doesn't compute it).
dashboard:
	streamlit run src/dashboard/app.py

# Sprint 6 — FastAPI server. Runs in the foreground on localhost:8000
# until you stop it (Ctrl+C). Requires `make load`, `make ratios`,
# `make screener`, and `make valuation` to have been run first (the
# API reads their output tables, it doesn't compute them). /docs
# serves interactive OpenAPI documentation.
api:
	cd src/api && uvicorn main:app --host 0.0.0.0 --port 8000

# Sprint 6, Day 36-37 — KMeans clustering (5 archetypes), elbow plot,
# correlation heatmap, outlier report, portfolio percentile stats.
# Requires `make ratios` first.
clustering:
	cd src/analytics && python3 clustering.py

# Remove Python cache and test artifacts (does NOT touch the database).
clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	@echo "Cleaned Python cache and test artifacts."
