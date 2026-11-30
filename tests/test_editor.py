def test_video_info_not_found(client):
    r = client.get("/api/editor/video/99999/info")
    assert r.status_code == 404


def test_stream_video_not_found(client):
    r = client.get("/api/editor/video/99999")
    assert r.status_code == 404


def test_split_clip_not_found(client):
    r = client.post("/api/editor/clips/99999/split", json={"split_at_sec": 5.0})
    assert r.status_code == 404


def test_trim_clip_not_found(client):
    r = client.post("/api/editor/clips/99999/trim", json={"start_sec": 0, "end_sec": 5})
    assert r.status_code == 404


def test_frame_not_found(client):
    r = client.get("/api/editor/clips/99999/frame?time_sec=0")
    assert r.status_code == 404
