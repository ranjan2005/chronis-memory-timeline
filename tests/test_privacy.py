"""Tests proving backend privacy enforcement and dynamic permission toggles."""


def _seed_one_per_category(client) -> dict[str, int]:
    ids = {}
    for idx, category in enumerate(["conversation", "location", "physiological", "note"], start=1):
        res = client.post(
            "/events",
            json={
                "type": category,
                "title": f"{category} event",
                "content": f"Sensitive {category} payload",
                "timestamp": f"2026-12-03T1{idx}:00:00Z",
            },
        )
        assert res.status_code == 201
        ids[category] = res.json()["id"]
    return ids


def test_enabled_category_is_returned(client):
    ids = _seed_one_per_category(client)

    res = client.get("/events")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 4
    assert {item["type"] for item in data["items"]} == {
        "conversation",
        "location",
        "physiological",
        "note",
    }

    single_res = client.get(f"/events/{ids['location']}")
    assert single_res.status_code == 200
    assert single_res.json()["type"] == "location"


def test_disabled_category_is_blocked_by_backend(client):
    ids = _seed_one_per_category(client)

    toggle_res = client.patch("/permissions/location", json={"enabled": False})
    assert toggle_res.status_code == 200
    assert toggle_res.json()["enabled"] is False

    # Unfiltered GET /events must exclude disabled category and adjust total
    list_res = client.get("/events")
    assert list_res.status_code == 200
    data = list_res.json()
    assert data["total"] == 3
    returned_types = {item["type"] for item in data["items"]}
    assert "location" not in returned_types
    assert returned_types == {"conversation", "physiological", "note"}

    # Filtered GET /events?type=location must be rejected with 403 Forbidden
    filtered_res = client.get("/events", params={"type": "location"})
    assert filtered_res.status_code == 403
    assert "location" in filtered_res.json()["detail"].lower()

    # Direct GET /events/{id} for a disabled category must be rejected with 403 Forbidden
    direct_res = client.get(f"/events/{ids['location']}")
    assert direct_res.status_code == 403
    assert "location" in direct_res.json()["detail"].lower()


def test_changing_permission_affects_later_requests(client):
    ids = _seed_one_per_category(client)

    # Initially allowed
    assert client.get(f"/events/{ids['physiological']}").status_code == 200

    # Turn OFF -> blocked immediately on subsequent requests
    assert client.patch("/permissions/physiological", json={"enabled": False}).status_code == 200
    assert client.get(f"/events/{ids['physiological']}").status_code == 403
    assert client.get("/events", params={"type": "physiological"}).status_code == 403

    # Turn back ON -> allowed again on subsequent requests
    assert client.patch("/permissions/physiological", json={"enabled": True}).status_code == 200
    re_enabled = client.get(f"/events/{ids['physiological']}")
    assert re_enabled.status_code == 200
    assert re_enabled.json()["id"] == ids["physiological"]

    list_res = client.get("/events")
    assert list_res.status_code == 200
    assert list_res.json()["total"] == 4


def test_all_categories_disabled_returns_empty_timeline(client):
    _seed_one_per_category(client)

    for category in ["conversation", "location", "physiological", "note"]:
        res = client.patch(f"/permissions/{category}", json={"enabled": False})
        assert res.status_code == 200

    list_res = client.get("/events")
    assert list_res.status_code == 200
    assert list_res.json()["total"] == 0
    assert list_res.json()["items"] == []
