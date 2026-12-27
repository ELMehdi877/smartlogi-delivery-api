import json

import httpx
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.modules.chatbot.router import get_chatbot_service
from app.modules.chatbot.service import ChatbotService


def _override_service(
    db_session: Session,
    transport: httpx.AsyncBaseTransport,
    *,
    api_url: str = "http://localhost:11434/v1/chat/completions",
    api_key: str = "",
    model: str = "local-model",
    timeout_seconds: float = 10.0,
) -> None:
    def _factory() -> ChatbotService:
        return ChatbotService(
            db_session,
            api_url=api_url,
            api_key=api_key,
            model=model,
            timeout_seconds=timeout_seconds,
            transport=transport,
        )

    app.dependency_overrides[get_chatbot_service] = _factory


def _create_colis_sample(client: TestClient) -> int:
    zone = client.post(
        "/api/v1/zones",
        json={"nom": "Maarif", "code_postal": "20100"},
    ).json()
    exp = client.post(
        "/api/v1/clients",
        json={
            "nom": "Alami",
            "prenom": "Youssef",
            "email": "youssef.alami@smartlogi.ma",
            "telephone": "0612345678",
            "adresse": "Casablanca",
        },
    ).json()
    dest = client.post(
        "/api/v1/destinataires",
        json={
            "nom": "Bennani",
            "prenom": "Sara",
            "email": "sara.bennani@smartlogi.ma",
            "telephone": "0698765432",
            "adresse": "Rabat",
        },
    ).json()
    colis = client.post(
        "/api/v1/colis",
        json={
            "description": "Carton fragile",
            "poids": 2.5,
            "priorite": "HAUTE",
            "ville_destination": "Rabat",
            "client_id": exp["id"],
            "destinataire_id": dest["id"],
            "zone_id": zone["id"],
        },
    )
    assert colis.status_code == 201
    colis_id = colis.json()["id"]
    client.patch(
        f"/api/v1/colis/{colis_id}/statut",
        json={"statut": "COLLECTE", "commentaire": "Pris en charge"},
    )
    return colis_id


def test_chatbot_ask_without_colis_sends_system_context_and_no_auth_header(
    client: TestClient,
    db_session: Session,
) -> None:
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["headers"] = request.headers
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json={
                "model": "local-model",
                "choices": [
                    {"message": {"role": "assistant", "content": "  Bonjour SmartLogi  "}}
                ],
            },
        )

    _override_service(db_session, httpx.MockTransport(handler))
    try:
        res = client.post(
            "/api/v1/chatbot/ask",
            json={"message": "Explique les statuts SmartLogi"},
        )
    finally:
        app.dependency_overrides.pop(get_chatbot_service, None)

    assert res.status_code == 200
    assert res.json() == {
        "reply": "Bonjour SmartLogi",
        "colis_id": None,
        "statut_colis": None,
        "model": "local-model",
    }
    assert captured["url"] == "http://localhost:11434/v1/chat/completions"
    assert "authorization" not in captured["headers"]
    assert captured["body"]["model"] == "local-model"
    assert captured["body"]["stream"] is False
    system_text = captured["body"]["messages"][0]["content"]
    assert "EN_TRANSIT" in system_text
    assert captured["body"]["messages"][1] == {
        "role": "user",
        "content": "Explique les statuts SmartLogi",
    }


def test_chatbot_ask_with_colis_includes_tracking_without_pii(
    client: TestClient,
    db_session: Session,
) -> None:
    colis_id = _create_colis_sample(client)
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["headers"] = request.headers
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json={
                "model": "local-model",
                "choices": [
                    {"message": {"role": "assistant", "content": "Colis collecté"}}
                ],
            },
        )

    _override_service(
        db_session,
        httpx.MockTransport(handler),
        api_key="secret-test-key",
    )
    try:
        res = client.post(
            "/api/v1/chatbot/ask",
            json={"message": "Où est mon colis ?", "colis_id": colis_id},
        )
    finally:
        app.dependency_overrides.pop(get_chatbot_service, None)

    assert res.status_code == 200
    data = res.json()
    assert data["reply"] == "Colis collecté"
    assert data["colis_id"] == colis_id
    assert data["statut_colis"] == "COLLECTE"
    assert captured["headers"]["authorization"] == "Bearer secret-test-key"

    system_text = captured["body"]["messages"][0]["content"]
    assert f"ID : {colis_id}" in system_text
    assert "Maarif (20100)" in system_text
    assert "Colis créé" in system_text
    assert "Pris en charge" in system_text
    assert "youssef.alami@smartlogi.ma" not in system_text
    assert "0612345678" not in system_text
    assert "sara.bennani@smartlogi.ma" not in system_text
    assert "0698765432" not in system_text


def test_chatbot_ask_unknown_colis_returns_404_without_calling_llm(
    client: TestClient,
    db_session: Session,
) -> None:
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json={})

    _override_service(db_session, httpx.MockTransport(handler))
    try:
        res = client.post(
            "/api/v1/chatbot/ask",
            json={"message": "Statut ?", "colis_id": 999999},
        )
    finally:
        app.dependency_overrides.pop(get_chatbot_service, None)

    assert res.status_code == 404
    assert res.json()["code"] == "ENTITY_NOT_FOUND"
    assert called is False


def test_chatbot_ask_missing_config_returns_502(
    client: TestClient,
    db_session: Session,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={})

    for kwargs in ({"api_url": ""}, {"model": ""}):
        _override_service(db_session, httpx.MockTransport(handler), **kwargs)
        try:
            res = client.post("/api/v1/chatbot/ask", json={"message": "Bonjour"})
        finally:
            app.dependency_overrides.pop(get_chatbot_service, None)
        assert res.status_code == 502
        assert res.json()["code"] == "EXTERNAL_SERVICE_ERROR"


def test_chatbot_ask_timeout_returns_502(
    client: TestClient,
    db_session: Session,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timeout", request=request)

    _override_service(db_session, httpx.MockTransport(handler))
    try:
        res = client.post("/api/v1/chatbot/ask", json={"message": "Bonjour"})
    finally:
        app.dependency_overrides.pop(get_chatbot_service, None)

    assert res.status_code == 502
    assert res.json()["code"] == "EXTERNAL_SERVICE_ERROR"


def test_chatbot_ask_network_error_returns_502(
    client: TestClient,
    db_session: Session,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    _override_service(db_session, httpx.MockTransport(handler))
    try:
        res = client.post("/api/v1/chatbot/ask", json={"message": "Bonjour"})
    finally:
        app.dependency_overrides.pop(get_chatbot_service, None)

    assert res.status_code == 502
    assert res.json()["code"] == "EXTERNAL_SERVICE_ERROR"


def test_chatbot_ask_upstream_http_error_returns_502(
    client: TestClient,
    db_session: Session,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="service unavailable")

    _override_service(db_session, httpx.MockTransport(handler))
    try:
        res = client.post("/api/v1/chatbot/ask", json={"message": "Bonjour"})
    finally:
        app.dependency_overrides.pop(get_chatbot_service, None)

    assert res.status_code == 502
    assert res.json()["code"] == "EXTERNAL_SERVICE_ERROR"


def test_chatbot_ask_invalid_payload_returns_502_and_empty_message_422(
    client: TestClient,
    db_session: Session,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": []})

    _override_service(db_session, httpx.MockTransport(handler))
    try:
        bad_upstream = client.post("/api/v1/chatbot/ask", json={"message": "Bonjour"})
        bad_input = client.post("/api/v1/chatbot/ask", json={"message": "   "})
    finally:
        app.dependency_overrides.pop(get_chatbot_service, None)

    assert bad_upstream.status_code == 502
    assert bad_upstream.json()["code"] == "EXTERNAL_SERVICE_ERROR"
    assert bad_input.status_code == 422
    assert bad_input.json()["code"] == "VALIDATION_ERROR"
