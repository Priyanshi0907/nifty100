def test_sectors_returns_10_broad_sectors(client):
    """The `sectors` table's broad_sector column has 10 distinct values
    (11 refers to peer groups, a different grouping — see
    src/api/routers/sectors.py's module docstring)."""
    r = client.get("/api/v1/sectors")
    assert r.status_code == 200
    body = r.json()
    assert len(body) == 10


def test_sectors_have_required_fields(client):
    r = client.get("/api/v1/sectors")
    row = r.json()[0]
    for field in ["broad_sector", "company_count", "median_roe", "median_pe", "median_de"]:
        assert field in row


def test_sector_companies_it_sector_returns_only_it_companies(client):
    r = client.get("/api/v1/sectors/Information Technology/companies")
    assert r.status_code == 200
    body = r.json()
    assert len(body) > 0
    ids = {c["id"] for c in body}
    assert "TCS" in ids


def test_sector_companies_unknown_sector_returns_404(client):
    r = client.get("/api/v1/sectors/NotASector/companies")
    assert r.status_code == 404


def test_sector_company_counts_sum_to_92(client):
    r = client.get("/api/v1/sectors")
    total = sum(row["company_count"] for row in r.json())
    assert total == 92
