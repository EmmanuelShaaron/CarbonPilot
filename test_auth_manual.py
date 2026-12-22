
from app import app
import uuid


def test_authentication():

    app.config["TESTING"] = True

    client = app.test_client()

    # --------------------------------
    # 1. TEST WITHOUT LOGIN
    # --------------------------------

    print("\n1. Testing protected pages without login")

    protected_pages = [
        "/dashboard",
        "/setup",
        "/data-entry",
        "/records",
        "/simulator",
        "/passport"
    ]

    for page in protected_pages:

        response = client.get(page, follow_redirects=False)

        print(
            page,
            "Status:",
            response.status_code,
            "Redirect:",
            response.location
        )

        assert response.status_code == 302
        assert "/login" in response.location

    # --------------------------------
    # 2. REGISTER A NEW USER
    # --------------------------------

    print("\n2. Testing registration")

    email = f"test_{uuid.uuid4().hex[:8]}@example.com"

    response = client.post(
        "/register",
        data={
            "full_name": "Test User",
            "email": email,
            "password": "Carbon123",
            "confirm_password": "Carbon123"
        },
        follow_redirects=False
    )

    print("Registration status:", response.status_code)

    assert response.status_code == 302

    # --------------------------------
    # 3. CHECK AUTHENTICATED ACCESS
    # --------------------------------

    print("\n3. Testing dashboard after registration")

    response = client.get(
        "/dashboard",
        follow_redirects=False
    )

    print("Dashboard status:", response.status_code)

    # A newly registered user has no company yet.
    # They should be redirected to company setup.
    assert response.status_code == 302
    assert "/setup" in response.location

    # --------------------------------
    # 4. LOGOUT
    # --------------------------------

    print("\n4. Testing logout")

    response = client.post(
        "/logout",
        follow_redirects=False
    )

    print("Logout status:", response.status_code)

    assert response.status_code == 302

    # --------------------------------
    # 5. CHECK DASHBOARD AFTER LOGOUT
    # --------------------------------

    print("\n5. Testing dashboard after logout")

    response = client.get(
        "/dashboard",
        follow_redirects=False
    )

    print("Dashboard after logout:", response.status_code)
    print("Redirect:", response.location)

    assert response.status_code == 302
    assert "/login" in response.location

    print("\nALL AUTHENTICATION TESTS PASSED!")


if __name__ == "__main__":
    test_authentication()
