RESUME_PAYLOAD = {
    "resume_text": "Final-year CSE student; Python, SQL; one solo web project.",
    "target_role": "Graduate Software Engineer",
    "source_context": "JD requires DSA and team projects; playlist and NPTEL links supplied.",
}

JOBS_PAYLOAD = {
    **RESUME_PAYLOAD,
    "job_descriptions": ["Graduate SWE at a startup: DSA, Git workflows, Python."],
}


def test_resume_diagnose_contract(signed_in_client):
    response = signed_in_client.post("/api/resume/diagnose", json=RESUME_PAYLOAD)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["mock"] is True
    assert 3 <= len(body["questions"]) <= 4
    assert all(isinstance(q, str) and q for q in body["questions"])


def test_resume_diagnose_requires_source_context(signed_in_client):
    response = signed_in_client.post("/api/resume/diagnose", json={**RESUME_PAYLOAD, "source_context": ""})
    assert response.status_code == 422


def test_job_match_contract(signed_in_client):
    response = signed_in_client.post("/api/jobs/match", json=JOBS_PAYLOAD)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["mock"] is True
    assert body["gaps"] and body["resources"]
    for gap in body["gaps"]:
        assert gap["skill"] and gap["evidence"]


def test_job_match_requires_at_least_one_jd(signed_in_client):
    response = signed_in_client.post("/api/jobs/match", json={**JOBS_PAYLOAD, "job_descriptions": []})
    assert response.status_code == 422
