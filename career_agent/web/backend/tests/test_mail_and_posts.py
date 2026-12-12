from app.schemas import MailStatus

MAIL_PAYLOAD = {
    "message": "Congratulations! Your interview is scheduled for Dec 12 at 10:00 IST.",
    "source_context": "Original job posting and interview loop details.",
}

POSTS_PAYLOAD = {
    "status": "Selected/Offer/Winner",
    "details": "Selected for the graduate software engineer program in the supplied context.",
    "source_context": "Offer mail and program details.",
}


def test_mail_triage_contract(signed_in_client):
    response = signed_in_client.post("/api/mail/triage", json=MAIL_PAYLOAD)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["mock"] is True
    assert MailStatus(body["status"]) in set(MailStatus)
    assert body["evidence"]
    assert body["checklist_48h"]


def test_mail_triage_rejects_empty_message(signed_in_client):
    response = signed_in_client.post("/api/mail/triage", json={**MAIL_PAYLOAD, "message": ""})
    assert response.status_code == 422


def test_posts_draft_returns_distinct_platforms(signed_in_client):
    response = signed_in_client.post("/api/posts/draft", json=POSTS_PAYLOAD)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["mock"] is True
    assert body["linkedin"] and body["x"]
    assert body["linkedin"] != body["x"]


def test_posts_draft_rejects_non_selection_status(signed_in_client):
    response = signed_in_client.post("/api/posts/draft", json={**POSTS_PAYLOAD, "status": "Rejected"})
    assert response.status_code == 422
