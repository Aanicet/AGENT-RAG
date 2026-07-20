def test_admin_can_create_user(client, admin_headers):
    response = client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "email": "new.user@ceibatest.com",
            "full_name": "New User",
            "password": "NewUserPass123!",
            "role": "user",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "new.user@ceibatest.com"
    assert body["role"] == "user"
    assert body["is_active"] is True


def test_non_admin_cannot_create_user(client, user_headers):
    response = client.post(
        "/api/v1/users",
        headers=user_headers,
        json={"email": "x@ceibatest.com", "full_name": "X", "password": "Password123!", "role": "user"},
    )
    assert response.status_code == 403


def test_duplicate_email_is_rejected(client, admin_headers, admin_user):
    response = client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "email": admin_user.email,
            "full_name": "Duplicate",
            "password": "Password123!",
            "role": "user",
        },
    )
    assert response.status_code == 409


def test_user_can_view_own_profile_but_not_others(client, user_headers, regular_user, admin_user):
    own = client.get(f"/api/v1/users/{regular_user.id}", headers=user_headers)
    assert own.status_code == 200

    other = client.get(f"/api/v1/users/{admin_user.id}", headers=user_headers)
    assert other.status_code == 403


def test_admin_can_deactivate_and_reactivate_user(client, admin_headers, regular_user):
    deactivate = client.patch(
        f"/api/v1/users/{regular_user.id}", headers=admin_headers, json={"is_active": False}
    )
    assert deactivate.status_code == 200
    assert deactivate.json()["is_active"] is False

    reactivate = client.patch(
        f"/api/v1/users/{regular_user.id}", headers=admin_headers, json={"is_active": True}
    )
    assert reactivate.json()["is_active"] is True


def test_admin_can_reset_password(client, admin_headers, regular_user):
    response = client.post(
        f"/api/v1/users/{regular_user.id}/reset-password",
        headers=admin_headers,
        json={"new_password": "BrandNewPassword123!"},
    )
    assert response.status_code == 200

    login = client.post(
        "/api/v1/auth/login", json={"email": regular_user.email, "password": "BrandNewPassword123!"}
    )
    assert login.status_code == 200


def test_admin_can_delete_user(client, admin_headers, regular_user):
    response = client.delete(f"/api/v1/users/{regular_user.id}", headers=admin_headers)
    assert response.status_code == 204

    follow_up = client.get(f"/api/v1/users/{regular_user.id}", headers=admin_headers)
    assert follow_up.status_code == 404
