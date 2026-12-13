"""Live resume-extraction output handling: a fine-tuned model naturally emits
field-name variants (company, title, name, cgpa, bare domains). Those are
renamed onto the strict schema deterministically; values are never added."""

import json

from app.services.structured import ModelOutputError, parse_resume_extraction


def test_model_field_variants_are_mapped_onto_the_schema():
    raw = json.dumps({
        "full_name": "Ranadeb Saha",
        "location": "Burdwan, WB",
        "experience_level": "experienced",
        "links": [
            {"label": "LinkedIn", "url": "linkedin.com/in/ranadebsaha"},
            {"label": "GitHub", "url": "github.com/ranadebsaha"},
        ],
        "education": [
            {"institution": "Example University", "degree": "B.Tech", "location": "Burdwan, WB",
             "start_date": "Aug 2023", "end_date": "Jul 2026", "cgpa": "8.99"},
        ],
        "experience": [
            {"title": "Full Stack Developer Intern", "company": "Infiuni Tech",
             "responsibilities": ["Engineered ERP solution", "Improved response time by 25%"]},
            {"title": "Trainee Software Engineer", "company": "Aponiar Solution Private Limited",
             "start_date": "Jan 2024", "end_date": "Present"},
        ],
        "skills": ["Python", {"name": "React"}],
        "projects": [
            {"name": "HaatBazar", "technologies": ["Django", "React.js", "PostgreSQL"],
             "start_date": "Jul 2025", "end_date": "Aug 2025", "description": "Marketplace app"},
        ],
        "certifications": [{"name": "Git & GitHub Masterclass", "date": "Jan 2025"}],
        "achievements": [{"name": "GATE 2026 Qualified", "field": "Computer Science & IT"}],
        "note": "Extra top-level commentary must be dropped.",
    })
    payload = parse_resume_extraction(raw)
    assert payload.full_name == "Ranadeb Saha"
    assert payload.links[0].url == "https://linkedin.com/in/ranadebsaha"
    assert payload.links[1].url == "https://github.com/ranadebsaha"
    education = payload.education[0]
    assert education.start_year == "2023" and education.end_year == "2026"
    assert education.grade == "8.99"
    intern, trainee = payload.experience
    assert intern.kind == "internship" and intern.organization == "Infiuni Tech"
    assert intern.role == "Full Stack Developer Intern"
    assert "ERP" in (intern.description or "")
    assert trainee.is_current is True and trainee.end_date is None
    assert payload.skills == ["Python", "React"]
    assert payload.projects[0].title == "HaatBazar"
    assert payload.projects[0].technologies == "Django, React.js, PostgreSQL"
    assert payload.certifications[0].title == "Git & GitHub Masterclass"
    assert payload.certifications[0].issue_date == "Jan 2025"
    assert payload.achievements[0].title == "GATE 2026 Qualified"


def test_unmappable_entries_are_dropped_not_invented():
    raw = json.dumps({
        "full_name": "Ada Lovelace",
        "education": [{"degree": "B.Tech"}],  # no institution: cannot be placed
        "experience": [{"title": "Intern"}],  # no organization: cannot be placed
        "projects": [{"description": "No title"}],
    })
    payload = parse_resume_extraction(raw)
    assert payload.education == [] and payload.experience == [] and payload.projects == []


def test_still_invalid_output_gets_a_concise_error():
    raw = json.dumps({"full_name": "Ada", "links": [{"label": "X", "url": "not a url with spaces"}]})
    try:
        parse_resume_extraction(raw)
    except ModelOutputError as error:
        message = str(error)
        assert "Resume extraction failed schema validation on:" in message
        assert "links.0.url" in message
        assert "input_value" not in message  # never dumps the whole pydantic trace
    else:
        raise AssertionError("expected ModelOutputError")
