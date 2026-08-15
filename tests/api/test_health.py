def test_health_returns_200_with_status_ok(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"


def test_health_db_row_counts_contains_all_10_sprint1_tables(client):
    r = client.get("/api/v1/health")
    body = r.json()
    sprint1_tables = {
        "companies",
        "profitandloss",
        "balancesheet",
        "cashflow",
        "analysis",
        "documents",
        "prosandcons",
        "sectors",
        "stock_prices",
    }
    assert sprint1_tables.issubset(set(body["db_row_counts"].keys()))
    assert body["db_row_counts"]["companies"] == 92


def test_health_has_uptime_and_version(client):
    r = client.get("/api/v1/health")
    body = r.json()
    assert isinstance(body["uptime_seconds"], (int, float))
    assert body["uptime_seconds"] >= 0
    assert isinstance(body["version"], str) and body["version"]
