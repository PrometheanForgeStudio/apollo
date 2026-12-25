from conftest import add_user
from fastapi.testclient import TestClient


def test_done_once_for_the_whole_app(admin: TestClient) -> None:
    assert admin.get("/api/onboarding").json() == {"completed": False}
    assert admin.put("/api/onboarding", json={"completed": True}).status_code == 200
    other = add_user(admin, "bob", is_admin=True)
    assert other.get("/api/onboarding").json() == {"completed": True}
