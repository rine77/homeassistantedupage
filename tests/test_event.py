"""Tests for the EduPage event entity."""

from datetime import datetime
from enum import Enum
import logging
from types import SimpleNamespace

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from ha_test_helpers import async_capture_events

from custom_components.homeassistantedupage.event import (
    EVENT_EDUPAGE,
    EVENT_NEW_EXAM,
    EVENT_NEW_GRADE,
    EVENT_NEW_HOMEWORK,
    EVENT_NEW_NOTE,
    EduPageEventEntity,
)


class _EventType(str, Enum):
    HOMEWORK = "homework"


@pytest.fixture
def coordinator(hass: HomeAssistant):
    """Return coordinator data suitable for event entity tests."""
    coord = DataUpdateCoordinator(
        hass,
        logging.getLogger("test"),
        name="test",
        config_entry=None,
    )
    coord.data = {
        "student": {
            "id": 1,
            "name": "Max Example",
            "class_names": ["4b"],
            "subject_names": ["Maths"],
        },
        "grades": [],
        "notifications": [],
        "subjects": [SimpleNamespace(subject_id=1, name="Maths")],
    }
    return coord


def _event(event_id, event_type, **kwargs):
    return SimpleNamespace(
        event_id=event_id,
        event_type=event_type,
        text=kwargs.get("text", "Example"),
        timestamp=kwargs.get("timestamp", datetime(2026, 9, 14, 8, 0)),
        author=kwargs.get("author"),
        recipient=kwargs.get("recipient"),
        additional_data=kwargs.get("additional_data", {}),
        is_done=kwargs.get("is_done", False),
        is_starred=kwargs.get("is_starred", False),
    )


def _entity(coordinator):
    return EduPageEventEntity(coordinator, 1, "Max Example")


def test_existing_notifications_form_initial_baseline(coordinator):
    """Notifications present during setup must not be replayed."""
    coordinator.data["notifications"] = [_event(1, "znamka")]
    entity = _entity(coordinator)
    triggered = []
    entity._trigger_event = lambda event_type, data: triggered.append(
        (event_type, data)
    )
    entity.async_write_ha_state = lambda: None

    entity._handle_coordinator_update()

    assert triggered == []


def test_new_supported_notifications_are_triggered_oldest_first(coordinator):
    """Every supported new timeline item is emitted exactly once."""
    entity = _entity(coordinator)
    triggered = []
    entity._trigger_event = lambda event_type, data: triggered.append(
        (event_type, data)
    )
    entity.async_write_ha_state = lambda: None

    # EduPage returns newest first.
    coordinator.data["notifications"] = [
        _event(3, "rexam"),
        _event(2, _EventType.HOMEWORK),
        _event(1, "znamka"),
    ]
    entity._handle_coordinator_update()
    entity._handle_coordinator_update()

    assert [event_type for event_type, _data in triggered] == [
        EVENT_NEW_GRADE,
        EVENT_NEW_HOMEWORK,
        EVENT_NEW_EXAM,
    ]


@pytest.mark.parametrize(
    "recipient,expected",
    [
        ("Max Example", True),
        ("4b", True),
        ("4b · Maths", True),
        ("Anna Example", False),
        ("05A", False),
        (None, True),
        ("Whole school", True),
    ],
    ids=[
        "own-child",
        "own-class",
        "own-group",
        "sibling",
        "other-class",
        "missing",
        "school-wide",
    ],
)
def test_homework_events_respect_student_recipient(
    coordinator, recipient, expected
):
    """Sibling assignments are filtered without changing own/group events."""
    entity = _entity(coordinator)
    triggered = []
    entity._trigger_event = lambda event_type, data: triggered.append(
        (event_type, data)
    )
    entity.async_write_ha_state = lambda: None
    coordinator.data["notifications"] = [
        _event(40, "homework", recipient=recipient)
    ]

    entity._handle_coordinator_update()

    assert [event_type for event_type, _data in triggered] == (
        [EVENT_NEW_HOMEWORK] if expected else []
    )


def test_ambiguous_homework_group_without_class_is_not_triggered(coordinator):
    """An unverified group recipient is not enough to trigger automation."""
    entity = _entity(coordinator)
    triggered = []
    entity._trigger_event = lambda event_type, data: triggered.append(
        (event_type, data)
    )
    entity.async_write_ha_state = lambda: None
    coordinator.data["student"]["class_names"] = []
    coordinator.data["notifications"] = [
        _event(41, "homework", recipient="Anna Example - 5a")
    ]

    entity._handle_coordinator_update()

    assert triggered == []


def test_unsupported_notifications_are_not_triggered_or_retried(coordinator):
    """Unknown timeline types are ignored and added to the baseline."""
    entity = _entity(coordinator)
    triggered = []
    entity._trigger_event = lambda event_type, data: triggered.append(
        (event_type, data)
    )
    entity.async_write_ha_state = lambda: None

    coordinator.data["notifications"] = [_event(10, "news")]
    entity._handle_coordinator_update()
    entity._handle_coordinator_update()

    assert triggered == []
    assert 10 in entity._known_event_ids


def test_event_attributes_are_structured_and_serializable(coordinator):
    """Event metadata contains resolved subjects and ISO timestamps."""
    entity = _entity(coordinator)
    event = _event(
        20,
        _EventType.HOMEWORK,
        text="Read chapter 1",
        author=SimpleNamespace(name="Mrs Teacher"),
        recipient="Max Example",
        additional_data={"predmetid": 1, "date": "2026-09-16"},
        is_starred=True,
    )

    attributes = entity._event_attributes(event, "homework")

    assert attributes["event_id"] == 20
    assert attributes["student_name"] == "Max Example"
    assert attributes["subject"] == "Maths"
    assert attributes["author"] == "Mrs Teacher"
    assert attributes["recipient"] == "Max Example"
    assert attributes["deadline"] == "2026-09-16"
    assert attributes["timestamp"] == "2026-09-14T08:00:00"
    assert attributes["is_starred"] is True


def test_grade_event_attributes_are_enriched_from_matching_grade(coordinator):
    """Nested school-event IDs enrich grades without parsing localized text."""
    coordinator.data["grades"] = [
        SimpleNamespace(
            event_id="21",
            subject_id=2,
            subject_name="Slovak language and literature",
            grade_n="10/10",
            percent=100.0,
            max_points=10.0,
            class_grade_avg=8.4,
            title="Written exercise",
            comment="Well done",
            teacher=SimpleNamespace(name="Mrs Teacher"),
        )
    ]
    entity = _entity(coordinator)
    event = _event(
        900,
        "znamka",
        text="Známka - Slovenský jazyk a literatúra: 10/10",
        additional_data={"-19": [{"udalostid": "21"}]},
    )

    attributes = entity._event_attributes(event, "znamka")

    assert attributes["subject"] == "Slovak language and literature"
    assert attributes["subject_id"] == 2
    assert attributes["grade"] == "10/10"
    assert attributes["grade_percent"] == 100.0
    assert attributes["max_points"] == 10.0
    assert attributes["class_avg"] == 8.4
    assert attributes["title"] == "Written exercise"
    assert attributes["comment"] == "Well done"
    assert attributes["teacher"] == "Mrs Teacher"


def test_grade_event_direct_id_match_remains_supported(coordinator):
    """Timeline IDs remain a fallback for compatible EduPage variants."""
    coordinator.data["grades"] = [
        SimpleNamespace(event_id=24, grade_n="1")
    ]
    entity = _entity(coordinator)

    attributes = entity._event_attributes(_event(24, "znamka"), "znamka")

    assert attributes["grade"] == "1"


def test_grade_event_without_matching_grade_keeps_existing_attributes(coordinator):
    """A missing grade object must not suppress or corrupt the event."""
    entity = _entity(coordinator)
    event = _event(
        22,
        "znamka",
        text="Známka - Maths: 1",
        additional_data={"predmetid": 1},
    )

    attributes = entity._event_attributes(event, "znamka")

    assert attributes["event_id"] == 22
    assert attributes["subject"] == "Maths"
    assert "grade" not in attributes
    assert "grade_percent" not in attributes


def test_grade_enrichment_preserves_existing_subject_attributes(coordinator):
    """Existing event fields retain their values and types for compatibility."""
    coordinator.data["grades"] = [
        SimpleNamespace(
            event_id=23,
            subject_id=1,
            subject_name="Maths from grade",
            grade_n="1",
        )
    ]
    entity = _entity(coordinator)
    event = _event(
        23,
        "znamka",
        additional_data={"predmetid": "1"},
    )

    attributes = entity._event_attributes(event, "znamka")

    assert attributes["subject"] == "Maths"
    assert attributes["subject_id"] == "1"
    assert attributes["grade"] == "1"


def test_event_entity_creates_student_device(coordinator):
    """The event entity belongs to a stable per-student HA device."""
    entity = _entity(coordinator)

    assert entity.device_info["identifiers"] == {
        ("homeassistantedupage", "1")
    }
    assert entity.device_info["name"] == "EduPage - Max Example"


async def test_bus_event_uses_the_device_assigned_to_the_entity(hass, coordinator):
    """Device triggers rely on the ID assigned by the entity platform."""
    entity = _entity(coordinator)
    entity.device_entry = SimpleNamespace(id="assigned-device")
    entity.async_write_ha_state = lambda: None
    events = async_capture_events(hass, EVENT_EDUPAGE)

    coordinator.data["notifications"] = [_event(1, "homework")]
    entity._handle_coordinator_update()
    await hass.async_block_till_done()

    assert len(events) == 1
    assert events[0].data["device_id"] == "assigned-device"
    assert events[0].data["type"] == EVENT_NEW_HOMEWORK


_NOTE_DATA = {
    "typ": "disrespecting",
    "typ_text": "Does not follow the teacher's instructions",
    "predmetid": 1,
    "vcelickaid": 1304438,
    "mesiac": "P1",
}


def test_behaviour_note_is_triggered_with_label(coordinator):
    """A ``vcelicka`` timeline item is emitted as a new behaviour note."""
    entity = _entity(coordinator)
    triggered = []
    entity._trigger_event = lambda event_type, data: triggered.append(
        (event_type, data)
    )
    entity.async_write_ha_state = lambda: None

    coordinator.data["notifications"] = [
        _event(
            30,
            "vcelicka",
            text=None,
            recipient="Max Example",
            additional_data=_NOTE_DATA,
        )
    ]
    entity._handle_coordinator_update()

    assert len(triggered) == 1
    event_type, data = triggered[0]
    assert event_type == EVENT_NEW_NOTE
    assert data["text"] == "Does not follow the teacher's instructions"
    assert data["note_label"] == "Does not follow the teacher's instructions"
    assert data["note_type"] == "disrespecting"
    assert data["subject"] == "Maths"


def test_behaviour_note_for_sibling_is_not_triggered(coordinator):
    """Notes addressed to another child on a shared parent timeline are skipped."""
    entity = _entity(coordinator)
    triggered = []
    entity._trigger_event = lambda event_type, data: triggered.append(
        (event_type, data)
    )
    entity.async_write_ha_state = lambda: None

    coordinator.data["notifications"] = [
        _event(
            31,
            "vcelicka",
            text=None,
            recipient="Other Child",
            additional_data=_NOTE_DATA,
        )
    ]
    entity._handle_coordinator_update()

    assert triggered == []
    assert 31 in entity._known_event_ids


@pytest.mark.parametrize("recipient", [None, "*", "Whole school", "5.A"])
def test_behaviour_note_without_reliable_recipient_is_not_triggered(
    coordinator, recipient
):
    """Notes that cannot be attributed to one student are never emitted."""
    entity = _entity(coordinator)
    triggered = []
    entity._trigger_event = lambda event_type, data: triggered.append(
        (event_type, data)
    )
    entity.async_write_ha_state = lambda: None

    coordinator.data["notifications"] = [
        _event(
            32,
            "vcelicka",
            text=None,
            recipient=recipient,
            additional_data=_NOTE_DATA,
        )
    ]
    entity._handle_coordinator_update()
    entity._handle_coordinator_update()

    assert triggered == []
    assert 32 in entity._known_event_ids
