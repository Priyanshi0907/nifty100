import threading


def test_concurrent_requests_do_not_raise_sqlite_thread_errors(client):
    """Regression test for the Day 43 load-test bug: sqlite3 connections
    opened with the default check_same_thread=True raised
    ProgrammingError under FastAPI's threadpool when a request's
    dependency and endpoint function landed on different worker
    threads. Fixed via check_same_thread=False in api_db.get_connection().
    TestClient requests still run through the same threadpool
    machinery, so this reproduces the failure mode without needing a
    real uvicorn process."""
    results = []
    lock = threading.Lock()

    def call():
        r = client.get("/api/v1/screener", params={"min_roe": "10"})
        with lock:
            results.append(r.status_code)

    threads = [threading.Thread(target=call) for _ in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert len(results) == 10
    assert all(status == 200 for status in results), results
