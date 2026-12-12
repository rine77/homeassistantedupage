"""Regression tests for EduPage calendar local wall-clock times."""

from datetime import date, datetime, time, timedelta, timezone
import os
import time as system_time
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

from custom_components.homeassistantedupage.calendar import (
    EdupageCalendar,
    EdupageCanteenCalendar,
)

_DAYS = [
    date(2026, 1, 12),  # winter time
    date(2026, 7, 12),  # summer time
    date(2026, 3, 29),  # spring DST transition
    date(2026, 10, 25),  # autumn DST transition
]
_TIMEZONES = ["Europe/Berlin", "UTC"]


@pytest.fixture(autouse=True)
def _force_system_timezone_utc(monkeypatch):
    """Make the host timezone independent of the machine running the tests."""
    previous_tz = os.environ.get("TZ")
    monkeypatch.setenv("TZ", "UTC")
    system_time.tzset()
    yield
    if previous_tz is None:
        monkeypatch.delenv("TZ", raising=False)
    else:
        monkeypatch.setenv("TZ", previous_tz)
    system_time.tzset()


def _student_data():
    return {"student": {"id": 1, "name": "Test Student"}}


def _lesson():
    return SimpleNamespace(
        start_time=time(8),
        end_time=time(8, 45),
        teachers=[],
        classrooms=[],
        subject=None,
        is_event=False,
        curriculum=None,
        is_cancelled=False,
    )


def _meal(*, served_from=None, served_to=None):
    return SimpleNamespace(
        meal_type=SimpleNamespace(name="LUNCH"),
        served_from=served_from,
        served_to=served_to,
        title="Menu",
    )


@pytest.mark.parametrize("zone_name", _TIMEZONES)
@pytest.mark.parametrize("day", _DAYS)
def test_lesson_times_keep_local_wall_clock_time(hass, zone_name, day):
    """Timetable times are local school times, not host-system times."""
    hass.config.time_zone = zone_name
    local_tz = ZoneInfo(zone_name)
    calendar = EdupageCalendar(SimpleNamespace(data=_student_data()), {})
    calendar.hass = hass

    event = calendar.map_lesson_to_calender_event(_lesson(), day)

    assert event.start == datetime.combine(day, time(8), tzinfo=local_tz)
    assert event.end == datetime.combine(day, time(8, 45), tzinfo=local_tz)


@pytest.mark.parametrize("zone_name", _TIMEZONES)
@pytest.mark.parametrize("day", _DAYS)
def test_meal_window_keeps_local_wall_clock_time(hass, zone_name, day):
    """Canteen serving hours stay at the times reported by EduPage."""
    hass.config.time_zone = zone_name
    local_tz = ZoneInfo(zone_name)
    calendar = EdupageCanteenCalendar(
        SimpleNamespace(data={**_student_data(), "canteen_menu": {}}), {}
    )
    calendar.hass = hass
    meal = _meal(
        served_from=datetime.combine(day, time(11)),
        served_to=datetime.combine(day, time(13)),
    )

    event = calendar.map_meal_to_calender_event(meal, day)

    assert event is not None
    assert event.start == datetime.combine(day, time(11), tzinfo=local_tz)
    assert event.end == datetime.combine(day, time(13), tzinfo=local_tz)


@pytest.mark.parametrize("zone_name", _TIMEZONES)
@pytest.mark.parametrize("day", _DAYS)
def test_meal_without_window_spans_local_calendar_day(hass, zone_name, day):
    """Meals without serving hours start and end at local midnight."""
    hass.config.time_zone = zone_name
    local_tz = ZoneInfo(zone_name)
    calendar = EdupageCanteenCalendar(
        SimpleNamespace(data={**_student_data(), "canteen_menu": {}}), {}
    )

    calendar.hass = hass
    event = calendar.map_meal_to_calender_event(_meal(), day)

    assert event is not None
    assert event.start == datetime.combine(day, time.min, tzinfo=local_tz)
    assert event.end == datetime.combine(
        day + timedelta(days=1), time.min, tzinfo=local_tz
    )


@pytest.mark.parametrize("zone_name", _TIMEZONES)
@pytest.mark.parametrize(
    ("scenario", "local_time"),
    [("current", time(8, 15)), ("next", time(8, 50)), ("midnight", time(0, 30))],
)
def test_lesson_event_selection_uses_ha_local_time(
    hass, freezer, zone_name, scenario, local_time
):
    """The lesson entity selects events using the configured HA timezone."""
    day = date(2026, 1, 15)
    local_tz = ZoneInfo(zone_name)
    hass.config.time_zone = zone_name
    frozen_local = datetime.combine(day, local_time, tzinfo=local_tz)
    freezer.move_to(frozen_local.astimezone(timezone.utc))

    if scenario == "midnight":
        timetable = {
            day - timedelta(days=1): [
                _selector_lesson(time(23, 40), time(23, 59), "Previous day")
            ],
            day: [_selector_lesson(time(1), time(2), "Target")],
        }
        expected = datetime.combine(day, time(1), tzinfo=local_tz)
    else:
        timetable = {
            day: [
                _selector_lesson(time(7), time(7, 30), "Earlier"),
                _selector_lesson(time(8), time(8, 30), "Current"),
                _selector_lesson(time(9), time(9, 30), "Next"),
            ]
        }
        expected_hour = 8 if scenario == "current" else 9
        expected = datetime.combine(day, time(expected_hour), tzinfo=local_tz)

    coordinator = SimpleNamespace(
        data={**_student_data(), "timetable": timetable}
    )
    calendar = EdupageCalendar(coordinator, {})
    calendar.hass = hass

    event = calendar.event

    assert event is not None
    assert event.start == expected


def _selector_lesson(start, end, title):
    """Build one lesson for the actual event-selector path."""
    return SimpleNamespace(
        start_time=start,
        end_time=end,
        teachers=[],
        classrooms=[],
        subject=SimpleNamespace(name=title),
        is_event=False,
        curriculum=None,
        is_cancelled=False,
    )


@pytest.mark.parametrize("zone_name", _TIMEZONES)
@pytest.mark.parametrize(
    ("scenario", "local_time"),
    [("current", time(12, 30)), ("next", time(13, 30)), ("midnight", time(0, 30))],
)
def test_meal_event_selection_uses_ha_local_time(
    hass, freezer, zone_name, scenario, local_time
):
    """The canteen entity selects events using the configured HA timezone."""
    day = date(2026, 1, 15)
    local_tz = ZoneInfo(zone_name)
    hass.config.time_zone = zone_name
    frozen_local = datetime.combine(day, local_time, tzinfo=local_tz)
    freezer.move_to(frozen_local.astimezone(timezone.utc))

    if scenario == "midnight":
        canteen_menu = {
            day - timedelta(days=1): [
                _selector_meal(
                    day - timedelta(days=1),
                    time(23, 40),
                    time(23, 59),
                    "Previous day",
                )
            ],
            day: [_selector_meal(day, time(1), time(2), "Target")],
        }
        expected = datetime.combine(day, time(1), tzinfo=local_tz)
    else:
        canteen_menu = {
            day: [
                _selector_meal(day, time(11), time(12), "Earlier"),
                _selector_meal(day, time(12), time(13), "Current"),
                _selector_meal(day, time(14), time(15), "Next"),
            ]
        }
        expected_hour = 12 if scenario == "current" else 14
        expected = datetime.combine(day, time(expected_hour), tzinfo=local_tz)

    coordinator = SimpleNamespace(
        data={**_student_data(), "canteen_menu": canteen_menu}
    )
    calendar = EdupageCanteenCalendar(coordinator, {})
    calendar.hass = hass

    event = calendar.event

    assert event is not None
    assert event.start == expected


@pytest.mark.parametrize("zone_name", _TIMEZONES)
def test_all_day_meal_selection_uses_ha_local_midnight(hass, freezer, zone_name):
    """An all-day meal belongs to the current HA-local day after midnight."""
    day = date(2026, 1, 15)
    previous_day = day - timedelta(days=1)
    local_tz = ZoneInfo(zone_name)
    hass.config.time_zone = zone_name
    frozen_local = datetime.combine(day, time(0, 30), tzinfo=local_tz)
    freezer.move_to(frozen_local.astimezone(timezone.utc))
    canteen_menu = {
        previous_day: [
            _selector_meal(previous_day, time(23, 40), time(23, 59), "Previous day")
        ],
        day: [_selector_meal(day, None, None, "All-day")],
    }
    coordinator = SimpleNamespace(
        data={**_student_data(), "canteen_menu": canteen_menu}
    )
    calendar = EdupageCanteenCalendar(coordinator, {})
    calendar.hass = hass

    event = calendar.event

    assert event is not None
    assert event.description == "All-day"
    assert event.start == datetime.combine(day, time.min, tzinfo=local_tz)
    assert event.end == datetime.combine(
        day + timedelta(days=1), time.min, tzinfo=local_tz
    )


def _selector_meal(day, start, end, title):
    """Build one canteen meal for the actual event-selector path."""
    return SimpleNamespace(
        served_from=datetime.combine(day, start) if start is not None else None,
        served_to=datetime.combine(day, end) if end is not None else None,
        meal_type=SimpleNamespace(name="LUNCH"),
        title=title,
    )
