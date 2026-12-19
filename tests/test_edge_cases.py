from fastapi.testclient import TestClient

from app.models import Document
from app.rules import evaluate
from app.main import app

client = TestClient(app)


def packet(*records):
    return [Document(id=doc_id, text=text) for doc_id, text in records]


def noise_records():
    return [
        (f"N{i:02d}", f"Unrelated campus notice {i}: library hours and club announcements.")
        for i in range(1, 27)
    ]


def full_packet(core):
    return packet(*(list(core) + noise_records()[:30-len(core)]))


def test_30_records_outdated_draft_ignored_and_exact_minimum_evidence():
    core = [
        ("D1", "Final policy for Nexa: CGPA at least 7.0 and zero active backlogs."),
        ("D2", "Draft policy for Nexa: CGPA at least 7.5 and zero active backlogs."),
        ("D3", "Official student record: Asha CGPA is 7.2."),
        ("D5", "Official student record: Asha has no active backlogs."),
    ]
    result = evaluate("Is Asha eligible for Nexa?", full_packet(core))
    assert result == {"decision": "eligible", "evidence": ["D1", "D3", "D5"]}


def test_30_records_final_tightening_draft_makes_ineligible():
    core = [
        ("P1", "Draft policy for Nexa: CGPA at least 7.0."),
        ("P2", "Final policy for Nexa: CGPA at least 7.5."),
        ("F1", "Official student record: Asha CGPA is 7.2."),
    ]
    assert evaluate("Is Asha eligible for Nexa?", full_packet(core)) == {
        "decision": "ineligible", "evidence": ["P2", "F1"]}


def test_30_records_official_correction_is_cited_instead_of_old_fact():
    core = [
        ("P1", "Final policy for Nexa: CGPA at least 7.0."),
        ("F1", "Official student record: Asha CGPA is 7.2."),
        ("C1", "Official correction to F1: Asha CGPA is 6.8."),
    ]
    assert evaluate("Is Asha eligible for Nexa?", full_packet(core)) == {
        "decision": "ineligible", "evidence": ["P1", "C1"]}


def test_30_records_misleading_chat_ignored():
    core = [
        ("P1", "Final policy for Nexa: CGPA at least 7.0."),
        ("F1", "Official student record: Asha CGPA is 7.2."),
        ("CHAT", "WhatsApp chat forwarded: I heard Asha has CGPA 4.0."),
    ]
    assert evaluate("Is Asha eligible for Nexa?", full_packet(core)) == {
        "decision": "eligible", "evidence": ["P1", "F1"]}


def test_30_records_missing_cgpa_cites_policy_only():
    core = [
        ("P1", "Final policy for Nexa: CGPA at least 7.0."),
        ("F2", "Official student record: Asha has no active backlogs."),
    ]
    assert evaluate("Is Asha eligible for Nexa?", full_packet(core)) == {
        "decision": "insufficient_info", "evidence": ["P1"]}


def test_30_records_conflicting_cgpa_cites_both_records():
    core = [
        ("P1", "Final policy for Nexa: CGPA at least 7.0."),
        ("F1", "Official student record: Asha CGPA is 7.2."),
        ("F2", "Official student record: Asha CGPA is 6.8."),
    ]
    assert evaluate("Is Asha eligible for Nexa?", full_packet(core)) == {
        "decision": "insufficient_info", "evidence": ["P1", "F1", "F2"]}


def test_30_records_failed_backlogs_overrides_missing_cgpa():
    core = [
        ("P1", "Final policy for Nexa: CGPA at least 7.0 and zero active backlogs."),
        ("F1", "Official student record: Asha has 1 active backlog."),
    ]
    result = evaluate("Is Asha eligible for Nexa?", full_packet(core))
    assert result == {"decision": "ineligible", "evidence": ["P1", "F1"]}


def test_other_student_and_other_drive_records_are_ignored():
    core = [
        ("P1", "Final policy for Nexa: CGPA at least 7.0."),
        ("P2", "Final policy for Acme: CGPA at least 9.0."),
        ("F1", "Official student record: Asha CGPA is 7.2."),
        ("F2", "Official student record: Ravi CGPA is 3.0."),
    ]
    assert evaluate("Is Asha eligible for Nexa?", full_packet(core)) == {
        "decision": "eligible", "evidence": ["P1", "F1"]}


def test_unrelated_records_never_cited():
    core = [
        ("P1", "Final policy for Nexa: CGPA at least 7.0."),
        ("F1", "Official student record: Asha CGPA is 7.2."),
        ("NOISE", "Official hostel notice: Asha's room is B-12."),
    ]
    result = evaluate("Is Asha eligible for Nexa?", full_packet(core))
    assert result["evidence"] == ["P1", "F1"]
    assert "NOISE" not in result["evidence"]


def test_api_never_emits_invalid_evidence_for_strange_but_valid_documents():
    strange_packets = [
        {"question": "Q", "documents": [{"id": "D1", "text": "random"}]},
        {"question": "Is Asha eligible for Nexa?", "documents": [
            {"id": f"D{i}", "text": f"Unrelated note {i}"} for i in range(30)]},
        {"question": "Q", "documents": [{"document_id": 7, "body": "unknown fact"}]},
    ]
    for payload in strange_packets:
        response = client.post("/api/context-war", json=payload)
        assert response.status_code == 200
        body = response.json()
        ids = [str(d.get("id", d.get("doc_id", d.get("document_id"))))
               for d in payload["documents"]]
        assert body["decision"] in {"eligible", "ineligible", "insufficient_info"}
        assert 1 <= len(body["evidence"]) <= 5
        assert len(body["evidence"]) == len(set(body["evidence"]))
        assert set(body["evidence"]).issubset(set(ids))
        assert set(body) == {"decision", "evidence"}

def test_correction_reference_is_parsed_and_old_record_removed():
    from app.parser import parse_document
    correction = parse_document({
        "id": "C1",
        "text": "Official correction to F1: Asha CGPA is 6.8."
    })
    assert correction.references == ["F1"]
    result = evaluate("Is Asha eligible for Nexa?", packet(
        ("P1", "Final policy for Nexa: CGPA at least 7.0."),
        ("F1", "Official student record: Asha CGPA is 7.2."),
        ("C1", "Official correction to F1: Asha CGPA is 6.8."),
    ))
    assert result == {"decision": "ineligible", "evidence": ["P1", "C1"]}
