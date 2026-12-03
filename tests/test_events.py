"""Tests for event CRUD, chronological ordering, filtering, pagination, and validation."""

from app.seed import seed_database


def test_create_and_fetch_event(client):
    payload = {
        "type": "note",
        "title": "Design note",
        "content": "Enforce privacy permissions in the backend service layer.",
        "timestamp": "2026-12-03T09:30:00Z",
    }
    create_res = client.post("/events", json=payload)
    assert create_res.status_code == 201
    created = create_res.json()
    assert created["id"] > 0
    assert created["user_id"] == 1
    assert created["type"] == "note"
    assert created["title"] == "Design note"

    get_res = client.get(f"/events/{created['id']}")
    assert get_res.status_code == 200
    assert get_res.json()["id"] == created["id"]
    assert get_res.json()["content"] == payload["content"]

    list_res = client.get("/events")
    assert list_res.status_code == 200
    data = list_res.json()
    assert data["total"] == 1
    assert [item["id"] for item in data["items"]] == [created["id"]]


def test_filtering_pagination_and_chronological_order(client):
    sample_events = [
        {"type": "note", "title": "Note 2", "content": "Second note", "timestamp": "2026-12-03T12:00:00Z"},
        {"type": "location", "title": "Cafe", "content": "Coffee stop", "timestamp": "2026-12-03T08:00:00Z"},
        {"type": "note", "title": "Note 1", "content": "First note", "timestamp": "2026-12-03T09:00:00Z"},
        {"type": "note", "title": "Note 3", "content": "Third note", "timestamp": "2026-12-03T15:00:00Z"},
    ]
    for ev in sample_events:
        res = client.post("/events", json=ev)
        assert res.status_code == 201

    page_1 = client.get("/events", params={"type": "note", "limit": 2, "offset": 0, "order": "asc"})
    assert page_1.status_code == 200
    p1_data = page_1.json()
    assert p1_data["total"] == 3
    assert p1_data["has_more"] is True
    assert [e["title"] for e in p1_data["items"]] == ["Note 1", "Note 2"]

    page_2 = client.get("/events", params={"type": "note", "limit": 2, "offset": 2, "order": "asc"})
    assert page_2.status_code == 200
    p2_data = page_2.json()
    assert p2_data["total"] == 3
    assert p2_data["has_more"] is False
    assert [e["title"] for e in p2_data["items"]] == ["Note 3"]


def test_delete_event_and_not_found_handling(client):
    create_res = client.post(
        "/events",
        json={"type": "conversation", "title": "Quick chat", "content": "Discussed tests."},
    )
    event_id = create_res.json()["id"]

    del_res = client.delete(f"/events/{event_id}")
    assert del_res.status_code == 200
    assert del_res.json() == {"deleted": True, "id": event_id}

    missing_res = client.get(f"/events/{event_id}")
    assert missing_res.status_code == 404

    del_missing = client.delete(f"/events/{event_id}")
    assert del_missing.status_code == 404


def test_validation_rejects_blank_or_invalid_inputs(client):
    blank_res = client.post(
        "/events",
        json={"type": "note", "title": "   ", "content": "Valid content"},
    )
    assert blank_res.status_code == 422

    bad_type_res = client.post(
        "/events",
        json={"type": "biometric_secret", "title": "Title", "content": "Body"},
    )
    assert bad_type_res.status_code == 422


def test_seed_database_is_idempotent(db_session):
    seed_database(db_session, default_user_id=1, seed_events=True)
    seed_database(db_session, default_user_id=1, seed_events=True)

    from sqlalchemy import func, select
    from app.models import Event

    count = db_session.scalar(select(func.count(Event.id)).where(Event.user_id == 1))
    assert count == 10
