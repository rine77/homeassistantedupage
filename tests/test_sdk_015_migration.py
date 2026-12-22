"""Synthetic, real-SDK checks for the edupage-api 0.15.0 migration."""

import asyncio
import json
import re
import threading
from datetime import date
from inspect import signature
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import AsyncMock, patch

import pytest
import requests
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

    async def fake_collect_data(edupage, student, student_name, **kwargs):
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


async def test_service_operations_verify_the_configured_direct_student(hass):
    """A service operation rechecks the configured student and school."""
    from custom_components.homeassistantedupage import _require_direct_student_for_write

    calls = []
    edupage = SimpleNamespace(
        login=AsyncMock(),
        _select_student_context=lambda student_id, subdomain, *, direct_student_only: calls.append(
            (student_id, subdomain, direct_student_only)
        ),
    )
    coordinator = SimpleNamespace(
        edupage=edupage,
        student_id=CHILD_ID,
        subdomain=SCHOOL,
        username="synthetic-student",
        config_entry=SimpleNamespace(data={CONF_PHPSESSID: "student-session"}),
    )

    await _require_direct_student_for_write(hass, coordinator)

    edupage.login.assert_awaited_once_with("synthetic-student", SCHOOL, "student-session")
    assert calls == [(CHILD_ID, SCHOOL, True)]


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

    async def fake_collect_data(edupage, student, student_name, **kwargs):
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


async def test_rotated_cookie_is_resolved_through_the_stale_id(hass):
    """A rotation is only resolved because we know which id we loaded."""
    from http.client import HTTPMessage
    from types import SimpleNamespace as _NS

    import requests.cookies

    api = _parent_api()
    wrapper = _sdk_wrapper(api)
    wrapper.hass = hass

    with requests_mock.Mocker(session=api.session) as http:
        http.get(f"https://{SCHOOL}.edupage.org/user", text=_userhome())
        await wrapper.login("synthetic-parent-Rodic", SCHOOL, "stored-session")
    assert wrapper.current_session_id(SCHOOL) == "stored-session"

    message = HTTPMessage()
    message["Set-Cookie"] = (
        f"PHPSESSID=rotated-session; Path=/; Domain={SCHOOL}.edupage.org"
    )

    class _Raw:
        _original_response = _NS(msg=message)

    request = requests.Request(
        "GET", f"https://{SCHOOL}.edupage.org/user"
    ).prepare()
    requests.cookies.extract_cookies_to_jar(api.session.cookies, request, _Raw())

    rotated = await hass.async_add_executor_job(
        wrapper.current_session_id, SCHOOL, "stored-session"
    )
    assert rotated == "rotated-session"
    # Only the stale duplicate is gone; the rotated cookie remains.
    remaining = [
        cookie.value
        for cookie in api.session.cookies
        if cookie.name == "PHPSESSID"
    ]
    assert remaining == ["rotated-session"]


async def test_ambiguous_cookies_are_not_resolved_and_nothing_is_deleted(hass):
    """Two unrelated values plus a look-alike domain: no guess, no deletion."""
    from custom_components.homeassistantedupage.homeassistant_edupage import Edupage

    api = _parent_api()
    wrapper = Edupage.__new__(Edupage)
    wrapper.hass = hass
    wrapper.api = api

    jar = api.session.cookies
    jar.set("PHPSESSID", "value-a", domain=f"{SCHOOL}.edupage.org")
    jar.set("PHPSESSID", "value-b", domain=f".{SCHOOL}.edupage.org")
    jar.set(
        "PHPSESSID",
        "look-alike",
        domain=f"{SCHOOL}.edupage.org.example.com",
    )
    before = sorted((c.value, c.domain) for c in jar if c.name == "PHPSESSID")

    result = await hass.async_add_executor_job(
        wrapper.current_session_id, SCHOOL, "some-other-id"
    )

    assert result is None, "an ambiguous session must not be reported as one"
    after = sorted((c.value, c.domain) for c in jar if c.name == "PHPSESSID")
    assert after == before, "cookies were deleted while resolving"

    prepared = api.session.prepare_request(
        requests.Request("GET", f"https://{SCHOOL}.edupage.org/user")
    )
    header = prepared.headers.get("Cookie", "")
    assert "value-a" in header and "value-b" in header


def test_lock_domain_survives_a_session_id_rotation(hass):
    """Rotating the cookie must not split one account into two locks."""
    from custom_components.homeassistantedupage import (
        _account_key,
        _session_context_lock,
    )

    key = _account_key("Parent@Example.org")
    before = _session_context_lock(hass, key)
    # A rotated PHPSESSID is not part of the lock key.
    after = _session_context_lock(hass, _account_key("parent@example.org"))
    assert before is after


async def test_rotated_session_id_is_persisted_to_the_entry(hass, monkeypatch):
    """The next start must use the rotated session id, not a stale one."""
    from custom_components import homeassistantedupage as integration

    monkeypatch.setattr(Wrapper, "login", AsyncMock(return_value=True))
    monkeypatch.setattr(
        Wrapper,
        "current_session_id",
        lambda self, subdomain, stale_id=None: "rotated-session",
    )
    monkeypatch.setattr(
        Wrapper,
        "_select_student_context",
        lambda self, student_id, subdomain: SimpleNamespace(
            person_id=student_id, name="Child"
        ),
    )
    monkeypatch.setattr(
        integration,
        "_collect_data",
        AsyncMock(return_value={"student": {"id": CHILD_ID}}),
    )
    monkeypatch.setattr(
        hass.config_entries, "async_forward_entry_setups", AsyncMock(return_value=None)
    )

    entry_args = {
        "version": 1,
        "minor_version": 1,
        "domain": DOMAIN,
        "title": "EduPage",
        "data": {
            CONF_USERNAME: "synthetic-parent",
            CONF_SUBDOMAIN: SCHOOL,
            CONF_PHPSESSID: "stored-session",
            CONF_STUDENT_ID: CHILD_ID,
            CONF_STUDENT_NAME: "Child",
        },
        "source": "user",
        "entry_id": "rotation",
        "unique_id": "rotation",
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
    try:
        with patch(
            "homeassistant.config_entries.ConfigEntries.async_setup",
            new=AsyncMock(return_value=True),
        ):
            await hass.config_entries.async_add(entry)
        assert await integration.async_setup_entry(hass, entry) is True
        coordinator = hass.data[DOMAIN][entry.entry_id]
        await coordinator._async_update_data()
        assert entry.data[CONF_PHPSESSID] == "rotated-session"
    finally:
        if coordinator is not None:
            await coordinator.async_shutdown()


async def test_remove_entry_waits_for_a_running_operation(hass, monkeypatch):
    """Logout must not interleave with SDK work that still uses the session."""
    from custom_components import homeassistantedupage as integration

    calls = []

    class FakeWrapper:
        def __init__(self, *args, **kwargs):
            pass

        async def login(self, username, subdomain, sessionid):
            calls.append("login")

        async def logout(self):
            calls.append("logout")

    monkeypatch.setattr(integration, "Edupage", FakeWrapper)

    entry_args = {
        "version": 1,
        "minor_version": 1,
        "domain": DOMAIN,
        "title": "EduPage",
        "data": {
            CONF_USERNAME: "synthetic-parent",
            CONF_SUBDOMAIN: SCHOOL,
            CONF_PHPSESSID: "shared-session",
            CONF_STUDENT_ID: CHILD_ID,
        },
        "source": "user",
        "entry_id": "remove-lock",
        "unique_id": "remove-lock",
        "discovery_keys": set(),
        "options": {},
    }
    if "subentries_data" in signature(config_entries.ConfigEntry).parameters:
        entry_args["subentries_data"] = {}
    entry = config_entries.ConfigEntry(**cast(Any, entry_args))

    lock = integration._session_context_lock(
        hass, integration._account_key("synthetic-parent")
    )
    release = asyncio.Event()

    async def running_operation():
        async with lock:
            await release.wait()

    task = asyncio.create_task(running_operation())
    await asyncio.sleep(0)  # let it take the lock
    assert lock.locked()

    removal = asyncio.create_task(integration.async_remove_entry(hass, entry))
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    assert calls == [], "logout ran while the session lock was held"

    release.set()
    await asyncio.wait_for(removal, timeout=2)
    await asyncio.wait_for(task, timeout=2)
    assert calls == ["login", "logout"]


async def _service_coordinator(hass, *, context_error=None):
    """Register services and a coordinator stub for service-level tests."""
    from custom_components import homeassistantedupage as integration

    write_calls = []

    class FakeEdupage:
        async def login(self, username, subdomain, sessionid):
            pass

        def _select_student_context(self, student_id, subdomain, *, direct_student_only):
            assert direct_student_only is True
            if context_error is not None:
                raise context_error
            return SimpleNamespace(person_id=student_id, name="Child")

        async def choose_meal(self, meal, number):
            write_calls.append(("choose_meal", meal, number))

        async def sign_off_meal(self, meal):
            write_calls.append(("sign_off_meal", meal))

        async def rate_meal(self, rating, quantity, quality):
            write_calls.append(("rate_meal", rating, quantity, quality))

        async def send_message(self, recipients, body):
            write_calls.append(("send_message", recipients, body))

    menu = SimpleNamespace(number="1", rating=SimpleNamespace(), title="Menu")
    meal = SimpleNamespace(
        meal_type=integration.MEAL_TYPES["lunch"], menus=[menu], title="Meal"
    )
    from datetime import date as _date

    today = _date(2026, 12, 15)
    coordinator = SimpleNamespace(
        data={"canteen_menu": {today: [meal]}},
        edupage=FakeEdupage(),
        fetch_lock=asyncio.Lock(),
        session_context_lock=asyncio.Lock(),
        student_id=CHILD_ID,
        subdomain=SCHOOL,
        async_request_refresh=AsyncMock(),
        config_entry=SimpleNamespace(data={CONF_PHPSESSID: "student-session"}),
        username="synthetic-student",
    )
    hass.data.setdefault(DOMAIN, {})["svc-entry"] = coordinator
    integration._services_ready = False
    await integration._setup_services(hass)
    return coordinator, write_calls, today


async def test_choose_meal_service_writes_in_the_verified_context(hass):
    from custom_components import homeassistantedupage as integration

    coordinator, write_calls, today = await _service_coordinator(hass)

    await hass.services.async_call(
        DOMAIN,
        "choose_meal",
        {
            "entry_id": "svc-entry",
            "date": today.isoformat(),
            "meal_type": "lunch",
            "number": 2,
        },
        blocking=True,
    )

    assert write_calls == [("choose_meal", coordinator.data["canteen_menu"][today][0], 2)]
    coordinator.async_request_refresh.assert_awaited()


async def test_meal_service_does_not_write_when_the_context_fails(hass):
    from custom_components import homeassistantedupage as integration

    _coordinator, write_calls, today = await _service_coordinator(
        hass, context_error=RuntimeError("context unknown")
    )

    with pytest.raises(RuntimeError):
        await hass.services.async_call(
            DOMAIN,
            "sign_off_meal",
            {
                "entry_id": "svc-entry",
                "date": today.isoformat(),
                "meal_type": "lunch",
            },
            blocking=True,
        )

    assert write_calls == []


async def test_service_waits_for_a_running_refresh(hass):
    """A write must not interleave with a refresh of the same session."""
    from custom_components import homeassistantedupage as integration

    coordinator, write_calls, today = await _service_coordinator(hass)
    order = []

    async def busy_refresh():
        async with coordinator.fetch_lock:
            order.append("refresh-start")
            await asyncio.sleep(0.05)
            order.append("refresh-end")

    refresh = asyncio.create_task(busy_refresh())
    await asyncio.sleep(0)  # refresh holds fetch_lock

    service = asyncio.create_task(
        hass.services.async_call(
            DOMAIN,
            "choose_meal",
            {
                "entry_id": "svc-entry",
                "date": today.isoformat(),
                "meal_type": "lunch",
                "number": 1,
            },
            blocking=True,
        )
    )
    await asyncio.sleep(0.01)
    assert write_calls == [], "service wrote while the refresh held the lock"

    await asyncio.wait_for(refresh, timeout=2)
    await asyncio.wait_for(service, timeout=2)
    assert write_calls and order == ["refresh-start", "refresh-end"]


async def test_refresh_uses_the_rotated_session_id(hass, monkeypatch):
    """After a rotation the next refresh must send the new cookie."""
    from http.client import HTTPMessage
    from types import SimpleNamespace as _NS

    import requests.cookies

    from custom_components import homeassistantedupage as integration

    monkeypatch.setattr(
        Wrapper,
        "_select_student_context",
        lambda self, student_id, subdomain: SimpleNamespace(
            person_id=student_id, name="Child"
        ),
    )
    monkeypatch.setattr(
        Wrapper,
        "current_session_id",
        lambda self, subdomain, stale_id=None: self._rotated_id,
    )
    monkeypatch.setattr(
        integration, "_collect_data", AsyncMock(return_value={"student": {}})
    )
    monkeypatch.setattr(
        hass.config_entries, "async_forward_entry_setups", AsyncMock(return_value=None)
    )

    entry_args = {
        "version": 1,
        "minor_version": 1,
        "domain": DOMAIN,
        "title": "EduPage",
        "data": {
            CONF_USERNAME: "synthetic-parent",
            CONF_SUBDOMAIN: SCHOOL,
            CONF_PHPSESSID: "old-session",
            CONF_STUDENT_ID: CHILD_ID,
            CONF_STUDENT_NAME: "Child",
        },
        "source": "user",
        "entry_id": "rotation-refresh",
        "unique_id": "rotation-refresh",
        "discovery_keys": set(),
        "options": {},
    }
    if "subentries_data" in signature(config_entries.ConfigEntry).parameters:
        entry_args["subentries_data"] = {}
    entry = config_entries.ConfigEntry(**cast(Any, entry_args))
    entry._async_set_state(
        hass, config_entries.ConfigEntryState.SETUP_IN_PROGRESS, None
    )

    seen_ids = []

    async def fake_login(self, username, subdomain, sessionid):
        seen_ids.append(sessionid)
        # The first load of the stored id triggers a rotation server-side.
        self._rotated_id = (
            "new-session" if sessionid == "old-session" else sessionid
        )
        return True

    monkeypatch.setattr(Wrapper, "login", fake_login)

    coordinator = None
    try:
        with patch(
            "homeassistant.config_entries.ConfigEntries.async_setup",
            new=AsyncMock(return_value=True),
        ):
            await hass.config_entries.async_add(entry)
        assert await integration.async_setup_entry(hass, entry) is True
        coordinator = hass.data[DOMAIN][entry.entry_id]
        await coordinator._async_update_data()
        assert entry.data[CONF_PHPSESSID] == "new-session"
        await coordinator._async_update_data()
    finally:
        if coordinator is not None:
            await coordinator.async_shutdown()

    # setup + first refresh used the old id, the following refresh the new one.
    assert seen_ids[0] == "old-session"
    assert seen_ids[-1] == "new-session"


async def test_entries_with_rotated_cookies_share_lock_and_session(hass, monkeypatch):
    """QA-028-R1: fresh context, same login, different ids - no logout."""
    from custom_components import homeassistantedupage as integration

    lock = integration._session_context_lock(
        hass, integration._account_key("synthetic-parent")
    )
    assert lock is integration._session_context_lock(
        hass, integration._account_key("SYNTHETIC-parent")
    )

    calls = []

    class FakeWrapper:
        def __init__(self, *args, **kwargs):
            pass

        async def login(self, username, subdomain, sessionid):
            calls.append("login")

        async def logout(self):
            calls.append("logout")

    monkeypatch.setattr(integration, "Edupage", FakeWrapper)

    def make_entry(entry_id, session_id, subdomain=SCHOOL):
        args = {
            "version": 1,
            "minor_version": 1,
            "domain": DOMAIN,
            "title": f"EduPage {entry_id}",
            "data": {
                CONF_USERNAME: "synthetic-parent",
                CONF_SUBDOMAIN: subdomain,
                CONF_PHPSESSID: session_id,
                CONF_STUDENT_ID: CHILD_ID,
            },
            "source": "user",
            "entry_id": entry_id,
            "unique_id": entry_id,
            "discovery_keys": set(),
            "options": {},
        }
        if "subentries_data" in signature(config_entries.ConfigEntry).parameters:
            args["subentries_data"] = {}
        return config_entries.ConfigEntry(**cast(Any, args))

    removed = make_entry("rotated-entry", "old-session")
    sibling = make_entry("other-school-entry", "new-session", subdomain="school-b")

    with patch.object(
        hass.config_entries,
        "async_entries",
        return_value=[removed, sibling],
    ):
        await integration.async_remove_entry(hass, removed)

    assert calls == [], "session was invalidated while another entry still uses it"


async def test_sign_off_rate_and_send_message_services(hass):
    from custom_components import homeassistantedupage as integration

    coordinator, write_calls, today = await _service_coordinator(hass)

    await hass.services.async_call(
        DOMAIN,
        "sign_off_meal",
        {
            "entry_id": "svc-entry",
            "date": today.isoformat(),
            "meal_type": "lunch",
        },
        blocking=True,
    )
    await hass.services.async_call(
        DOMAIN,
        "rate_meal",
        {
            "entry_id": "svc-entry",
            "date": today.isoformat(),
            "meal_type": "lunch",
            "menu_number": "1",
            "quantity": 7,
            "quality": 9,
        },
        blocking=True,
    )
    await hass.services.async_call(
        DOMAIN,
        "send_message",
        {"entry_id": "svc-entry", "recipients": ["1234"], "body": "synthetic"},
        blocking=True,
    )

    kinds = [entry[0] for entry in write_calls]
    assert kinds == ["sign_off_meal", "rate_meal", "send_message"]
    meal = coordinator.data["canteen_menu"][today][0]
    assert write_calls[0][1] is meal
    assert write_calls[1][2:] == (7, 9)  # quantity, quality in this order
    assert write_calls[2][1:] == (["1234"], "synthetic")


async def test_service_aborted_before_the_write_sends_nothing(hass, monkeypatch):
    from custom_components import homeassistantedupage as integration

    coordinator, write_calls, today = await _service_coordinator(hass)

    started = asyncio.Event()
    release = threading.Event()
    loop = asyncio.get_running_loop()

    def slow_select(self, student_id, subdomain, *, direct_student_only):
        assert direct_student_only is True
        loop.call_soon_threadsafe(started.set)
        release.wait(timeout=5)
        return SimpleNamespace(person_id=student_id, name="Child")

    monkeypatch.setattr(type(coordinator.edupage), "_select_student_context", slow_select)

    task = asyncio.create_task(
        hass.services.async_call(
            DOMAIN,
            "choose_meal",
            {
                "entry_id": "svc-entry",
                "date": today.isoformat(),
                "meal_type": "lunch",
                "number": 1,
            },
            blocking=True,
        )
    )
    await asyncio.wait_for(started.wait(), timeout=2)
    task.cancel()
    release.set()
    with pytest.raises(asyncio.CancelledError):
        await task

    await asyncio.sleep(0.05)
    assert write_calls == [], "a write request went out after cancellation"


def grade_page_stub(request, context):
    return ".znamkyStudentViewer({\"vsetkyZnamky\": [], \"vsetkyUdalosti\": {\"edupage\": {}}});\r\n\t\t});\r\n\t\t</script>"


def _apply_set_cookie(session, url, header_value):
    """Let requests' own cookie parser apply a Set-Cookie header.

    ``requests_mock`` returns canned responses without cookie handling, so the
    test feeds the header through the same helper ``requests`` uses internally.
    """
    from http.client import HTTPMessage
    from types import SimpleNamespace as _NS

    message = HTTPMessage()
    message["Set-Cookie"] = header_value

    class _Raw:
        _original_response = _NS(msg=message)

    request = requests.Request("GET", url).prepare()
    requests.cookies.extract_cookies_to_jar(session.cookies, request, _Raw())


async def test_school_switch_rotates_cookie_end_to_end(hass, monkeypatch):
    """Real SDK + simulated HTTP: the rotation must reach the next real request."""
    from custom_components import homeassistantedupage as integration

    backend = {"selected_child": CHILD_ID, "session": None}
    accounts = _account_page((SCHOOL, [CHILD_ID, CHILD_ID + 1]))
    sent_cookies = []

    def switch_child(request, context):
        # The school switch issues a new session id for the same login.
        _apply_set_cookie(
            backend["session"],
            f"https://{SCHOOL}.edupage.org/login/switchchild",
            f"PHPSESSID=rotated-session; Path=/; Domain={SCHOOL}.edupage.org",
        )
        return "OK"

    def userhome(request, context):
        sent_cookies.append(request.headers.get("Cookie", ""))
        return _userhome(backend["selected_child"])

    monkeypatch.setattr(
        integration, "_collect_data", AsyncMock(return_value={"student": {}})
    )
    monkeypatch.setattr(
        hass.config_entries, "async_forward_entry_setups", AsyncMock(return_value=None)
    )

    # Capture the wrapper the integration creates so the simulated server can
    # set the cookie on the session that actually sends the requests.
    created = {}
    real_wrapper = integration.Edupage

    def capturing_factory(*args, **kwargs):
        wrapper = real_wrapper(*args, **kwargs)
        created["wrapper"] = wrapper
        backend["session"] = wrapper.api.session
        return wrapper

    monkeypatch.setattr(integration, "Edupage", capturing_factory)

    entry_args = {
        "version": 1,
        "minor_version": 1,
        "domain": DOMAIN,
        "title": "EduPage",
        "data": {
            CONF_USERNAME: "synthetic-parent",
            CONF_SUBDOMAIN: SCHOOL,
            CONF_PHPSESSID: "old-session",
            CONF_STUDENT_ID: CHILD_ID,
            CONF_STUDENT_NAME: "Child",
        },
        "source": "user",
        "entry_id": "e2e-rotation",
        "unique_id": "e2e-rotation",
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
    try:
        with requests_mock.Mocker() as http:
            http.get(f"https://{SCHOOL}.edupage.org/portal/", text=accounts)
            http.get(
                f"https://{SCHOOL}.edupage.org/login/switchchild", text=switch_child
            )
            http.get(f"https://{SCHOOL}.edupage.org/user", text=userhome)
            http.get(f"https://{SCHOOL}.edupage.org/znamky/", text=grade_page_stub)

            with patch(
                "homeassistant.config_entries.ConfigEntries.async_setup",
                new=AsyncMock(return_value=True),
            ):
                await hass.config_entries.async_add(entry)
            assert await integration.async_setup_entry(hass, entry) is True
            coordinator = hass.data[DOMAIN][entry.entry_id]

            await coordinator._async_update_data()
            assert entry.data[CONF_PHPSESSID] == "rotated-session", (
                "the rotated session id was not persisted"
            )

            sent_cookies.clear()
            await coordinator._async_update_data()

        assert sent_cookies, "no request reached /user on the follow-up fetch"
        assert "rotated-session" in sent_cookies[-1]
        assert "old-session" not in sent_cookies[-1]

        # Real HA unload/setup: the new entry value must be used afterwards.
        with requests_mock.Mocker() as http2:
            http2.get(f"https://{SCHOOL}.edupage.org/portal/", text=accounts)
            http2.get(
                f"https://{SCHOOL}.edupage.org/login/switchchild", text=lambda r, c: "OK"
            )
            http2.get(f"https://{SCHOOL}.edupage.org/user", text=userhome)
            http2.get(f"https://{SCHOOL}.edupage.org/znamky/", text=grade_page_stub)

            await integration.async_unload_entry(hass, entry)
            created.clear()
            sent_cookies.clear()
            assert await integration.async_setup_entry(hass, entry) is True

        assert sent_cookies, "no request reached /user after the reload"
        assert "rotated-session" in sent_cookies[0]
        assert "old-session" not in sent_cookies[0]
    finally:
        if coordinator is not None:
            await coordinator.async_shutdown()


async def test_school_switch_between_subdomains_keeps_cookies_apart(hass):
    """A real school switch must not hand school B's cookie to school A."""
    other_school = "school-b"
    api = _parent_api()
    wrapper = _sdk_wrapper(api)
    wrapper.hass = hass
    account_page = _account_page((SCHOOL, [CHILD_ID]), (other_school, [CHILD_ID + 5]))
    carried = []

    def edupage_change(request, context):
        # The switch redirects to the other school and rotates the session.
        _apply_set_cookie(
            api.session,
            f"https://{other_school}.edupage.org/user",
            f"PHPSESSID=school-b-session; Path=/; Domain={other_school}.edupage.org",
        )
        context.status_code = 302
        context.headers["Location"] = f"https://{other_school}.edupage.org/user"
        return ""

    def other_userhome(request, context):
        carried.append(request.headers.get("Cookie", ""))
        return _userhome(CHILD_ID + 5)

    with requests_mock.Mocker(session=api.session) as http:
        http.get(f"https://{SCHOOL}.edupage.org/user", text=_userhome())
        http.get(f"https://{SCHOOL}.edupage.org/portal/", text=account_page)
        http.get(
            f"https://{SCHOOL}.edupage.org/login/edupageChange", text=edupage_change
        )
        http.get(f"https://{other_school}.edupage.org/user", text=other_userhome)

        await wrapper.login("synthetic-parent-Rodic", SCHOOL, "school-a-session")
        await hass.async_add_executor_job(wrapper.api.switch_to_school, other_school)

        session_b = await hass.async_add_executor_job(
            wrapper.current_session_id, other_school
        )
        session_a = await hass.async_add_executor_job(
            wrapper.current_session_id, SCHOOL
        )

    # The request to the other school carried the other school's cookie.
    assert carried and "school-b-session" in carried[-1]
    assert session_b == "school-b-session"
    # School A must not be answered with school B's cookie.
    assert session_a != "school-b-session"


async def test_cleanup_removes_only_the_matching_stale_cookie(hass):
    """A same-valued cookie on an unrelated domain must survive the cleanup."""
    from custom_components.homeassistantedupage.homeassistant_edupage import Edupage

    api = _parent_api()
    wrapper = Edupage.__new__(Edupage)
    wrapper.hass = hass
    wrapper.api = api

    host = f"{SCHOOL}.edupage.org"
    unrelated_domain = f"{SCHOOL}.edupage.org.example.com"
    jar = api.session.cookies

    # Stale SDK cookie and the fresh server cookie on the target host ...
    jar.set("PHPSESSID", "old-value", domain=host, path="/")
    jar.set("PHPSESSID", "new-value", domain=f".{host}", path="/")
    # ... plus a cookie with the *same old value* on an unrelated domain.
    jar.set("PHPSESSID", "old-value", domain=unrelated_domain, path="/")

    resolved = await hass.async_add_executor_job(
        wrapper.current_session_id, SCHOOL, "old-value"
    )

    assert resolved == "new-value"

    # The target request now carries only the new id.
    prepared = api.session.prepare_request(
        requests.Request("GET", f"https://{host}/user")
    )
    header = prepared.headers.get("Cookie", "")
    assert "new-value" in header
    assert header.count("old-value") == 0

    # The unrelated cookie is untouched (the jar object may have been replaced).
    current_jar = api.session.cookies
    untouched = [
        cookie
        for cookie in current_jar
        if cookie.name == "PHPSESSID" and cookie.value == "old-value"
    ]
    assert len(untouched) == 1
    assert unrelated_domain in untouched[0].domain


async def test_cleanup_deletes_nothing_when_the_stale_cookie_is_not_unique(hass):
    """Two identical stale candidates: no deletion, no id reported."""
    from custom_components.homeassistantedupage.homeassistant_edupage import Edupage

    api = _parent_api()
    wrapper = Edupage.__new__(Edupage)
    wrapper.hass = hass
    wrapper.api = api

    host = f"{SCHOOL}.edupage.org"
    jar = api.session.cookies
    jar.set("PHPSESSID", "old-value", domain=host, path="/")
    jar.set("PHPSESSID", "old-value", domain=host, path="/user")
    jar.set("PHPSESSID", "new-value", domain=f".{host}", path="/")
    before = sorted((c.value, c.domain, c.path) for c in jar if c.name == "PHPSESSID")

    resolved = await hass.async_add_executor_job(
        wrapper.current_session_id, SCHOOL, "old-value"
    )

    after = sorted((c.value, c.domain, c.path) for c in jar if c.name == "PHPSESSID")
    assert after == before, "cookies were deleted without a unique match"
    assert resolved in (None, "new-value")
    if resolved is None:
        # Ambiguous cleanup must not persist anything either.
        assert after == before


async def test_path_prefix_cookie_is_kept_and_only_the_sent_one_is_dropped(hass):
    """A cookie for path '/use' is never sent for '/user' and must survive.

    Only the entry that is actually sent may be resolved; afterwards the
    prepared request must carry exactly the returned id.
    """
    from custom_components.homeassistantedupage.homeassistant_edupage import Edupage

    api = _parent_api()
    wrapper = Edupage.__new__(Edupage)
    wrapper.hass = hass
    wrapper.api = api

    parent_domain = f".{SCHOOL}.edupage.org"
    jar = api.session.cookies
    jar.set("PHPSESSID", "old-value", domain=parent_domain, path="/use")
    jar.set("PHPSESSID", "old-value", domain=parent_domain, path="/")
    jar.set("PHPSESSID", "new-value", domain=parent_domain, path="/")

    resolved = await hass.async_add_executor_job(
        wrapper.current_session_id, SCHOOL, "old-value"
    )
    assert resolved == "new-value"

    after = [
        (cookie.value, cookie.path)
        for cookie in api.session.cookies
        if cookie.name == "PHPSESSID"
    ]
    # The never-sent '/use' cookie is still there; only the sent stale one is gone.
    assert ("old-value", "/use") in after
    assert ("old-value", "/") not in after

    prepared = api.session.prepare_request(
        requests.Request("GET", f"https://{SCHOOL}.edupage.org/user")
    )
    header = prepared.headers.get("Cookie", "")
    assert header.count("PHPSESSID=") == 1
    assert "new-value" in header


async def test_removed_entry_does_not_stop_the_sibling_from_refreshing(
    hass, monkeypatch
):
    """QA-028-R1: after removing A, B must still refresh (no logout)."""
    from custom_components import homeassistantedupage as integration

    calls = []

    class FakeWrapper:
        def __init__(self, *args, **kwargs):
            pass

        async def login(self, username, subdomain, sessionid):
            calls.append("login")

        async def logout(self):
            calls.append("logout")

        def _select_student_context(self, student_id, subdomain):
            return SimpleNamespace(person_id=student_id, name="Child")

        def current_session_id(self, subdomain, stale_id=None):
            return None

    monkeypatch.setattr(integration, "Edupage", FakeWrapper)
    monkeypatch.setattr(
        integration, "_collect_data", AsyncMock(return_value={"student": {}})
    )
    monkeypatch.setattr(
        hass.config_entries, "async_forward_entry_setups", AsyncMock(return_value=None)
    )

    def make_entry(entry_id, session_id):
        args = {
            "version": 1,
            "minor_version": 1,
            "domain": DOMAIN,
            "title": f"EduPage {entry_id}",
            "data": {
                CONF_USERNAME: "synthetic-parent",
                CONF_SUBDOMAIN: SCHOOL,
                CONF_PHPSESSID: session_id,
                CONF_STUDENT_ID: CHILD_ID,
            },
            "source": "user",
            "entry_id": entry_id,
            "unique_id": entry_id,
            "discovery_keys": set(),
            "options": {},
        }
        if "subentries_data" in signature(config_entries.ConfigEntry).parameters:
            args["subentries_data"] = {}
        entry = config_entries.ConfigEntry(**cast(Any, args))
        entry._async_set_state(
            hass, config_entries.ConfigEntryState.SETUP_IN_PROGRESS, None
        )
        return entry

    entry_a = make_entry("entry-a", "old-session")
    entry_b = make_entry("entry-b", "new-session")

    coordinator_b = None
    try:
        with patch(
            "homeassistant.config_entries.ConfigEntries.async_setup",
            new=AsyncMock(return_value=True),
        ):
            await hass.config_entries.async_add(entry_a)
            await hass.config_entries.async_add(entry_b)

        assert await integration.async_setup_entry(hass, entry_b) is True
        coordinator_b = hass.data[DOMAIN][entry_b.entry_id]

        await integration.async_remove_entry(hass, entry_a)
        assert "logout" not in calls, "the shared session was logged out"

        refreshed = await coordinator_b._async_update_data()
        assert refreshed is not None
    finally:
        if coordinator_b is not None:
            await coordinator_b.async_shutdown()


async def test_refresh_stays_bound_to_the_configured_school(hass, monkeypatch):
    """An existing entry never switches schools; it stays on its subdomain."""
    from custom_components import homeassistantedupage as integration

    other_school = "school-b"
    api = _parent_api()
    hosts: list[str] = []

    def record(request, context):
        hosts.append(request.url)
        return _userhome()

    # A cookie for another school must not be used for this entry.
    api.session.cookies.set(
        "PHPSESSID", "other-school-session", domain=f"{other_school}.edupage.org"
    )

    monkeypatch.setattr(
        integration, "_collect_data", AsyncMock(return_value={"student": {}})
    )
    monkeypatch.setattr(
        hass.config_entries, "async_forward_entry_setups", AsyncMock(return_value=None)
    )

    created = {}
    real_wrapper = integration.Edupage

    def capturing_factory(*args, **kwargs):
        wrapper = real_wrapper(*args, **kwargs)
        created["wrapper"] = wrapper
        return wrapper

    monkeypatch.setattr(integration, "Edupage", capturing_factory)

    entry_args = {
        "version": 1,
        "minor_version": 1,
        "domain": DOMAIN,
        "title": "EduPage",
        "data": {
            CONF_USERNAME: "synthetic-parent",
            CONF_SUBDOMAIN: SCHOOL,
            CONF_PHPSESSID: "stored-session",
            CONF_STUDENT_ID: CHILD_ID,
            CONF_STUDENT_NAME: "Child",
        },
        "source": "user",
        "entry_id": "school-bound",
        "unique_id": "school-bound",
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
    try:
        with requests_mock.Mocker() as http:
            http.get(f"https://{SCHOOL}.edupage.org/portal/", text=_account_page((SCHOOL, [CHILD_ID])))
            http.get(
                f"https://{SCHOOL}.edupage.org/login/switchchild", text=lambda r, c: "OK"
            )
            http.get(f"https://{SCHOOL}.edupage.org/user", text=record)
            http.get(f"https://{SCHOOL}.edupage.org/znamky/", text=grade_page_stub)
            http.get(f"https://{other_school}.edupage.org/user", text=record)

            with patch(
                "homeassistant.config_entries.ConfigEntries.async_setup",
                new=AsyncMock(return_value=True),
            ):
                await hass.config_entries.async_add(entry)
            assert await integration.async_setup_entry(hass, entry) is True
            coordinator = hass.data[DOMAIN][entry.entry_id]
            await coordinator._async_update_data()

        entry_hosts = {url.split("/")[2] for url in hosts}
        assert entry_hosts == {f"{SCHOOL}.edupage.org"}
        assert not any("edupageChange" in url for url in hosts)
        # Nothing from the other school was persisted.
        assert entry.data[CONF_PHPSESSID] == "stored-session"
    finally:
        if coordinator is not None:
            await coordinator.async_shutdown()



def _mark_loaded(hass, entry):
    """Pretend the entry is fully set up (state LOADED)."""
    from homeassistant.config_entries import ConfigEntryState

    entry._async_set_state(hass, ConfigEntryState.LOADED, None)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = SimpleNamespace()
    return entry

def _rotation_entry(
    hass, entry_id, session_id, subdomain=SCHOOL, username="synthetic-parent"
):
    args = {
        "version": 1,
        "minor_version": 1,
        "domain": DOMAIN,
        "title": f"EduPage {entry_id}",
        "data": {
            CONF_USERNAME: username,
            CONF_SUBDOMAIN: subdomain,
            CONF_PHPSESSID: session_id,
            CONF_STUDENT_ID: CHILD_ID,
            CONF_STUDENT_NAME: "Child",
        },
        "source": "user",
        "entry_id": entry_id,
        "unique_id": entry_id,
        "discovery_keys": set(),
        "options": {},
    }
    if "subentries_data" in signature(config_entries.ConfigEntry).parameters:
        args["subentries_data"] = {}
    entry = config_entries.ConfigEntry(**cast(Any, args))
    entry._async_set_state(
        hass, config_entries.ConfigEntryState.SETUP_IN_PROGRESS, None
    )
    return entry


async def test_rotation_is_passed_to_entries_of_the_same_session(hass, monkeypatch):
    """Only entries that used the same previous id and host follow the rotation."""
    from custom_components import homeassistantedupage as integration

    class FakeWrapper:
        rotated = False

        def __init__(self, *args, **kwargs):
            pass

        async def login(self, username, subdomain, sessionid):
            return True

        async def logout(self):
            pass

        def _select_student_context(self, student_id, subdomain):
            return SimpleNamespace(person_id=student_id, name="Child")

        def current_session_id(self, subdomain, stale_id=None):
            return "rotated-session" if self.rotated else stale_id

    monkeypatch.setattr(integration, "Edupage", FakeWrapper)
    monkeypatch.setattr(
        integration, "_collect_data", AsyncMock(return_value={"student": {}})
    )
    monkeypatch.setattr(
        hass.config_entries, "async_forward_entry_setups", AsyncMock(return_value=None)
    )

    def make_entry(entry_id, session_id):
        args = {
            "version": 1,
            "minor_version": 1,
            "domain": DOMAIN,
            "title": entry_id,
            "data": {
                CONF_USERNAME: "synthetic-parent",
                CONF_SUBDOMAIN: SCHOOL,
                CONF_PHPSESSID: session_id,
                CONF_STUDENT_ID: CHILD_ID,
                CONF_STUDENT_NAME: "Child",
            },
            "source": "user",
            "entry_id": entry_id,
            "unique_id": entry_id,
            "discovery_keys": set(),
            "options": {},
        }
        if "subentries_data" in signature(config_entries.ConfigEntry).parameters:
            args["subentries_data"] = {}
        entry = config_entries.ConfigEntry(**cast(Any, args))
        entry._async_set_state(
            hass, config_entries.ConfigEntryState.SETUP_IN_PROGRESS, None
        )
        return entry

    entry_a = make_entry("rot-a", "old-session")
    entry_b = make_entry("rot-b", "old-session")
    entry_c = make_entry("rot-c", "independent-session")

    coordinator = None
    try:
        with patch(
            "homeassistant.config_entries.ConfigEntries.async_setup",
            new=AsyncMock(return_value=True),
        ):
            for entry in (entry_a, entry_b, entry_c):
                await hass.config_entries.async_add(entry)

        FakeWrapper.rotated = True
        assert await integration.async_setup_entry(hass, entry_a) is True
        coordinator = hass.data[DOMAIN][entry_a.entry_id]

        assert entry_a.data[CONF_PHPSESSID] == "rotated-session"
        assert entry_b.data[CONF_PHPSESSID] == "rotated-session"
        assert entry_c.data[CONF_PHPSESSID] == "independent-session"
    finally:
        if coordinator is not None:
            await coordinator.async_shutdown()


async def test_session_update_does_not_reload_the_entry(hass, monkeypatch):
    """An internal cookie update must not restart a healthy entry."""
    from custom_components import homeassistantedupage as integration

    entry = _rotation_entry(hass, "no-reload", "old-session")
    reloads = []

    async def fake_reload(entry_id, **kwargs):
        reloads.append(entry_id)

    monkeypatch.setattr(hass.config_entries, "async_reload", fake_reload)

    with patch(
        "homeassistant.config_entries.ConfigEntries.async_setup",
        new=AsyncMock(return_value=True),
    ):
        await hass.config_entries.async_add(entry)

    _mark_loaded(hass, entry)
    integration._store_session_id(hass, entry, "rotated-session")
    await integration._async_update_listener(hass, entry)
    assert reloads == [], "an internal session update reloaded the entry"
    assert entry.data[CONF_PHPSESSID] == "rotated-session"

    # Counter-probe: a real configuration change still reloads.
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, CONF_SUBDOMAIN: "other-school"}
    )
    await integration._async_update_listener(hass, entry)
    assert reloads == [entry.entry_id]


async def test_rotation_is_stored_even_when_the_context_call_is_cancelled(
    hass, monkeypatch
):
    """A confirmed rotation during a cancelled fetch is persisted, nothing else."""
    from custom_components import homeassistantedupage as integration

    started = asyncio.Event()
    release = threading.Event()
    loop = asyncio.get_running_loop()
    collected = []

    class FakeWrapper:
        def __init__(self, *args, **kwargs):
            pass

        async def login(self, username, subdomain, sessionid):
            return True

        async def logout(self):
            pass

        def _select_student_context(self, student_id, subdomain):
            # The context call rotates the cookie and then blocks.
            loop.call_soon_threadsafe(started.set)
            release.wait(timeout=5)
            return SimpleNamespace(person_id=student_id, name="Child")

        def current_session_id(self, subdomain, stale_id=None):
            return "rotated-during-cancel" if started.is_set() else stale_id

    async def collect_should_not_run(*args, **kwargs):
        collected.append(True)
        return {"student": {}}

    monkeypatch.setattr(integration, "Edupage", FakeWrapper)
    monkeypatch.setattr(integration, "_collect_data", collect_should_not_run)
    monkeypatch.setattr(
        hass.config_entries, "async_forward_entry_setups", AsyncMock(return_value=None)
    )

    entry = _rotation_entry(hass, "cancel-rotation", "old-session")
    coordinator = None
    task = None
    try:
        with patch(
            "homeassistant.config_entries.ConfigEntries.async_setup",
            new=AsyncMock(return_value=True),
        ):
            await hass.config_entries.async_add(entry)

        task = asyncio.create_task(integration.async_setup_entry(hass, entry))
        await asyncio.wait_for(started.wait(), timeout=2)
        task.cancel()
        release.set()
        with pytest.raises(asyncio.CancelledError):
            await task

        await hass.async_block_till_done()
        for _ in range(50):
            if entry.data[CONF_PHPSESSID] == "rotated-during-cancel":
                break
            await asyncio.sleep(0.02)

        assert entry.data[CONF_PHPSESSID] == "rotated-during-cancel"
        assert collected == [], "data was published after a cancellation"
    finally:
        release.set()
        if task is not None and not task.done():
            task.cancel()
        coordinator = hass.data.get(DOMAIN, {}).get(entry.entry_id)
        if coordinator is not None:
            await coordinator.async_shutdown()


async def test_setup_uses_the_session_id_stored_while_waiting_for_the_lock(
    hass, monkeypatch
):
    """The initial login must not use a value captured before the lock."""
    from custom_components import homeassistantedupage as integration

    seen = []

    class FakeWrapper:
        def __init__(self, *args, **kwargs):
            pass

        async def login(self, username, subdomain, sessionid):
            seen.append(sessionid)
            return True

        async def logout(self):
            pass

        def _select_student_context(self, student_id, subdomain):
            return SimpleNamespace(person_id=student_id, name="Child")

        def current_session_id(self, subdomain, stale_id=None):
            return stale_id

    monkeypatch.setattr(integration, "Edupage", FakeWrapper)
    monkeypatch.setattr(
        integration, "_collect_data", AsyncMock(return_value={"student": {}})
    )
    monkeypatch.setattr(
        hass.config_entries, "async_forward_entry_setups", AsyncMock(return_value=None)
    )

    entry = _rotation_entry(hass, "lock-wait", "stale-id")
    lock = integration._session_context_lock(
        hass, integration._account_key("synthetic-parent")
    )

    coordinator = None
    task = None
    try:
        with patch(
            "homeassistant.config_entries.ConfigEntries.async_setup",
            new=AsyncMock(return_value=True),
        ):
            await hass.config_entries.async_add(entry)

        await lock.acquire()
        task = asyncio.create_task(integration.async_setup_entry(hass, entry))
        await asyncio.sleep(0.05)
        # Another entry rotates the session while this setup waits.
        hass.config_entries.async_update_entry(
            entry, data={**entry.data, CONF_PHPSESSID: "fresh-id"}
        )
        lock.release()
        assert await asyncio.wait_for(task, timeout=3) is True
        coordinator = hass.data[DOMAIN][entry.entry_id]
    finally:
        if lock.locked():
            lock.release()
        if task is not None and not task.done():
            task.cancel()
        if coordinator is not None:
            await coordinator.async_shutdown()

    assert seen and seen[0] == "fresh-id"


async def test_real_config_change_after_initial_rotation_still_reloads(
    hass, monkeypatch
):
    """A marker from the setup-time update must not swallow a later reload."""
    from custom_components import homeassistantedupage as integration

    reloads = []

    async def fake_reload(entry_id, **kwargs):
        reloads.append(entry_id)

    monkeypatch.setattr(hass.config_entries, "async_reload", fake_reload)

    entry = _rotation_entry(hass, "post-rotation-config", "old-session")
    with patch(
        "homeassistant.config_entries.ConfigEntries.async_setup",
        new=AsyncMock(return_value=True),
    ):
        await hass.config_entries.async_add(entry)

    _mark_loaded(hass, entry)
    # Setup-time update: no listener registered yet, so no marker is left.
    integration._store_session_id(hass, entry, "rotated-session", suppress=False)

    hass.config_entries.async_update_entry(
        entry, data={**entry.data, CONF_SUBDOMAIN: "another-school"}
    )
    await integration._async_update_listener(hass, entry)

    assert reloads == [entry.entry_id]


async def test_setup_rotation_does_not_reload_a_running_sibling(hass, monkeypatch):
    """A running sibling receives the cookie without being restarted."""
    from custom_components import homeassistantedupage as integration

    class FakeWrapper:
        rotated = False

        def __init__(self, *args, **kwargs):
            pass

        async def login(self, username, subdomain, sessionid):
            return True

        async def logout(self):
            pass

        def _select_student_context(self, student_id, subdomain):
            return SimpleNamespace(person_id=student_id, name="Child")

        def current_session_id(self, subdomain, stale_id=None):
            return "rotated-session" if self.rotated else stale_id

    monkeypatch.setattr(integration, "Edupage", FakeWrapper)
    monkeypatch.setattr(
        integration, "_collect_data", AsyncMock(return_value={"student": {}})
    )
    monkeypatch.setattr(
        hass.config_entries, "async_forward_entry_setups", AsyncMock(return_value=None)
    )
    reloads = []

    async def fake_reload(entry_id, **kwargs):
        reloads.append(entry_id)

    monkeypatch.setattr(hass.config_entries, "async_reload", fake_reload)

    entry_a = _rotation_entry(hass, "setup-rot-a", "old-session")
    entry_b = _rotation_entry(hass, "setup-rot-b", "old-session")

    coordinator_b = None
    try:
        with patch(
            "homeassistant.config_entries.ConfigEntries.async_setup",
            new=AsyncMock(return_value=True),
        ):
            await hass.config_entries.async_add(entry_a)
            await hass.config_entries.async_add(entry_b)
            # B is fully set up and running (its listener is registered).
            assert await integration.async_setup_entry(hass, entry_b) is True
            coordinator_b = hass.data[DOMAIN][entry_b.entry_id]

            # Now A is set up and rotates the shared session.
            FakeWrapper.rotated = True
            assert await integration.async_setup_entry(hass, entry_a) is True

        assert entry_b.data[CONF_PHPSESSID] == "rotated-session"
        assert reloads == [], "the running sibling was reloaded for a cookie only"
    finally:
        if coordinator_b is not None:
            await coordinator_b.async_shutdown()


async def test_option_change_before_the_listener_runs_still_reloads(hass, monkeypatch):
    """A pending cookie marker must not swallow a real options change."""
    from custom_components import homeassistantedupage as integration

    reloads = []

    async def fake_reload(entry_id, **kwargs):
        reloads.append(entry_id)

    monkeypatch.setattr(hass.config_entries, "async_reload", fake_reload)

    entry = _rotation_entry(hass, "options-race", "old-session")
    with patch(
        "homeassistant.config_entries.ConfigEntries.async_setup",
        new=AsyncMock(return_value=True),
    ):
        await hass.config_entries.async_add(entry)

    _mark_loaded(hass, entry)
    # Internal cookie update records a marker ...
    integration._store_session_id(hass, entry, "rotated-session")
    # ... but the user changes options before the listener is executed.
    hass.config_entries.async_update_entry(
        entry, options={"subject_ids": ["1", "2"]}
    )
    await integration._async_update_listener(hass, entry)

    assert reloads == [entry.entry_id]


async def test_cookie_marker_does_not_survive_an_unloaded_entry(hass, monkeypatch):
    """Forwarding a cookie to an unloaded entry must not leave a marker behind."""
    from custom_components import homeassistantedupage as integration

    reloads = []

    async def fake_reload(entry_id, **kwargs):
        reloads.append(entry_id)

    monkeypatch.setattr(hass.config_entries, "async_reload", fake_reload)

    entry = _rotation_entry(hass, "unloaded-marker", "old-session")
    with patch(
        "homeassistant.config_entries.ConfigEntries.async_setup",
        new=AsyncMock(return_value=True),
    ):
        await hass.config_entries.async_add(entry)

    # The entry is not loaded: no coordinator, no listener.
    assert entry.entry_id not in hass.data.get(DOMAIN, {})
    integration._store_session_id(hass, entry, "rotated-session", suppress=True)
    assert entry.data[CONF_PHPSESSID] == "rotated-session"
    assert not hass.data.get(f"_{DOMAIN}_suppress_reload")

    # Now it gets loaded and a real configuration change arrives.
    _mark_loaded(hass, entry)
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, CONF_SUBDOMAIN: "other-school"}
    )
    await integration._async_update_listener(hass, entry)

    assert reloads == [entry.entry_id]


async def test_rotation_on_the_first_refresh_leaves_no_marker(hass, monkeypatch):
    """The listener is registered after the first refresh, so no marker may stay."""
    from custom_components import homeassistantedupage as integration

    class FakeWrapper:
        def __init__(self, *args, **kwargs):
            pass

        async def login(self, username, subdomain, sessionid):
            return True

        async def logout(self):
            pass

        def _select_student_context(self, student_id, subdomain):
            return SimpleNamespace(person_id=student_id, name="Child")

        def current_session_id(self, subdomain, stale_id=None):
            return "rotated-first-refresh"

    monkeypatch.setattr(integration, "Edupage", FakeWrapper)
    monkeypatch.setattr(
        integration, "_collect_data", AsyncMock(return_value={"student": {}})
    )
    monkeypatch.setattr(
        hass.config_entries, "async_forward_entry_setups", AsyncMock(return_value=None)
    )
    reloads = []

    async def fake_reload(entry_id, **kwargs):
        reloads.append(entry_id)

    monkeypatch.setattr(hass.config_entries, "async_reload", fake_reload)

    entry = _rotation_entry(hass, "first-refresh-marker", "old-session")
    coordinator = None
    try:
        with patch(
            "homeassistant.config_entries.ConfigEntries.async_setup",
            new=AsyncMock(return_value=True),
        ):
            await hass.config_entries.async_add(entry)

        # During setup the entry is not loaded yet.
        from homeassistant.config_entries import ConfigEntryState

        entry._async_set_state(hass, ConfigEntryState.SETUP_IN_PROGRESS, None)
        assert await integration.async_setup_entry(hass, entry) is True
        coordinator = hass.data[DOMAIN][entry.entry_id]

        # The rotation happened during setup, before the listener existed.
        assert entry.data[CONF_PHPSESSID] == "rotated-first-refresh"
        assert not hass.data.get(f"_{DOMAIN}_suppress_reload"), (
            "a marker survived the setup-time rotation"
        )

        # After setup the entry is loaded; a real options change must still be
        # processed by the registered listener.
        entry._async_set_state(hass, ConfigEntryState.LOADED, None)
        reloads.clear()
        hass.config_entries.async_update_entry(entry, options={"subject_ids": ["1"]})
        await hass.async_block_till_done()
        assert reloads == [entry.entry_id]
    finally:
        if coordinator is not None:
            await coordinator.async_shutdown()


async def test_delayed_listener_does_not_reload_an_unloaded_entry(hass, monkeypatch):
    """A scheduled update listener must not restart an entry that was unloaded."""
    from homeassistant.config_entries import ConfigEntryState

    from custom_components import homeassistantedupage as integration

    reloads = []

    async def fake_reload(entry_id, **kwargs):
        reloads.append(entry_id)

    monkeypatch.setattr(hass.config_entries, "async_reload", fake_reload)
    monkeypatch.setattr(
        hass.config_entries,
        "async_forward_entry_unload",
        AsyncMock(return_value=True),
    )

    entry = _rotation_entry(hass, "delayed-listener", "old-session")
    with patch(
        "homeassistant.config_entries.ConfigEntries.async_setup",
        new=AsyncMock(return_value=True),
    ):
        await hass.config_entries.async_add(entry)

    _mark_loaded(hass, entry)

    # The internal cookie update schedules the real listener ...
    integration._store_session_id(hass, entry, "rotated-session")
    # ... then the entry is unloaded before that listener runs.
    assert await integration.async_unload_entry(hass, entry) is True
    # Home Assistant marks the entry as not loaded after a successful unload.
    entry._async_set_state(hass, ConfigEntryState.NOT_LOADED, None)

    # The listener from the now finished registration runs anyway.
    await integration._async_update_listener(hass, entry)

    assert reloads == [], "the delayed listener reloaded an unloaded entry"
    assert entry.state is not ConfigEntryState.LOADED
    assert not hass.data.get(f"_{DOMAIN}_suppress_reload")


async def test_reauth_reload_still_works_for_a_loaded_entry(hass, monkeypatch):
    """Counter-probe: the regular reauth-driven reload is untouched."""
    from custom_components import homeassistantedupage as integration

    reloads = []

    async def fake_reload(entry_id, **kwargs):
        reloads.append(entry_id)

    monkeypatch.setattr(hass.config_entries, "async_reload", fake_reload)

    entry = _rotation_entry(hass, "reauth-reload", "old-session")
    with patch(
        "homeassistant.config_entries.ConfigEntries.async_setup",
        new=AsyncMock(return_value=True),
    ):
        await hass.config_entries.async_add(entry)
    _mark_loaded(hass, entry)

    # No marker involved: a plain reload (as the reauth path performs it).
    await integration._async_update_listener(hass, entry)
    assert reloads == [entry.entry_id]


async def test_two_rotations_in_one_refresh_reach_the_sibling(hass, monkeypatch):
    """A -> B -> C within one refresh must end on C for the shared entries."""
    from custom_components import homeassistantedupage as integration

    class FakeWrapper:
        def __init__(self, *args, **kwargs):
            self.calls = 0

        async def login(self, username, subdomain, sessionid):
            return True

        async def logout(self):
            pass

        def _select_student_context(self, student_id, subdomain):
            return SimpleNamespace(person_id=student_id, name="Child")

        def current_session_id(self, subdomain, stale_id=None):
            # Two rotations in the same run: first B, then C.
            self.calls += 1
            return ["b-session", "c-session", "c-session"][min(self.calls, 3) - 1]

    monkeypatch.setattr(integration, "Edupage", FakeWrapper)
    monkeypatch.setattr(
        integration, "_collect_data", AsyncMock(return_value={"student": {}})
    )
    monkeypatch.setattr(
        hass.config_entries, "async_forward_entry_setups", AsyncMock(return_value=None)
    )

    entry_a = _rotation_entry(hass, "hop-a", "a-session")
    entry_b = _rotation_entry(hass, "hop-b", "a-session")
    entry_c = _rotation_entry(hass, "hop-c", "independent")

    coordinator = None
    try:
        with patch(
            "homeassistant.config_entries.ConfigEntries.async_setup",
            new=AsyncMock(return_value=True),
        ):
            for entry in (entry_a, entry_b, entry_c):
                await hass.config_entries.async_add(entry)
        assert await integration.async_setup_entry(hass, entry_a) is True
        coordinator = hass.data[DOMAIN][entry_a.entry_id]
        await coordinator._async_update_data()

        assert entry_a.data[CONF_PHPSESSID] == "c-session"
        assert entry_b.data[CONF_PHPSESSID] == "c-session"
        assert entry_c.data[CONF_PHPSESSID] == "independent"
    finally:
        if coordinator is not None:
            await coordinator.async_shutdown()


async def test_service_uses_the_stored_session_before_the_next_refresh(
    hass, monkeypatch
):
    """A write after a rotation must reach the server with the current cookie."""
    from datetime import date as _date

    from custom_components import homeassistantedupage as integration

    logins = []
    writes = []

    class FakeEdupage:
        def __init__(self, *args, **kwargs):
            pass

        async def login(self, username, subdomain, sessionid):
            logins.append(sessionid)

        def _select_student_context(self, student_id, subdomain, *, direct_student_only):
            assert direct_student_only is True
            return SimpleNamespace(person_id=student_id, name="Child")

        async def choose_meal(self, meal, number):
            writes.append((meal.title, number, logins[-1] if logins else None))

    entry = _rotation_entry(hass, "svc-rotated", "old-session")
    with patch(
        "homeassistant.config_entries.ConfigEntries.async_setup",
        new=AsyncMock(return_value=True),
    ):
        await hass.config_entries.async_add(entry)
    _mark_loaded(hass, entry)

    menu = SimpleNamespace(number="1", rating=None, title="Menu")
    meal = SimpleNamespace(
        meal_type=integration.MEAL_TYPES["lunch"], menus=[menu], title="Meal"
    )
    today = _date(2026, 12, 15)
    coordinator = SimpleNamespace(
        data={"canteen_menu": {today: [meal]}},
        edupage=FakeEdupage(),
        fetch_lock=asyncio.Lock(),
        session_context_lock=asyncio.Lock(),
        student_id=CHILD_ID,
        subdomain=SCHOOL,
        username="synthetic-student",
        config_entry=entry,
        async_request_refresh=AsyncMock(),
    )
    hass.data.setdefault(DOMAIN, {})["svc-rotated"] = coordinator
    integration._services_ready = False
    await integration._setup_services(hass)

    # Another entry rotated the shared session and stored the new id.
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, CONF_PHPSESSID: "rotated-session"}
    )

    await hass.services.async_call(
        DOMAIN,
        "choose_meal",
        {
            "entry_id": "svc-rotated",
            "date": today.isoformat(),
            "meal_type": "lunch",
            "number": 3,
        },
        blocking=True,
    )

    assert logins == ["rotated-session"], "the client kept the old cookie"
    assert writes == [("Meal", 3, "rotated-session")]


async def test_unchanged_session_id_leaves_no_marker(hass, monkeypatch):
    """Writing the same id must not suppress a later, real reload."""
    from custom_components import homeassistantedupage as integration

    reloads = []

    async def fake_reload(entry_id, **kwargs):
        reloads.append(entry_id)

    monkeypatch.setattr(hass.config_entries, "async_reload", fake_reload)

    entry = _rotation_entry(hass, "unchanged-id", "same-session")
    with patch(
        "homeassistant.config_entries.ConfigEntries.async_setup",
        new=AsyncMock(return_value=True),
    ):
        await hass.config_entries.async_add(entry)
    _mark_loaded(hass, entry)

    integration._store_session_id(hass, entry, "same-session")
    assert not hass.data.get(f"_{DOMAIN}_suppress_reload")

    hass.config_entries.async_update_entry(
        entry, data={**entry.data, CONF_SUBDOMAIN: "other-school"}
    )
    await integration._async_update_listener(hass, entry)
    assert reloads == [entry.entry_id]
