"""Bounded lesson-content cache, read-only entities and change notifications."""

from __future__ import annotations

import asyncio
import hashlib
import logging
from datetime import datetime, time, timedelta
from weakref import WeakValueDictionary
from zoneinfo import ZoneInfo

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .assignment_helpers import event_matches_student
from .const import DOMAIN
from .entity_helpers import student_device_info

_LOGGER = logging.getLogger(__name__)
CONF_HIDE_TECHNICAL = "hide_technical_notifications"
EVENT_LESSON_PLAN_UPDATED = "edupage_lesson_plan_updated"


def raw_type(event):
    value = getattr(event, "event_type", None)
    return str(getattr(value, "value", value) or "")


def visible_notifications(events, hide=True):
    return [e for e in events if not hide or not raw_type(e).startswith("h_")]


def session_fetch_lock(hass, entry):
    """Serialize child selection and all reads sharing one server session."""
    binding = hashlib.sha256(
        repr((entry.data.get("subdomain"), entry.data.get("PHPSESSID"))).encode()
    ).hexdigest()
    locks = hass.data.setdefault(f"{DOMAIN}_session_locks", WeakValueDictionary())
    return locks.setdefault(binding, asyncio.Lock())


def entry_learning_cache(hass, entry):
    """Retain bounded snapshots across reloads, never across account changes."""
    values = tuple(
        str(entry.data.get(key, ""))
        for key in ("subdomain", "student_id", "username", "PHPSESSID")
    )
    binding = hashlib.sha256(repr(values).encode()).hexdigest()
    records = hass.data.setdefault(f"{DOMAIN}_learning_caches", {})
    previous = records.get(entry.entry_id)
    cache = (
        previous[1]
        if previous is not None and previous[0] == binding
        else LearningPlanCache()
    )
    records[entry.entry_id] = (binding, cache)
    cache.reload_pending = set(cache.sections)
    cache.ok = {key: False for key in cache.sections}
    cache.failures.clear()
    return cache


_PLAN_ERROR_MESSAGES = {
    "account_does_not_match_requested_child": "Account does not match requested child",
    "daily_plan_child_response_unavailable": "Daily plan child response unavailable",
    "daily_plan_response_did_not_cover_the_requested_day": "Daily plan response did not cover the requested day",
    "daily_plan_response_limit_exceeded": "Daily plan response limit exceeded",
    "daily_plan_token_unavailable": "Daily plan token unavailable",
    "invalid_daily_plan": "Invalid daily plan",
    "invalid_daily_plan_date_map": "Invalid daily plan date map",
    "invalid_daily_plan_response": "Invalid daily plan response",
    "invalid_lesson_student_membership_shape": "Invalid lesson student membership shape",
    "invalid_plan_source_json": "Invalid plan source JSON",
    "invalid_subject_plan_identifier": "Invalid subject plan identifier",
    "lesson_plan_item_limit_exceeded": "Lesson plan item limit exceeded",
    "missing_daily_plan_dates": "Missing daily plan dates",
    "missing_subject_plan_list": "Missing subject plan list",
    "missing_subject_plan_topics": "Missing subject plan topics",
    "plan_source_must_be_an_object": "Plan source must be an object",
    "plan_source_response_limit_exceeded": "Plan source response limit exceeded",
    "plan_source_unavailable": "Plan source unavailable",
    "plan_source_widget_unavailable": "Plan source widget unavailable",
    "subject_plan_identity_mismatch": "Subject plan identity mismatch",
    "subject_plan_limit_exceeded": "Subject plan limit exceeded",
    "subject_topic_limit_exceeded": "Subject topic limit exceeded",
    "total_subject_topic_limit_exceeded": "Total subject topic limit exceeded",
    "missing_assigned_subject_courses": "Missing assigned subject courses",
    "invalid_assigned_subject_course_identity": "Invalid assigned subject course identity",
    "invalid_subject_plan_classes": "Invalid subject plan classes",
}


def _safe_plan_reason(exc):
    try:
        from edupage_api.exceptions import PlanDataError
    except ImportError:
        return "unclassified", "Plan source failed"

    if isinstance(exc, PlanDataError):
        for code, message in _PLAN_ERROR_MESSAGES.items():
            if str(exc) == message:
                return code, message
    return "unclassified", "Plan source failed"


class LearningPlanCache:
    """Keep successful snapshots on source failure; never replay startup events."""

    def __init__(self):
        self.sections = {"lesson_plans": [], "subject_plans": []}
        self.loaded = {}
        self.signals = {}
        self.ok = {"lesson_plans": False, "subject_plans": False}
        self.failures = {}
        self.reload_pending = set()

    def snapshot(self):
        return {
            **self.sections,
            "learning_plans_ok": dict(self.ok),
            "learning_plans_updated": {
                k: v.isoformat() for k, v in self.loaded.items()
            },
        }

    async def update(self, wrapper, student, data, now, fire):
        student_data = data.get("student", {})
        signals = {"lesson_plans": set(), "subject_plans": set()}
        for event in (
            data.get("_learning_signals", data.get("notifications", []))
            if data.get("data_ok", {}).get("notifications", False)
            else []
        ):
            kind = raw_type(event)
            if kind not in ("h_dailyplan", "h_clearplany"):
                continue
            if not event_matches_student(
                event,
                student.person_id,
                student.name,
                student_data.get("class_names", []),
            ):
                continue
            key = "lesson_plans" if kind == "h_dailyplan" else "subject_plans"
            signals[key].add(
                str(getattr(event, "event_id", ""))
                + ":"
                + str(getattr(event, "timestamp", ""))
            )
        for key in signals:
            loaded = self.loaded.get(key)
            retry = self.failures.get(key)
            changed = bool(signals[key] - self.signals.get(key, set()))
            if retry and now - retry < timedelta(minutes=10):
                continue
            if (
                loaded
                and loaded.date() == now.date()
                and now - loaded < timedelta(hours=12)
                and not changed
                and key not in self.reload_pending
            ):
                continue
            # Debounce notification batches; next regular poll sees pending IDs.
            if (
                loaded
                and key not in self.reload_pending
                and now - loaded < timedelta(minutes=2)
            ):
                continue
            try:
                if key == "lesson_plans":
                    rows = await wrapper.get_learning_plans(
                        student,
                        key,
                        now.date() - timedelta(days=14),
                        now.date() + timedelta(days=7),
                    )
                else:
                    rows = await wrapper.get_learning_plans(student, key)
            except Exception as exc:
                self.ok[key] = False
                self.failures[key] = now
                # Exception messages/payloads can contain private plan contents.
                reason_code, reason = _safe_plan_reason(exc)
                _LOGGER.debug(
                    "Learning source failed source=%s student_id=%s exception_type=%s reason_code=%s reason=%s",
                    key,
                    student.person_id,
                    type(exc).__name__,
                    reason_code,
                    reason,
                )
                continue
            if key == "lesson_plans" and loaded:
                previous = {r.uid: r for r in self.sections[key]}
                for row in rows:
                    if previous.get(row.uid) != row and (
                        row.topic or row.uid in previous and previous[row.uid].topic
                    ):
                        fire(
                            EVENT_LESSON_PLAN_UPDATED,
                            {
                                "student_id": student.person_id,
                                "student_name": student.name,
                                "subject_id": row.subject_id,
                                "subject": row.subject,
                                "date": row.date.isoformat(),
                                "uid": row.uid,
                            },
                        )
            if key == "subject_plans" and loaded:
                previous = {p.plan_id: p for p in self.sections[key]}
                for plan in rows:
                    before = (
                        {t.topic_id: t for t in previous[plan.plan_id].topics}
                        if plan.plan_id in previous
                        else {}
                    )
                    for topic in plan.topics:
                        if before.get(topic.topic_id) != topic:
                            fire(
                                EVENT_LESSON_PLAN_UPDATED,
                                {
                                    "student_id": student.person_id,
                                    "student_name": student.name,
                                    "subject_id": plan.subject_id,
                                    "subject": plan.subject,
                                    "date": topic.last_taught.isoformat()
                                    if topic.last_taught
                                    else None,
                                    "plan_id": plan.plan_id,
                                    "topic_id": topic.topic_id,
                                    "source": "subject_plan",
                                },
                            )
            _LOGGER.debug(
                "Learning source loaded source=%s student_id=%s count=%d",
                key,
                student.person_id,
                len(rows),
            )
            self.sections[key] = rows
            self.loaded[key] = now
            self.signals[key] = (
                set(signals[key])
                if data.get("data_ok", {}).get("notifications", False)
                else self.signals.get(key, set())
            )
            self.ok[key] = True
            self.failures.pop(key, None)
            self.reload_pending.discard(key)
        data.update(self.snapshot())


class _LearningEntity(CoordinatorEntity):
    def __init__(self, coordinator, data, kind, label):
        super().__init__(coordinator)
        # HA prepends the device name to this base ID when has_entity_name is
        # true. Repeating the child name here doubled it in generated IDs.
        self._suggested_id = kind
        self.student_id = data.get("id", data.get("student_id"))
        self._attr_unique_id = f"edupage_{self.student_id}_{kind}"
        self._attr_has_entity_name = True
        self._attr_translation_key = kind
        self._attr_device_info = student_device_info(
            self.student_id, data.get("name", data.get("student_name", "EduPage"))
        )

    @property
    def suggested_object_id(self):
        return self._suggested_id

    @property
    def available(self):
        # Empty/not-yet-used school plans are valid empty entities. Freshness is
        # explicit so an outage is never presented as a newly empty response.
        return self.coordinator.data is not None


class EduPageLessonCalendar(_LearningEntity, CalendarEntity):
    _attr_icon = "mdi:book-open-page-variant"

    def __init__(self, coordinator, data):
        super().__init__(coordinator, data, "lessons", "Lessons")

    def _events(self):
        tz = ZoneInfo(self.hass.config.time_zone)
        events = []
        for row in (self.coordinator.data or {}).get("lesson_plans", []):
            if not row.topic:
                continue
            description = "\n".join(
                filter(
                    None,
                    [
                        row.note,
                        ", ".join(row.teachers),
                        *(f"{a.name}: {a.url}" for a in row.attachments),
                    ],
                )
            )[:6000]
            if (
                row.start_time is not None
                and row.end_time is not None
                and row.end_time > row.start_time
            ):
                start = datetime.combine(row.date, row.start_time, tzinfo=tz)
                end = datetime.combine(row.date, row.end_time, tzinfo=tz)
            else:
                start, end = row.date, row.date + timedelta(days=1)
            events.append(
                CalendarEvent(
                    start=start,
                    end=end,
                    summary=f"{row.subject}: {row.topic}"[:500],
                    description=description,
                    uid=row.uid,
                )
            )
        return events

    @property
    def event(self):
        now = dt_util.now()
        return next(
            (
                e
                for e in self._events()
                if (e.end > now if isinstance(e.end, datetime) else e.end > now.date())
            ),
            None,
        )

    async def async_get_events(self, hass, start_date, end_date):
        tz = ZoneInfo(hass.config.time_zone)

        def stamp(value):
            return (
                value
                if isinstance(value, datetime)
                else datetime.combine(value, time.min, tzinfo=tz)
            )

        return [
            e
            for e in self._events()
            if stamp(e.start) < end_date and stamp(e.end) > start_date
        ]

    @property
    def extra_state_attributes(self):
        data = self.coordinator.data or {}
        return {
            "data_stale": not self.coordinator.last_update_success
            or not data.get("learning_plans_ok", {}).get("lesson_plans", False),
            "last_success": data.get("learning_plans_updated", {}).get("lesson_plans"),
        }


class EduPageSubjectPlansSensor(_LearningEntity, SensorEntity):
    _attr_icon = "mdi:book-education-outline"

    def __init__(self, coordinator, data):
        super().__init__(coordinator, data, "subject_plans", "Subject plans")

    @property
    def native_value(self):
        return len((self.coordinator.data or {}).get("subject_plans", []))

    @property
    def extra_state_attributes(self):
        data = self.coordinator.data or {}
        # Only current/latest taught topics in HA state, not whole annual plans.
        plans = []
        remaining = 10000
        for plan in data.get("subject_plans", []):
            row = {
                "plan_id": plan.plan_id,
                "subject_id": plan.subject_id,
                "subject": plan.subject,
                "teachers": plan.teachers,
                "current_topics": [
                    {
                        "id": t.topic_id,
                        "title": t.title[:500],
                        "last_taught": t.last_taught.isoformat()
                        if t.last_taught
                        else None,
                        "period": t.period,
                        "current_basis": t.current_basis,
                    }
                    for t in plan.topics
                    if t.current
                ][:5],
            }
            import json

            remaining -= len(json.dumps(row, ensure_ascii=False).encode())
            if remaining < 0:
                break
            plans.append(row)
        return {
            "subjects": plans,
            "data_stale": not self.coordinator.last_update_success
            or not data.get("learning_plans_ok", {}).get("subject_plans", False),
            "last_success": data.get("learning_plans_updated", {}).get("subject_plans"),
            "truncated": len(plans) < self.native_value,
        }
