"""Tests for service health, OpenAPI documentation, and frontend static serving."""


def test_health_docs_and_frontend_served(client):
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}

    openapi = client.get("/openapi.json")
    assert openapi.status_code == 200
    paths = openapi.json()["paths"]
    assert "/events" in paths
    assert "/events/{event_id}" in paths
    assert "/permissions" in paths
    assert "/permissions/{event_type}" in paths
    assert "/audit-log" in paths

    docs = client.get("/docs")
    assert docs.status_code == 200

    index = client.get("/")
    assert index.status_code == 200
    assert "Chronis Memory Timeline" in index.text

    js = client.get("/static/app.js")
    assert js.status_code == 200
