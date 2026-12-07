from __future__ import annotations

import pytest


def test_guest_identity_and_documented_guest_permissions(page, guest_session, api_url):
    """Check only permissions and identity explicitly defined by the context."""
    assert guest_session["status"] == "guest"
    assert guest_session.get("roles", []) == [], "The context defines guests as having no role."

    profiles = page.context.request.get(f"{api_url}/api/report-profiles")
    assert profiles.status == 200, f"Profiles are available to any session; got HTTP {profiles.status}"

    # Moderation queue access is explicitly admin-only. A missing route is a block,
    # not evidence that the permission check passed.
    queue = page.context.request.get(f"{api_url}/api/moderation/queue")
    if queue.status == 404:
        pytest.skip("BLOCKED: moderation queue is not implemented in the running application.")
    assert queue.status in {401, 403}, (
        f"A guest must be denied the admin-only moderation queue; got HTTP {queue.status}."
    )


@pytest.mark.parametrize("role", ["student", "guide", "department", "admin"])
def test_role_preview_and_permission_matrix_requires_real_role_sessions(role, page):
    """Do not simulate role sessions or map the Department persona to another role."""
    if role == "department":
        pytest.skip(
            "BLOCKED: Department is a persona, not a defined API role. The context defines student, guide, admin; mapping requires team confirmation."
        )
    pytest.skip(
        f"BLOCKED: no real {role} account/session fixture or auth request body is provided in the inspected source or workspace. "
        "Add verified team credentials/session setup before asserting that role's permissions."
    )

