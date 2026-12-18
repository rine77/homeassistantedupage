"""Setup verifies the /user child marker from the same response it adopts.

The SDK 0.15.0 ``switch_to_child()`` reads ``/user`` and then overwrites its
parsed selected-child id with the requested id. Some parent accounts receive a
``userhome`` payload without ``loggedChild``; the page may still name the
active child in the outer ``edubar(...)`` script. The wrapper therefore reads
``/user`` itself, verifies every server marker, and parses that very response
into ``api.data`` before any child-scoped data is read.
"""

import json
from inspect import signature

import pytest
import requests_mock
from edupage_api import Edupage as SdkEdupage

from custom_components.homeassistantedupage.homeassistant_edupage import (
    Edupage as Wrapper,
    EdupageChildContextError,
    EdupageSessionExpired,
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
    wrapper.verify_server_marker = False
    return wrapper, api


def _run_setup(first_response, second_response):
    wrapper, api = _wrapper_with_api()
    wrapper.verify_server_marker = True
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


@pytest.mark.parametrize(
    "marker", ["edubar-only", "missing", "conflicting", "mismatched"]
)
@pytest.mark.parametrize(
    "service", ["choose_meal", "sign_off_meal", "rate_meal", "send_message"]
)
async def test_registered_writers_require_confirming_user_page(
    hass, monkeypatch, service, marker
):
    """The SDK sends a dry write only after matching /user evidence."""
    import asyncio
    from base64 import b64decode
    from datetime import date
    from types import SimpleNamespace
    from unittest.mock import AsyncMock
    from urllib.parse import parse_qs
    import zlib

    from edupage_api.lunches import Meal, MealType, Menu, Rating
    from ha_test_helpers import MockConfigEntry

    from custom_components import homeassistantedupage as integration
    from custom_components.homeassistantedupage.const import CONF_PHPSESSID, DOMAIN

    day = date(2026, 12, 14)
    day_text = day.isoformat()
    boarder = "synthetic-boarder-for-child-42"
    rating = Rating(day_text, boarder, 0, 0, 0, 0)
    menu = Menu("Synthetic menu", "", "", "B", rating)
    meal = Meal(
        None, None, 2, ["A", "B"], None, "Lunch", [menu], day,
        "A", MealType.LUNCH, boarder, "2",
    )
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_PHPSESSID: "current-session"})
    entry.add_to_hass(hass)
    wrapper = Wrapper(hass, "previous-session")
    coordinator = SimpleNamespace(
        config_entry=entry, edupage=wrapper, username="synthetic-parent",
        student_id=CHILD_ID, subdomain=SCHOOL, fetch_lock=asyncio.Lock(),
        session_context_lock=asyncio.Lock(), async_request_refresh=AsyncMock(),
        data={"canteen_menu": {day: [meal]}},
    )
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    monkeypatch.setattr(integration, "_services_ready", False)
    await integration._setup_services(hass)

    meal_fields = {"date": day_text, "meal_type": "lunch"}
    service_data = {
        "choose_meal": {**meal_fields, "number": 2},
        "sign_off_meal": meal_fields,
        "rate_meal": {**meal_fields, "menu_number": "B", "quantity": 3, "quality": 7},
        "send_message": {
            "recipients": ["Confirmed Child" if marker == "edubar-only" else str(CHILD_ID)],
            "body": "Synthetic message",
        },
    }[service]
    confirming = {
        "edubar-only": {"edubar_child": CHILD_ID},
        "missing": {},
        "conflicting": {"edubar_child": OTHER_CHILD_ID, "userhome_child": CHILD_ID},
        "mismatched": {"edubar_child": OTHER_CHILD_ID},
    }[marker]
    origin = f"https://{SCHOOL}.edupage.org"
    sdk_switch_page = _user_page(
        userhome_child=None if marker == "edubar-only" else CHILD_ID,
        student_firstname="Unconfirmed",
    )
    with requests_mock.Mocker(session=wrapper.api.session) as http:
        http.get(f"{origin}/portal/", text=_account_page())
        http.get(f"{origin}/login/switchchild", text="OK")
        http.get(
            f"{origin}/user",
            [
                {"text": _user_page(userhome_child=CHILD_ID)},  # stored-session restore
                {"text": sdk_switch_page},
                {"text": _user_page(**confirming, student_firstname="Confirmed")},
            ],
        )
        http.post(f"{origin}/menu/", json={"error": ""})
        http.post(f"{origin}/timeline/", json={"changes": [{"timelineid": 123}]})

        selection_error = None
        try:
            await hass.services.async_call(
                DOMAIN, service, {"entry_id": entry.entry_id, **service_data}, blocking=True
            )
        except EdupageChildContextError as exc:
            selection_error = exc

    requests = http.request_history
    writes = [request for request in requests if request.method == "POST"]
    if marker != "edubar-only":
        assert writes == [], "unverified context reached the write endpoint"
        assert selection_error is not None
        coordinator.async_request_refresh.assert_not_awaited()
    else:
        assert selection_error is None
        (write,) = writes
        assert write.headers["Cookie"] == "PHPSESSID=current-session"
        assert requests.index(write) > max(
            i for i, req in enumerate(requests) if req.path == "/user"
        )
        form = parse_qs(write.text)
        if service == "send_message":
            assert write.path == "/timeline/"
            assert write.qs["akcia"] == ["createitem"]
            (encoded,) = form["eqap"]
            compressed = b64decode(encoded.removeprefix("dz:"))
            payload = parse_qs(zlib.decompress(compressed, -15).decode())
            assert payload["selectedUser"] == ["Student42"]
            assert payload["text"] == ["Synthetic message"]
        elif service == "rate_meal":
            assert write.path == "/menu/"
            assert form == {
                "akcia": ["ulozHodnotenia"], "stravnikid": [boarder],
                "mysqlDate": [day_text], "jedlo_dna": ["2"],
                "kvalita": ["7"], "mnozstvo": ["3"],
            }
        else:
            assert write.path == "/menu/"
            assert form["akcia"] == ["ulozJedlaStravnika"]
            assert json.loads(form["jedlaStravnika"][0]) == {
                "stravnikid": boarder, "mysqlDate": day_text,
                "jids": {"2": "B" if service == "choose_meal" else "AX"},
                "view": "pc_listok", "pravo": "Student",
            }
    assert [request.path for request in requests if request.method == "GET"] == [
        "/user", "/portal/", "/login/switchchild", "/user", "/user",
    ]


def test_setup_raises_session_expired_when_new_user_fetch_is_login_page():
    """A login page on the setup-only /user fetch is session expiry, not a marker error."""
    wrapper, api = _wrapper_with_api()
    wrapper.verify_server_marker = True
    with requests_mock.Mocker(session=api.session) as http:
        http.get(f"https://{SCHOOL}.edupage.org/portal/", text=_account_page())
        http.get(f"https://{SCHOOL}.edupage.org/login/switchchild", text="OK")
        http.get(
            f"https://{SCHOOL}.edupage.org/user",
            response_list=[
                {"text": _user_page(edubar_child=CHILD_ID, userhome_child=CHILD_ID)},
                {"text": "<html><body>EduPage login</body></html>"},
            ],
        )

        with pytest.raises(EdupageSessionExpired):
            wrapper._select_student_context(CHILD_ID, SCHOOL)


async def test_setup_starts_reauth_when_new_user_fetch_returns_login_page(hass):
    """Initial setup triggers HA reauthentication for expiry on the new fetch."""
    from inspect import signature
    from unittest.mock import Mock

    from homeassistant import config_entries

    from custom_components.homeassistantedupage import async_setup_entry
    from custom_components.homeassistantedupage.const import (
        CONF_PHPSESSID,
        CONF_STUDENT_ID,
        CONF_STUDENT_NAME,
        CONF_SUBDOMAIN,
        DOMAIN,
    )

    entry = config_entries.ConfigEntry(
        version=1,
        minor_version=1,
        domain=DOMAIN,
        title="Edupage (Synthetic Child)",
        data={
            "username": "synthetic-parent",
            CONF_SUBDOMAIN: SCHOOL,
            CONF_PHPSESSID: "synthetic-session",
            CONF_STUDENT_ID: CHILD_ID,
            CONF_STUDENT_NAME: "Synthetic Child",
        },
        source="user",
        entry_id="marker-reauth-entry",
        unique_id="marker-reauth-unique",
        discovery_keys=set(),
        options={},
        **(
            {"subentries_data": {}}
            if "subentries_data" in signature(config_entries.ConfigEntry).parameters
            else {}
        ),
    )
    entry._async_set_state(
        hass,
        config_entries.ConfigEntryState.SETUP_IN_PROGRESS,
        None,
    )
    reauth = Mock()
    entry.async_start_reauth = reauth
    valid_page = _user_page(edubar_child=CHILD_ID, userhome_child=CHILD_ID)

    with requests_mock.Mocker() as http:
        http.get(f"https://{SCHOOL}.edupage.org/portal/", text=_account_page())
        http.get(f"https://{SCHOOL}.edupage.org/login/switchchild", text="OK")
        http.get(
            f"https://{SCHOOL}.edupage.org/user",
            response_list=[
                {"text": valid_page},
                {"text": valid_page},
                {"text": "<html><body>EduPage login</body></html>"},
            ],
        )

        result = await async_setup_entry(hass, entry)

    assert result is False
    reauth.assert_called_once()
    assert entry.entry_id not in hass.data.get(DOMAIN, {})


async def test_ha_entry_load_and_refresh_publish_only_confirmed_data(hass, monkeypatch):
    """Same HA entry: load and later regular refresh adopt only confirmed data."""
    from unittest.mock import AsyncMock

    from homeassistant import config_entries

    from custom_components import homeassistantedupage as integration
    from custom_components.homeassistantedupage.const import (
        CONF_PHPSESSID,
        CONF_STUDENT_ID,
        CONF_STUDENT_NAME,
        CONF_SUBDOMAIN,
        DOMAIN,
    )

    entry = config_entries.ConfigEntry(
        version=1,
        minor_version=1,
        domain=DOMAIN,
        title="Edupage (Synthetic Child)",
        data={
            "username": "synthetic-parent",
            CONF_SUBDOMAIN: SCHOOL,
            CONF_PHPSESSID: "synthetic-session",
            CONF_STUDENT_ID: CHILD_ID,
            CONF_STUDENT_NAME: "Stored Name",
        },
        source="user",
        entry_id="marker-refresh-entry",
        unique_id="marker-refresh-unique",
        discovery_keys=set(),
        options={},
        **(
            {"subentries_data": {}}
            if "subentries_data" in signature(config_entries.ConfigEntry).parameters
            else {}
        ),
    )
    entry._async_set_state(
        hass,
        config_entries.ConfigEntryState.SETUP_IN_PROGRESS,
        None,
    )

    async def fake_collect(edupage, student, student_name):
        return {"student": {"id": student.person_id, "name": student_name}}

    monkeypatch.setattr(integration, "_collect_data", fake_collect)
    monkeypatch.setattr(integration, "_setup_services", AsyncMock(return_value=None))
    monkeypatch.setattr(
        hass.config_entries,
        "async_forward_entry_setups",
        AsyncMock(return_value=None),
    )

    login_page = _user_page(
        edubar_child=CHILD_ID, userhome_child=CHILD_ID, student_firstname="Login"
    )
    sdk_page = _user_page(
        edubar_child=CHILD_ID, student_firstname="Sdk Stale"
    )
    user_responses = [
        # initial setup: pre-login, fetch-login, SDK switch, wrapper confirm
        login_page,
        login_page,
        sdk_page,
        _user_page(edubar_child=CHILD_ID, student_firstname="Setup Confirmed"),
        # first regular refresh: login at fetch start, SDK switch, confirm
        login_page,
        sdk_page,
        _user_page(edubar_child=CHILD_ID, student_firstname="Refresh Confirmed"),
        # second regular refresh: valid page, but no child marker
        login_page,
        sdk_page,
        _user_page(student_firstname="Should Not Publish"),
        # third regular refresh: marker contradicts the configured child
        login_page,
        sdk_page,
        _user_page(
            edubar_child=OTHER_CHILD_ID,
            student_firstname="Should Not Publish Either",
        ),
    ]

    coordinator = None
    try:
        with requests_mock.Mocker() as http:
            http.get(f"https://{SCHOOL}.edupage.org/portal/", text=_account_page())
            http.get(f"https://{SCHOOL}.edupage.org/login/switchchild", text="OK")
            http.get(
                f"https://{SCHOOL}.edupage.org/user",
                response_list=[{"text": page} for page in user_responses],
            )

            assert await integration.async_setup_entry(hass, entry) is True
            coordinator = hass.data[DOMAIN][entry.entry_id]
            assert coordinator.data["student"]["name"] == "Setup Confirmed Child"

            await coordinator.async_refresh()
            assert coordinator.last_update_success is True
            assert coordinator.data["student"]["name"] == "Refresh Confirmed Child"

            await coordinator.async_refresh()
            assert coordinator.last_update_success is False
            assert coordinator.data["student"]["name"] == "Refresh Confirmed Child"

            await coordinator.async_refresh()
            assert coordinator.last_update_success is False
            assert coordinator.data["student"]["name"] == "Refresh Confirmed Child"
    finally:
        if coordinator is not None:
            await coordinator.async_shutdown()
