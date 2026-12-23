"""Real Coordinator/SDK path for the experimental get_homework() source.

Uses synthetic HTTP responses, the real edupage-api 0.15.0 client and the
existing shared session-context lock; no real account or network is used.
"""

from __future__ import annotations

import asyncio
import json
import threading
from datetime import date

import pytest
import requests_mock
from edupage_api import Edupage as SdkEdupage

from custom_components.homeassistantedupage import (
    _session_context_lock,
    _start_session_context_operation,
)
from custom_components.homeassistantedupage.field_test_assignments import (
    normalize_field_test_assignments,
)
from custom_components.homeassistantedupage.homeassistant_edupage import (
    Edupage as Wrapper,
)

SCHOOL = "synthetic-school"
CHILD_A = 42
CHILD_B = 43


def _account_page(children):
    child_links = "".join(
        f'<li>Synthetic Child {child} · <a data-uid="{child}"></a></li>'
        for child in children
    )
    return (
        f'<div class="account-box selected box-ok">'
        f'<a data-rowid="edupage;{SCHOOL};synthetic-parent;Rodic" '
        f'data-edupage="{SCHOOL}"></a>'
        f'<ul class="circles">{child_links}</ul></div>'
    )


def _userhome(child_id):
    payload = {
        "userid": "synthetic-parent-Rodic",
        "loggedChild": child_id,
        "dp": {"year": 2026},
        "dbi": {
            "students": {
                str(child_id): {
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
        "items": [],
        "userProps": {},
    }
    return (
        f'<script>ASC.gsechash="synthetic";'
        f'ASC.req_props={json.dumps({"schoolyear_turnover": "09-01", "custom_turnover": []})};</script>'
        f'<script>$j("#x").userhome({json.dumps(payload)});</script>'
    )


def _exam_page(child_id):
    payload = {
        "datefrom": "2026-09-01",
        "homeworks": [
            {
                "homeworkid": f"subid:CH{child_id}",
                "typ": "sexam",
                "name": f"Synthetic exam for {child_id}",
                "datefrom": "2026-09-15",
                "dateto": "2026-09-20",
                "datecreated": "2026-09-15 09:00:00",
                "predmetid": "",
                "userid": "Admin1",
                "groupnames": ["4b"],
            }
        ],
    }
    return f'<script>$j("#x").homeworklist({json.dumps(payload)});</script>'


class _FakeHass:
    async def async_add_executor_job(self, func, *args, **kwargs):
        return func(*args, **kwargs)


def _wrapper():
    api = SdkEdupage()
    api.is_logged_in = True
    api.subdomain = SCHOOL
    api.username = "synthetic-parent"
    api.data = {"userid": "synthetic-parent-Rodic"}
    api.school_settings = {
        "schoolyear_turnover": "09-01",
        "custom_turnover": [],
    }
    wrapper = Wrapper.__new__(Wrapper)
    wrapper.hass = _FakeHass()
    wrapper.api = api
    wrapper.sessionid = "synthetic-session"
    wrapper.verify_server_marker = False
    return wrapper, api


def _register_routes(http, backend, *, gate=None, started=None, loop=None):
    http.get(
        f"https://{SCHOOL}.edupage.org/portal/",
        text=_account_page([CHILD_A, CHILD_B]),
    )

    def switch_callback(request, context):
        backend["selected_child"] = int(request.qs["studentid"][0])
        return "OK"

    http.get(
        f"https://{SCHOOL}.edupage.org/login/switchchild",
        text=switch_callback,
    )
    http.get(
        f"https://{SCHOOL}.edupage.org/user",
        text=lambda request, context: _userhome(backend["selected_child"]),
    )

    def exam_callback(request, context):
        child_id = backend["selected_child"]
        if gate is not None and child_id == CHILD_A and started is not None:
            loop.call_soon_threadsafe(started.set)
            assert gate.wait(timeout=5)
        return _exam_page(child_id)

    http.get(f"https://{SCHOOL}.edupage.org/exam/", text=exam_callback)


async def test_two_children_parallel_get_homework_refresh_stays_isolated(hass):
    """The real SDK, lock and get_homework path keep A and B responses separate."""
    lock = _session_context_lock(hass, "synthetic-field-test")
    wrappers = [_wrapper() for _ in range(2)]
    for wrapper, _api in wrappers:
        wrapper.hass = hass
    backend = {"selected_child": CHILD_A}

    async def read_child(wrapper, child_id):
        async def operation():
            await hass.async_add_executor_job(
                wrapper._select_student_context, child_id, SCHOOL
            )
            return await wrapper.get_homework()

        return await _start_session_context_operation(lock, operation)

    with (
        requests_mock.Mocker(session=wrappers[0][1].session) as http_a,
        requests_mock.Mocker(session=wrappers[1][1].session) as http_b,
    ):
        _register_routes(http_a, backend)
        _register_routes(http_b, backend)
        first, second = await asyncio.gather(
            read_child(wrappers[0][0], CHILD_A),
            read_child(wrappers[1][0], CHILD_B),
        )

    assert [item.homework_id for item in first] == [f"subid:CH{CHILD_A}"]
    assert [item.homework_id for item in second] == [f"subid:CH{CHILD_B}"]


async def test_cancelled_get_homework_refresh_keeps_lock_until_worker_ends(hass):
    """Cancelling one get_homework() refresh does not release the shared lock."""
    lock = _session_context_lock(hass, "synthetic-field-test-cancel")
    wrapper_a, api_a = _wrapper()
    wrapper_b, api_b = _wrapper()
    wrapper_a.hass = hass
    wrapper_b.hass = hass
    backend = {"selected_child": CHILD_A}
    started = asyncio.Event()
    release = threading.Event()
    loop = asyncio.get_running_loop()

    async def read_child(wrapper, child_id):
        async def operation():
            await hass.async_add_executor_job(
                wrapper._select_student_context, child_id, SCHOOL
            )
            return await wrapper.get_homework()

        return await _start_session_context_operation(lock, operation)

    try:
        with (
            requests_mock.Mocker(session=api_a.session) as http_a,
            requests_mock.Mocker(session=api_b.session) as http_b,
        ):
            _register_routes(
                http_a, backend, gate=release, started=started, loop=loop
            )
            _register_routes(http_b, backend)
            task_a = asyncio.create_task(read_child(wrapper_a, CHILD_A))
            await asyncio.wait_for(started.wait(), timeout=2)
            task_a.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task_a

            task_b = asyncio.create_task(read_child(wrapper_b, CHILD_B))
            await asyncio.sleep(0)
            assert not task_b.done()
            release.set()
            result_b = await asyncio.wait_for(task_b, timeout=3)

        assert [item.homework_id for item in result_b] == [f"subid:CH{CHILD_B}"]
    finally:
        release.set()


async def test_real_sdk_homework_normalizes_after_child_switch(hass):
    """Selected-child get_homework() responses normalize with real SDK objects."""
    wrapper, api = _wrapper()
    wrapper.hass = hass
    backend = {"selected_child": CHILD_B}
    with requests_mock.Mocker(session=api.session) as http:
        _register_routes(http, backend)
        await hass.async_add_executor_job(
            wrapper._select_student_context, CHILD_B, SCHOOL
        )
        raw = await wrapper.get_homework()

    normalized = normalize_field_test_assignments(raw)
    assert [item.uid for item in normalized] == [f"subid:CH{CHILD_B}"]
    assert normalized[0].kind == "exam"
    assert normalized[0].due == date(2026, 9, 20)
