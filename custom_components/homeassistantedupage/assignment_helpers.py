"""Helpers shared by EduPage assignment entities."""

from __future__ import annotations

from collections.abc import Iterable
import re
from typing import Any

from unidecode import unidecode

# Recipient attribution outcomes. ``EVENT_UNKNOWN`` means this poll cannot
# decide because the selected student's class metadata is missing.
EVENT_MATCH = "match"
EVENT_NO_MATCH = "no_match"
EVENT_UNKNOWN = "unknown"


def event_recipient(event: Any) -> Any:
    """Return a serializable recipient name when one is available."""
    recipient = getattr(event, "recipient", None)
    if recipient is None or isinstance(recipient, str):
        return recipient
    return getattr(recipient, "name", None) or str(recipient)


def _normalize_name(value: Any) -> str:
    """Normalize a person's display name for comparison."""
    return " ".join(unidecode(str(value)).casefold().split())


def _contains_class_name(recipient: str, class_name: str) -> bool:
    """Return whether a recipient contains a delimited class name."""
    return bool(
        re.search(
            rf"(?<!\w){re.escape(class_name)}(?!\w)",
            recipient,
        )
    )


def _contains_group_separator(value: Any) -> bool:
    """Return whether a raw recipient contains a known group separator.

    Check this before transliteration because ``unidecode`` converts the
    middle dot used by some EduPage schools to an asterisk.
    """
    recipient = " ".join(str(value).split())
    return " · " in recipient or " - " in recipient


def event_match_status(
    event: Any,
    student_id: Any,
    student_name: str | None,
    student_class_names: Iterable[str] = (),
) -> str:
    """Classify an assignment recipient against the selected student.

    Returns ``EVENT_MATCH`` or ``EVENT_NO_MATCH`` when the recipient decides the
    attribution. Returns ``EVENT_UNKNOWN`` when the recipient looks like a class
    or teaching-group label but the student's class metadata is unavailable, so
    this poll cannot decide it. Callers that must not guess treat
    ``EVENT_UNKNOWN`` as "not now, but not never".
    """
    recipient = getattr(event, "recipient", None)
    if recipient is None:
        return EVENT_MATCH

    recipient_id = getattr(recipient, "person_id", None)
    if recipient_id is not None and student_id is not None:
        return (
            EVENT_MATCH
            if str(recipient_id) == str(student_id)
            else EVENT_NO_MATCH
        )

    recipient_name = event_recipient(event)
    if recipient_name in (None, "", "*"):
        return EVENT_MATCH

    normalized_recipient = _normalize_name(recipient_name)
    if normalized_recipient in {
        "cela skola",
        "entire school",
        "gesamte schule",
        "whole school",
    }:
        return EVENT_MATCH

    if student_name and normalized_recipient == _normalize_name(student_name):
        return EVENT_MATCH

    normalized_classes = [
        _normalize_name(class_name)
        for class_name in student_class_names
        if class_name
    ]
    for normalized_class in normalized_classes:
        if normalized_class and _contains_class_name(
            normalized_recipient, normalized_class
        ):
            return EVENT_MATCH
    if normalized_classes:
        return EVENT_NO_MATCH

    # Without class metadata a group-like recipient cannot be attributed yet.
    if _contains_group_separator(recipient_name) or re.match(
        r"^\d{1,2}\s*[a-z]?(?:\b|$)", normalized_recipient
    ):
        return EVENT_UNKNOWN
    return EVENT_NO_MATCH


def event_matches_student(
    event: Any,
    student_id: Any,
    student_name: str | None,
    student_class_names: Iterable[str] = (),
    *,
    include_unverified_groups: bool = True,
) -> bool:
    """Return whether an assignment event belongs to the selected student.

    EduPage normally exposes the raw ``user_meno`` value as a string in
    ``TimelineEvent.recipient``. Support an account object as well so a future
    API version can provide a stable person ID without another integration
    change. Class and teaching-group recipients are matched through the
    selected student's class name. Missing and school-wide recipients remain
    visible because they cannot be assigned safely to one student.

    ``include_unverified_groups`` preserves the existing permissive behavior
    for non-automation assignment surfaces when class metadata is unavailable.
    Event triggers can disable that fallback while still allowing exact student
    and explicit school-wide recipients.
    """
    status = event_match_status(
        event, student_id, student_name, student_class_names
    )
    if status == EVENT_MATCH:
        return True
    if status == EVENT_NO_MATCH:
        return False
    return include_unverified_groups
