from fastapi.testclient import TestClient
import app.main as main_module
from app.main import app

client = TestClient(app)

def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

def test_aliases_extra_fields_and_string_ids():
    response = client.post("/api/context-war", json={
        "question": "Q",
        "documents": [{"doc_id": 101, "content": "fact", "extra": "ignored"},
                      {"document_id": "D2", "body": "policy"}]})
    assert response.status_code == 200
    assert response.json() == {"decision": "insufficient_info", "evidence": ["101"]}
    assert set(response.json()) == {"decision", "evidence"}

def test_empty_documents_is_422():
    assert client.post("/api/context-war", json={"documents": []}).status_code == 422

def test_non_list_documents_is_not_422():
    response = client.post("/api/context-war", json={"documents": "not-a-list"})
    assert response.status_code == 400

def test_missing_document_id_is_not_422_or_500():
    response = client.post("/api/context-war", json={"documents": [{"content": "record"}]})
    assert response.status_code == 400

def test_engine_exception_never_500(monkeypatch):
    monkeypatch.setattr(main_module, "decide", lambda *_: (_ for _ in ()).throw(RuntimeError()))
    response = client.post("/api/context-war", json={
        "question": "Q", "documents": [{"id": "D1", "text": "fact"}]})
    assert response.status_code == 200
    assert response.json() == {"decision": "insufficient_info", "evidence": ["D1"]}
