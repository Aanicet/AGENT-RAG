import io

from app.services.rag_service import NO_INFO_FALLBACK


def _upload_txt(client, headers, content: bytes):
    return client.post(
        "/api/v1/documents/upload",
        headers=headers,
        files={"file": ("policy.txt", io.BytesIO(content), "text/plain")},
    )


def test_chat_answers_from_indexed_document(
    client, admin_headers, isolated_chroma_collection, sync_indexing, stub_llm_provider
):
    _upload_txt(
        client,
        admin_headers,
        content=b"Le budget annuel pour le materiel de bureau a domicile est de 300 euros par employe.",
    )

    response = client.post(
        "/api/v1/chat",
        headers=admin_headers,
        json={"message": "Quel est le budget pour le materiel de bureau ?"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["content"] == "Réponse de test générée par le stub."
    assert len(body["sources"]) >= 1
    assert body["sources"][0]["filename"] == "policy.txt"


def test_chat_returns_fallback_when_no_documents_indexed(client, admin_headers, isolated_chroma_collection):
    response = client.post(
        "/api/v1/chat",
        headers=admin_headers,
        json={"message": "Une question sans aucun document pertinent en base"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["content"] == NO_INFO_FALLBACK
    assert body["sources"] == []


def test_chat_persists_conversation_and_history(
    client, admin_headers, isolated_chroma_collection, sync_indexing, stub_llm_provider
):
    _upload_txt(client, admin_headers, content=b"Les employes ont droit a 25 jours de conges par an.")

    first = client.post("/api/v1/chat", headers=admin_headers, json={"message": "Combien de jours de conges ?"})
    conversation_id = first.json()["conversation_id"]

    second = client.post(
        "/api/v1/chat",
        headers=admin_headers,
        json={"message": "Et pour les jours feries ?", "conversation_id": conversation_id},
    )
    assert second.status_code == 200
    assert second.json()["conversation_id"] == conversation_id

    detail = client.get(f"/api/v1/chat/conversations/{conversation_id}", headers=admin_headers)
    assert detail.status_code == 200
    assert len(detail.json()["messages"]) == 4  # 2 user + 2 assistant


def test_failed_llm_call_does_not_create_orphan_conversation(
    client, admin_headers, isolated_chroma_collection, sync_indexing
):
    # A document must actually be retrieved so rag_service reaches the model
    # lookup — with an empty index it would short-circuit to the "no info"
    # fallback before ever validating the model, masking this failure path.
    _upload_txt(client, admin_headers, content=b"Contenu indexe pour forcer une correspondance.")

    before = client.get("/api/v1/chat/conversations", headers=admin_headers).json()

    response = client.post(
        "/api/v1/chat",
        headers=admin_headers,
        json={"message": "Contenu indexe", "model": "unknown-model-xyz"},
    )
    assert response.status_code == 400

    after = client.get("/api/v1/chat/conversations", headers=admin_headers).json()
    assert len(after) == len(before)


def test_conversation_export_markdown(
    client, admin_headers, isolated_chroma_collection, sync_indexing, stub_llm_provider
):
    _upload_txt(client, admin_headers, content=b"Contenu de test pour export.")
    chat_response = client.post("/api/v1/chat", headers=admin_headers, json={"message": "Question de test ?"})
    conversation_id = chat_response.json()["conversation_id"]

    export = client.get(
        f"/api/v1/chat/conversations/{conversation_id}/export",
        headers=admin_headers,
        params={"format": "markdown"},
    )
    assert export.status_code == 200
    assert "Question de test" in export.text
    assert "Réponse de test générée par le stub." in export.text
