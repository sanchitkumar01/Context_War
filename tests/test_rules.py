from app.models import Document
from app.rules import evaluate


def docs(*items):
    return [Document(id=i, text=t) for i, t in items]


def test_demo_case_eligible_and_draft_ignored():
    packet = docs(
        ("D1", "Final policy for Nexa: CGPA at least 7.0 and zero active backlogs."),
        ("D2", "Draft policy for Nexa: CGPA at least 7.5 and zero active backlogs."),
        ("D3", "Official student record: Asha CGPA is 7.2."),
        ("D5", "Official student record: Asha has no active backlogs."),
    )
    result = evaluate("Is Asha eligible for Nexa?", packet)
    assert result["decision"] == "eligible"
    assert set(result["evidence"]) == {"D1", "D3", "D5"}


def test_draft_ignored_when_final_exists():
    packet = docs(
        ("P1", "Draft policy for Acme: CGPA at least 8.0."),
        ("P2", "Final policy for Acme: CGPA at least 6.0."),
        ("F1", "Riya CGPA is 7.0."),
    )
    assert evaluate("Is Riya eligible for Acme?", packet)["decision"] == "eligible"


def test_final_tightening_the_draft_applies_final_threshold():
    packet = docs(
        ("P1", "Draft policy for Acme: CGPA at least 6.0."),
        ("P2", "Final policy for Acme: CGPA at least 8.0."),
        ("F1", "Riya CGPA is 7.0."),
    )
    assert evaluate("Is Riya eligible for Acme?", packet)["decision"] == "ineligible"


def test_official_correction_flips_answer():
    packet = docs(
        ("P1", "Final policy for Acme: CGPA at least 7.0."),
        ("F1", "Official student record: Riya CGPA is 7.5."),
        ("C1", "Official correction to F1: Riya CGPA is 6.5."),
    )
    result = evaluate("Is Riya eligible for Acme?", packet)
    assert result["decision"] == "ineligible"
    assert "F1" not in result["evidence"]


def test_unofficial_correction_is_ignored():
    packet = docs(
        ("P1", "Final policy for Acme: CGPA at least 7.0."),
        ("F1", "Official student record: Riya CGPA is 7.5."),
        ("C1", "WhatsApp forwarded correction to F1: Riya CGPA is 5.0."),
    )
    assert evaluate("Is Riya eligible for Acme?", packet)["decision"] == "eligible"


def test_missing_cgpa_is_insufficient_info():
    packet = docs(
        ("P1", "Final policy for Acme: CGPA at least 7.0 and zero backlogs."),
        ("F1", "Official student record: Riya has zero backlogs."),
    )
    assert evaluate("Is Riya eligible for Acme?", packet)["decision"] == "insufficient_info"


def test_conflicting_equal_authority_records_are_insufficient():
    packet = docs(
        ("P1", "Final policy for Acme: CGPA at least 7.0."),
        ("F1", "Official student record: Riya CGPA is 7.5."),
        ("F2", "Official student record: Riya CGPA is 6.5."),
    )
    assert evaluate("Is Riya eligible for Acme?", packet)["decision"] == "insufficient_info"
