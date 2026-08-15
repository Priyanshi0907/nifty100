def test_screener_min_roe_returns_only_qualifying_companies(client):
    r = client.get("/api/v1/screener", params={"min_roe": "15"})
    assert r.status_code == 200
    body = r.json()
    assert len(body) > 0
    assert all(row["return_on_equity_pct"] >= 15 for row in body)


def test_screener_invalid_parameter_returns_400(client):
    r = client.get("/api/v1/screener", params={"min_roe": "not-a-number"})
    assert r.status_code == 400


def test_screener_unknown_sector_returns_400(client):
    r = client.get("/api/v1/screener", params={"sector": "Not A Real Sector"})
    assert r.status_code == 400


def test_screener_combined_filters(client):
    r = client.get("/api/v1/screener", params={"min_roe": "15", "max_de": "1"})
    body = r.json()
    assert len(body) > 0
    for row in body:
        # D/E filter is skipped for Financials (documented sector convention)
        if row["broad_sector"] != "Financials":
            assert row["debt_to_equity"] <= 1
        assert row["return_on_equity_pct"] >= 15


def test_screener_results_sorted_by_composite_score_descending(client):
    r = client.get("/api/v1/screener", params={"min_roe": "10"})
    scores = [row["screener_composite_score"] for row in r.json()]
    assert scores == sorted(scores, reverse=True)


def test_screener_no_filters_returns_all_92(client):
    r = client.get("/api/v1/screener")
    assert len(r.json()) == 92


def test_screener_sector_filter_narrows_results(client):
    r = client.get("/api/v1/screener", params={"sector": "Information Technology"})
    body = r.json()
    assert len(body) > 0
    assert all(row["broad_sector"] == "Information Technology" for row in body)


def test_screener_api_results_match_screener_output_xlsx():
    """Integration check (Day 42): the API's Quality Compounder-style
    filter set should agree with the pre-generated screener_output.xlsx
    Quality Compounder sheet on company membership."""
    import sys
    from pathlib import Path

    import openpyxl

    SRC_API = Path(__file__).resolve().parents[2] / "src" / "api"
    if str(SRC_API) not in sys.path:
        sys.path.insert(0, str(SRC_API))
    from fastapi.testclient import TestClient
    from main import app

    client = TestClient(app)
    r = client.get(
        "/api/v1/screener",
        params={"min_roe": "15", "max_de": "1.0", "min_fcf": "0", "min_rev_cagr_5yr": "10"},
    )
    api_ids = {row["company_id"] for row in r.json()}

    xlsx_path = Path(__file__).resolve().parents[2] / "output" / "screener_output.xlsx"
    wb = openpyxl.load_workbook(xlsx_path)
    ws = wb["Quality Compounder"]
    header = [c.value for c in ws[1]]
    id_col = header.index("company_id")
    xlsx_ids = {row[id_col].value for row in ws.iter_rows(min_row=2) if row[id_col].value}

    assert api_ids == xlsx_ids
