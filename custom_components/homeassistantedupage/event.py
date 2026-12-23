"""EduPage event entities."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from homeassistant.components.event import EventEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .assignment_helpers import (
    EVENT_NO_MATCH,
    EVENT_UNKNOWN,
    event_match_status,
    event_recipient,
)
from .const import CONF_STUDENT_ID, CONF_STUDENT_NAME, DOMAIN
from .entity_helpers import compact_entity_name, student_device_info
from .field_test_assignments import experimental_enabled
from .grade_helpers import grade_event_details_withheld, matching_grade
from .note_helpers import NOTE_TYPES, note_attributes, note_matches_student

EVENT_NEW_GRADE = "new_grade"
EVENT_NEW_HOMEWORK = "new_homework"
EVENT_NEW_MESSAGE = "new_message"
EVENT_NEW_EXAM = "new_exam"
EVENT_TIMETABLE_CHANGE = "timetable_change"
EVENT_ARRIVAL_AT_SCHOOL = "arrival_at_school"
EVENT_NEW_NOTE = "new_note"
EVENT_EDUPAGE = f"{DOMAIN}_event"

EVENT_TYPES = [
    EVENT_NEW_GRADE,
    EVENT_NEW_HOMEWORK,
    EVENT_NEW_MESSAGE,
    EVENT_NEW_EXAM,
    EVENT_TIMETABLE_CHANGE,
    EVENT_ARRIVAL_AT_SCHOOL,
    EVENT_NEW_NOTE,
]

_TYPE_MAP = {
    "znamka": EVENT_NEW_GRADE,
    "homework": EVENT_NEW_HOMEWORK,
    "sprava": EVENT_NEW_MESSAGE,
    "bexam": EVENT_NEW_EXAM,
    "oexam": EVENT_NEW_EXAM,
    "rexam": EVENT_NEW_EXAM,
    "pexam": EVENT_NEW_EXAM,
    "sexam": EVENT_NEW_EXAM,
    "testing": EVENT_NEW_EXAM,
    "testpridelenie": EVENT_NEW_EXAM,
    "substitution": EVENT_TIMETABLE_CHANGE,
    "changeroom": EVENT_TIMETABLE_CHANGE,
    "bookroom": EVENT_TIMETABLE_CHANGE,
    "timetable": EVENT_TIMETABLE_CHANGE,
    "pipnutie": EVENT_ARRIVAL_AT_SCHOOL,
    "vcelicka": EVENT_NEW_NOTE,
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the EduPage event entity."""
    coordinator = hass.data[DOMAIN][entry.entry_id]
    student = coordinator.data.get("student", {}) if coordinator.data else {}
    student_id = student.get("id", entry.data.get(CONF_STUDENT_ID))
    student_name = student.get("name") or entry.data.get(CONF_STUDENT_NAME)

    async_add_entities(
        [EduPageEventEntity(coordinator, student_id, student_name)]
    )


def _event_type_value(event: Any) -> str:
    """Return the raw EduPage event type value."""
    event_type = getattr(event, "event_type", None)
    return str(getattr(event_type, "value", event_type) or "")


def _serialize_value(value: Any) -> Any:
    """Convert common EduPage values to Home Assistant-safe values."""
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(key): _serialize_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_serialize_value(item) for item in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def _event_ids(coordinator, attribute: str) -> set[int]:
    """Return a per-entry event-ID set stored on the coordinator.

    Keeping the sets on the coordinator makes them survive an unload and setup
    of only the event platform: a deferred delivery therefore stays pending and
    an already delivered event stays consumed. They are deliberately not
    persisted, so entries present at a fresh setup remain baseline and silent.
    """
    ids = getattr(coordinator, attribute, None)
    if ids is None:
        ids = set()
        setattr(coordinator, attribute, ids)
    return ids


class EduPageEventEntity(CoordinatorEntity, EventEntity):
    """Emit Home Assistant events for new EduPage timeline entries."""

    _attr_event_types = EVENT_TYPES

    def __init__(self, coordinator, student_id, student_name) -> None:
        """Initialize the event entity and baseline known notification IDs."""
        super().__init__(coordinator)
        self._student_id = student_id
        self._student_name = student_name or str(student_id)
        self._attr_name = compact_entity_name(self._student_name, "Events")
        self._attr_unique_id = f"edupage_events_{self._student_id}"
        self._attr_device_info = student_device_info(
            self._student_id, self._student_name
        )
        # Entries whose attribution is not decidable yet, and every ID already
        # decided (delivered or dropped). Both sets belong to the coordinator so
        # a reload of only this platform neither replays nor forgets them. A
        # fresh setup still keeps whatever is already there as baseline.
        self._pending_event_ids = _event_ids(coordinator, "pending_event_ids")
        self._known_event_ids = _event_ids(coordinator, "known_event_ids")
        self._known_event_ids.update(
            self._notification_ids() - self._pending_event_ids
        )

    def _device_id(self) -> str | None:
        """Return the Home Assistant device ID for this student."""
        device = self.device_entry
        return device.id if device is not None else None

    def _notifications(self) -> list[Any]:
        """Return current timeline notifications."""
        if not self.coordinator.data:
            return []
        return self.coordinator.data.get("notifications", []) or []

    def _notification_ids(self) -> set[int]:
        """Return valid event IDs from the current coordinator data."""
        return {
            event_id
            for event in self._notifications()
            if (event_id := getattr(event, "event_id", None)) is not None
        }

    def _subject_name(self, subject_id: Any) -> str | None:
        """Resolve a subject ID through the coordinator's subject list."""
        if subject_id is None or not self.coordinator.data:
            return None
        for subject in self.coordinator.data.get("subjects", []) or []:
            if str(getattr(subject, "subject_id", "")) == str(subject_id):
                return getattr(subject, "name", None)
        return None

    def _grade_for_event(self, event: Any) -> Any | None:
        """Return the grade referenced by an EduPage timeline event."""
        if event is None or not self.coordinator.data:
            return None
        if not self.coordinator.data.get("grades_attributable", True):
            return None
        return matching_grade(
            event,
            self.coordinator.data.get("grades", []) or [],
        )

    def _grade_attributes(self, event: Any) -> dict[str, Any]:
        """Return structured attributes for a grade timeline event."""
        grade = self._grade_for_event(event)
        if grade is None:
            return {}

        teacher = getattr(grade, "teacher", None)
        teacher_name = getattr(teacher, "name", None) or teacher
        return {
            "subject": getattr(grade, "subject_name", None),
            "subject_id": getattr(grade, "subject_id", None),
            "grade": getattr(grade, "grade_n", None),
            "grade_percent": getattr(grade, "percent", None),
            "max_points": getattr(grade, "max_points", None),
            "class_avg": getattr(grade, "class_grade_avg", None),
            "title": getattr(grade, "title", None),
            "comment": getattr(grade, "comment", None),
            "teacher": teacher_name,
        }

    def _event_attributes(self, event: Any, raw_type: str) -> dict[str, Any]:
        """Map an EduPage timeline event to HA event attributes."""
        additional_data = getattr(event, "additional_data", None) or {}
        author = getattr(event, "author", None)
        author_name = getattr(author, "name", None) or author
        subject_id = additional_data.get("predmetid")

        attributes = {
            "event_id": getattr(event, "event_id", None),
            "edupage_event_type": raw_type,
            "student_id": self._student_id,
            "student_name": self._student_name,
            "text": getattr(event, "text", None),
            "timestamp": getattr(event, "timestamp", None),
            "author": author_name,
            "recipient": event_recipient(event),
            "subject": self._subject_name(subject_id),
            "subject_id": subject_id,
            "deadline": additional_data.get("date"),
            "is_done": getattr(event, "is_done", False),
            "is_starred": getattr(event, "is_starred", False),
            "additional_data": additional_data,
        }
        if raw_type == "znamka":
            grade_attributes = {
                key: value
                for key, value in self._grade_attributes(event).items()
                if value is not None
            }
            for key in ("subject", "subject_id"):
                if attributes.get(key) is None and key in grade_attributes:
                    attributes[key] = grade_attributes[key]
                grade_attributes.pop(key, None)
            attributes.update(grade_attributes)
        if raw_type in NOTE_TYPES:
            attributes.update(note_attributes(event))
        return {
            key: _serialize_value(value)
            for key, value in attributes.items()
            if value is not None
        }

    def _handle_coordinator_update(self) -> None:
        """Emit supported notifications that appeared since the last update."""
        notifications = self._notifications()
        current_ids = self._notification_ids()
        student_data = (self.coordinator.data or {}).get("student") or {}
        student_class_names = student_data.get("class_names") or []
        event_triggered = False

        # EduPage returns the newest notifications first. Trigger older new
        # entries first so multiple events from one poll remain chronological.
        handled_ids: set[int] = set()
        for event in reversed(notifications):
            event_id = getattr(event, "event_id", None)
            if (
                event_id is None
                or event_id in self._known_event_ids
                or event_id in handled_ids
            ):
                continue
            # A poll can repeat the same timeline row. Decide each event ID at
            # most once per poll so it is published at most once.
            handled_ids.add(event_id)
            raw_type = _event_type_value(event)
            if grade_event_details_withheld(raw_type, self.coordinator.data):
                # Even a redacted event would attribute a grade to this child
                # by updating the event entity or triggering its automations.
                continue
            mapped_type = _TYPE_MAP.get(raw_type)
            if experimental_enabled(self.coordinator) and mapped_type in {
                EVENT_NEW_HOMEWORK,
                EVENT_NEW_EXAM,
            }:
                # Experimental display entries must not trigger automations,
                # and the shared timeline must not fire unverified homework or
                # exam events while the opt-in source is active.
                mapped_type = None
                handled_ids.add(event_id)
                continue
            if raw_type == "homework":
                status = event_match_status(
                    event,
                    self._student_id,
                    self._student_name,
                    student_class_names,
                )
                if status == EVENT_UNKNOWN:
                    # The recipient may belong to this child's class, but class
                    # metadata is not available yet. Hold the entry back: it is
                    # neither delivered nor consumed, so a later poll can still
                    # deliver it exactly once.
                    self._pending_event_ids.add(event_id)
                    continue
                self._pending_event_ids.discard(event_id)
                if status == EVENT_NO_MATCH:
                    mapped_type = None
            if raw_type in NOTE_TYPES and not note_matches_student(
                event, self._student_id, self._student_name
            ):
                # Behaviour notes are personal, but parent accounts share a
                # timeline across siblings: emit only when attributable.
                mapped_type = None
            if mapped_type is not None:
                attributes = self._event_attributes(event, raw_type)
                self._trigger_event(
                    mapped_type,
                    attributes,
                )
                self.coordinator.hass.bus.async_fire(
                    EVENT_EDUPAGE,
                    {
                        "device_id": self._device_id(),
                        "type": mapped_type,
                        **attributes,
                    },
                )
                self.async_write_ha_state()
                event_triggered = True

        self._pending_event_ids.intersection_update(current_ids)
        self._known_event_ids.update(current_ids - self._pending_event_ids)
        if not event_triggered:
            self.async_write_ha_state()
