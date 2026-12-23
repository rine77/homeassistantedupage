import logging
import json
from collections import defaultdict
from datetime import date, datetime

from unidecode import unidecode
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util
from .assignment_helpers import event_matches_student, event_recipient
from .note_helpers import NOTE_TYPES, note_attributes
from .field_test_assignments import (
    EXPERIMENTAL_HOMEWORK_KEY,
    experimental_assignments,
    experimental_enabled,
    experimental_source_ok,
)
from .const import (
    CONF_STUDENT_ID,
    CONF_STUDENT_NAME,
    CONF_SUBJECT_IDS,
    DOMAIN,
)
from .calendar import _EXAM_TYPES, _parse_notification_date
from .event import _event_type_value
from .entity_helpers import compact_entity_name, student_device_info
from .grade_helpers import grade_event_details_withheld

_LOGGER = logging.getLogger("custom_components.homeassistant_edupage")

# Bound on the number of events exposed in the "events" state attribute, to
# keep stored state attributes from growing without limit over time.
_MAX_EVENTS = 50
_MAX_STATE_ATTRIBUTES_BYTES = 14 * 1024

_WITHHELD_GRADE_SECTIONS = frozenset({"grades", "grades_per_term", "text_grades"})


def _section_fresh(coordinator, key):
    """True when a specific data section was successfully refreshed.

    With partial coordinator failures (#109) ``last_update_success`` stays
    ``True`` even when one source (e.g. grades) failed and fell back to an
    empty list. Each sensor tracks its own section via the ``data_ok`` map
    produced by ``_collect_data`` so it does not mistake a failed section for
    fresh data.
    """
    if not coordinator.last_update_success or not coordinator.data:
        return False
    return bool(
        coordinator.data.get("data_ok", {}).get(key, True),
    )


def _section_attributable(coordinator, key):
    """False when a grade section cannot be tied to the configured child."""
    if key not in _WITHHELD_GRADE_SECTIONS:
        return True
    return bool((coordinator.data or {}).get("grades_attributable", True))


class StateRestoringSensor(CoordinatorEntity, SensorEntity, RestoreEntity):
    """Base class that keeps sensor states stable across restarts and outages.

    On startup the previous state is restored from the recorder and used as a
    seed while the coordinator is still fetching its first data. After that the
    entity keeps an in-memory ``_last_value`` that is refreshed on every
    successful coordinator update, so during a subsequent EduPage outage it
    keeps exposing the most recent value instead of dropping to 0/unknown.

    Availability is intentionally __not__ tied to the coordinator alone: the
    entity stays ``available`` while it holds a last-known value, so dashboards
    can keep showing it during an outage. The ``data_stale`` attribute is set to
    ``True`` whenever the exposed value is not backed by a fresh update of this
    sensor's own data section, so automations can avoid acting on stale data.
    """

    #: Key (in ``coordinator.data`` / ``data_ok``) identifying this sensor's data.
    _data_key = "grades"

    _last_value = None

    async def async_added_to_hass(self) -> None:
        """Seed the last-known value from the recorder before any update."""
        await super().async_added_to_hass()
        self._apply_restored(await self.async_get_last_state())

    def _section_withheld(self):
        """True when this sensor's section must stay unavailable."""
        return not _section_attributable(self.coordinator, self._data_key)

    def _apply_restored(self, last_state):
        """Apply a recorder-restored state as the initial last-known value.

        Non-restorable restored states (``unknown``/``unavailable``/``none``)
        are ignored, leaving ``_last_value`` as ``None`` so the sensor stays
        unavailable rather than showing an unbacked value.
        """
        if self._section_withheld():
            self._last_value = None
            return
        if last_state is not None:
            self._last_value = self._coerce_restored(last_state.state)

    def _coerce_restored(self, raw_state):
        """Convert a recorder-restored string state back to the native type.

        Returns ``None`` for non-restorable states so the entity does not
        surface ``unknown``/``unavailable`` (or an invented ``0``) as a real
        last-known value.
        """
        if raw_state is None or not raw_state or raw_state in (
            "unknown",
            "unavailable",
            "none",
        ):
            return None
        return raw_state

    def _set_value(self, fresh_value):
        """Remember the freshest value and return it as the current state."""
        if fresh_value is not None:
            self._last_value = fresh_value
        return fresh_value

    def _data_is_fresh(self):
        """True when this sensor's own data section was refreshed."""
        return _section_fresh(self.coordinator, self._data_key) and not self._section_withheld()

    @property
    def available(self):
        """Follow this sensor's own freshness, not just the whole coordinator.

        A sensor stays available when its own data section refreshed, or while
        it can still show a last-known value. When its section failed and there
        is no restored/last-known value to fall back on, it must be unavailable
        even if the overall coordinator update succeeded.
        """
        if self._section_withheld():
            return False
        return self._data_is_fresh() or self._last_value is not None

    @property
    def data_stale(self):
        """True when the exposed value is not from a fresh coordinator update."""
        return not self._data_is_fresh()


def group_grades_by_subject(grades):
    """grouping grades based on subject_id."""
    grouped = defaultdict(list)
    for grade in grades:
        grouped[grade.subject_id].append(grade)
    return grouped


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up EduPage sensors for each student and their grades."""
    _LOGGER.debug("SENSOR called async_setup_entry")
    coordinator = hass.data[DOMAIN][entry.entry_id]

    student = coordinator.data.get("student", {})

    # Fall back to the stored student from the config entry when the first
    # coordinator refresh has not produced student data (e.g. EduPage was
    # unavailable at HA startup). Without this, construction would pass a
    # None name into unidecode() and abort before RestoreEntity is attached.
    student_id = student.get("id") if student else entry.data.get(CONF_STUDENT_ID)
    student_name = (
        student.get("name")
        if student and student.get("name")
        else entry.data.get(CONF_STUDENT_NAME)
    )

    subjects = coordinator.data.get("subjects", [])
    selected_subject_ids = entry.options.get(CONF_SUBJECT_IDS)

    # Entries without this option predate subject selection and retain the
    # previous behavior. An explicitly stored empty list disables all
    # individual subject sensors.
    if selected_subject_ids is not None:
        selected_subject_ids = {
            str(subject_id) for subject_id in selected_subject_ids
        }
        subjects = [
            subject
            for subject in subjects
            if str(subject.subject_id) in selected_subject_ids
        ]
    grades = coordinator.data.get("grades", [])
    notifications = coordinator.data.get("notifications", [])
    grades_by_subject = group_grades_by_subject(grades)

    sensors = []
    subject_unique_ids = set()

    for subject in subjects:
        subject_grades = grades_by_subject.get(subject.subject_id, [])

        sensor = EduPageSubjectSensor(
            coordinator,
            student_id,
            student_name,
            subject.name,
            subject.subject_id,
            subject_grades,
        )

        if sensor.unique_id in subject_unique_ids:
            sensor._unique_id = f"{sensor.unique_id}_{subject.subject_id}"

        subject_unique_ids.add(sensor.unique_id)
        sensors.append(sensor)

    sensors.append(
        EduPageNotificationSensor(
            coordinator, student_id, student_name, notifications
        )
    )
    sensors.append(
        EduPageSubstitutionSensor(
            coordinator, student_id, student_name, "timetable_changes"
        )
    )
    sensors.append(
        EduPageSubstitutionSensor(
            coordinator, student_id, student_name, "missing_teachers"
        )
    )
    sensors.append(
        EduPageRingingSensor(coordinator, student_id, student_name)
    )
    sensors.append(
        EduPageTermAverageSensor(
            coordinator,
            student_id,
            student_name,
            term_key="first",
        )
    )
    sensors.extend(
        [
            EduPageOpenHomeworkSensor(coordinator, student_id, student_name),
            EduPageOverdueHomeworkSensor(coordinator, student_id, student_name),
            EduPageNextHomeworkDeadlineSensor(
                coordinator, student_id, student_name
            ),
            EduPageUpcomingExamsSensor(coordinator, student_id, student_name),
        ]
    )
    sensors.append(
        EduPageTermAverageSensor(
            coordinator,
            student_id,
            student_name,
            term_key="second",
        )
    )

    sensors.append(EduPageTextAssessmentSensor(coordinator, student_id, student_name))

    async_add_entities(sensors, True)


class EduPageAssignmentSensor(StateRestoringSensor):
    """Base class for sensors derived from assignment notifications."""

    @property
    def _data_key(self):
        """Return the coordinator section backing this sensor."""
        if experimental_enabled(self.coordinator):
            return EXPERIMENTAL_HOMEWORK_KEY
        return "notifications"

    @property
    def _experimental_enabled(self) -> bool:
        """Return whether the opt-in get_homework() source is active."""
        return experimental_enabled(self.coordinator)

    def _data_is_fresh(self):
        """True when this sensor's data section was refreshed."""
        if self._experimental_enabled:
            return bool(
                self.coordinator.last_update_success
                and experimental_source_ok(self.coordinator)
            )
        return super()._data_is_fresh()

    @property
    def available(self):
        """Return whether this sensor can show current usable data."""
        if self._experimental_enabled:
            return bool(
                self.coordinator.last_update_success
                and experimental_source_ok(self.coordinator)
            )
        return super().available

    def __init__(self, coordinator, student_id, student_name) -> None:
        """Initialize a sensor associated with the student's device."""
        super().__init__(coordinator)
        self._student_id = student_id
        self._student_name = student_name or str(student_id)
        student = coordinator.data.get("student", {}) if coordinator.data else {}
        self._student_class_names = student.get("class_names", [])
        self._attr_device_info = student_device_info(
            student_id, self._student_name
        )

    def _apply_restored(self, last_state):
        """Do not restore a legacy timeline value into experimental mode."""
        if self._experimental_enabled:
            self._last_value = None
            return
        super()._apply_restored(last_state)

    def _experimental_unknown_status(self) -> bool:
        """Clear stale values when experimental status is unknown."""
        if not self._experimental_enabled:
            return False
        self._last_value = None
        return True

    @property
    def _notifications(self):
        """Return the latest notification data."""
        if not self.coordinator.data:
            return []
        return [
            notification
            for notification in self.coordinator.data.get("notifications", [])
            or []
            if event_matches_student(
                notification,
                self._student_id,
                self._student_name,
                self._student_class_names,
            )
        ]

    def _experimental_items(self):
        """Return normalized experimental entries."""
        if not self._experimental_enabled:
            return []
        return experimental_assignments(self.coordinator)

    def _homework(self):
        """Return homework notifications, including undated items."""
        if self._experimental_enabled:
            return [
                item
                for item in self._experimental_items()
                if item.kind == "homework"
            ]
        return [
            notification
            for notification in self._notifications
            if _event_type_value(notification) == "homework"
        ]

    def _dated_exams(self):
        """Return pairs of exam dates and exam notifications."""
        if self._experimental_enabled:
            exams = []
            for item in self._experimental_items():
                if item.kind in {"exam", "project", "test"} and item.due:
                    exams.append((item.due, item))
            return exams
        exams = []
        for notification in self._notifications:
            if _event_type_value(notification) not in _EXAM_TYPES:
                continue
            additional_data = getattr(notification, "additional_data", None) or {}
            if (exam_date := _parse_notification_date(additional_data.get("date"))):
                exams.append((exam_date, notification))
        return exams

    def _due_date(self, notification) -> date | None:
        """Return a homework item's deadline."""
        if self._experimental_enabled:
            return getattr(notification, "due", None)
        additional_data = getattr(notification, "additional_data", None) or {}
        return _parse_notification_date(additional_data.get("date"))

    @staticmethod
    def _today() -> date:
        """Return today's local Home Assistant date."""
        return dt_util.now().date()

    def _state_with_fallback(self, fresh_value):
        """Expose a fresh value or retain the last value during an outage."""
        if self._data_is_fresh():
            return self._set_value(fresh_value)
        return self._last_value

    @property
    def extra_state_attributes(self):
        """Expose whether the notification data is stale."""
        attributes = {"data_stale": self.data_stale}
        if self._experimental_enabled:
            attributes["data_source"] = "experimental_get_homework"
        return attributes


class EduPageOpenHomeworkSensor(EduPageAssignmentSensor):
    """Count incomplete homework notifications."""

    def __init__(self, coordinator, student_id, student_name) -> None:
        """Initialize the open-homework sensor."""
        super().__init__(coordinator, student_id, student_name)
        self._attr_name = compact_entity_name(self._student_name, "Open homework")
        self._attr_unique_id = f"edupage_open_homework_{student_id}"
        self._attr_icon = "mdi:clipboard-text-outline"

    def _coerce_restored(self, raw_state):
        """Restore the homework count as an integer."""
        try:
            return int(float(raw_state))
        except (TypeError, ValueError):
            return None

    @property
    def state(self):
        """Return the number of incomplete homework items."""
        if self._experimental_unknown_status():
            return None
        count = sum(
            not bool(getattr(item, "is_done", False)) for item in self._homework()
        )
        return self._state_with_fallback(count)

    @property
    def extra_state_attributes(self):
        """Expose whether the experimental status is known."""
        attributes = super().extra_state_attributes
        if self._experimental_enabled:
            attributes["status_known"] = False
        return attributes


class EduPageOverdueHomeworkSensor(EduPageOpenHomeworkSensor):
    """Count incomplete homework whose deadline has passed."""

    def __init__(self, coordinator, student_id, student_name) -> None:
        """Initialize the overdue-homework sensor."""
        super().__init__(coordinator, student_id, student_name)
        self._attr_name = compact_entity_name(
            self._student_name, "Overdue homework"
        )
        self._attr_unique_id = f"edupage_overdue_homework_{student_id}"
        self._attr_icon = "mdi:clipboard-alert-outline"

    @property
    def state(self):
        """Return the number of incomplete overdue homework items."""
        if self._experimental_unknown_status():
            return None
        today = self._today()
        count = sum(
            not bool(getattr(item, "is_done", False))
            and (due := self._due_date(item)) is not None
            and due < today
            for item in self._homework()
        )
        return self._state_with_fallback(count)


class EduPageNextHomeworkDeadlineSensor(EduPageAssignmentSensor):
    """Expose the next incomplete homework deadline."""

    _attr_device_class = SensorDeviceClass.DATE

    def __init__(self, coordinator, student_id, student_name) -> None:
        """Initialize the next-deadline sensor."""
        super().__init__(coordinator, student_id, student_name)
        self._attr_name = compact_entity_name(
            self._student_name, "Next homework deadline"
        )
        self._attr_unique_id = f"edupage_next_homework_deadline_{student_id}"
        self._next_homework = None

    def _coerce_restored(self, raw_state):
        """Restore an ISO date from the recorder."""
        try:
            return date.fromisoformat(raw_state)
        except (TypeError, ValueError):
            return None

    def _next_item(self):
        """Return the nearest incomplete homework due today or later."""
        today = self._today()
        candidates = [
            (due, item)
            for item in self._homework()
            if not bool(getattr(item, "is_done", False))
            and (due := self._due_date(item)) is not None
            and due >= today
        ]
        return (
            min(candidates, key=lambda candidate: candidate[0])
            if candidates
            else None
        )

    @property
    def state(self):
        """Return the next incomplete homework deadline."""
        if self._experimental_unknown_status():
            self._next_homework = None
            return None
        if self._data_is_fresh():
            next_item = self._next_item()
            self._next_homework = next_item[1] if next_item else None
            self._last_value = next_item[0] if next_item else None
            return self._last_value
        return self._last_value

    @property
    def extra_state_attributes(self):
        """Expose details of the homework behind the next deadline."""
        attributes = super().extra_state_attributes
        if self._experimental_enabled:
            attributes["status_known"] = False
        if self._next_homework is None:
            return attributes

        additional_data = (
            getattr(self._next_homework, "additional_data", None) or {}
        )
        subject_id = additional_data.get("predmetid")
        subject = next(
            (
                getattr(item, "name", None)
                for item in self.coordinator.data.get("subjects", []) or []
                if str(getattr(item, "subject_id", "")) == str(subject_id)
            ),
            None,
        )
        attributes.update(
            {
                "text": getattr(self._next_homework, "text", None),
                "subject": subject,
                "days_remaining": (
                    self._due_date(self._next_homework) - self._today()
                ).days,
            }
        )
        return attributes


class EduPageUpcomingExamsSensor(EduPageOpenHomeworkSensor):
    """Count dated exams scheduled for today or later."""

    def __init__(self, coordinator, student_id, student_name) -> None:
        """Initialize the upcoming-exams sensor."""
        super().__init__(coordinator, student_id, student_name)
        self._attr_name = compact_entity_name(self._student_name, "Upcoming exams")
        self._attr_unique_id = f"edupage_upcoming_exams_{student_id}"
        self._attr_icon = "mdi:calendar-alert"

    @property
    def state(self):
        """Return the number of exams scheduled for today or later."""
        today = self._today()
        count = sum(exam_date >= today for exam_date, _ in self._dated_exams())
        if self._experimental_enabled:
            if not self._data_is_fresh():
                self._last_value = None
                return None
            return self._set_value(count)
        return self._state_with_fallback(count)


class EduPageSubjectSensor(StateRestoringSensor):
    """Subject sensor entity for a specific student."""

    def _coerce_restored(self, raw_state):
        """Restore the grade count as an int when possible."""
        try:
            return int(float(raw_state))
        except (TypeError, ValueError):
            return None

    def __init__(self, coordinator, student_id, student_name, subject_name, subject_id, grades=None):
        """Initialize the sensor."""
        super().__init__(coordinator)

        self._student_id = student_id
        self._student_name = unidecode(student_name).replace(" ", "_").lower()
        self._subject_name = unidecode(subject_name).replace(" ", "_").lower()
        self._subject_id = subject_id
        self._grades = grades or []
        self._last_text_attributes = {}
        self._attr_device_info = student_device_info(student_id, student_name)

        self._attr_name = compact_entity_name(student_name, subject_name)
        self._name = self._attr_name

        self._unique_id = f"edupage_subject_{self._student_id}_{self._student_name}_{self._subject_name}"

    def _apply_restored(self, last_state):
        super()._apply_restored(last_state)
        if last_state is not None and not self._section_withheld():
            self._last_text_attributes = {
                key: value for key, value in (getattr(last_state, "attributes", {}) or {}).items()
                if key.startswith("text_assessments_")
                and key != "text_assessments_data_stale"
            }

    def _text_attributes(self, base_attributes):
        fresh = (
            _section_fresh(self.coordinator, "text_grades")
            and "text_grades" in (self.coordinator.data or {})
        )
        if fresh:
            grades = [
                grade for grade in self.coordinator.data.get("text_grades") or []
                if self._subject_id is not None
                and getattr(grade, "subject_id", None) is not None
                and str(grade.subject_id) == str(self._subject_id)
            ]
            values = _text_assessment_attributes(grades, base_attributes)
            self._last_text_attributes = {
                "text_assessments": values["assessments"],
                "text_assessments_count": values["assessments_count"],
                "text_assessments_exposed": values["assessments_exposed"],
                "text_assessments_truncated": values["assessments_truncated"],
                "text_assessments_latest": values["latest"],
                "text_assessments_latest_with_text": values["latest_with_text"],
            }
        return {
            **self._last_text_attributes,
            "text_assessments_data_stale": not fresh,
        }

    @property
    def unique_id(self):
        """Return a unique identifier for this sensor."""
        return self._unique_id

    @property
    def _current_grades(self):
        """Return live grades for this subject from the coordinator."""
        all_grades = self.coordinator.data.get("grades", [])
        if self._subject_id is None:
            return self._grades
        return [
            g for g in all_grades if getattr(g, "subject_id", None) == self._subject_id
        ]

    @property
    def state(self):
        """Return the grade count, falling back to the last-known value."""
        if self._section_withheld():
            self._last_value = None
            self._last_text_attributes = {}
            return None
        if self._data_is_fresh():
            return self._set_value(len(self._current_grades))
        if self._last_value is not None:
            return self._last_value
        return 0

    @property
    def extra_state_attributes(self):
        """Return additional attributes."""
        if self._section_withheld():
            self._last_text_attributes = {}
            return {"data_stale": True}
        current_grades = self._current_grades
        if not current_grades:
            attributes = {"info": "no grades yet"}
        else:
            attributes = {
                "student": self.coordinator.data.get("student", {}),
                "unique_id": self._unique_id,
            }

            for i, grade in enumerate(current_grades):
                attributes[f"grade_{i+1}_title"] = grade.title
                attributes[f"grade_{i+1}_grade_n"] = grade.grade_n
                if grade.max_points:
                    attributes[f"grade_{i+1}_max_points"] = grade.max_points
                importance = getattr(grade, "importance", None)
                if importance is not None:
                    attributes[f"grade_{i+1}_importance"] = importance
                if grade.class_grade_avg:
                    attributes[f"grade_{i+1}_class_avg_grade"] = grade.class_grade_avg
                if grade.percent:
                    attributes[f"grade_{i+1}_percent"] = grade.percent
                if grade.comment:
                    attributes[f"grade_{i+1}_comment"] = grade.comment
                attributes[f"grade_{i+1}_date"] = grade.date.strftime("%Y-%m-%d %H:%M:%S")

                teacher_name = grade.teacher.name if grade.teacher else "unknown"
                attributes[f"grade_{i+1}_teacher"] = teacher_name

            latest_grade = max(
                current_grades,
                key=lambda grade: grade.date,
            )
            attributes["latest_grade"] = latest_grade.grade_n
            attributes["latest_grade_title"] = latest_grade.title

            latest_date = getattr(latest_grade, "date", None)
            if latest_date is not None:
                attributes["latest_grade_date"] = latest_date.strftime(
                    "%Y-%m-%d %H:%M:%S"
                )

            latest_teacher = getattr(latest_grade, "teacher", None)
            latest_teacher_name = getattr(latest_teacher, "name", None)
            if latest_teacher_name:
                attributes["latest_grade_teacher"] = latest_teacher_name

            optional_latest_attributes = {
                "latest_grade_comment": getattr(latest_grade, "comment", None),
                "latest_grade_percent": getattr(latest_grade, "percent", None),
                "latest_grade_max_points": getattr(
                    latest_grade, "max_points", None
                ),
                "latest_grade_class_avg_grade": getattr(
                    latest_grade, "class_grade_avg", None
                ),
            }
            attributes.update(
                {
                    key: value
                    for key, value in optional_latest_attributes.items()
                    if value is not None
                }
            )
        attributes["data_stale"] = self.data_stale
        attributes.update(self._text_attributes(attributes))
        return attributes


class EduPageNotificationSensor(StateRestoringSensor):
    """Notification sensor for a specific student (counts all event types)."""

    def _coerce_restored(self, raw_state):
        """Restore the notification count as an int when possible."""
        try:
            return int(float(raw_state))
        except (TypeError, ValueError):
            return None

    def __init__(self, coordinator, student_id, student_name, notifications):
        """Initialize the sensor."""
        super().__init__(coordinator)

        self._data_key = "notifications"
        self._notifications = notifications
        self._student_id = student_id
        self._student_name = unidecode(student_name).replace(" ", "_").lower()
        self._attr_device_info = student_device_info(student_id, student_name)

        self._attr_name = compact_entity_name(student_name, "Notifications")
        self._name = self._attr_name

        self._unique_id = f"edupage_notification_{self._student_id}_{self._student_name}"

    @property
    def unique_id(self):
        """Return a unique identifier for this sensor."""
        return self._unique_id

    @property
    def _current_notifications(self):
        """Return the latest notifications from the coordinator."""
        return self.coordinator.data.get("notifications", [])

    @property
    def state(self):
        """Return state, falling back to the last-known value."""
        if self._data_is_fresh():
            return self._set_value(len(self._current_notifications))
        if self._last_value is not None:
            return self._last_value
        return 0

    @property
    def extra_state_attributes(self):
        """Return additional attributes."""
        notifications = self._current_notifications
        attributes = {
            "student": self.coordinator.data.get("student", {}),
            "unique_id": self._unique_id,
            "event_count": len(notifications),
        }

        # Per-type breakdown of all notification types.
        type_counts = defaultdict(int)
        for event in notifications:
            event_type = getattr(event.event_type, "value", None) or str(event.event_type)
            type_counts[event_type] += 1
        attributes["type_counts"] = dict(type_counts)

        # Expose as many recent events as safely fit below Home Assistant's
        # recorder attribute-size limit. Each event is provided in both the
        # structured and legacy flat formats for backward compatibility.
        events = []

        for event in notifications[:_MAX_EVENTS]:
            raw_type = (
                getattr(event.event_type, "value", None)
                or str(event.event_type)
            )
            withheld_grade = grade_event_details_withheld(
                raw_type, self.coordinator.data
            )
            item = {
                "id": event.event_id,
                "type": raw_type,
                "timestamp": event.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
            }
            if not withheld_grade:
                item["text"] = event.text
                if item["type"] in NOTE_TYPES:
                    item.update(
                        {
                            key: value
                            for key, value in note_attributes(event).items()
                            if value is not None
                        }
                    )

                if event.additional_data:
                    if "date" in event.additional_data:
                        item["deadline"] = event.additional_data["date"]
                    if "predmetid" in event.additional_data:
                        item["subject"] = self._subject_name_by_id(
                            event.additional_data["predmetid"]
                        )

                if event.author:
                    item["author"] = (
                        event.author.name
                        if hasattr(event.author, "name")
                        else event.author
                    )

                if (recipient := event_recipient(event)) is not None:
                    item["recipient"] = recipient

            event_number = len(events) + 1
            flat_attributes = {
                f"event_{event_number}_id": item["id"],
                f"event_{event_number}_type": item["type"],
                f"event_{event_number}_timestamp": item["timestamp"],
            }
            if "text" in item:
                flat_attributes[f"event_{event_number}_text"] = item["text"]

            for optional_key in (
                "deadline",
                "subject",
                "author",
                "recipient",
                "note_label",
                "note_type",
            ):
                if optional_key in item:
                    flat_attributes[
                        f"event_{event_number}_{optional_key}"
                    ] = item[optional_key]

            candidate_events = [*events, item]
            candidate_attributes = {
                **attributes,
                **flat_attributes,
                "events": candidate_events,
                "events_exposed": len(candidate_events),
                "events_truncated": (
                        len(candidate_events) < len(notifications)
                ),
            }

            serialized_size = len(
                json.dumps(
                    candidate_attributes,
                    ensure_ascii=False,
                    default=str,
                    separators=(",", ":"),
                ).encode("utf-8")
            )

            if serialized_size > _MAX_STATE_ATTRIBUTES_BYTES:
                break

            events.append(item)
            attributes.update(flat_attributes)

        attributes["events"] = events
        attributes["events_exposed"] = len(events)
        attributes["events_truncated"] = len(events) < len(notifications)
        attributes["data_stale"] = self.data_stale
        return attributes

    def _subject_name_by_id(self, subject_id):
        for subject in self.coordinator.data.get("subjects", []):
            if subject.subject_id == subject_id:
                return subject.name
        return None


def _subject_slug(name):
    return unidecode(name).replace(" ", "_").lower()


def _grade_numeric(grade_n):
    """Best-effort numeric conversion of a grade value for averaging."""
    if grade_n is None:
        return None
    if isinstance(grade_n, (int, float)):
        return float(grade_n)
    try:
        return float(str(grade_n).replace(",", "."))
    except (TypeError, ValueError):
        return None


def _average(grades):
    """Weighted-agnostic arithmetic mean of numeric grade values."""
    values = [v for v in (_grade_numeric(g.grade_n) for g in grades) if v is not None]
    return round(sum(values) / len(values), 2) if values else None


class EduPageSubstitutionSensor(StateRestoringSensor):
    """Sensor for timetable changes or missing teachers for the current day."""

    def _coerce_restored(self, raw_state):
        """Restore the substitution count as an int when possible."""
        try:
            return int(float(raw_state))
        except (TypeError, ValueError):
            return None

    def __init__(self, coordinator, student_id, student_name, data_key):
        """data_key is 'timetable_changes' or 'missing_teachers'."""
        super().__init__(coordinator)

        self._student_id = student_id
        self._student_name = _subject_slug(student_name)
        self._data_key = data_key
        self._attr_device_info = student_device_info(student_id, student_name)
        label = (
            "Timetable Changes"
            if data_key == "timetable_changes"
            else "Missing Teachers"
        )

        self._attr_name = compact_entity_name(student_name, label)

        self._unique_id = f"edupage_{data_key}_{self._student_id}_{self._student_name}"

    @property
    def unique_id(self):
        """Return a unique identifier for this sensor."""
        return self._unique_id

    @property
    def state(self):
        if self._data_is_fresh():
            return self._set_value(
                len(self.coordinator.data.get(self._data_key) or [])
            )
        if self._last_value is not None:
            return self._last_value
        return 0

    @property
    def extra_state_attributes(self):
        entries = self.coordinator.data.get(self._data_key) or []
        attributes = {
            "student": self.coordinator.data.get("student", {}),
            "unique_id": self._unique_id,
            "date": datetime.now().strftime("%Y-%m-%d"),
            "count": len(entries),
            "last_updated": self.coordinator.data.get("last_updated"),
        }
        if self._data_key == "timetable_changes":
            for i, change in enumerate(entries):
                attributes[f"change_{i+1}_class"] = change.change_class
                attributes[f"change_{i+1}_lesson"] = change.lesson_n
                attributes[f"change_{i+1}_title"] = change.title
                attributes[f"change_{i+1}_action"] = change.action
        else:
            for i, teacher in enumerate(entries):
                attributes[f"teacher_{i+1}_name"] = teacher.name
                if (teacher_id := getattr(teacher, "person_id", None)) is not None:
                    attributes[f"teacher_{i+1}_id"] = teacher_id
        attributes["data_stale"] = self.data_stale
        return attributes


class EduPageRingingSensor(StateRestoringSensor):
    """Sensor exposing the next school-bell ringing time."""

    def __init__(self, coordinator, student_id, student_name):
        super().__init__(coordinator)
        self._data_key = "next_ringing"
        self._student_id = student_id
        self._student_name = _subject_slug(student_name)
        self._attr_device_info = student_device_info(student_id, student_name)
        self._attr_name = compact_entity_name(student_name, "Next ringing")
        self._unique_id = (
            f"edupage_next_ringing_{self._student_id}_{self._student_name}"
        )

    @property
    def unique_id(self):
        return self._unique_id

    @property
    def state(self):
        ringing = self.coordinator.data.get("next_ringing")
        if self._data_is_fresh():
            if ringing is None:
                return self._set_value("unknown")
            return self._set_value(ringing.time.strftime("%H:%M"))
        if self._last_value is not None:
            return self._last_value
        return "unknown"

    @property
    def extra_state_attributes(self):
        ringing = self.coordinator.data.get("next_ringing")
        attrs = {
            "student": self.coordinator.data.get("student", {}),
            "unique_id": self._unique_id,
        }
        if ringing is not None:
            attrs["ringing_type"] = ringing.type.name
            attrs["time"] = ringing.time.strftime("%H:%M")
            attrs["date"] = datetime.now().strftime("%Y-%m-%d")
        attrs["data_stale"] = self.data_stale
        return attrs


class EduPageTermAverageSensor(StateRestoringSensor):
    """Sensor showing grade count and average for a specific school term.

    Reads the per-term grades live from the coordinator each poll, so the
    average follows later coordinator updates instead of freezing the initial
    snapshot.
    """

    def __init__(self, coordinator, student_id, student_name, term_key):
        super().__init__(coordinator)
        self._data_key = "grades_per_term"
        self._student_id = student_id
        self._student_name = _subject_slug(student_name)
        self._term_key = term_key
        self._attr_device_info = student_device_info(student_id, student_name)
        term_label = "1st" if term_key == "first" else "2nd"

        self._attr_name = compact_entity_name(
            student_name, f"{term_label} term average"
        )

        self._unique_id = (
            f"edupage_term_{term_key}_{self._student_id}_{self._student_name}"
        )

    @property
    def unique_id(self):
        return self._unique_id

    @property
    def _current_grades(self):
        return self.coordinator.data.get("grades_per_term", {}).get(
            self._term_key, []
        )

    @property
    def _school_year(self):
        return self.coordinator.data.get("school_year")

    def _coerce_restored(self, raw_state):
        """Restore the term average as a float when possible."""
        try:
            return round(float(raw_state), 2)
        except (TypeError, ValueError):
            return None

    @property
    def state(self):
        if self._section_withheld():
            self._last_value = None
            return None
        if self._data_is_fresh():
            avg = _average(self._current_grades)
            return self._set_value(avg if avg is not None else "unknown")
        if self._last_value is not None:
            return self._last_value
        return "unknown"

    @property
    def extra_state_attributes(self):
        if self._section_withheld():
            return {"data_stale": True}
        grades = self._current_grades
        by_subject = defaultdict(list)
        for grade in grades:
            by_subject[grade.subject_name or grade.subject_id].append(grade)

        subject_averages = {
            str(subject): _average(subject_grades)
            for subject, subject_grades in by_subject.items()
        }

        return {
            "student": self.coordinator.data.get("student", {}),
            "unique_id": self._unique_id,
            "school_year": self._school_year,
            "term": self._term_key,
            "grade_count": len(grades),
            "grade_average": _average(grades),
            "subject_averages": subject_averages,
            "data_stale": self.data_stale,
        }


class EduPageTextAssessmentSensor(StateRestoringSensor):
    """Count textual assessments and expose a bounded list, newest first."""

    _data_key = "text_grades"
    _attr_icon = "mdi:comment-text-outline"

    def __init__(self, coordinator, student_id, student_name):
        super().__init__(coordinator)
        self._attr_name = compact_entity_name(
            student_name or str(student_id), "Text assessments"
        )
        self._attr_unique_id = f"edupage_text_assessments_{student_id}"
        self._attr_device_info = student_device_info(
            student_id, student_name or str(student_id)
        )
        self._last_attributes = {}

    def _data_is_fresh(self):
        return super()._data_is_fresh() and "text_grades" in (self.coordinator.data or {})

    def _coerce_restored(self, raw_state):
        try:
            return int(raw_state)
        except (TypeError, ValueError):
            return None

    def _apply_restored(self, last_state):
        super()._apply_restored(last_state)
        if last_state is not None and self._last_value is not None:
            self._last_attributes = {
                key: last_state.attributes[key]
                for key in ("assessments", "assessments_count", "assessments_exposed", "assessments_truncated", "latest", "latest_with_text")
                if key in last_state.attributes
            }

    def _snapshot(self):
        if self._section_withheld():
            self._last_value = None
            self._last_attributes = {}
            return
        if not self._data_is_fresh():
            return
        grades = self.coordinator.data.get("text_grades") or []
        self._set_value(len(grades))
        self._last_attributes = _text_assessment_attributes(grades)

    @property
    def state(self):
        self._snapshot()
        return self._last_value

    @property
    def extra_state_attributes(self):
        self._snapshot()
        return {**self._last_attributes, "data_stale": self.data_stale}


def _text_assessment_attributes(grades, base_attributes=None):
    """Build bounded text assessment attributes, preserving raw API types."""
    items = []
    for grade in grades:
        grade_date = getattr(grade, "date", None)
        items.append({
            "id": getattr(grade, "grade_id", None),
            "text": getattr(grade, "comment", None),
            "type": getattr(grade, "grade_type", None),
            "date": grade_date.isoformat() if grade_date is not None else None,
            "subject_id": getattr(grade, "subject_id", None),
            "subject": getattr(grade, "subject_name", None),
        })
    items.sort(key=lambda item: item["date"] or "", reverse=True)
    attributes = {
        "assessments": [], "latest": None, "latest_with_text": None,
        "assessments_count": len(items),
    }

    def fits(candidate):
        return len(json.dumps(
            {**(base_attributes or {}), **candidate}, ensure_ascii=False
        ).encode("utf-8")) <= _MAX_STATE_ATTRIBUTES_BYTES - 256

    # The latest non-empty comment can be outside the exposed list.
    latest_with_text = next(
        (item for item in items if str(item["text"] or "").strip()), None
    )
    candidate = {**attributes, "latest_with_text": latest_with_text}
    if fits(candidate):
        attributes = candidate
    for item in items[:_MAX_EVENTS]:
        candidate = {
            **attributes,
            "assessments": [*attributes["assessments"], item],
            "latest": items[0],
        }
        if not fits(candidate):
            break
        attributes = candidate
    attributes["assessments_exposed"] = len(attributes["assessments"])
    attributes["assessments_truncated"] = len(attributes["assessments"]) < len(items)
    return attributes
