"""Socket-disabled write regressions adapted from independent QA of 9217364."""

import asyncio
from base64 import b64decode
from datetime import date
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock
from urllib.parse import parse_qs
import zlib

from edupage_api.lunches import Meal, MealType, Menu, Rating
from ha_test_helpers import MockConfigEntry
from homeassistant.exceptions import HomeAssistantError
import pytest
import requests_mock
from voluptuous import Invalid

from custom_components import homeassistantedupage as integration
from custom_components.homeassistantedupage.const import CONF_PHPSESSID, DOMAIN
from custom_components.homeassistantedupage.homeassistant_edupage import Edupage

STUDENT, SIBLING = 707, 809
SCHOOL = "independent-fixture"
ORIGIN = f"https://{SCHOOL}.edupage.org"
COOKIE = "qa-current-session"
DAY = date(2026, 10, 4)
BOARDER, SIBLING_BOARDER = "qa-boarder-alpha", "qa-boarder-bravo"
MEAL_SERVICES = ("choose_meal", "sign_off_meal", "rate_meal")


def _user_page(user_id, *, home_child=None, edubar_child=None):
    students = {
        str(person_id): {
            "firstname": first,
            "lastname": "Sample",
            "numberinclass": number,
            "classid": 11,
            "gender": "F",
            "datefrom": "2020-01-01",
        }
        for person_id, first, number in ((STUDENT, "Alpha", 1), (SIBLING, "Bravo", 2))
    }
    data = {
        "parentStudentids": [STUDENT, SIBLING] if user_id == "qa-parent-Rodic" else [],
        "items": [],
        "userProps": {},
        "dbi": {"students": students, "teachers": {}, "parents": {}},
    }
    if user_id is not None:
        data["userid"] = user_id
    if home_child is not None:
        data["loggedChild"] = home_child
    edubar = (
        '<script>edubar('
        + json.dumps({"loggedUser": "Rodic-1", "loggedChild": edubar_child})
        + ');</script>'
        if edubar_child is not None
        else ""
    )
    return edubar + f'<script>$j("#qa").userhome({json.dumps(data)});</script>'


def _portal():
    return (
        '<div class="account-box selected box-ok">'
        f'<a data-rowid="edupage;{SCHOOL};qa-parent;Rodic" data-edupage="{SCHOOL}"></a>'
        f'<ul class="circles"><li>Alpha Sample <a data-uid="{STUDENT}"></a></li>'
        f'<li>Bravo Sample <a data-uid="{SIBLING}"></a></li></ul></div>'
    )


@pytest.mark.parametrize("service", (*MEAL_SERVICES, "send_message"))
@pytest.mark.parametrize(
    "scenario",
    [
        "parent",
        "parent-sibling-boarder-legacy",
        "parent-sibling-boarder-edubar-only",
        "parent-no-cached-menu",
        "unknown-after-student",
        "different-student",
        "no-session-after-student",
        "direct-student",
    ],
)
async def test_registered_writers_require_fresh_direct_student(hass, monkeypatch, service, scenario):
    """Observe real SDK requests rather than trusting the selected child or cache."""
    parent = scenario.startswith("parent")
    boarder = SIBLING_BOARDER if "sibling-boarder" in scenario else BOARDER
    rating = Rating(DAY.isoformat(), boarder, 0, 0, 0, 0)
    meal = Meal(
        None, None, 2, ["A", "B"], None, "Lunch",
        [Menu("Invented menu", "", "", "B", rating)],
        DAY, "A", MealType.LUNCH, boarder, "2",
    )
    no_session = scenario == "no-session-after-student"
    entry = MockConfigEntry(domain=DOMAIN, data={} if no_session else {CONF_PHPSESSID: COOKIE})
    entry.add_to_hass(hass)
    wrapper = Edupage(hass, "qa-previous-session")
    coordinator = SimpleNamespace(
        config_entry=entry,
        edupage=wrapper,
        username="qa-account",
        student_id=STUDENT,
        subdomain=SCHOOL,
        fetch_lock=asyncio.Lock(),
        session_context_lock=asyncio.Lock(),
        async_request_refresh=AsyncMock(),
        data={
            "student": {"id": STUDENT, "name": "Alpha Sample"},
            "grades_attributable": True,
            "canteen_menu": {} if scenario == "parent-no-cached-menu" else {DAY: [meal]},
            "data_ok": {"canteen_menu": True},
        },
    )
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    monkeypatch.setattr(integration, "_services_ready", False)
    await integration._setup_services(hass)
    fields = {"date": DAY.isoformat(), "meal_type": "lunch"}
    service_data = {
        "choose_meal": {**fields, "number": 2},
        "sign_off_meal": fields,
        "rate_meal": {**fields, "menu_number": "B", "quantity": 4, "quality": 8},
        "send_message": {"recipients": ["Bravo Sample"], "body": "QA dry message recipient Bravo"},
    }[service]

    if scenario.endswith("after-student"):
        # Establish a real prior success, not just the default grades flag.
        with requests_mock.Mocker(session=wrapper.api.session) as previous:
            previous.get(f"{ORIGIN}/user", text=_user_page(f"Student{STUDENT}"))
            await wrapper.login("qa-account", SCHOOL, "qa-previous-session")
            student = await hass.async_add_executor_job(wrapper._select_student_context, STUDENT, SCHOOL)
            assert student.person_id == STUDENT

    with requests_mock.Mocker(session=wrapper.api.session) as http:
        if parent:
            parent_id = "qa-parent-Rodic"
            http.get(f"{ORIGIN}/portal/", text=_portal())
            http.get(f"{ORIGIN}/login/switchchild?studentid={STUDENT}", text="OK", complete_qs=True)
            marker = None if scenario.endswith("edubar-only") else STUDENT
            http.get(f"{ORIGIN}/user", [
                {"text": _user_page(parent_id, home_child=STUDENT)},
                {"text": _user_page(parent_id, home_child=marker)},
                {"text": _user_page(parent_id, edubar_child=STUDENT)},
            ])
        elif not no_session:
            login_id = {
                "different-student": f"Student{SIBLING}",
                "unknown-after-student": None,
                "direct-student": f"Student{STUDENT}",
            }[scenario]
            http.get(f"{ORIGIN}/user", text=_user_page(login_id))
        http.post(f"{ORIGIN}/menu/", json={"error": ""})
        http.post(f"{ORIGIN}/timeline/", json={"changes": [{"timelineid": 64}]})
        error = None
        try:
            await hass.services.async_call(
                DOMAIN, service, {"entry_id": entry.entry_id, **service_data}, blocking=True
            )
        except (HomeAssistantError, Invalid) as exc:
            error = exc

    writes = [request for request in http.request_history if request.method == "POST"]
    if scenario != "direct-student":
        assert writes == [], [(request.path, request.text) for request in writes]
        assert isinstance(error, HomeAssistantError), repr(error)
        assert "verified direct student account" in str(error)
        coordinator.async_request_refresh.assert_not_awaited()
        return

    assert error is None
    (read, write) = http.request_history
    assert (read.method, read.path) == ("GET", "/user")
    assert writes == [write]
    assert read.headers["Cookie"] == write.headers["Cookie"] == f"PHPSESSID={COOKIE}"
    form = parse_qs(write.text)
    if service == "send_message":
        assert write.path == "/timeline/"
        assert write.qs["akcia"] == ["createitem"]
        (encoded,) = form["eqap"]
        payload = parse_qs(zlib.decompress(b64decode(encoded.removeprefix("dz:")), -15).decode())
        assert payload["selectedUser"] == [f"Student{SIBLING}"]
        assert payload["text"] == [service_data["body"]]
        coordinator.async_request_refresh.assert_not_awaited()
        return

    assert write.path == "/menu/"
    if service == "rate_meal":
        assert form == {
            "akcia": ["ulozHodnotenia"], "stravnikid": [BOARDER],
            "mysqlDate": [DAY.isoformat()], "jedlo_dna": ["2"],
            "mnozstvo": ["4"], "kvalita": ["8"],
        }
    else:
        assert form["akcia"] == ["ulozJedlaStravnika"]
        assert json.loads(form["jedlaStravnika"][0]) == {
            "stravnikid": BOARDER, "mysqlDate": DAY.isoformat(),
            "jids": {"2": "B" if service == "choose_meal" else "AX"},
            "view": "pc_listok", "pravo": "Student",
        }
    coordinator.async_request_refresh.assert_awaited_once()
