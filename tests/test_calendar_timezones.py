"""Regression tests for EduPage calendar local wall-clock times."""

from datetime import date, datetime, time, timedelta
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
