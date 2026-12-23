"""Tests for the opt-in experimental get_homework() field-test source."""

from __future__ import annotations

from datetime import date, datetime
import logging
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from zoneinfo import ZoneInfo

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)

from edupage_api.homework import HomeworkType

from custom_components.homeassistantedupage import _collect_data
from custom_components.homeassistantedupage.calendar import (
    EduPageAssignmentsCalendar,
    EduPageExperimentalAssignmentsCalendar,
)
from custom_components.homeassistantedupage.const import DOMAIN
from custom_components.homeassistantedupage.event import (
    EVENT_NEW_EXAM,
    EVENT_NEW_HOMEWORK,
    EVENT_NEW_MESSAGE,
    EduPageEventEntity,
)
from custom_components.homeassistantedupage.field_test_assignments import (
    EXPERIMENTAL_HOMEWORK_ENABLED_KEY,
    EXPERIMENTAL_HOMEWORK_KEY,
    FieldTestAssignment,
    normalize_field_test_assignments,
)
from custom_components.homeassistantedupage.homeassistant_edupage import (
    Edupage as Wrapper,
)
from custom_components.homeassistantedupage.sensor import (
    EduPageAssignmentSensor,
    EduPageNextHomeworkDeadlineSensor,
    EduPageOpenHomeworkSensor,
    EduPageOverdueHomeworkSensor,
    EduPageUpcomingExamsSensor,
)
from custom_components.homeassistantedupage.todo import (
    EduPageHomeworkTodoEntity,
)


class _FakeHass:
    async def async_add_executor_job(self, func, *args, **kwargs):
        return func(*args, **kwargs)


def _assignment(
    uid="subid:SYNTH-1",
    *,
    kind="exam",
    title="Synthetic exam",
    subject="Maths",
    teacher="Teacher Example",
    course_name="4b · Maths",
    details=None,
    date_from=date(2026, 9, 15),
    due=date(2026, 9, 20),
    due_next_lesson=False,
):
    return FieldTestAssignment(
        uid=uid,
        kind=kind,
        title=title,
        details=details,
        subject=subject,
        teacher=teacher,
        course_name=course_name,
        date_from=date_from,
        due=due,
        due_next_lesson=due_next_lesson,
        type_id="sexam" if kind == "exam" else "hw",
        type_name=None,
    )


def _coordinator(hass: HomeAssistant, *, experimental=False, ok=True):
    coordinator = DataUpdateCoordinator(
        hass,
        logging.getLogger("field-test"),
        name="field-test",
        config_entry=None,
    )
    coordinator.data = {
        "student": {"id": 1, "name": "Max Example", "class_names": ["4b"]},
        "notifications": [],
        "subjects": [],
        "timetable": {},
        "data_ok": {"notifications": True},
        EXPERIMENTAL_HOMEWORK_ENABLED_KEY: experimental,
        EXPERIMENTAL_HOMEWORK_KEY: [],
    }
    if experimental:
        coordinator.data["data_ok"][EXPERIMENTAL_HOMEWORK_KEY] = ok
    coordinator.last_update_success = True
    return coordinator


# ---------------------------------------------------------------------------
# normalization and collection
# ---------------------------------------------------------------------------


def test_normalize_maps_supported_types_and_keeps_unknown_status():
    """SDK types map by HomeworkType.category, never by recipient labels."""
    exam = SimpleNamespace(
        homework_id="subid:EXAM1",
        type=HomeworkType("sexam", "Short exam"),
        name="Exam title",
        details="",
        subject=SimpleNamespace(name="Maths"),
        teacher=SimpleNamespace(name="Teacher"),
        course_name="4b · Maths",
        date_from=date(2026, 9, 15),
        date_to=date(2026, 9, 20),
        due_next_lesson=False,
    )
    homework = SimpleNamespace(
        homework_id="superid:123",
        type=HomeworkType("etesthw|hw", None),
        name="Homework title",
        details=None,
        subject=None,
        teacher=None,
        course_name=None,
        date_from=datetime(2026, 9, 15, 8, 0),
        date_to=None,
        due_next_lesson=True,
    )
    project = SimpleNamespace(
        homework_id="subid:PROJ",
        type=HomeworkType("projekt", None),
        name="Project",
        date_from=date(2026, 9, 1),
        date_to=date(2026, 9, 30),
    )
    test = SimpleNamespace(
        homework_id="subid:TEST",
        type=HomeworkType("test", None),
        name="Test",
        date_from=date(2026, 9, 1),
        date_to=date(2026, 9, 2),
    )
    lesson = SimpleNamespace(
        homework_id="subid:LESSON",
        type=HomeworkType("lekcia", None),
        name="Lesson",
        date_from=date(2026, 9, 1),
        date_to=date(2026, 9, 2),
    )
    custom = SimpleNamespace(
        homework_id="subid:CUSTOM",
        type=HomeworkType("school_event", None),
        name="Custom",
        date_from=date(2026, 9, 1),
        date_to=date(2026, 9, 2),
    )

    normalized = normalize_field_test_assignments(
        [exam, homework, project, test, lesson, custom]
    )

    assert [(item.uid, item.kind, item.status) for item in normalized] == [
        ("subid:EXAM1", "exam", "unknown"),
        ("superid:123", "homework", "unknown"),
        ("subid:PROJ", "project", "unknown"),
        ("subid:TEST", "test", "unknown"),
    ]
    assert normalized[1].due is None
    assert normalized[1].due_next_lesson is True
    assert normalized[0].subject == "Maths"
    assert normalized[0].kind_title == "Exam"


def test_normalize_drops_missing_and_duplicate_ids():
    """Missing IDs are invalid and duplicate IDs are ambiguous."""
    valid = SimpleNamespace(
        homework_id="subid:ONE",
        type=HomeworkType("hw", None),
        name="One",
        date_from=date(2026, 9, 1),
        date_to=date(2026, 9, 2),
    )
    duplicate = SimpleNamespace(
        homework_id="subid:ONE",
        type=HomeworkType("hw", None),
        name="Duplicate",
        date_from=date(2026, 9, 1),
        date_to=date(2026, 9, 2),
    )
    missing = SimpleNamespace(
        homework_id="",
        type=HomeworkType("hw", None),
        name="Missing",
    )

    assert normalize_field_test_assignments([valid, duplicate, missing]) == []


def _collect_edupage(homework=None, error=None):
    edupage = MagicMock()
    edupage.get_grades = AsyncMock(return_value=[])
    edupage.get_text_grades = AsyncMock(return_value=[])
    edupage.get_subjects = AsyncMock(return_value=[])
    edupage.get_notifications = AsyncMock(return_value=[])
    edupage.get_homework = AsyncMock(
        side_effect=error, return_value=homework or []
    )
    edupage.get_timetable = AsyncMock(return_value=[])
    edupage.get_meals = AsyncMock(return_value=None)
    edupage.get_timetable_changes = AsyncMock(return_value=[])
    edupage.get_missing_teachers = AsyncMock(return_value=[])
    edupage.get_next_ringing_time = AsyncMock(return_value=None)
    edupage.get_school_year = AsyncMock(return_value=None)
    edupage.get_grades_for_term = AsyncMock(return_value=[])
    return edupage


async def test_collect_data_opt_in_fetches_and_normalizes_homework():
    """Opt-in calls get_homework() once and records freshness."""
    edupage = _collect_edupage(
        homework=[
            SimpleNamespace(
                homework_id="subid:EXAM",
                type=HomeworkType("sexam", None),
                name="Synthetic exam",
                date_from=date(2026, 9, 15),
                date_to=date(2026, 9, 20),
            )
        ]
    )
    student = SimpleNamespace(person_id=1, name="Max")

    data = await _collect_data(
        edupage,
        student,
        "Max",
        experimental_homework_source=True,
    )

    assert edupage.get_homework.await_count == 1
    assert data[EXPERIMENTAL_HOMEWORK_ENABLED_KEY] is True
    assert data["data_ok"][EXPERIMENTAL_HOMEWORK_KEY] is True
    assert [item.uid for item in data[EXPERIMENTAL_HOMEWORK_KEY]] == [
        "subid:EXAM"
    ]


async def test_collect_data_opt_out_does_not_call_get_homework():
    """Existing behavior stays unchanged when the option is off."""
    edupage = _collect_edupage()
    student = SimpleNamespace(person_id=1, name="Max")

    data = await _collect_data(edupage, student, "Max")

    assert edupage.get_homework.await_count == 0
    assert data[EXPERIMENTAL_HOMEWORK_ENABLED_KEY] is False
    assert EXPERIMENTAL_HOMEWORK_KEY not in data["data_ok"]


async def test_collect_data_opt_in_failure_is_explicit_not_timeline_fallback(
    caplog,
):
    """A failed get_homework() call marks the source failed and hides raw text."""
    edupage = _collect_edupage(
        error=RuntimeError("SYNTHETIC-PRIVATE-TITLE")
    )
    edupage.get_notifications = AsyncMock(
        return_value=[{"id": 1, "type": "homework"}]
    )
    student = SimpleNamespace(person_id=1, name="Max")

    with caplog.at_level(logging.WARNING):
        data = await _collect_data(
            edupage,
            student,
            "Max",
            experimental_homework_source=True,
        )

    assert data[EXPERIMENTAL_HOMEWORK_KEY] == []
    assert data["data_ok"][EXPERIMENTAL_HOMEWORK_KEY] is False
    assert data["notifications"] == [{"id": 1, "type": "homework"}]
    assert "SYNTHETIC-PRIVATE-TITLE" not in caplog.text
    assert "RuntimeError" in caplog.text


async def test_wrapper_get_homework_delegates_and_wraps_errors():
    """The async wrapper runs get_homework() in the executor and maps errors."""
    api = SimpleNamespace(get_homework=lambda: ["entry"])
    wrapper = Wrapper.__new__(Wrapper)
    wrapper.hass = _FakeHass()
    wrapper.api = api
    assert await wrapper.get_homework() == ["entry"]

    api.get_homework = MagicMock(side_effect=RuntimeError("boom"))
    with pytest.raises(UpdateFailed):
        await wrapper.get_homework()


# ---------------------------------------------------------------------------
# calendar display
# ---------------------------------------------------------------------------


async def test_calendar_uses_only_experimental_entries_when_enabled(hass):
    """Opt-in calendar renders get_homework entries and ignores the timeline."""
    coordinator = _coordinator(hass, experimental=True)
    coordinator.data[EXPERIMENTAL_HOMEWORK_KEY] = [
        _assignment(
            "subid:EXAM",
            kind="exam",
            title="Algebra test",
            details="SYNTHETIC-EXAM-DETAIL",
        ),
        _assignment(
            "superid:HW", kind="homework", title="Read chapter", due=date(2026, 9, 21)
        ),
        _assignment(
            "subid:UNDATED",
            kind="homework",
            title="Next lesson",
            due=None,
            due_next_lesson=True,
        ),
    ]
    coordinator.data["notifications"] = [
        SimpleNamespace(
            event_id=99,
            event_type="homework",
            text="Legacy timeline",
            additional_data={"date": "2026-09-22", "predmetid": 1},
            author=None,
            is_done=False,
            recipient=None,
        )
    ]
    calendar = EduPageExperimentalAssignmentsCalendar(coordinator, {})
    calendar.hass = hass
    tz = ZoneInfo("Europe/Berlin")

    events = await calendar.async_get_events(
        hass,
        datetime(2026, 9, 19, tzinfo=tz),
        datetime(2026, 9, 23, tzinfo=tz),
    )

    assert [event.summary for event in events] == [
        "[Exam] Maths: Algebra test",
        "[Homework] Maths: Read chapter",
    ]
    assert "Status: unknown" in events[0].description
    assert "SYNTHETIC-EXAM-DETAIL" in events[0].description
    assert "Source: experimental get_homework()" in events[0].description
    assert calendar.available is True
    assert "Experimental" in calendar.name


async def test_established_calendar_never_emits_experimental_entries(hass):
    """Existing assignments calendar keeps only the timeline path."""
    coordinator = _coordinator(hass, experimental=True)
    coordinator.data[EXPERIMENTAL_HOMEWORK_KEY] = [
        _assignment("subid:EXAM", kind="exam", title="Algebra test")
    ]
    calendar = EduPageAssignmentsCalendar(coordinator, {})
    calendar.hass = hass
    tz = ZoneInfo("Europe/Berlin")

    events = await calendar.async_get_events(
        hass,
        datetime(2026, 9, 19, tzinfo=tz),
        datetime(2026, 9, 21, tzinfo=tz),
    )

    assert events == []
    assert calendar.available is False


async def test_calendar_setup_registers_separate_entity_only_when_opted_in(
    hass,
):
    """The field-test calendar is a separate entity and only created on opt-in."""
    from custom_components.homeassistantedupage.calendar import (
        async_setup_entry as setup_calendars,
    )
    from custom_components.homeassistantedupage.const import (
        CONF_EXPERIMENTAL_HOMEWORK_SOURCE,
    )

    coordinator = _coordinator(hass, experimental=True)
    hass.data.setdefault(DOMAIN, {})["entry"] = coordinator
    entry = SimpleNamespace(
        entry_id="entry",
        data={},
        options={CONF_EXPERIMENTAL_HOMEWORK_SOURCE: True},
    )
    added = []

    await setup_calendars(hass, entry, lambda entities: added.extend(entities))

    assert any(
        isinstance(entity, EduPageExperimentalAssignmentsCalendar)
        for entity in added
    )
    assert any(
        isinstance(entity, EduPageAssignmentsCalendar) for entity in added
    )

    coordinator.data[EXPERIMENTAL_HOMEWORK_ENABLED_KEY] = False
    entry.options = {}
    added.clear()
    await setup_calendars(hass, entry, lambda entities: added.extend(entities))
    assert not any(
        isinstance(entity, EduPageExperimentalAssignmentsCalendar)
        for entity in added
    )


async def test_calendar_experimental_failure_is_unavailable_no_fallback(hass):
    """Failure marks the calendar unavailable and emits no timeline entries."""
    coordinator = _coordinator(hass, experimental=True, ok=False)
    coordinator.data["notifications"] = [
        SimpleNamespace(
            event_id=1,
            event_type="homework",
            text="Legacy timeline",
            additional_data={"date": "2026-09-20", "predmetid": 1},
            author=None,
            is_done=False,
            recipient=None,
        )
    ]
    calendar = EduPageExperimentalAssignmentsCalendar(coordinator, {})
    calendar.hass = hass
    tz = ZoneInfo("Europe/Berlin")

    events = await calendar.async_get_events(
        hass,
        datetime(2026, 9, 19, tzinfo=tz),
        datetime(2026, 9, 21, tzinfo=tz),
    )

    assert events == []
    assert calendar.available is False


async def test_calendar_experimental_unavailable_after_coordinator_failure(
    hass,
):
    """A whole-coordinator failure is not reported as fresh data."""
    coordinator = _coordinator(hass, experimental=True)
    coordinator.data[EXPERIMENTAL_HOMEWORK_KEY] = [
        _assignment("subid:EXAM", kind="exam", title="Algebra test")
    ]
    calendar = EduPageExperimentalAssignmentsCalendar(coordinator, {})
    calendar.hass = hass
    tz = ZoneInfo("Europe/Berlin")
    span = (
        datetime(2026, 9, 19, tzinfo=tz),
        datetime(2026, 9, 21, tzinfo=tz),
    )

    assert await calendar.async_get_events(hass, *span)
    coordinator.last_update_success = False
    assert calendar.available is False
    assert await calendar.async_get_events(hass, *span) == []

    coordinator.last_update_success = True
    assert calendar.available is True
    assert await calendar.async_get_events(hass, *span)


# ---------------------------------------------------------------------------
# to-do display
# ---------------------------------------------------------------------------


async def test_todo_uses_experimental_homework_with_unknown_status(hass):
    """Experimental to-do shows homework only and never claims open status."""
    coordinator = _coordinator(hass, experimental=True)
    coordinator.data[EXPERIMENTAL_HOMEWORK_KEY] = [
        _assignment(
            "superid:HW",
            kind="homework",
            title="Read chapter",
            due=date(2026, 9, 21),
        ),
        _assignment(
            "superid:UNDATED",
            kind="homework",
            title="Next lesson",
            due=None,
            due_next_lesson=True,
        ),
        _assignment("subid:EXAM", kind="exam", title="Algebra test"),
    ]
    coordinator.data["notifications"] = [
        SimpleNamespace(
            event_id=5,
            event_type="homework",
            text="Legacy timeline",
            additional_data={"date": "2026-09-22", "predmetid": 1},
            author=None,
            is_done=False,
            recipient=None,
        )
    ]
    entity = EduPageHomeworkTodoEntity(coordinator, 1, "Max Example")

    items = entity.todo_items

    assert [item.uid for item in items] == ["superid:HW", "superid:UNDATED"]
    assert all(item.status is None for item in items)
    assert items[0].due == date(2026, 9, 21)
    assert items[1].due is None
    assert "Status: unknown" in items[0].description
    assert entity.state is None
    assert entity.available is True


async def test_todo_experimental_failure_is_unavailable_no_fallback(hass):
    """Failure marks the to-do list unavailable without showing timeline data."""
    coordinator = _coordinator(hass, experimental=True, ok=False)
    coordinator.data[EXPERIMENTAL_HOMEWORK_KEY] = [
        _assignment("superid:HW", kind="homework", title="Should not show")
    ]
    coordinator.data["notifications"] = [
        SimpleNamespace(
            event_id=5,
            event_type="homework",
            text="Legacy timeline",
            additional_data={"date": "2026-09-22", "predmetid": 1},
            author=None,
            is_done=False,
            recipient=None,
        )
    ]
    entity = EduPageHomeworkTodoEntity(coordinator, 1, "Max Example")

    assert entity.todo_items == []
    assert entity.available is False
    assert entity.state is None

    coordinator.data["data_ok"][EXPERIMENTAL_HOMEWORK_KEY] = True
    coordinator.last_update_success = False
    assert entity.available is False

    coordinator.last_update_success = True
    assert entity.available is True


async def test_todo_experimental_details_are_visible(hass):
    """Task details must remain visible when the title is unhelpful."""
    coordinator = _coordinator(hass, experimental=True)
    coordinator.data[EXPERIMENTAL_HOMEWORK_KEY] = [
        _assignment(
            "superid:DETAIL",
            kind="homework",
            title="Assignment",
            details="SYNTHETIC-TASK-DETAIL",
            due=date(2026, 9, 21),
        )
    ]
    entity = EduPageHomeworkTodoEntity(coordinator, 1, "Max Example")

    item = entity.todo_items[0]

    assert "SYNTHETIC-TASK-DETAIL" in f"{item.summary} {item.description}"


# ---------------------------------------------------------------------------
# sensors
# ---------------------------------------------------------------------------


async def test_experimental_sensors_do_not_claim_unknown_homework_status(hass):
    """Status-dependent sensors stay unknown while exams still count."""
    coordinator = _coordinator(hass, experimental=True)
    coordinator.data[EXPERIMENTAL_HOMEWORK_KEY] = [
        _assignment(
            "superid:HW", kind="homework", title="Task", due=date(2026, 9, 19)
        ),
        _assignment(
            "subid:EXAM", kind="exam", title="Exam", due=date(2026, 9, 21)
        ),
        _assignment(
            "subid:PROJECT", kind="project", title="Project", due=date(2026, 9, 22)
        ),
        _assignment("subid:UNDATED", kind="exam", title="Undated", due=None),
    ]
    coordinator.data["notifications"] = [
        SimpleNamespace(
            event_id=1,
            event_type="homework",
            additional_data={"date": "2026-09-20", "predmetid": 1},
            text="Legacy",
            is_done=False,
            recipient=None,
        )
    ]
    open_sensor = EduPageOpenHomeworkSensor(coordinator, 1, "Max Example")
    overdue = EduPageOverdueHomeworkSensor(coordinator, 1, "Max Example")
    next_deadline = EduPageNextHomeworkDeadlineSensor(
        coordinator, 1, "Max Example"
    )
    upcoming = EduPageUpcomingExamsSensor(coordinator, 1, "Max Example")

    # Fix the date used by the sensors so the upcoming exam counts.
    for sensor in (open_sensor, overdue, next_deadline, upcoming):
        sensor._today = lambda: date(2026, 9, 20)

    assert open_sensor.state is None
    assert overdue.state is None
    assert next_deadline.state is None
    assert upcoming.state == 2
    assert open_sensor.extra_state_attributes["data_source"] == (
        "experimental_get_homework"
    )
    assert open_sensor.extra_state_attributes["status_known"] is False

    coordinator.data["data_ok"][EXPERIMENTAL_HOMEWORK_KEY] = False
    assert upcoming.state is None
    assert upcoming.available is False
    assert open_sensor.available is False

    coordinator.data["data_ok"][EXPERIMENTAL_HOMEWORK_KEY] = True
    coordinator.last_update_success = False
    assert upcoming.state is None
    assert upcoming.available is False

    coordinator.last_update_success = True
    assert upcoming.state == 2
    assert upcoming.available is True


# ---------------------------------------------------------------------------
# automation trigger suppression
# ---------------------------------------------------------------------------


async def test_experimental_mode_suppresses_homework_and_exam_triggers(hass):
    """Experimental mode keeps timeline homework/exam off the event entity."""
    coordinator = _coordinator(hass, experimental=True)
    entity = EduPageEventEntity(coordinator, 1, "Max Example")
    triggered = []
    entity._trigger_event = lambda event_type, data: triggered.append(
        (event_type, data)
    )
    entity.async_write_ha_state = lambda: None

    def event(event_id, event_type, text):
        return SimpleNamespace(
            event_id=event_id,
            event_type=event_type,
            text=text,
            timestamp=datetime(2026, 9, 14, 8, 0),
            author=None,
            recipient="*",
            additional_data={},
            is_done=False,
            is_starred=False,
        )

    coordinator.data["notifications"] = [
        event(1, "homework", "Synthetic homework"),
        event(2, "sexam", "Synthetic exam"),
        event(3, "sprava", "Synthetic message"),
    ]
    entity._handle_coordinator_update()

    assert [item[0] for item in triggered] == [EVENT_NEW_MESSAGE]
    assert EVENT_NEW_HOMEWORK not in [item[0] for item in triggered]
    assert EVENT_NEW_EXAM not in [item[0] for item in triggered]
