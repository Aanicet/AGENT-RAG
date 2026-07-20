import os

import requests
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000/api/v1")


class APIError(Exception):
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)


def _auth_headers() -> dict:
    token = st.session_state.get("access_token")
    return {"Authorization": f"Bearer {token}"} if token else {}


def _refresh_access_token() -> bool:
    refresh_token = st.session_state.get("refresh_token")
    if not refresh_token:
        return False
    resp = requests.post(f"{API_BASE_URL}/auth/refresh", json={"refresh_token": refresh_token}, timeout=30)
    if resp.status_code != 200:
        return False
    st.session_state["access_token"] = resp.json()["access_token"]
    return True


def request(method: str, path: str, retry_on_401: bool = True, **kwargs) -> requests.Response:
    url = f"{API_BASE_URL}{path}"
    headers = {**_auth_headers(), **kwargs.pop("headers", {})}
    resp = requests.request(method, url, headers=headers, timeout=120, **kwargs)

    if resp.status_code == 401 and retry_on_401 and _refresh_access_token():
        headers = {**_auth_headers(), **kwargs.pop("headers", {})}
        resp = requests.request(method, url, headers=headers, timeout=120, **kwargs)

    if resp.status_code >= 400:
        try:
            detail = resp.json().get("detail", resp.text)
        except ValueError:
            detail = resp.text
        raise APIError(resp.status_code, detail)

    return resp


def login(email: str, password: str) -> None:
    resp = requests.post(f"{API_BASE_URL}/auth/login", json={"email": email, "password": password}, timeout=30)
    if resp.status_code != 200:
        detail = resp.json().get("detail", "Login failed") if resp.headers.get("content-type", "").startswith("application/json") else resp.text
        raise APIError(resp.status_code, detail)

    tokens = resp.json()
    st.session_state["access_token"] = tokens["access_token"]
    st.session_state["refresh_token"] = tokens["refresh_token"]

    me = request("GET", "/auth/me").json()
    st.session_state["user"] = me


def logout() -> None:
    for key in ("access_token", "refresh_token", "user"):
        st.session_state.pop(key, None)


def is_authenticated() -> bool:
    return bool(st.session_state.get("access_token")) and bool(st.session_state.get("user"))


def current_user() -> dict:
    return st.session_state.get("user", {})


# --- Documents ---

def list_documents(page: int = 1, page_size: int = 50, search: str | None = None) -> dict:
    params = {"page": page, "page_size": page_size}
    if search:
        params["search"] = search
    return request("GET", "/documents", params=params).json()


def upload_document(file, author: str | None = None) -> dict:
    files = {"file": (file.name, file.getvalue())}
    params = {"author": author} if author else {}
    return request("POST", "/documents/upload", files=files, params=params).json()


def delete_document(document_id: str) -> None:
    request("DELETE", f"/documents/{document_id}")


def reindex_document(document_id: str) -> dict:
    return request("POST", f"/documents/{document_id}/reindex").json()


def preview_document(document_id: str) -> str:
    return request("GET", f"/documents/{document_id}/preview").text


def download_document_url(document_id: str) -> str:
    return f"{API_BASE_URL}/documents/{document_id}/download"


# --- Chat ---

def available_models() -> list[str]:
    return request("GET", "/chat/models").json()


def ask(message: str, conversation_id: str | None, model: str | None, document_ids: list[str] | None = None) -> dict:
    payload = {"message": message, "conversation_id": conversation_id, "model": model}
    if document_ids:
        payload["document_ids"] = document_ids
    return request("POST", "/chat", json=payload).json()


def list_conversations(favorites_only: bool = False) -> list[dict]:
    return request("GET", "/chat/conversations", params={"favorites_only": favorites_only}).json()


def get_conversation(conversation_id: str) -> dict:
    return request("GET", f"/chat/conversations/{conversation_id}").json()


def update_conversation(conversation_id: str, **fields) -> dict:
    return request("PATCH", f"/chat/conversations/{conversation_id}", json=fields).json()


def delete_conversation(conversation_id: str) -> None:
    request("DELETE", f"/chat/conversations/{conversation_id}")


def export_conversation(conversation_id: str, export_format: str) -> bytes:
    return request("GET", f"/chat/conversations/{conversation_id}/export", params={"format": export_format}).content


# --- Stats ---

def stats_overview() -> dict:
    return request("GET", "/stats/overview").json()


# --- Users (admin) ---

def list_users(page: int = 1, page_size: int = 100) -> list[dict]:
    return request("GET", "/users", params={"page": page, "page_size": page_size}).json()


def create_user(email: str, full_name: str, password: str, role: str) -> dict:
    return request(
        "POST", "/users", json={"email": email, "full_name": full_name, "password": password, "role": role}
    ).json()


def update_user(user_id: str, **fields) -> dict:
    return request("PATCH", f"/users/{user_id}", json=fields).json()


def delete_user(user_id: str) -> None:
    request("DELETE", f"/users/{user_id}")


def reset_password(user_id: str, new_password: str) -> dict:
    return request("POST", f"/users/{user_id}/reset-password", json={"new_password": new_password}).json()


def login_history(user_id: str) -> list[dict]:
    return request("GET", f"/users/{user_id}/login-history").json()
