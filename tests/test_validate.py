from app.models import Document
from app.validate import validate_response

DOCS = [Document(id=str(i), text="record") for i in range(1, 7)]

def test_valid_response():
    result = {"decision": "eligible", "evidence": ["1", "2", "3"]}
    assert validate_response(result, DOCS) == result

def test_invalid_decision_falls_back():
    assert validate_response({"decision": "maybe", "evidence": ["1"]}, DOCS) == {
        "decision": "insufficient_info", "evidence": ["1"]}

def test_duplicate_and_unknown_ids_fall_back():
    expected = {"decision": "insufficient_info", "evidence": ["1"]}
    assert validate_response({"decision": "eligible", "evidence": ["1", "1"]}, DOCS) == expected
    assert validate_response({"decision": "eligible", "evidence": ["x"]}, DOCS) == expected

def test_more_than_five_or_empty_falls_back():
    expected = {"decision": "insufficient_info", "evidence": ["1"]}
    assert validate_response({"decision": "eligible", "evidence": ["1","2","3","4","5","6"]}, DOCS) == expected
    assert validate_response({"decision": "eligible", "evidence": []}, DOCS) == expected

def test_non_object_falls_back():
    assert validate_response(None, DOCS) == {"decision": "insufficient_info", "evidence": ["1"]}
