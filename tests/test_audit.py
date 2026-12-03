"""Tests for audit log creation and read-only enforcement."""


def test_audit_entries_created_for_important_actions(client):
    # 1. Create event -> CREATE_EVENT / CREATED
    create_res = client.post(
        "/events",
        json={"type": "location", "title": "Office", "content": "Arrived at office."},
    )
    assert create_res.status_code == 201
    event_id = create_res.json()["id"]

    # 2. Allowed single-event read -> READ_EVENT / ALLOWED
    assert client.get(f"/events/{event_id}").status_code == 200

    # 3. Disable permission -> PERMISSION_UPDATED / DISABLED
    assert client.patch("/permissions/location", json={"enabled": False}).status_code == 200

    # 4. Denied read -> READ_EVENT / DENIED
    assert client.get(f"/events/{event_id}").status_code == 403

    # 5. Delete event -> DELETE_EVENT / DELETED
    assert client.delete(f"/events/{event_id}").status_code == 200

    audit_res = client.get("/audit-log", params={"limit": 50})
    assert audit_res.status_code == 200
    entries = audit_res.json()["items"]

    observed = {(e["action"], e["event_type"], e["result"]) for e in entries}
    assert ("CREATE_EVENT", "location", "CREATED") in observed
    assert ("READ_EVENT", "location", "ALLOWED") in observed
    assert ("PERMISSION_UPDATED", "location", "DISABLED") in observed
    assert ("READ_EVENT", "location", "DENIED") in observed
    assert ("DELETE_EVENT", "location", "DELETED") in observed

    for entry in entries:
        assert entry["user_id"] == 1
        assert entry["timestamp"]


def test_audit_log_is_read_only(client):
    assert client.post("/audit-log", json={"action": "FAKE"}).status_code == 405
    assert client.put("/audit-log", json={"action": "FAKE"}).status_code == 405
    assert client.patch("/audit-log", json={"action": "FAKE"}).status_code == 405
    assert client.delete("/audit-log").status_code == 405
