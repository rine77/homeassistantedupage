"""Read-only learning sources are independent of authentication and other data."""

import asyncio
import logging
from dataclasses import replace
from datetime import datetime, time, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest
from custom_components.homeassistantedupage.const import DOMAIN
from custom_components.homeassistantedupage.homeassistant_edupage import Edupage
from custom_components.homeassistantedupage.learning_plans import (
    EVENT_LESSON_PLAN_UPDATED,
    EduPageLessonCalendar,
    EduPageSubjectPlansSensor,
    LearningPlanCache,
    visible_notifications,
)
from edupage_api.lesson_plans import LessonPlan, PlanAttachment
from homeassistant.exceptions import ConfigEntryAuthFailed
from ha_test_helpers import MockConfigEntry

NOW = datetime(2026, 11, 20, 14, tzinfo=timezone.utc)
STUDENT = SimpleNamespace(person_id=1, name="Example Student")


def row(topic="Fractions"):
    return LessonPlan(
        "stable-uid",
        NOW.date(),
        "1",
        "2",
        "Math",
        ("Example Teacher",),
        topic,
        "Bring a ruler",
        time(8, 30),
        time(9, 15),
        (PlanAttachment("Worksheet", "https://school.test/a.pdf"),),
    )


def data():
    return {
        "student": {"id": 1, "name": "Example Student", "class_names": ["4."]},
        "notifications": [],
        "data_ok": {"notifications": True},
        "grades": ["retained"],
    }


def signal(kind="h_dailyplan", ident=1, recipient="4."):
    return SimpleNamespace(
        event_type=SimpleNamespace(value=kind),
        event_id=ident,
        recipient=recipient,
        timestamp=NOW,
    )


def wrapper():
    return SimpleNamespace(
        get_learning_plans=AsyncMock(
            side_effect=lambda student, key, *a: (
                [row()] if key == "lesson_plans" else []
            )
        )
    )


async def test_cache_signal_debounce_uid_changes_and_no_startup_replay():
    cache = LearningPlanCache()
    api = wrapper()
    d = data()
    fire = Mock()
    d["notifications"] = [signal()]
    await cache.update(api, STUDENT, d, NOW, fire)
    assert api.get_learning_plans.await_count == 2
    fire.assert_not_called()
    # A burst is observed but the minimum refresh spacing coalesces it.
    d["notifications"] = [signal(ident=2), signal()]
    await cache.update(api, STUDENT, d, NOW + timedelta(seconds=30), fire)
    assert api.get_learning_plans.await_count == 2
    api.get_learning_plans.side_effect = lambda student, key, *a: (
        [row("New topic")] if key == "lesson_plans" else []
    )
    await cache.update(api, STUDENT, d, NOW + timedelta(minutes=3), fire)
    assert api.get_learning_plans.await_count == 3
    fire.assert_called_once()
    assert fire.call_args.args[0] == EVENT_LESSON_PLAN_UPDATED
    assert fire.call_args.args[1]["uid"] == "stable-uid"
    assert d["lesson_plans"][0].topic == "New topic"
    await cache.update(api, STUDENT, d, NOW + timedelta(minutes=4), fire)
    fire.assert_called_once()


async def test_wrong_class_signal_does_not_refresh_and_daily_rollover_does():
    cache = LearningPlanCache()
    api = wrapper()
    d = data()
    await cache.update(api, STUDENT, d, NOW, Mock())
    d["notifications"] = [signal(recipient="9.")]
    await cache.update(api, STUDENT, d, NOW + timedelta(minutes=3), Mock())
    assert api.get_learning_plans.await_count == 2
    await cache.update(api, STUDENT, d, NOW + timedelta(hours=11), Mock())
    assert api.get_learning_plans.await_count == 4  # next date maintains 7 days ahead


@pytest.mark.parametrize(
    "error",
    [RuntimeError("PRIVATE_PLAN_CONTENT"), ConfigEntryAuthFailed("PRIVATE_COOKIE")],
)
async def test_failure_retains_last_good_and_other_sources_no_auth_flow(caplog, error):
    cache = LearningPlanCache()
    api = wrapper()
    d = data()
    fire = Mock()
    await cache.update(api, STUDENT, d, NOW, fire)
    api.get_learning_plans.side_effect = error
    with caplog.at_level(logging.DEBUG):
        await cache.update(api, STUDENT, d, NOW + timedelta(hours=13), fire)
    assert d["lesson_plans"][0].topic == "Fractions"
    assert d["grades"] == ["retained"]
    assert d["learning_plans_ok"] == {"lesson_plans": False, "subject_plans": False}
    assert "PRIVATE" not in caplog.text
    fire.assert_not_called()


async def test_empty_unused_school_is_success_not_failure():
    cache = LearningPlanCache()
    api = wrapper()
    api.get_learning_plans.side_effect = None
    api.get_learning_plans.return_value = []
    d = data()
    await cache.update(api, STUDENT, d, NOW, Mock())
    assert d["lesson_plans"] == [] and d["subject_plans"] == []
    assert all(d["learning_plans_ok"].values())


async def test_calendar_overlap_stable_uid_empty_topic_and_attachment(hass):
    coordinator = Mock(
        data={"lesson_plans": [row(), row("")]}, last_update_success=True
    )
    calendar = EduPageLessonCalendar(coordinator, data()["student"])
    calendar.hass = hass
    events = await calendar.async_get_events(
        hass, NOW - timedelta(days=1), NOW + timedelta(days=1)
    )
    assert len(events) == 1 and events[0].uid == "stable-uid"
    assert events[0].summary == "Math: Fractions"
    assert "Worksheet: https://school.test/a.pdf" in events[0].description
    assert events[0].start.tzinfo is not None
    assert (
        await calendar.async_get_events(
            hass, NOW + timedelta(days=1), NOW + timedelta(days=2)
        )
        == []
    )
    coordinator.data["lesson_plans"] = [row("New topic")]
    updated = await calendar.async_get_events(
        hass, NOW - timedelta(days=1), NOW + timedelta(days=1)
    )
    assert updated[0].uid == events[0].uid
    assert (
        calendar.unique_id
        == EduPageLessonCalendar(coordinator, data()["student"]).unique_id
    )
    assert calendar.suggested_object_id == "lessons"


async def test_optional_module_does_not_set_auth_failed(hass):
    w = Edupage(hass)
    w.api = Mock()
    w.api.get_lesson_plans.side_effect = ConfigEntryAuthFailed("private module denial")
    with pytest.raises(ConfigEntryAuthFailed):
        await w.get_learning_plans(STUDENT, "lesson_plans", NOW.date(), NOW.date())
    assert not getattr(w, "auth_failed", False)
    w.api.switch_to_parent.assert_not_called()


def test_technical_notifications_option():
    technical = signal()
    normal = signal(kind="homework")
    assert visible_notifications([technical, normal]) == [normal]
    assert visible_notifications([technical, normal], False) == [technical, normal]


@pytest.mark.parametrize("child_id", [1, 2])
async def test_real_entry_reload_waits_for_learning_worker_without_reauth(
    hass, child_id
):
    await hass.async_start()
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            "username": "parent",
            "subdomain": "school",
            "PHPSESSID": "session",
            "student_id": child_id,
            "student_name": "Student",
        },
        unique_id=f"child-{child_id}",
    )
    entry.add_to_hass(hass)
    entered = asyncio.Event()
    finish = asyncio.Event()
    calls = 0

    async def plans(self, student, key, *args):
        nonlocal calls
        calls += 1
        if calls == 1:
            entered.set()
            try:
                await finish.wait()
            except asyncio.CancelledError:
                await finish.wait()
                raise
        return []

    student = SimpleNamespace(person_id=child_id, name="Student")
    with (
        patch.object(Edupage, "login", AsyncMock(return_value=True)),
        patch.object(Edupage, "get_students", AsyncMock(return_value=[student])),
        patch.object(Edupage, "get_learning_plans", plans),
        patch(
            "custom_components.homeassistantedupage._collect_data",
            AsyncMock(return_value=data()),
        ),
        patch.object(hass.config_entries, "async_forward_entry_setups", AsyncMock()),
        patch.object(
            hass.config_entries,
            "async_forward_entry_unload",
            AsyncMock(return_value=True),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await asyncio.wait_for(entered.wait(), 2)
        task = asyncio.create_task(hass.config_entries.async_reload(entry.entry_id))
        await asyncio.sleep(0)
        assert not task.done()
        finish.set()
        assert await task
        await hass.async_block_till_done()
        assert entry.state.value == "loaded"
        assert not hass.config_entries.flow.async_progress()
        await hass.config_entries.async_unload(entry.entry_id)


async def test_subject_signal_refresh_and_events_only_after_real_content_change():
    from edupage_api.lesson_plans import SubjectPlan, SubjectPlanTopic

    topic = SubjectPlanTopic(
        "t1",
        "Fractions",
        "Numbers",
        None,
        NOW.date(),
        (NOW.date(),),
        True,
        True,
        "latest_taught",
    )
    plan = SubjectPlan("p1", "2", "Math", "Teacher", (topic,))
    cache = LearningPlanCache()
    w = wrapper()
    d = data()
    fire = Mock()
    w.get_learning_plans.side_effect = lambda student, key, *a: (
        [plan] if key == "subject_plans" else []
    )
    await cache.update(w, STUDENT, d, NOW, fire)
    d["notifications"] = [signal("h_clearplany")]
    await cache.update(w, STUDENT, d, NOW + timedelta(minutes=3), fire)
    fire.assert_not_called()
    d["notifications"] = [signal("h_clearplany", 2)]
    plan = replace(plan, topics=(replace(topic, title="Decimals"),))
    await cache.update(w, STUDENT, d, NOW + timedelta(minutes=6), fire)
    assert fire.call_args.args[1]["source"] == "subject_plan"
    sensor = EduPageSubjectPlansSensor(
        Mock(data=d, last_update_success=True), d["student"]
    )
    assert sensor.native_value == 1
    assert (
        sensor.extra_state_attributes["subjects"][0]["current_topics"][0][
            "current_basis"
        ]
        == "latest_taught"
    )
    assert not sensor.extra_state_attributes["data_stale"]


async def test_both_entries_reload_together_no_failed_unload_or_auth(hass):
    await hass.async_start()
    entries = []
    students = [SimpleNamespace(person_id=n, name=f"Student {n}") for n in (1, 2)]
    for student in students:
        e = MockConfigEntry(
            domain=DOMAIN,
            data={
                "username": "parent",
                "subdomain": "school",
                "PHPSESSID": "same-session",
                "student_id": student.person_id,
                "student_name": student.name,
            },
            unique_id=f"child-{student.person_id}",
        )
        e.add_to_hass(hass)
        entries.append(e)
    active = 0
    seen = []

    async def plans(self, student, key, *args):
        nonlocal active
        active += 1
        assert active == 1
        seen.append(student.person_id)
        await asyncio.sleep(0.001)
        active -= 1
        return []

    async def collect(self, student, name, **kwargs):
        d = data()
        d["student"] = {"id": student.person_id, "name": name}
        return d

    with (
        patch.object(Edupage, "login", AsyncMock(return_value=True)),
        patch.object(Edupage, "get_students", AsyncMock(return_value=students)),
        patch.object(Edupage, "get_learning_plans", plans),
        patch(
            "custom_components.homeassistantedupage._collect_data", side_effect=collect
        ),
        patch.object(hass.config_entries, "async_forward_entry_setups", AsyncMock()),
        patch.object(
            hass.config_entries,
            "async_forward_entry_unload",
            AsyncMock(return_value=True),
        ),
    ):
        assert all(
            await asyncio.gather(
                *(hass.config_entries.async_setup(e.entry_id) for e in entries)
            )
        )
        await hass.async_block_till_done()
        assert all(
            await asyncio.gather(
                *(hass.config_entries.async_reload(e.entry_id) for e in entries)
            )
        )
        await hass.async_block_till_done()
        for e in entries:
            assert e.state.value == "loaded"
            assert (
                hass.data[DOMAIN][e.entry_id].data["student"]["id"]
                == e.data["student_id"]
            )
        await asyncio.gather(
            *(
                hass.data[DOMAIN][e.entry_id]._startup_learning_plans_task
                for e in entries
            )
        )
        assert set(seen) == {1, 2}
        assert not hass.config_entries.flow.async_progress()
        for e in entries:
            await hass.config_entries.async_unload(e.entry_id)


async def test_cancelled_plan_read_keeps_real_executor_under_session_lock(hass):
    import threading

    started = asyncio.Event()
    finish = threading.Event()
    lock = asyncio.Lock()
    loop = asyncio.get_running_loop()
    w = Edupage(hass)
    w.api = Mock()

    def read(*args):
        loop.call_soon_threadsafe(started.set)
        assert finish.wait(3)
        assert lock.locked()
        return []

    w.api.get_lesson_plans = read

    async def operation():
        async with lock:
            await w.get_learning_plans(STUDENT, "lesson_plans", NOW.date(), NOW.date())

    task = asyncio.create_task(operation())
    await asyncio.wait_for(started.wait(), 2)
    task.cancel()
    await asyncio.sleep(0)
    task.cancel()
    await asyncio.sleep(0)
    assert lock.locked() and not task.done()
    finish.set()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert not lock.locked() and not getattr(w, "auth_failed", False)
    w.api.switch_to_parent.assert_not_called()


async def test_generated_learning_ids_do_not_repeat_device_name(hass):
    from homeassistant.helpers import entity_registry as er

    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            "username": "parent",
            "subdomain": "school",
            "PHPSESSID": "test-cookie",
            "student_id": 1,
            "student_name": "Example Student",
        },
    )
    entry.add_to_hass(hass)
    snapshot = data()
    snapshot["grades"] = []
    with (
        patch.object(Edupage, "login", AsyncMock(return_value=True)),
        patch.object(Edupage, "get_students", AsyncMock(return_value=[STUDENT])),
        patch.object(Edupage, "get_learning_plans", AsyncMock(return_value=[])),
        patch(
            "custom_components.homeassistantedupage._collect_data",
            AsyncMock(return_value=snapshot),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        entities = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
        generated = {entity.unique_id: entity.entity_id for entity in entities}
        assert (
            generated["edupage_1_lessons"] == "calendar.edupage_example_student_lessons"
        )
        assert (
            generated["edupage_1_subject_plans"]
            == "sensor.edupage_example_student_subject_plans"
        )
        await hass.config_entries.async_unload(entry.entry_id)


async def test_reload_cache_retains_subjects_and_success_time_on_failure(hass, caplog):
    from custom_components.homeassistantedupage.learning_plans import (
        entry_learning_cache,
    )
    from edupage_api.exceptions import PlanDataError
    from edupage_api.lesson_plans import SubjectPlan

    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            "student_id": 1,
            "username": "parent",
            "subdomain": "school",
            "PHPSESSID": "same",
        },
    )
    cache = entry_learning_cache(hass, entry)
    w = wrapper()
    d = data()
    w.get_learning_plans.side_effect = lambda student, key, *args: (
        [SubjectPlan("p1", "2", "Math", "Teacher", ())]
        if key == "subject_plans"
        else [row()]
    )
    await cache.update(w, STUDENT, d, NOW, Mock())
    previous = d["learning_plans_updated"]["subject_plans"]
    reloaded = entry_learning_cache(hass, entry)
    assert reloaded is cache
    w.get_learning_plans.side_effect = PlanDataError("Plan source widget unavailable")
    fresh = data()
    with caplog.at_level(logging.DEBUG):
        await reloaded.update(w, STUDENT, fresh, NOW + timedelta(minutes=1), Mock())
    assert len(fresh["subject_plans"]) == 1
    assert fresh["learning_plans_updated"]["subject_plans"] == previous
    assert not fresh["learning_plans_ok"]["subject_plans"]
    assert "reason_code=plan_source_widget_unavailable" in caplog.text
    assert "reason=Plan source widget unavailable" in caplog.text


async def test_cache_does_not_cross_changed_child_or_credentials(hass):
    from custom_components.homeassistantedupage.learning_plans import (
        entry_learning_cache,
    )

    entry = MockConfigEntry(domain=DOMAIN, data={"student_id": 1, "PHPSESSID": "old"})
    entry.add_to_hass(hass)
    old = entry_learning_cache(hass, entry)
    old.sections["lesson_plans"] = [row()]
    hass.config_entries.async_update_entry(
        entry, data={"student_id": 2, "PHPSESSID": "new"}
    )
    new = entry_learning_cache(hass, entry)
    assert new is not old and new.sections["lesson_plans"] == []


async def test_unclassified_plan_error_never_logs_arbitrary_message(caplog):
    from edupage_api.exceptions import PlanDataError

    cache = LearningPlanCache()
    w = wrapper()
    w.get_learning_plans.side_effect = PlanDataError("PRIVATE_TOPIC PRIVATE_COOKIE")
    with caplog.at_level(logging.DEBUG):
        await cache.update(w, STUDENT, data(), NOW, Mock())
    assert "PRIVATE" not in caplog.text
    assert "reason_code=unclassified" in caplog.text


@pytest.mark.parametrize("child_id", [1, 2])
async def test_actual_entry_reload_failure_keeps_subject_snapshot(hass, child_id):
    from edupage_api.exceptions import PlanDataError
    from edupage_api.lesson_plans import SubjectPlan

    await hass.async_start()
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            "username": "parent",
            "subdomain": "school",
            "PHPSESSID": "same-session",
            "student_id": child_id,
            "student_name": "Student",
        },
        unique_id=f"retain-{child_id}",
    )
    entry.add_to_hass(hass)
    fail = False

    async def plans(self, student, key, *args):
        if key == "subject_plans":
            if fail:
                raise PlanDataError("Plan source widget unavailable")
            return [SubjectPlan(str(child_id), "2", "Math", "Teacher", ())]
        return []

    student = SimpleNamespace(person_id=child_id, name="Student")

    async def collect(*args, **kwargs):
        d = data()
        d["student"] = {"id": child_id, "name": "Student"}
        return d

    with (
        patch.object(Edupage, "login", AsyncMock(return_value=True)),
        patch.object(Edupage, "get_students", AsyncMock(return_value=[student])),
        patch.object(Edupage, "get_learning_plans", plans),
        patch(
            "custom_components.homeassistantedupage._collect_data", side_effect=collect
        ),
        patch.object(hass.config_entries, "async_forward_entry_setups", AsyncMock()),
        patch.object(
            hass.config_entries,
            "async_forward_entry_unload",
            AsyncMock(return_value=True),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        first = hass.data[DOMAIN][entry.entry_id]
        await asyncio.wait_for(asyncio.shield(first._startup_learning_plans_task), 2)
        before = first.data["learning_plans_updated"]["subject_plans"]
        assert len(first.data["subject_plans"]) == 1
        fail = True
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
        updated = hass.data[DOMAIN][entry.entry_id]
        await asyncio.wait_for(asyncio.shield(updated._startup_learning_plans_task), 2)
        assert updated is not first and updated.learning_cache is first.learning_cache
        assert updated.data["subject_plans"][0].plan_id == str(child_id)
        assert updated.data["learning_plans_updated"]["subject_plans"] == before
        assert not updated.data["learning_plans_ok"]["subject_plans"]
        assert (
            entry.state.value == "loaded"
            and not hass.config_entries.flow.async_progress()
        )
        await hass.config_entries.async_unload(entry.entry_id)


def test_session_locks_share_only_the_same_school_and_cookie(hass):
    from custom_components.homeassistantedupage.learning_plans import session_fetch_lock

    def entry(school, cookie):
        return MockConfigEntry(
            domain=DOMAIN, data={"subdomain": school, "PHPSESSID": cookie}
        )

    shared = session_fetch_lock(hass, entry("school", "cookie"))
    assert session_fetch_lock(hass, entry("school", "cookie")) is shared
    assert session_fetch_lock(hass, entry("school", "other")) is not shared
    assert session_fetch_lock(hass, entry("other", "cookie")) is not shared
