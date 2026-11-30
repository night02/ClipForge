def test_system_resources_endpoint(client):
    r = client.get("/api/system/resources")
    assert r.status_code == 200
    data = r.json()
    assert "resources" in data
    assert "storage" in data


def test_create_batch_requires_items(client):
    r = client.post("/api/batches", json={"name": "Test", "items": []})
    assert r.status_code == 422


def test_create_batch_and_list(client):
    # Create a project first
    r = client.post("/api/projects", json={"name": "Batch test project", "source_type": "upload"})
    pid = r.json()["id"]

    r = client.post("/api/batches", json={
        "name": "Test batch",
        "max_concurrent": 1,
        "items": [
            {"type": "generate_clips", "project_id": pid, "payload": {"max_clips": 2}},
        ],
    })
    assert r.status_code in (200, 201)
    data = r.json()
    assert data["name"] == "Test batch"
    assert data["total_items"] == 1


def test_list_batches(client):
    r = client.get("/api/batches")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_get_batch_not_found(client):
    r = client.get("/api/batches/99999")
    assert r.status_code == 404


def test_batch_pause_cancel_not_found(client):
    r = client.post("/api/batches/99999/pause")
    assert r.status_code == 404
    r = client.post("/api/batches/99999/cancel")
    assert r.status_code == 404
