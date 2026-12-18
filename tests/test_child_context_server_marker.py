"""Setup verifies the /user child marker from the same response it adopts.

The SDK 0.15.0 ``switch_to_child()`` reads ``/user`` and then overwrites its
parsed selected-child id with the requested id. Some parent accounts receive a
``userhome`` payload without ``loggedChild``; the page may still name the
active child in the outer ``edubar(...)`` script. The wrapper therefore reads
``/user`` itself, verifies every server marker, and parses that very response
into ``api.data`` before any child-scoped data is read.
"""

import json

import pytest
import requests_mock
from edupage_api import Edupage as SdkEdupage

from custom_components.homeassistantedupage.homeassistant_edupage import (
    Edupage as Wrapper,
    EdupageChildContextError,
)

SCHOOL = "school-a"
CHILD_ID = 42
OTHER_CHILD_ID = CHILD_ID + 1


class _FakeHass:
    async def async_add_executor_job(self, func, *args, **kwargs):
        return func(*args, **kwargs)


def _account_page():
    return (
        f'<div class="account-box selected box-ok">'
        f'<a data-rowid="edupage;{SCHOOL};synthetic-parent;Rodic" '
        f'data-edupage="{SCHOOL}"></a>'
        f'<ul class="circles"><li>Synthetic Child · '
        f'<a data-uid="{CHILD_ID}"></a></li></ul></div>'
    )


def _user_page(
    *,
    edubar_child=None,
    userhome_child=None,
    student_firstname="Synthetic",
):
    """One /user page with optional edubar and userhome child markers."""
    edubar = ""
    if edubar_child is not None:
        edubar = (
            '<script>edubar('
            f'{{"loggedUser":"Rodic-1","loggedChild":{edubar_child},"lang":"sk"}}'
            ");</script>\n"
        )
    payload = {
        "userid": "synthetic-parent-Rodic",
        "parentStudentids": [CHILD_ID, OTHER_CHILD_ID],
        "dbi": {
            "students": {
                str(CHILD_ID): {
                    "firstname": student_firstname,
                    "lastname": "Child",
                    "numberinclass": 1,
                    "classid": 7,
                    "gender": "F",
                    "datefrom": "2020-01-01",
                }
            },
            "subjects": {},
            "classes": {},
            "teachers": {},
            "parents": {},
            "classrooms": {},
        },
        "items": [],
        "userProps": {},
    }
    if userhome_child is not None:
        payload["loggedChild"] = userhome_child
    return (
        edubar
        + f'<script>$j("#x").userhome({json.dumps(payload)});</script>'
    )


def _wrapper_with_api():
    api = SdkEdupage()
    api.is_logged_in = True
    api.subdomain = SCHOOL
    api.username = "synthetic-parent"
    api.data = {"userid": "synthetic-parent-Rodic"}
    wrapper = Wrapper.__new__(Wrapper)
    wrapper.hass = _FakeHass()
    wrapper.api = api
    wrapper.sessionid = "synthetic-session"
    return wrapper, api


def _run_setup(first_response, second_response):
    wrapper, api = _wrapper_with_api()
    with requests_mock.Mocker(session=api.session) as http:
        http.get(f"https://{SCHOOL}.edupage.org/portal/", text=_account_page())
        http.get(f"https://{SCHOOL}.edupage.org/login/switchchild", text="OK")
        http.get(
            f"https://{SCHOOL}.edupage.org/user",
            response_list=[
                {"text": first_response},
                {"text": second_response},
            ],
        )
        student = wrapper._select_student_context(CHILD_ID, SCHOOL)
        user_requests = [
            request
            for request in http.request_history
            if request.url.endswith("/user")
        ]
    return student, api, user_requests


def test_setup_uses_edubar_marker_and_data_from_confirming_response():
    """No loggedChild in userhome, edubar confirms A -> load with A's data."""
    student, api, user_requests = _run_setup(
        _user_page(student_firstname="Stale"),
        _user_page(edubar_child=CHILD_ID, student_firstname="Confirmed"),
    )

    assert student.person_id == CHILD_ID
    assert student.name == "Confirmed Child"
    assert "loggedChild" not in api.data
    assert api.data["dbi"]["students"][str(CHILD_ID)]["firstname"] == "Confirmed"
    assert len(user_requests) == 2


def test_setup_rejects_edubar_marker_for_another_child():
    """No loggedChild in userhome, edubar reports B -> reject."""
    with pytest.raises(EdupageChildContextError):
        _run_setup(
            _user_page(edubar_child=CHILD_ID),
            _user_page(edubar_child=OTHER_CHILD_ID),
        )


def test_setup_rejects_conflicting_edubar_and_userhome_markers():
    """Contradictory server markers cannot confirm the configured child."""
    with pytest.raises(EdupageChildContextError):
        _run_setup(
            _user_page(edubar_child=CHILD_ID),
            _user_page(edubar_child=CHILD_ID, userhome_child=OTHER_CHILD_ID),
        )


def test_setup_rejects_mismatched_userhome_marker_without_edubar():
    """The legacy userhome loggedChild stays an independent check."""
    with pytest.raises(EdupageChildContextError):
        _run_setup(
            _user_page(userhome_child=CHILD_ID),
            _user_page(userhome_child=OTHER_CHILD_ID),
        )


def test_setup_rejects_missing_server_marker():
    """Neither edubar nor userhome names the active child -> reject."""
    with pytest.raises(EdupageChildContextError):
        _run_setup(_user_page(), _user_page())


@pytest.mark.parametrize("marker", [True, "null", '"abc"'])
def test_setup_rejects_invalid_server_marker(marker):
    """Non-numeric, boolean and null markers are invalid, not confirmation."""
    with pytest.raises(EdupageChildContextError):
        _run_setup(
            _user_page(edubar_child=marker),
            _user_page(edubar_child=marker),
        )


def test_setup_accepts_legacy_userhome_marker_without_edubar():
    """Accounts whose userhome still carries loggedChild keep loading."""
    student, api, _ = _run_setup(
        _user_page(userhome_child=CHILD_ID),
        _user_page(userhome_child=CHILD_ID, student_firstname="Legacy"),
    )

    assert student.person_id == CHILD_ID
    assert student.name == "Legacy Child"
    assert api.data["loggedChild"] == CHILD_ID
