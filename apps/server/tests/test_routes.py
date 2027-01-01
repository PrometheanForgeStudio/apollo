"""Who may call each route."""

import re

from conftest import add_user
from fastapi.testclient import TestClient

# fireWebhook: its secret address is the key.
PUBLIC = {"getAuthStatus", "setupAdmin", "login", "fireWebhook"}

# Every other route is admin-only. A new route is admin-only until it is listed here on
# purpose, so a forgotten guard fails this test instead of shipping.
USER_OPERATIONS = {
    "logout",
    "changePassword",
    "getAppearance",
    "setAppearance",
    "getSystemSettings",
    "getAiSettings",
    "getCapabilities",
    "getVersion", "listPluginWeb",
    "getUpdateStatus",
}



def test_routes_are_admin_only_unless_listed(admin: TestClient) -> None:
    user = add_user(admin)
    anon = TestClient(admin.app)
    seen = set()
    for path, item in admin.app.openapi()["paths"].items():
        for method, spec in item.items():
            op, url = spec["operationId"], re.sub(r"\{[^}]+\}", "1", path)
            seen.add(op)
            if op in PUBLIC:
                continue
            assert anon.request(method, url).status_code == 401, f"{op} must need a session"
            if op not in USER_OPERATIONS:
                assert user.request(method, url).status_code == 403, f"{op} must be admin-only"
    assert seen >= PUBLIC | USER_OPERATIONS
