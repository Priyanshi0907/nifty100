def test_peer_group_it_services(client):
    r = client.get("/api/v1/peers/IT Services")
    assert r.status_code == 200
    body = r.json()
    assert body["peer_group_name"] == "IT Services"
    assert body["company_count"] > 0
    assert any(c["is_benchmark"] for c in body["companies"])


def test_peer_group_unknown_returns_404(client):
    r = client.get("/api/v1/peers/NotAGroup")
    assert r.status_code == 404


def test_peer_group_highest_roe_has_highest_roe_percentile(client):
    """Within the IT Services peer group, the company with the highest
    raw ROE should also carry the highest ROE percentile rank."""
    r = client.get("/api/v1/peers/IT Services")
    companies = r.json()["companies"]

    best_value, best_pct = None, None
    for c in companies:
        for p in c["percentiles"]:
            if p["metric"] == "return_on_equity_pct" and (best_value is None or p["value"] > best_value):
                best_value, best_pct = p["value"], p["percentile_rank"]

    assert best_pct is not None
    all_roe_pcts = [
        p["percentile_rank"] for c in companies for p in c["percentiles"] if p["metric"] == "return_on_equity_pct"
    ]
    assert best_pct == max(all_roe_pcts)


def test_peers_compare_known_company(client):
    r = client.get("/api/v1/companies/TCS/peers/compare")
    assert r.status_code == 200
    body = r.json()
    assert body["company_id"] == "TCS"
    assert len(body["axes"]) == 8
    assert len(body["company_values"]) == 8


def test_peers_compare_unknown_ticker_404(client):
    r = client.get("/api/v1/companies/INVALID/peers/compare")
    assert r.status_code == 404


def test_market_cap_history_for_tcs(client):
    r = client.get("/api/v1/market-cap/TCS")
    assert r.status_code == 200
    body = r.json()
    assert body["simulated_data"] is True
    assert len(body["history"]) > 0


def test_market_cap_unknown_ticker_404(client):
    r = client.get("/api/v1/market-cap/INVALID")
    assert r.status_code == 404


def test_portfolio_stats_has_percentile_columns(client):
    r = client.get("/api/v1/portfolio/stats")
    assert r.status_code == 200
    body = r.json()
    assert len(body) > 0
    for col in ["metric", "P10", "P25", "P50", "P75", "P90", "Mean", "Std"]:
        assert col in body[0]
