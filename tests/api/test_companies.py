def test_list_companies_returns_92_records(client):
    r = client.get("/api/v1/companies")
    assert r.status_code == 200
    assert len(r.json()) == 92


def test_list_companies_has_expected_fields(client):
    r = client.get("/api/v1/companies")
    row = r.json()[0]
    for field in ["id", "company_name", "broad_sector", "sub_sector", "roe_pct", "roce_pct"]:
        assert field in row


def test_list_companies_sector_filter(client):
    r = client.get("/api/v1/companies", params={"sector": "Financials"})
    assert r.status_code == 200
    body = r.json()
    assert len(body) > 0
    assert all(c["broad_sector"] == "Financials" for c in body)


def test_list_companies_search_filter(client):
    r = client.get("/api/v1/companies", params={"search": "TCS"})
    body = r.json()
    assert any(c["id"] == "TCS" for c in body)


def test_get_company_tcs_returns_correct_data(client):
    r = client.get("/api/v1/companies/TCS")
    assert r.status_code == 200
    body = r.json()
    assert body["id"] == "TCS"
    assert "sector" in body
    assert "latest_ratios" in body


def test_get_company_invalid_returns_404(client):
    r = client.get("/api/v1/companies/INVALID")
    assert r.status_code == 404


def test_get_pl_history_for_tcs(client):
    r = client.get("/api/v1/companies/TCS/pl")
    assert r.status_code == 200
    body = r.json()
    assert len(body) > 0
    assert "sales" in body[0]


def test_get_pl_history_invalid_ticker_404(client):
    r = client.get("/api/v1/companies/INVALID/pl")
    assert r.status_code == 404


def test_get_pl_history_year_range_filter(client):
    r = client.get("/api/v1/companies/TCS/pl", params={"from_year": "2020-03", "to_year": "2022-03"})
    body = r.json()
    assert len(body) > 0
    assert all("2020-03" <= row["year"] <= "2022-03" for row in body)


def test_get_balance_sheet_for_tcs(client):
    r = client.get("/api/v1/companies/TCS/bs")
    assert r.status_code == 200
    assert len(r.json()) > 0


def test_get_cashflow_for_tcs(client):
    r = client.get("/api/v1/companies/TCS/cashflow")
    assert r.status_code == 200
    assert len(r.json()) > 0


def test_get_ratios_full_history(client):
    r = client.get("/api/v1/companies/TCS/ratios")
    assert r.status_code == 200
    assert len(r.json()) > 1


def test_get_ratios_single_year(client):
    r = client.get("/api/v1/companies/TCS/ratios", params={"year": "2024-03"})
    body = r.json()
    assert len(body) == 1
    assert body[0]["year"] == "2024-03"


def test_get_tearsheet_returns_pdf(client):
    r = client.get("/api/v1/companies/TCS/tearsheet")
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"


def test_get_tearsheet_skipped_company_returns_404(client):
    # JIOFIN has fewer than 3 years of data and is documented as skipped
    # in output/skipped_tearsheets.csv (Sprint 5, Day 34).
    r = client.get("/api/v1/companies/JIOFIN/tearsheet")
    assert r.status_code == 404


def test_get_documents_for_tcs(client):
    r = client.get("/api/v1/companies/TCS/documents")
    assert r.status_code == 200
    body = r.json()
    assert len(body) > 0
    assert "is_url_valid" in body[0]
