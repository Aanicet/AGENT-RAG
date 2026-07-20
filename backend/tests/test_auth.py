def test_login_success(client, admin_user):
    response = client.post(
        "/api/v1/auth/login", json={"email": "admin@ceibatest.com", "password": "AdminPass123!"}
    )
    assert response.status_code == 200
    body = response.json()
    assert "access_token" in body
    assert "refresh_token" in body
    assert body["token_type"] == "bearer"


def test_login_wrong_password(client, admin_user):
    response = client.post(
        "/api/v1/auth/login", json={"email": "admin@ceibatest.com", "password": "WrongPassword"}
    )
    assert response.status_code == 401


def test_login_unknown_email(client):
    response = client.post(
        "/api/v1/auth/login", json={"email": "nobody@ceibatest.com", "password": "whatever123"}
    )
    assert response.status_code == 401


def test_login_inactive_user_is_rejected(client, db_session, admin_user):
    admin_user.is_active = False
    db_session.commit()

    response = client.post(
        "/api/v1/auth/login", json={"email": "admin@ceibatest.com", "password": "AdminPass123!"}
    )
    assert response.status_code == 403


def test_me_requires_authentication(client):
    response = client.get("/api/v1/auth/me")
    assert response.status_code in (401, 403)


def test_me_returns_current_user(client, admin_headers):
    response = client.get("/api/v1/auth/me", headers=admin_headers)
    assert response.status_code == 200
    assert response.json()["email"] == "admin@ceibatest.com"
    assert response.json()["role"] == "admin"


def test_refresh_token_issues_new_access_token(client, admin_user):
    login = client.post(
        "/api/v1/auth/login", json={"email": "admin@ceibatest.com", "password": "AdminPass123!"}
    )
    refresh_token = login.json()["refresh_token"]

    response = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert response.status_code == 200
    assert "access_token" in response.json()


def test_refresh_with_access_token_is_rejected(client, admin_headers, admin_user):
    login = client.post(
        "/api/v1/auth/login", json={"email": "admin@ceibatest.com", "password": "AdminPass123!"}
    )
    access_token = login.json()["access_token"]

    response = client.post("/api/v1/auth/refresh", json={"refresh_token": access_token})
    assert response.status_code == 401
