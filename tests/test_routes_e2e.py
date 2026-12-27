def test_all_pages_and_api_endpoints_e2e(client, qualify_deshmukh_dsa):
    # Health & Dashboard
    assert client.get("/health").status_code == 200
    assert client.get("/api/dashboard").status_code == 200
    assert b"SchedResQ" in client.get("/").data
    assert b"ClassRescue" not in client.get("/").data

    # Core pages
    for path in ["/timetable", "/resources", "/disruptions/new", "/notices", "/history", "/import-export", "/login"]:
        resp = client.get(path)
        assert resp.status_code == 200, f"Failed on {path}"
        assert b"ClassRescue" not in resp.data

    # API parse
    r_parse = client.post("/api/disruptions/parse", json={"raw_text": "Patil sir is on leave after 11."})
    assert r_parse.status_code == 200
    assert r_parse.get_json()["parsed"]["start_time"] == "11:00"

    # API create disruption -> solve -> simulate -> validate -> approve
    r_create = client.post(
        "/api/disruptions",
        json={"raw_text": "Patil sir is on leave after 11.", "confirmed_date": "2026-12-23"},
    )
    assert r_create.status_code == 201
    d_id = r_create.get_json()["disruption"]["id"]

    assert client.get(f"/disruptions/{d_id}").status_code == 200
    assert client.get(f"/api/disruptions/{d_id}/impact").status_code == 200

    r_solve = client.post(f"/api/disruptions/{d_id}/solve")
    assert r_solve.status_code == 200
    proposals = r_solve.get_json()["proposals"]
    assert len(proposals) >= 1
    p_id = proposals[0]["id"]

    assert client.get(f"/disruptions/{d_id}/repairs").status_code == 200
    assert client.post(f"/api/repairs/{p_id}/simulate").status_code == 200
    assert client.get(f"/api/repairs/{p_id}/validate").status_code == 200
    assert client.get(f"/repairs/{p_id}/simulate").status_code == 200
    assert client.get(f"/repairs/{p_id}/validate").status_code == 200

    r_app = client.post(f"/api/repairs/{p_id}/approve")
    assert r_app.status_code == 200
    assert r_app.get_json()["new_version"]["version_number"] == 2

    # Report & notices
    assert client.get(f"/reports/disruption/{d_id}").status_code == 200
    r_notices = client.get("/api/notices")
    assert r_notices.status_code == 200
    assert len(r_notices.get_json()) == 1
