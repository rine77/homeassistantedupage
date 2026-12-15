"""Synthetic, real-SDK checks for the edupage-api 0.15.0 migration."""

import asyncio
import json
import re
import threading
from datetime import date
from inspect import signature
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import AsyncMock

import pytest
import requests_mock
from edupage_api import Edupage as SdkEdupage
from edupage_api.people import EduStudent, Gender
from edupage_api.grades import Term
from homeassistant import config_entries
from homeassistant.const import CONF_USERNAME
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.homeassistantedupage.const import (
    CONF_PHPSESSID,
    CONF_STUDENT_ID,
    CONF_STUDENT_NAME,
    CONF_SUBDOMAIN,
    DOMAIN,
)
from custom_components.homeassistantedupage.homeassistant_edupage import (
    Edupage as Wrapper,
    EdupageChildContextError,
    EdupageSessionExpired,
)


SCHOOL = "school-a"
CHILD_ID = 42
DAY = date(2026, 12, 14)


def _userhome_data(logged_child=CHILD_ID):
    return {
        "userid": "synthetic-parent-Rodic",
        "loggedChild": logged_child,
        "dp": {"year": 2026},
        "dbi": {
            "students": {
                str(logged_child): {
                    "firstname": "Synthetic",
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
        "items": [
            {
                "timelineid": str(logged_child),
                "data": "{}",
                "typ": "homework",
                "timestamp": "2026-12-14 08:00:00",
                "text": f"synthetic-todo-{logged_child}",
                "user_meno": "*",
                "vlastnik_meno": "*",
            }
        ],
        "userProps": {
            str(logged_child): {"doneMaxCas": "2026-12-14 09:00:00"}
        },
    }


def _userhome(logged_child=CHILD_ID):
    return f"userhome({json.dumps(_userhome_data(logged_child))});"


class _FakeHass:
    async def async_add_executor_job(self, func, *args, **kwargs):
        return func(*args, **kwargs)


def _sdk_wrapper(api):
    wrapper = Wrapper.__new__(Wrapper)
    wrapper.hass = _FakeHass()
    wrapper.api = api
    wrapper.sessionid = "synthetic-session"
    return wrapper


def _parent_api():
    api = SdkEdupage()
    api.is_logged_in = True
    api.subdomain = SCHOOL
    api.username = "synthetic-parent"
    api.data = _userhome_data()
    return api


def _student():
    return EduStudent(
        CHILD_ID,
        "Synthetic Child",
        Gender.FEMALE,
        None,
        7,
        1,
    )


def test_text_grades_parent_path_works_with_sdk_015():
    """A successful child read must not call the removed switch_to_parent()."""
    api = _parent_api()
    child = _student()
    wrapper = _sdk_wrapper(api)

    with requests_mock.Mocker(session=api.session) as http:
        http.get(
            f"https://{SCHOOL}.edupage.org/portal/",
            text=_account_page((SCHOOL, [CHILD_ID])),
        )
        http.get(f"https://{SCHOOL}.edupage.org/login/switchchild", text="OK")
        http.get(f"https://{SCHOOL}.edupage.org/user", text=_userhome())
        http.get(
            f"https://{SCHOOL}.edupage.org/znamky/",
            text=(
                '.znamkyStudentViewer({"vsetkyVcelicky": []});'
                "\r\n\t\t});\r\n\t\t</script>"
            ),
        )

        wrapper._select_student_context(CHILD_ID, SCHOOL)
        assert wrapper._get_text_grades(child) == []

    assert http.call_count == 4


def test_timetable_fallback_parent_path_works_with_sdk_015():
    """Fallback returns the synthetic child's timetable under SDK 0.15.0."""
    api = _parent_api()
    wrapper = _sdk_wrapper(api)
    student = _student()
    timetable_url = (
        f"https://{SCHOOL}.edupage.org/timetable/server/currenttt.js"
        "?__func=curentttGetData"
    )

    with requests_mock.Mocker(session=api.session) as http:
        http.post(
            timetable_url,
            response_list=[
                {"json": {"r": {"error": "insuficient permissions"}}},
                {"json": {"r": {"error": None, "ttitems": []}}},
            ],
        )
        http.get(
            f"https://{SCHOOL}.edupage.org/portal/",
            text=_account_page((SCHOOL, [CHILD_ID])),
        )
        http.get(f"https://{SCHOOL}.edupage.org/login/switchchild", text="OK")
        http.get(f"https://{SCHOOL}.edupage.org/user", text=_userhome())

        wrapper._select_student_context(CHILD_ID, SCHOOL)
        try:
            timetable = wrapper._get_timetable(student, DAY)
        finally:
            assert http.call_count == 5, [request.url for request in http.request_history]

    assert list(timetable) == []
    assert http.call_count == 5


def _account_page(*accounts, current=SCHOOL):
    boxes = []
    for subdomain, child_ids in accounts:
        selected = "selected " if subdomain == current else ""
        children = "".join(
            f'<li>Synthetic Child · <a data-uid="{child_id}"></a></li>'
            for child_id in child_ids
        )
        boxes.append(
            f'<div class="account-box {selected}box-ok">'
            f'<a data-rowid="edupage;{subdomain};synthetic-parent;Rodic" '
            f'data-edupage="{subdomain}"></a>'
            f'<ul class="circles">{children}</ul></div>'
        )
    return "".join(boxes)


def test_parent_context_uses_configured_school_and_server_child():
    """The selected child is matched by both school and person ID."""
    api = _parent_api()
    api.subdomain = "school-b"
    wrapper = _sdk_wrapper(api)
    child_id = CHILD_ID
    school_b = "school-b"
    accounts = _account_page(
        (SCHOOL, [child_id]),
        (school_b, [child_id]),
        current=school_b,
    )

    with requests_mock.Mocker(session=api.session) as http:
        http.get(f"https://{school_b}.edupage.org/portal/", text=accounts)
        http.get(
            f"https://{school_b}.edupage.org/login/edupageChange",
            status_code=302,
            headers={"Location": f"https://{SCHOOL}.edupage.org/user"},
        )
        http.get(f"https://{SCHOOL}.edupage.org/user", text=_userhome(child_id))
        http.get(f"https://{SCHOOL}.edupage.org/login/switchchild", text="OK")

        student = wrapper._select_student_context(child_id, SCHOOL)

    assert student.person_id == child_id
    assert api.subdomain == SCHOOL
    assert api.data["loggedChild"] == child_id
    assert http.call_count == 6
    assert all(SCHOOL in request.url for request in http.request_history[-3:])


def test_parent_context_rejects_server_reported_child_mismatch():
    """An SDK-local selection echo cannot override the /user response."""
    api = _parent_api()
    wrapper = _sdk_wrapper(api)

    with requests_mock.Mocker(session=api.session) as http:
        http.get(
            f"https://{SCHOOL}.edupage.org/portal/",
            text=_account_page((SCHOOL, [CHILD_ID])),
        )
        http.get(f"https://{SCHOOL}.edupage.org/login/switchchild", text="OK")
        http.get(
            f"https://{SCHOOL}.edupage.org/user",
            text=_userhome(CHILD_ID + 1),
        )

        with pytest.raises(UpdateFailed):
            wrapper._select_student_context(CHILD_ID, SCHOOL)

    assert api._selected_child_id == CHILD_ID
    assert api.data["loggedChild"] == CHILD_ID + 1
    assert http.call_count == 3
    assert not any("znamky" in request.url for request in http.request_history)


def test_expired_session_during_sdk_child_switch_requests_reauthentication():
    """An invalid /user response during SDK switching is not a generic mismatch."""
    api = _parent_api()
    wrapper = _sdk_wrapper(api)

    with requests_mock.Mocker(session=api.session) as http:
        http.get(
            f"https://{SCHOOL}.edupage.org/portal/",
            text=_account_page((SCHOOL, [CHILD_ID])),
        )
        http.get(f"https://{SCHOOL}.edupage.org/login/switchchild", text="OK")
        http.get(f"https://{SCHOOL}.edupage.org/user", text="EdupageLoginFailed")

        with pytest.raises(EdupageSessionExpired):
            wrapper._select_student_context(CHILD_ID, SCHOOL)

    assert http.call_count == 3
    assert not any("znamky" in request.url for request in http.request_history)


async def test_child_scoped_reads_use_the_verified_sdk_context():
    """Grades, term grades, text assessments and to-dos use the selected child."""
    api = _parent_api()
    wrapper = _sdk_wrapper(api)
    grade_response = (
        '.znamkyStudentViewer({"vsetkyVcelicky": [], "vsetkyZnamky": [], '
        '"vsetkyUdalosti": {"edupage": {}}});'
        "\r\n\t\t});\r\n\t\t</script>"
    )

    with requests_mock.Mocker(session=api.session) as http:
        http.get(
            f"https://{SCHOOL}.edupage.org/portal/",
            text=_account_page((SCHOOL, [CHILD_ID])),
        )
        http.get(f"https://{SCHOOL}.edupage.org/login/switchchild", text="OK")
        http.get(f"https://{SCHOOL}.edupage.org/user", text=_userhome(CHILD_ID))
        http.get(f"https://{SCHOOL}.edupage.org/znamky/", text=grade_response)
        http.post(
            re.compile(rf"https://{SCHOOL}\.edupage\.org/znamky/\?.*"),
            text=grade_response,
        )

        student = wrapper._select_student_context(CHILD_ID, SCHOOL)
        assert await wrapper.get_grades() == []
        assert await wrapper.get_grades_for_term(2026, Term.FIRST) == []
        assert await wrapper.get_text_grades(student) == []
        notifications = await wrapper.get_notifications()

    assert [(event.text, event.is_done) for event in notifications] == [
        (f"synthetic-todo-{CHILD_ID}", True)
    ]
    assert [request.method for request in http.request_history] == [
        "GET",
        "GET",
        "GET",
        "GET",
        "POST",
        "GET",
    ]


def test_direct_student_context_matches_sdk_identity():
    """A direct student account is accepted only for its parsed identity."""
    api = _parent_api()
    api.data["userid"] = f"Student{CHILD_ID}"
    wrapper = _sdk_wrapper(api)

    student = wrapper._select_student_context(CHILD_ID, SCHOOL)

    assert student.person_id == CHILD_ID
    assert student.get_id() == f"Student{CHILD_ID}"


def test_direct_student_context_rejects_another_account_identity():
    api = _parent_api()
    api.data["userid"] = f"Student{CHILD_ID + 1}"
    wrapper = _sdk_wrapper(api)

    with pytest.raises(UpdateFailed):
        wrapper._select_student_context(CHILD_ID, SCHOOL)


async def test_entries_with_same_session_share_the_context_lock(hass):
    """Concurrent entry refreshes cannot interleave their shared session."""
    from custom_components.homeassistantedupage import _session_context_lock

    lock_a = _session_context_lock(hass, "synthetic-shared-session")
    lock_b = _session_context_lock(hass, "synthetic-shared-session")
    session = {"selected_child": None}

    async def read_as(child_id):
        async with lock_a if child_id == CHILD_ID else lock_b:
            session["selected_child"] = child_id
            await asyncio.sleep(0)
            return session["selected_child"]

    assert await asyncio.gather(read_as(CHILD_ID), read_as(CHILD_ID + 1)) == [
        CHILD_ID,
        CHILD_ID + 1,
    ]


async def test_cancelled_child_switch_keeps_sibling_sdk_read_isolated(hass):
    """An in-flight real SDK switch finishes before a sibling reads grades."""
    from custom_components.homeassistantedupage import (
        _session_context_lock,
        _start_session_context_operation,
    )

    other_child = CHILD_ID + 1
    backend = {"selected_child": CHILD_ID}
    switch_started = asyncio.Event()
    sibling_switch_started = asyncio.Event()
    first_grade_read = asyncio.Event()
    release_switch = threading.Event()
    loop = asyncio.get_running_loop()
    grade_children = []
    accounts = _account_page((SCHOOL, [CHILD_ID, other_child]))

    def switch_child(request, context):
        child_id = int(request.qs["studentid"][0])
        if child_id == CHILD_ID:
            loop.call_soon_threadsafe(switch_started.set)
            assert release_switch.wait(timeout=5), "synthetic switch gate timed out"
        else:
            loop.call_soon_threadsafe(sibling_switch_started.set)
        backend["selected_child"] = child_id
        return "OK"

    def userhome(request, context):
        return _userhome(backend["selected_child"])

    def grade_page(request, context):
        child_id = backend["selected_child"]
        grade_children.append(child_id)
        if child_id == CHILD_ID:
            loop.call_soon_threadsafe(first_grade_read.set)
        return (
            ".znamkyStudentViewer("
            + json.dumps(
                {
                    "vsetkyVcelicky": [
                        {
                            "VcelickaID": child_id,
                            "p_text": f"synthetic-assessment-{child_id}",
                            "p_typ": "praise",
                            "p_datum": "2026-12-14 08:00:00",
                            "PredmetID": "1",
                            "predmet_meno": "Synthetic Subject",
                        }
                    ]
                }
            )
            + ");\r\n\t\t});\r\n\t\t</script>"
        )

    apis = [_parent_api(), _parent_api()]
    wrappers = [_sdk_wrapper(api) for api in apis]
    for wrapper in wrappers:
        wrapper.hass = hass
    lock = _session_context_lock(hass, "synthetic-shared-session")

    def register_routes(http):
        http.get(f"https://{SCHOOL}.edupage.org/portal/", text=accounts)
        http.get(
            f"https://{SCHOOL}.edupage.org/login/switchchild",
            text=switch_child,
        )
        http.get(f"https://{SCHOOL}.edupage.org/user", text=userhome)
        http.get(f"https://{SCHOOL}.edupage.org/znamky/", text=grade_page)

    async def read_as(wrapper, child_id):
        async def read_in_context():
            student = await hass.async_add_executor_job(
                wrapper._select_student_context, child_id, SCHOOL
            )
            return await wrapper.get_text_grades(student)

        return await _start_session_context_operation(lock, read_in_context)

    task_a = task_b = None
    try:
        with (
            requests_mock.Mocker(session=apis[0].session) as http_a,
            requests_mock.Mocker(session=apis[1].session) as http_b,
        ):
            register_routes(http_a)
            register_routes(http_b)
            task_a = asyncio.create_task(read_as(wrappers[0], CHILD_ID))
            await asyncio.wait_for(switch_started.wait(), timeout=2)
            task_a.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task_a

            task_b = asyncio.create_task(read_as(wrappers[1], other_child))
            await asyncio.sleep(0)
            assert not sibling_switch_started.is_set()
            release_switch.set()
            await asyncio.wait_for(sibling_switch_started.wait(), timeout=2)
            grades_b = await asyncio.wait_for(task_b, timeout=2)
            await asyncio.wait_for(first_grade_read.wait(), timeout=2)

        assert grade_children == [CHILD_ID, other_child]
        assert [grade.comment for grade in grades_b] == [
            f"synthetic-assessment-{other_child}"
        ]
    finally:
        release_switch.set()
        if task_a and not task_a.done():
            task_a.cancel()
        if task_b and not task_b.done():
            task_b.cancel()
        await asyncio.gather(
            *(task for task in (task_a, task_b) if task is not None),
            return_exceptions=True,
        )


async def test_cancelled_refresh_keeps_shared_session_locked_until_worker_finishes(
    hass, monkeypatch
):
    """A canceled update cannot release context while its executor job is active."""
    import custom_components.homeassistantedupage as integration

    session_id = "synthetic-cancel-session"
    worker_started = asyncio.Event()
    sibling_started = asyncio.Event()
    release_worker = threading.Event()
    loop = asyncio.get_running_loop()
    collect_calls = 0

    async def fake_collect_data(edupage, student, student_name):
        nonlocal collect_calls
        collect_calls += 1
        if collect_calls == 3:
            def blocking_request():
                loop.call_soon_threadsafe(worker_started.set)
                release_worker.wait(timeout=5)

            await hass.async_add_executor_job(blocking_request)
        elif collect_calls == 4:
            sibling_started.set()
        return {"student": {"id": student.person_id, "name": student_name}}

    def select_student(_self, student_id, _subdomain):
        return SimpleNamespace(person_id=student_id, name=f"Child {student_id}")

    monkeypatch.setattr(Wrapper, "login", AsyncMock(return_value=True))
    monkeypatch.setattr(Wrapper, "_select_student_context", select_student)
    monkeypatch.setattr(integration, "_collect_data", fake_collect_data)
    monkeypatch.setattr(
        hass.config_entries,
        "async_forward_entry_setups",
        AsyncMock(return_value=None),
    )

    def make_entry(student_id, entry_id):
        entry_args = {
            "version": 1,
            "minor_version": 1,
            "domain": DOMAIN,
            "title": f"EduPage Child {student_id}",
            "data": {
                CONF_USERNAME: "synthetic-parent",
                CONF_SUBDOMAIN: SCHOOL,
                CONF_PHPSESSID: session_id,
                CONF_STUDENT_ID: student_id,
                CONF_STUDENT_NAME: f"Child {student_id}",
            },
            "source": "user",
            "entry_id": entry_id,
            "unique_id": entry_id,
            "discovery_keys": set(),
            "options": {},
        }
        if "subentries_data" in signature(config_entries.ConfigEntry).parameters:
            entry_args["subentries_data"] = {}
        entry = config_entries.ConfigEntry(**cast(Any, entry_args))
        entry._async_set_state(
            hass,
            config_entries.ConfigEntryState.SETUP_IN_PROGRESS,
            None,
        )
        return entry

    coordinators = []
    tasks = []
    release_worker_on_exit = True
    try:
        for student_id in (CHILD_ID, CHILD_ID + 1):
            entry = make_entry(student_id, f"cancel-lock-{student_id}")
            assert await integration.async_setup_entry(hass, entry) is True
            coordinators.append(hass.data[DOMAIN][entry.entry_id])

        task_a = asyncio.create_task(coordinators[0]._async_update_data())
        tasks.append(task_a)
        await asyncio.wait_for(worker_started.wait(), timeout=2)
        task_a.cancel()

        task_b = asyncio.create_task(coordinators[1]._async_update_data())
        tasks.append(task_b)
        await asyncio.sleep(0)
        overlap_before_worker_exit = sibling_started.is_set()

        release_worker.set()
        with pytest.raises(asyncio.CancelledError):
            await task_a
        await task_b
        release_worker_on_exit = False

        assert overlap_before_worker_exit is False
        assert sibling_started.is_set()
    finally:
        release_worker.set()
        if release_worker_on_exit:
            await asyncio.gather(*tasks, return_exceptions=True)
        for coordinator in coordinators:
            await coordinator.async_shutdown()


async def test_shared_session_refreshes_keep_each_child_response_isolated(hass):
    """Two real SDK wrappers cannot interleave child selection and text reads."""
    from custom_components.homeassistantedupage import _session_context_lock

    other_child = CHILD_ID + 1
    backend = {"selected_child": CHILD_ID}
    accounts = _account_page((SCHOOL, [CHILD_ID, other_child]))

    def select_child(request, context):
        backend["selected_child"] = int(request.qs["studentid"][0])
        return "OK"

    def userhome(request, context):
        return _userhome(backend["selected_child"])

    def grade_page(request, context):
        child_id = backend["selected_child"]
        payload = {
            "vsetkyVcelicky": [
                {
                    "VcelickaID": child_id,
                    "p_text": f"synthetic-assessment-{child_id}",
                    "p_typ": "praise",
                    "p_datum": "2026-12-14 08:00:00",
                    "PredmetID": "1",
                    "predmet_meno": "Synthetic Subject",
                }
            ]
        }
        return (
            f".znamkyStudentViewer({json.dumps(payload)});"
            "\r\n\t\t});\r\n\t\t</script>"
        )

    apis = [_parent_api(), _parent_api()]
    wrappers = [_sdk_wrapper(api) for api in apis]
    locks = [
        _session_context_lock(hass, "synthetic-shared-session")
        for _ in wrappers
    ]

    def register_routes(http):
        http.get(f"https://{SCHOOL}.edupage.org/portal/", text=accounts)
        http.get(
            f"https://{SCHOOL}.edupage.org/login/switchchild",
            text=select_child,
        )
        http.get(f"https://{SCHOOL}.edupage.org/user", text=userhome)
        http.get(f"https://{SCHOOL}.edupage.org/znamky/", text=grade_page)

    async def read_for(wrapper, lock, child_id):
        async with lock:
            student = await wrapper.hass.async_add_executor_job(
                wrapper._select_student_context, child_id, SCHOOL
            )
            await asyncio.sleep(0)
            return await wrapper.get_text_grades(student)

    with (
        requests_mock.Mocker(session=apis[0].session) as http_a,
        requests_mock.Mocker(session=apis[1].session) as http_b,
    ):
        register_routes(http_a)
        register_routes(http_b)
        grades_a, grades_b = await asyncio.gather(
            read_for(wrappers[0], locks[0], CHILD_ID),
            read_for(wrappers[1], locks[1], other_child),
        )

    assert [grade.comment for grade in grades_a] == [
        f"synthetic-assessment-{CHILD_ID}"
    ]
    assert [grade.comment for grade in grades_b] == [
        f"synthetic-assessment-{other_child}"
    ]


async def test_service_operations_reselect_the_configured_student(hass):
    """A service operation restores its entry's identity before using the API."""
    from custom_components.homeassistantedupage import _select_coordinator_context

    calls = []
    edupage = SimpleNamespace(
        _select_student_context=lambda student_id, subdomain: calls.append(
            (student_id, subdomain)
        )
    )
    coordinator = SimpleNamespace(
        edupage=edupage,
        student_id=CHILD_ID,
        subdomain=SCHOOL,
    )

    await _select_coordinator_context(hass, coordinator)

    assert calls == [(CHILD_ID, SCHOOL)]


async def test_context_mismatch_prevents_initial_entry_data_publication(hass):
    """An unverifiable child context aborts setup before entities are forwarded."""
    data = {
        CONF_USERNAME: "synthetic-parent",
        CONF_SUBDOMAIN: SCHOOL,
        CONF_PHPSESSID: "synthetic-session",
        CONF_STUDENT_ID: CHILD_ID,
        CONF_STUDENT_NAME: "Synthetic Child",
    }
    entry_args = {
        "version": 1,
        "minor_version": 1,
        "domain": DOMAIN,
        "title": "EduPage (Synthetic Child)",
        "data": data,
        "source": "user",
        "entry_id": "sdk015-context-fail-closed",
        "unique_id": "sdk015-context-fail-closed",
        "discovery_keys": set(),
        "options": {},
    }
    if "subentries_data" in signature(config_entries.ConfigEntry).parameters:
        entry_args["subentries_data"] = {}
    entry = config_entries.ConfigEntry(**cast(Any, entry_args))
    entry._async_set_state(
        hass,
        config_entries.ConfigEntryState.SETUP_IN_PROGRESS,
        None,
    )

    with (
        pytest.MonkeyPatch.context() as monkeypatch,
    ):
        monkeypatch.setattr(Wrapper, "login", AsyncMock(return_value=True))

        def reject_context(*_args):
            raise EdupageChildContextError("synthetic mismatch")

        monkeypatch.setattr(
            Wrapper,
            "_select_student_context",
            reject_context,
        )
        forward = AsyncMock(return_value=None)
        monkeypatch.setattr(hass.config_entries, "async_forward_entry_setups", forward)

        from custom_components.homeassistantedupage import async_setup_entry

        result = await async_setup_entry(hass, entry)

    assert result is False
    assert entry.entry_id not in hass.data[DOMAIN]
    forward.assert_not_awaited()



def _grade_page(child_id):
    """Synthetic grade response for one child, with a distinguishable title."""
    return (
        ".znamkyStudentViewer("
        + json.dumps(
            {
                "vsetkyZnamky": [
                    {
                        "udalostid": str(child_id),
                        "datum": "2026-12-14 08:00:00",
                        "data": "1" if child_id == CHILD_ID else "5",
                    }
                ],
                "vsetkyUdalosti": {
                    "edupage": {
                        str(child_id): {
                            "p_meno": f"synthetic-grade-{child_id}",
                            "PredmetID": "1",
                            "p_typ_udalosti": "1",
                            "p_vaha": "20",
                        }
                    }
                },
            }
        )
        + ");\r\n\t\t});\r\n\t\t</script>"
    )


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Open acceptance criterion: if the EduPage child changes only while the grade "
        "response is in flight, the payload cannot be attributed to the configured "
        "child. The SDK response carries no child identity, so verification before and "
        "after the read is not sufficient."
    ),
)
async def test_grade_response_switched_during_read_is_not_published(hass):
    """A response produced for another child must never be published as this child's."""
    other_child = CHILD_ID + 1
    backend = {"selected_child": CHILD_ID}
    accounts = _account_page((SCHOOL, [CHILD_ID, other_child]))

    def switch_child(request, context):
        backend["selected_child"] = int(request.qs["studentid"][0])
        return "OK"

    def userhome(request, context):
        return _userhome(backend["selected_child"])

    def grade_page(request, context):
        requested_child = backend["selected_child"]
        # The EduPage session switches to a sibling while the response is generated
        # and is back on the configured child before anyone can read it back.
        payload = _grade_page(other_child)
        backend["selected_child"] = requested_child
        return payload

    api = _parent_api()
    wrapper = _sdk_wrapper(api)

    with requests_mock.Mocker(session=api.session) as http:
        http.get(f"https://{SCHOOL}.edupage.org/portal/", text=accounts)
        http.get(f"https://{SCHOOL}.edupage.org/login/switchchild", text=switch_child)
        http.get(f"https://{SCHOOL}.edupage.org/user", text=userhome)
        http.get(f"https://{SCHOOL}.edupage.org/znamky/", text=grade_page)

        student = await hass.async_add_executor_job(
            wrapper._select_student_context, CHILD_ID, SCHOOL
        )
        assert student.person_id == CHILD_ID
        grades = await wrapper.get_grades()

    titles = {grade.title for grade in grades}
    assert f"synthetic-grade-{other_child}" not in titles, (
        "grade of another child was attributed to the configured child"
    )


async def test_refresh_recovers_after_a_cancelled_update(hass, monkeypatch):
    """A cancelled update must not disable later updates of the same entry."""
    from custom_components import homeassistantedupage as integration

    session_id = "synthetic-cancel-recovery"
    worker_started = asyncio.Event()
    release_worker = threading.Event()
    loop = asyncio.get_running_loop()
    collect_calls = 0

    async def fake_collect_data(edupage, student, student_name):
        nonlocal collect_calls
        collect_calls += 1
        if collect_calls == 2:
            # Only the update we are going to cancel blocks; setup (call 1) and
            # the recovery update (call 3) run straight through.
            def blocking_request():
                loop.call_soon_threadsafe(worker_started.set)
                release_worker.wait(timeout=5)

            await hass.async_add_executor_job(blocking_request)
        return {"student": {"id": student.person_id, "name": student_name}}

    def select_student(_self, student_id, _subdomain):
        return SimpleNamespace(person_id=student_id, name=f"Child {student_id}")

    monkeypatch.setattr(Wrapper, "login", AsyncMock(return_value=True))
    monkeypatch.setattr(Wrapper, "_select_student_context", select_student)
    monkeypatch.setattr(integration, "_collect_data", fake_collect_data)
    monkeypatch.setattr(
        hass.config_entries,
        "async_forward_entry_setups",
        AsyncMock(return_value=None),
    )

    entry_args = {
        "version": 1,
        "minor_version": 1,
        "domain": DOMAIN,
        "title": "EduPage Child",
        "data": {
            CONF_USERNAME: "synthetic-parent",
            CONF_SUBDOMAIN: SCHOOL,
            CONF_PHPSESSID: session_id,
            CONF_STUDENT_ID: CHILD_ID,
            CONF_STUDENT_NAME: "Child",
        },
        "source": "user",
        "entry_id": "cancel-recovery",
        "unique_id": "cancel-recovery",
        "discovery_keys": set(),
        "options": {},
    }
    if "subentries_data" in signature(config_entries.ConfigEntry).parameters:
        entry_args["subentries_data"] = {}
    entry = config_entries.ConfigEntry(**cast(Any, entry_args))
    entry._async_set_state(
        hass, config_entries.ConfigEntryState.SETUP_IN_PROGRESS, None
    )

    coordinator = None
    task = None
    try:
        assert await integration.async_setup_entry(hass, entry) is True
        coordinator = hass.data[DOMAIN][entry.entry_id]
        assert collect_calls == 1  # initial refresh only

        task = asyncio.create_task(coordinator._async_update_data())
        await asyncio.wait_for(worker_started.wait(), timeout=2)
        task.cancel()
        release_worker.set()
        with pytest.raises(asyncio.CancelledError):
            await task

        # Let the detached operation finish so the shared lock is released.
        await hass.async_block_till_done()
        for _ in range(50):
            if coordinator.session_context_lock.locked() is False:
                break
            await asyncio.sleep(0.02)
        assert coordinator.session_context_lock.locked() is False

        calls_before = collect_calls
        refreshed = await coordinator._async_update_data()

        assert refreshed is not None, (
            "the entry never refreshed again after a cancelled update"
        )
        assert refined_has_student(refreshed)
        assert collect_calls == calls_before + 1
    finally:
        release_worker.set()
        if task is not None and not task.done():
            task.cancel()
        if coordinator is not None:
            await coordinator.async_shutdown()


def refined_has_student(data) -> bool:
    return isinstance(data, dict) and "student" in data
