"""Experimental ``get_homework()`` assignment source for field testing.

This module only normalizes SDK objects for opt-in display surfaces. It never
uses class or group names to assign entries to a child; the child binding is
the verified session context from the coordinator refresh. Completion status is
unknown because ``EduHomework`` has no status field.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

EXPERIMENTAL_HOMEWORK_KEY = "experimental_homework"
EXPERIMENTAL_HOMEWORK_ENABLED_KEY = "experimental_homework_enabled"

_CATEGORY_KINDS = {
    "hw": "homework",
    "exam": "exam",
    "project": "project",
    "test": "test",
}
_CATEGORY_TITLES = {
    "homework": "Homework",
    "exam": "Exam",
    "project": "Project",
    "test": "Test",
}


@dataclass(frozen=True)
class FieldTestAssignment:
    """Normalized, display-only view of one EduHomework entry."""

    uid: str
    kind: str
    title: str
    details: str | None
    subject: str | None
    teacher: str | None
    course_name: str | None
    date_from: date | None
    due: date | None
    due_next_lesson: bool
    type_id: str | None
    type_name: str | None
    status: str = "unknown"

    @property
    def kind_title(self) -> str:
        """Return a human-readable label for the assignment kind."""
        return _CATEGORY_TITLES.get(self.kind, self.kind.title())


def _as_date(value: Any) -> date | None:
    """Parse the date portion of a date/datetime/ISO value."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not value:
        return None
    try:
        return date.fromisoformat(str(value).strip()[:10])
    except (TypeError, ValueError):
        return None


def normalize_field_test_assignment(item: Any) -> FieldTestAssignment | None:
    """Normalize one SDK homework object, or return None when unsupported."""
    uid = getattr(item, "homework_id", None)
    if not isinstance(uid, str) or not uid.strip():
        return None

    type_obj = getattr(item, "type", None)
    category = getattr(type_obj, "category", None)
    category_value = getattr(category, "value", category)
    if category_value is None:
        return None
    kind = _CATEGORY_KINDS.get(str(category_value).lower())
    if kind is None:
        return None

    subject_obj = getattr(item, "subject", None)
    teacher_obj = getattr(item, "teacher", None)
    title = getattr(item, "name", None)
    details = getattr(item, "details", None)
    course_name = getattr(item, "course_name", None)
    type_id = getattr(type_obj, "id", None)
    type_name = getattr(type_obj, "name", None)

    return FieldTestAssignment(
        uid=uid.strip(),
        kind=kind,
        title=title.strip() if isinstance(title, str) and title.strip() else "Assignment",
        details=details.strip() if isinstance(details, str) and details.strip() else None,
        subject=(
            getattr(subject_obj, "name", None)
            if isinstance(getattr(subject_obj, "name", None), str)
            and getattr(subject_obj, "name").strip()
            else None
        ),
        teacher=(
            getattr(teacher_obj, "name", None)
            if isinstance(getattr(teacher_obj, "name", None), str)
            and getattr(teacher_obj, "name").strip()
            else None
        ),
        course_name=(
            course_name.strip()
            if isinstance(course_name, str) and course_name.strip()
            else None
        ),
        date_from=_as_date(getattr(item, "date_from", None)),
        due=_as_date(getattr(item, "date_to", None)),
        due_next_lesson=bool(getattr(item, "due_next_lesson", False)),
        type_id=type_id if isinstance(type_id, str) else None,
        type_name=type_name if isinstance(type_name, str) else None,
    )


def normalize_field_test_assignments(items: Any) -> list[FieldTestAssignment]:
    """Normalize entries and drop unsupported or duplicate ambiguous IDs."""
    if not isinstance(items, (list, tuple)):
        return []

    normalized: list[FieldTestAssignment] = []
    seen: set[str] = set()
    duplicates: set[str] = set()
    for item in items:
        assignment = normalize_field_test_assignment(item)
        if assignment is None:
            continue
        if assignment.uid in seen:
            duplicates.add(assignment.uid)
        seen.add(assignment.uid)
        normalized.append(assignment)
    if duplicates:
        return [item for item in normalized if item.uid not in duplicates]
    return normalized


def experimental_enabled(coordinator: Any) -> bool:
    """Return whether the opt-in experimental source is active for an entry."""
    data = getattr(coordinator, "data", None) or {}
    return bool(data.get(EXPERIMENTAL_HOMEWORK_ENABLED_KEY))


def experimental_assignments(coordinator: Any) -> list[FieldTestAssignment]:
    """Return normalized experimental entries from coordinator data."""
    data = getattr(coordinator, "data", None) or {}
    items = data.get(EXPERIMENTAL_HOMEWORK_KEY) or []
    return [item for item in items if isinstance(item, FieldTestAssignment)]


def experimental_source_ok(coordinator: Any) -> bool:
    """Return whether the last experimental fetch succeeded."""
    data = getattr(coordinator, "data", None) or {}
    return bool((data.get("data_ok") or {}).get(EXPERIMENTAL_HOMEWORK_KEY))
