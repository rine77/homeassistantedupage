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
async def test_registered_writers_reject_parents_regardless_of_child_marker(
    hass, monkeypatch, service, marker
):
    """Even a confirmable parent context must not reach the switch or write."""
    import asyncio
    from datetime import date
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from edupage_api.lunches import Meal, MealType, Menu, Rating
    from ha_test_helpers import MockConfigEntry
    from homeassistant.exceptions import ServiceValidationError

    from custom_components import homeassistantedupage as integration
    from custom_components.homeassistantedupage.const import CONF_PHPSESSID, DOMAIN

    day = date(2026, 12, 14)
    boarder = "synthetic-boarder-for-child-42"
    rating = Rating(day.isoformat(), boarder, 0, 0, 0, 0)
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

    meal_fields = {"date": day.isoformat(), "meal_type": "lunch"}
    service_data = {
        "choose_meal": {**meal_fields, "number": 2},
        "sign_off_meal": meal_fields,
        "rate_meal": {**meal_fields, "menu_number": "B", "quantity": 3, "quality": 7},
        "send_message": {
            "recipients": [str(CHILD_ID)],
            "body": "Synthetic message",
        },
    }[service]
    child_markers = {
        "edubar-only": {"edubar_child": CHILD_ID},
        "missing": {},
        "conflicting": {"edubar_child": OTHER_CHILD_ID, "userhome_child": CHILD_ID},
        "mismatched": {"edubar_child": OTHER_CHILD_ID},
    }[marker]
    origin = f"https://{SCHOOL}.edupage.org"
    with requests_mock.Mocker(session=wrapper.api.session) as http:
        http.get(f"{origin}/portal/", text=_account_page())
        http.get(f"{origin}/user", text=_user_page(**child_markers))
        http.post(f"{origin}/menu/", json={"error": ""})
        http.post(f"{origin}/timeline/", json={"changes": [{"timelineid": 123}]})

        with pytest.raises(ServiceValidationError, match="verified direct student account"):
            await hass.services.async_call(
                DOMAIN, service, {"entry_id": entry.entry_id, **service_data}, blocking=True
            )
    coordinator.async_request_refresh.assert_not_awaited()
    assert [(request.method, request.path) for request in http.request_history] == [
        ("GET", "/user"), ("GET", "/portal/"),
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

    async def fake_collect(edupage, student, student_name, **kwargs):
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


def _account_page_without_children():
    """MyAccount page with a logged-in school box but zero child circles."""
    return (
        f'<div class="account-box selected box-ok">'
        f'<a data-rowid="edupage;{SCHOOL};synthetic-parent;Rodic" '
        f'data-edupage="{SCHOOL}"></a>'
        f"</div>"
    )


def _run_empty_roster_select(student_id=CHILD_ID, switch_text="OK", confirm_page=None):
    wrapper, api = _wrapper_with_api()
    wrapper.verify_server_marker = True
    if confirm_page is None:
        confirm_page = _user_page(
            edubar_child=CHILD_ID,
            userhome_child=CHILD_ID,
            student_firstname="Holiday",
        )
    with requests_mock.Mocker(session=api.session) as http:
        http.get(f"https://{SCHOOL}.edupage.org/portal/", text=_account_page_without_children())
        http.get(f"https://{SCHOOL}.edupage.org/login/switchchild", text=switch_text)
        http.get(
            f"https://{SCHOOL}.edupage.org/user",
            response_list=[
                {"text": _user_page(edubar_child=CHILD_ID, student_firstname="Sdk")},
                {"text": confirm_page},
            ],
        )
        student = wrapper._select_student_context(student_id, SCHOOL)
        history = list(http.request_history)
    return student, api, history, wrapper


def test_empty_roster_falls_back_to_direct_student_id_on_same_school():
    """MyAccount with no child circles still selects the configured child by id."""
    student, api, history, wrapper = _run_empty_roster_select()

    assert student.person_id == CHILD_ID
    assert student.name == "Holiday Child"
    assert api.data["dbi"]["students"][str(CHILD_ID)]["firstname"] == "Holiday"
    assert api.subdomain == SCHOOL
    assert wrapper.grades_attributable is False

    assert [(r.method, r.path_url.split("?")[0]) for r in history] == [
        ("GET", "/portal/"),
        ("GET", "/login/switchchild"),
        ("GET", "/user"),
        ("GET", "/user"),
    ]
    switch_req = history[1]
    assert switch_req.hostname == f"{SCHOOL}.edupage.org"
    assert switch_req.qs["studentid"] == [str(CHILD_ID)]


def test_empty_roster_refused_switch_does_not_adopt_data_or_request_reauth():
    """Server refusing switchchild raises child-context error, never session expiry."""
    wrapper, api = _wrapper_with_api()
    wrapper.verify_server_marker = True
    original_data = dict(api.data)
    with requests_mock.Mocker(session=api.session) as http:
        http.get(
            f"https://{SCHOOL}.edupage.org/portal/",
            text=_account_page_without_children(),
        )
        http.get(f"https://{SCHOOL}.edupage.org/login/switchchild", text="NOT_OK")
        http.get(f"https://{SCHOOL}.edupage.org/user", text=_user_page(edubar_child=CHILD_ID))

        with pytest.raises(EdupageChildContextError) as excinfo:
            wrapper._select_student_context(CHILD_ID, SCHOOL)

        assert not isinstance(excinfo.value, EdupageSessionExpired)
        assert [(r.method, r.path_url.split("?")[0]) for r in http.request_history] == [
            ("GET", "/portal/"),
            ("GET", "/login/switchchild"),
        ]
        assert api.data == original_data


def test_empty_roster_rejects_confirming_page_for_other_child():
    """Switchchild OK is not enough: confirming /user marker must match child."""
    with pytest.raises(EdupageChildContextError):
        _run_empty_roster_select(
            confirm_page=_user_page(
                edubar_child=OTHER_CHILD_ID,
                userhome_child=OTHER_CHILD_ID,
            )
        )


def test_empty_roster_rejects_missing_server_marker():
    """Missing loggedChild marker on confirming /user still rejects."""
    with pytest.raises(EdupageChildContextError):
        _run_empty_roster_select(confirm_page=_user_page())


def test_empty_roster_rejects_child_absent_from_students():
    """Marker match alone is insufficient if child is absent from school students."""
    raw = _user_page(edubar_child=CHILD_ID)
    raw = raw.replace(f'"{CHILD_ID}": {{', f'"{OTHER_CHILD_ID}": {{').replace(
        '"parentStudentids": [42, 43]', f'"parentStudentids": [{OTHER_CHILD_ID}]'
    )
    with pytest.raises(EdupageChildContextError):
        _run_empty_roster_select(confirm_page=raw)


def test_empty_roster_session_expiry_during_switch_still_raises_session_expired():
    """A login page during switch still surfaces EdupageSessionExpired (re-auth path)."""
    wrapper, api = _wrapper_with_api()
    wrapper.verify_server_marker = True
    with requests_mock.Mocker(session=api.session) as http:
        http.get(
            f"https://{SCHOOL}.edupage.org/portal/",
            text=_account_page_without_children(),
        )
        http.get(f"https://{SCHOOL}.edupage.org/login/switchchild", text="OK")
        http.get(
            f"https://{SCHOOL}.edupage.org/user",
            text="<html><body>EduPage login</body></html>",
        )
        with pytest.raises(EdupageSessionExpired):
            wrapper._select_student_context(CHILD_ID, SCHOOL)


@pytest.mark.parametrize("bad_id", ["abc", None, True, 42.9, "4_2"])
def test_empty_roster_invalid_configured_id_never_calls_switchchild(bad_id):
    """Non-integer / boolean configured ids fail closed before switching."""
    wrapper, api = _wrapper_with_api()
    wrapper.verify_server_marker = True
    with requests_mock.Mocker(session=api.session) as http:
        http.get(
            f"https://{SCHOOL}.edupage.org/portal/",
            text=_account_page_without_children(),
        )
        http.get(f"https://{SCHOOL}.edupage.org/login/switchchild", text="OK")
        http.get(f"https://{SCHOOL}.edupage.org/user", text=_user_page(edubar_child=CHILD_ID))

        with pytest.raises(EdupageChildContextError):
            wrapper._select_student_context(bad_id, SCHOOL)

        assert [(r.method, r.path_url.split("?")[0]) for r in http.request_history] == [
            ("GET", "/portal/"),
        ]


def test_non_empty_roster_missing_configured_child_does_not_fallback():
    """Unchanged upstream strictness when MyAccount lists other circles only."""
    other_circle_page = (
        f'<div class="account-box selected box-ok">'
        f'<a data-rowid="edupage;{SCHOOL};synthetic-parent;Rodic" '
        f'data-edupage="{SCHOOL}"></a>'
        f'<ul class="circles"><li>Other Child · '
        f'<a data-uid="{OTHER_CHILD_ID}"></a></li></ul></div>'
    )
    wrapper, api = _wrapper_with_api()
    wrapper.verify_server_marker = True
    with requests_mock.Mocker(session=api.session) as http:
        http.get(f"https://{SCHOOL}.edupage.org/portal/", text=other_circle_page)
        http.get(f"https://{SCHOOL}.edupage.org/login/switchchild", text="OK")
        http.get(f"https://{SCHOOL}.edupage.org/user", text=_user_page(edubar_child=CHILD_ID))

        with pytest.raises(EdupageChildContextError):
            wrapper._select_student_context(CHILD_ID, SCHOOL)

        assert [(r.method, r.path_url.split("?")[0]) for r in http.request_history] == [
            ("GET", "/portal/"),
        ]


async def test_ha_refresh_survives_empty_roster_without_reauth_or_child_swap(hass, monkeypatch):
    """End-to-end HA entry: normal load, then circles vanish on MyAccount.

    Refresh must keep succeeding via direct child selection, publish the
    configured child's data, and never start reauthentication.
    """
    from unittest.mock import AsyncMock, Mock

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
            CONF_STUDENT_NAME: "Synthetic Child",
        },
        source="user",
        entry_id="empty-roster-entry",
        unique_id="empty-roster-unique",
        discovery_keys=set(),
        options={},
        **(
            {"subentries_data": {}}
            if "subentries_data" in signature(config_entries.ConfigEntry).parameters
            else {}
        ),
    )
    entry._async_set_state(
        hass, config_entries.ConfigEntryState.SETUP_IN_PROGRESS, None
    )
    reauth = Mock()
    entry.async_start_reauth = reauth

    async def fake_collect(edupage, student, student_name, **kwargs):
        return {"student": {"id": student.person_id, "name": student.name}}

    monkeypatch.setattr(integration, "_collect_data", fake_collect)
    monkeypatch.setattr(integration, "_setup_services", AsyncMock(return_value=None))
    monkeypatch.setattr(
        hass.config_entries,
        "async_forward_entry_setups",
        AsyncMock(return_value=None),
    )

    state = {"portal": _account_page(), "switch_text": "OK"}
    login_page = _user_page(edubar_child=CHILD_ID, userhome_child=CHILD_ID)
    sdk_page = _user_page(edubar_child=CHILD_ID)

    def portal_text(request, context):
        return state["portal"]

    def switch_text_cb(request, context):
        return state["switch_text"]

    confirm_pages = []

    def user_cb(request, context):
        return confirm_pages.pop(0)

    coordinator = None
    try:
        with requests_mock.Mocker() as http:
            http.get(f"https://{SCHOOL}.edupage.org/portal/", text=portal_text)
            http.get(
                f"https://{SCHOOL}.edupage.org/login/switchchild",
                text=switch_text_cb,
            )
            http.get(f"https://{SCHOOL}.edupage.org/user", text=user_cb)

            def queue_cycle(confirm_firstname):
                confirm_pages.extend([
                    login_page,
                    sdk_page,
                    _user_page(
                        edubar_child=CHILD_ID,
                        userhome_child=CHILD_ID,
                        student_firstname=confirm_firstname,
                    ),
                ])

            # Initial setup fetches /user twice before switching (initial
            # session login + first-refresh login), then SDK switch + confirm.
            confirm_pages.extend([login_page, login_page, sdk_page])
            confirm_pages.append(
                _user_page(
                    edubar_child=CHILD_ID,
                    userhome_child=CHILD_ID,
                    student_firstname="Normal",
                )
            )
            assert await integration.async_setup_entry(hass, entry) is True
            coordinator = hass.data[DOMAIN][entry.entry_id]
            assert coordinator.data["student"]["id"] == CHILD_ID
            assert coordinator.data["student"]["name"] == "Normal Child"

            # Next refresh: MyAccount has zero child circles, switch still OK.
            state["portal"] = _account_page_without_children()
            queue_cycle("Holiday")
            await coordinator.async_refresh()
            assert coordinator.last_update_success is True
            assert coordinator.data["student"] == {
                "id": CHILD_ID,
                "name": "Holiday Child",
            }
            reauth.assert_not_called()

            # Next refresh: server refuses switchchild -> failed update, no reauth,
            # previously confirmed data retained.
            state["switch_text"] = "ERROR"
            confirm_pages.clear()
            confirm_pages.append(login_page)
            await coordinator.async_refresh()
            assert coordinator.last_update_success is False
            assert coordinator.data["student"] == {
                "id": CHILD_ID,
                "name": "Holiday Child",
            }
            reauth.assert_not_called()
    finally:
        if coordinator is not None:
            await coordinator.async_shutdown()
