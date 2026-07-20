import io


def _upload_txt(client, headers, filename="policy.txt", content=b"Ceci est un document de test sur les conges payes."):
    return client.post(
        "/api/v1/documents/upload",
        headers=headers,
        files={"file": (filename, io.BytesIO(content), "text/plain")},
    )


def test_upload_and_index_document(client, admin_headers, isolated_chroma_collection, sync_indexing):
    response = _upload_txt(client, admin_headers)
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "indexed"
    assert body["chunk_count"] >= 1
    assert body["file_type"] == ".txt"


def test_upload_rejects_unsupported_extension(client, admin_headers):
    response = client.post(
        "/api/v1/documents/upload",
        headers=admin_headers,
        files={"file": ("malware.exe", io.BytesIO(b"binary"), "application/octet-stream")},
    )
    assert response.status_code == 415


def test_list_documents(client, admin_headers, isolated_chroma_collection, sync_indexing):
    _upload_txt(client, admin_headers)
    response = client.get("/api/v1/documents", headers=admin_headers)
    assert response.status_code == 200
    assert response.json()["total"] >= 1


def test_semantic_search_finds_uploaded_document(client, admin_headers, isolated_chroma_collection, sync_indexing):
    _upload_txt(
        client,
        admin_headers,
        content=b"La politique de teletravail autorise trois jours par semaine a distance.",
    )
    response = client.get(
        "/api/v1/documents/search/semantic",
        headers=admin_headers,
        params={"q": "combien de jours de teletravail sont autorises", "top_k": 3},
    )
    assert response.status_code == 200
    results = response.json()
    assert len(results) >= 1
    assert "teletravail" in results[0]["chunk_text"].lower()


def test_delete_document_removes_it_from_list(client, admin_headers, isolated_chroma_collection, sync_indexing):
    upload = _upload_txt(client, admin_headers)
    document_id = upload.json()["id"]

    delete_response = client.delete(f"/api/v1/documents/{document_id}", headers=admin_headers)
    assert delete_response.status_code == 204

    get_response = client.get(f"/api/v1/documents/{document_id}", headers=admin_headers)
    assert get_response.status_code == 404


def test_user_cannot_delete_another_users_document(
    client, admin_headers, user_headers, isolated_chroma_collection, sync_indexing
):
    upload = _upload_txt(client, admin_headers)
    document_id = upload.json()["id"]

    response = client.delete(f"/api/v1/documents/{document_id}", headers=user_headers)
    assert response.status_code == 403
