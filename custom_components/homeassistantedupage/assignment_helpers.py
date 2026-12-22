"""Helpers shared by EduPage assignment entities."""

from __future__ import annotations

from collections.abc import Iterable
import re
from typing import Any

from unidecode import unidecode

# Recipient attribution outcomes. ``EVENT_UNKNOWN`` means this poll cannot
# decide because the selected student's class, group or subject metadata is
# incomplete, or because a teaching-group recipient is not backed by the
# student's own data. Callers that must not guess treat ``EVENT_UNKNOWN`` as
# "visible, but not an automation trigger".
EVENT_MATCH = "match"
EVENT_NO_MATCH = "no_match"
EVENT_UNKNOWN = "unknown"

_SCHOOL_WIDE_RECIPIENTS = {
    "cela skola",
    "entire school",
    "gesamte schule",
    "whole school",
}

# Concrete class identifiers such as ``6a``, ``14.A`` or ``03b``. A year
# number ("Klasse 6") is deliberately not matched: it is not a class name.
_CLASS_TOKEN_RE = re.compile(r"(?<![\w.])\d{1,2}\s*\.?\s*[a-z](?![\w.])")

# Tokens keep hyphenated labels such as ``M-Niveau`` whole. Splitting them at
# the hyphen would make G-Niveau and M-Niveau share the token ``niveau``.
_TOKEN_RE = re.compile(r"[a-z0-9]+(?:[.\-][a-z0-9]+)*")

# Grammatical hints that a label is a class/group label rather than a person's
# name. Used only when no class token or separator is available.
_LABEL_HINTS = (
    "klasse",
    "gruppe",
    "group",
    "niveau",
    "kurs",
    "team",
    "jahrgang",
    "class",
)

# Fixed structural words that can surround a group/subject label without
# distinguishing it. Class references and pure numbers are handled alongside.
_STRUCTURE_TOKENS = {
    "klasse",
    "class",
    "jahrgang",
    "grade",
    "year",
    "gruppe",
    "group",
}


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


def _canonical_class_token(value: str) -> str:
    """Return a comparable class identifier (``4.A`` and ``4a`` alike)."""
    return re.sub(r"[^a-z0-9]", "", value)


def _class_tokens_in(value: Any) -> set[str]:
    """Return concrete class tokens contained in a value."""
    return {
        _canonical_class_token(match.group(0))
        for match in _CLASS_TOKEN_RE.finditer(_normalize_name(value))
    }


def _normalize_tokens(value: Any) -> list[str]:
    """Tokenize a normalized label without splitting compound hyphens."""
    return _TOKEN_RE.findall(_normalize_name(value))


def _strip_class_references(
    value: Any, normalized_classes: list[str]
) -> str:
    """Remove class names and concrete class tokens from a label part."""
    text = _normalize_name(value)
    for class_name in normalized_classes:
        if not class_name:
            continue
        text = re.sub(
            rf"(?<![\w.]){re.escape(class_name)}(?![\w.])", " ", text
        )
    return _CLASS_TOKEN_RE.sub(" ", text)


def _evidence_tokens(
    values: Iterable[Any], normalized_classes: list[str]
) -> list[list[str]]:
    """Return normalized token tuples for class-stripped evidence labels."""
    result: list[list[str]] = []
    for value in values or ():
        tokens = _normalize_tokens(
            _strip_class_references(value, normalized_classes)
        )
        if tokens:
            result.append(tokens)
    return result


def _contains_token_sequence(needle: list[str], haystack: list[str]) -> bool:
    """Return whether ``needle`` occurs as a contiguous token sequence."""
    if not needle or not haystack or len(needle) > len(haystack):
        return False
    size = len(needle)
    return any(
        haystack[index : index + size] == needle
        for index in range(len(haystack) - size + 1)
    )


# Words that turn an adjacent number into a class/year reference.
_YEAR_STRUCTURE_TOKENS = {
    "klasse",
    "class",
    "jahrgang",
    "grade",
    "year",
}


def _token_is_covered(
    tokens: list[str],
    index: int,
    *,
    own_tokens: set[str],
    allow_own_tokens: bool,
    allow_own_digits: bool = False,
) -> bool:
    """Return whether one label token may be ignored as structure/evidence.

    A bare number is a distinguishing token (``Mathe 1``) unless it is bound
    directly to a class/year word such as ``Klasse 6`` or ``6 Klasse``.
    """
    token = tokens[index]
    if token in _STRUCTURE_TOKENS:
        return True
    if token.isdigit():
        if (
            index > 0 and tokens[index - 1] in _YEAR_STRUCTURE_TOKENS
        ) or (
            index + 1 < len(tokens)
            and tokens[index + 1] in _YEAR_STRUCTURE_TOKENS
        ):
            return True
        return allow_own_tokens and allow_own_digits and token in own_tokens
    return allow_own_tokens and token in own_tokens


def _extras_covered(
    longer: list[str],
    shorter: list[str],
    *,
    own_tokens: set[str],
    allow_own_tokens: bool,
) -> bool:
    """Return whether tokens outside a contiguous shorter sequence are covered."""
    size = len(shorter)
    for start in range(len(longer) - size + 1):
        if longer[start : start + size] != shorter:
            continue
        return all(
            start <= index < start + size
            or _token_is_covered(
                longer,
                index,
                own_tokens=own_tokens,
                allow_own_tokens=allow_own_tokens,
            )
            for index in range(len(longer))
        )
    return False


def _all_tokens_covered(
    tokens: list[str],
    *,
    own_tokens: set[str],
    allow_own_tokens: bool,
) -> bool:
    """Return whether every token may be ignored as structure/evidence.

    Own numeric tokens are allowed here because this check runs after the
    evidence match: an own group such as ``Mathe 1`` must cover its own digit.
    """
    return all(
        _token_is_covered(
            tokens,
            index,
            own_tokens=own_tokens,
            allow_own_tokens=allow_own_tokens,
            allow_own_digits=True,
        )
        for index in range(len(tokens))
    )


def _matches_evidence(
    part_tokens: list[str],
    evidence: list[list[str]],
    own_tokens: set[str],
) -> bool:
    """Return whether a label part is backed by one of the student's labels.

    Class references are removed from both sides before comparison. A label
    part matches when its token sequence equals the evidence, or when the
    extra tokens of the longer side are covered by structure words, class/year
    numbers or (on the recipient side) by the student's own subjects/groups.
    The evidence side does not get own-token coverage, so a shorter recipient
    label cannot claim a longer own label merely by being contained in it.
    """
    if not part_tokens:
        return False
    for evidence_tokens in evidence:
        if part_tokens == evidence_tokens:
            return True
        if _contains_token_sequence(evidence_tokens, part_tokens):
            if _extras_covered(
                part_tokens,
                evidence_tokens,
                own_tokens=own_tokens,
                allow_own_tokens=True,
            ):
                return True
        elif _contains_token_sequence(part_tokens, evidence_tokens):
            if _extras_covered(
                evidence_tokens,
                part_tokens,
                own_tokens=own_tokens,
                allow_own_tokens=False,
            ):
                return True
    return False


def _label_is_covered(
    recipient_name: Any,
    normalized_classes: list[str],
    own_tokens: set[str],
) -> bool:
    """Return whether all remaining label tokens are structural, numeric or own."""
    tokens = _normalize_tokens(
        _strip_class_references(recipient_name, normalized_classes)
    )
    return _all_tokens_covered(
        tokens, own_tokens=own_tokens, allow_own_tokens=True
    )


def _label_like(
    recipient_name: str,
    normalized_recipient: str,
    recipient_class_tokens: set[str],
) -> bool:
    """Return whether a recipient looks like a class/group label."""
    if recipient_class_tokens or _contains_group_separator(recipient_name):
        return True
    return any(hint in normalized_recipient for hint in _LABEL_HINTS)


def _split_label(
    recipient_name: str,
    normalized_recipient: str,
    recipient_class_tokens: set[str],
) -> tuple[list[str], str | None]:
    """Split a recipient into group parts and an optional subject part.

    Observed EduPage grammars:
    - ``6a - G-Niveau · Mathe G-Niveau`` (class - group · subject)
    - ``6a · Geschichte`` (class · subject)
    - ``SLJ 4.A - gramatika`` (subject class - group)
    - ``AES G-Niveau Klasse 6`` (year-wide group label without class)
    """
    raw = " ".join(str(recipient_name).split())
    group_parts: list[str] = []
    subject_part: str | None = None

    if " · " in raw:
        left, subject_part = raw.split(" · ", 1)
        if " - " in left:
            group_parts = left.split(" - ")[1:]
    elif " - " in raw:
        group_parts = raw.split(" - ")[1:]
    elif recipient_class_tokens or _label_like(
        raw, normalized_recipient, recipient_class_tokens
    ):
        group_parts = [raw]

    return group_parts, subject_part


def event_match_details(
    event: Any,
    student_id: Any,
    student_name: str | None,
    student_class_names: Iterable[str] = (),
    *,
    student_group_names: Iterable[str] = (),
    student_subject_names: Iterable[str] = (),
) -> tuple[str, str]:
    """Return the attribution status and a diagnostic reason.

    Only the status is a public contract; callers should not display the
    reason to users. Reasons are stable identifiers so diagnostics can count
    unverified group recipients without exposing any label.
    """
    recipient = getattr(event, "recipient", None)
    if recipient is None:
        return EVENT_MATCH, "missing_recipient"

    recipient_id = getattr(recipient, "person_id", None)
    if recipient_id is not None and student_id is not None:
        if str(recipient_id) == str(student_id):
            return EVENT_MATCH, "person_id"
        return EVENT_NO_MATCH, "person_id"

    recipient_name = event_recipient(event)
    if recipient_name in (None, "", "*"):
        return EVENT_MATCH, "missing_recipient"

    normalized_recipient = _normalize_name(recipient_name)
    if normalized_recipient in _SCHOOL_WIDE_RECIPIENTS:
        return EVENT_MATCH, "school_wide"

    if student_name and normalized_recipient == _normalize_name(student_name):
        return EVENT_MATCH, "student_name"

    normalized_classes = [
        _normalize_name(class_name)
        for class_name in student_class_names
        if class_name
    ]
    student_class_tokens = {
        token
        for class_name in normalized_classes
        for token in _class_tokens_in(class_name)
    }
    recipient_class_tokens = _class_tokens_in(recipient_name)

    class_match = any(
        _contains_class_name(normalized_recipient, class_name)
        for class_name in normalized_classes
    )
    if not class_match and normalized_classes:
        class_match = bool(recipient_class_tokens & student_class_tokens)

    # A class contradiction requires known class names. A failed class
    # lookup must never turn into NO_MATCH.
    if (
        normalized_classes
        and recipient_class_tokens
        and not class_match
    ):
        return EVENT_NO_MATCH, "class_mismatch"

    if not normalized_classes and recipient_class_tokens:
        # A class label cannot be attributed while the student's class names
        # are unknown; do not guess from a possibly unrelated group.
        return EVENT_UNKNOWN, "class_unverified"

    group_evidence = _evidence_tokens(
        student_group_names, normalized_classes
    )
    subject_evidence = _evidence_tokens(
        student_subject_names, normalized_classes
    )
    own_tokens = {
        token
        for tokens in group_evidence + subject_evidence
        for token in tokens
    }

    group_parts, subject_part = _split_label(
        recipient_name, normalized_recipient, recipient_class_tokens
    )
    group_tokens = [
        tokens
        for part in group_parts
        if (
            tokens := _normalize_tokens(
                _strip_class_references(part, normalized_classes)
            )
        )
    ]

    if group_tokens:
        if all(
            _matches_evidence(tokens, group_evidence, own_tokens)
            for tokens in group_tokens
        ) and _label_is_covered(
            recipient_name, normalized_classes, own_tokens
        ):
            return EVENT_MATCH, "group_matched"
        return EVENT_UNKNOWN, "group_unverified"

    if subject_part is not None:
        subject_tokens = _normalize_tokens(
            _strip_class_references(subject_part, normalized_classes)
        )
        if (
            subject_tokens
            and (
                _matches_evidence(subject_tokens, subject_evidence, own_tokens)
                or _matches_evidence(subject_tokens, group_evidence, own_tokens)
            )
            and _label_is_covered(
                recipient_name, normalized_classes, own_tokens
            )
        ):
            return EVENT_MATCH, "subject_matched"
        return EVENT_UNKNOWN, "subject_unverified"

    if class_match:
        return EVENT_MATCH, "class_only"

    if recipient_class_tokens:
        return EVENT_UNKNOWN, "class_unverified"

    if _label_like(
        recipient_name, normalized_recipient, recipient_class_tokens
    ):
        return EVENT_UNKNOWN, "label_unverified"

    return EVENT_NO_MATCH, "name_mismatch"


def event_match_status(
    event: Any,
    student_id: Any,
    student_name: str | None,
    student_class_names: Iterable[str] = (),
    *,
    student_group_names: Iterable[str] = (),
    student_subject_names: Iterable[str] = (),
) -> str:
    """Classify an assignment recipient against the selected student.

    Returns ``EVENT_MATCH`` or ``EVENT_NO_MATCH`` when the recipient decides
    the attribution. Returns ``EVENT_UNKNOWN`` when the recipient looks like a
    class or teaching-group label but the student's own data is missing or
    the group is not backed by it. Callers that must not guess treat
    ``EVENT_UNKNOWN`` as "not now, but not never".

    The decision order is: person ID, class contradiction (only when class
    names are known), group evidence, subject-only evidence, then UNKNOWN.
    """
    return event_match_details(
        event,
        student_id,
        student_name,
        student_class_names,
        student_group_names=student_group_names,
        student_subject_names=student_subject_names,
    )[0]


def event_matches_student(
    event: Any,
    student_id: Any,
    student_name: str | None,
    student_class_names: Iterable[str] = (),
    *,
    student_group_names: Iterable[str] = (),
    student_subject_names: Iterable[str] = (),
    include_unverified_groups: bool = True,
) -> bool:
    """Return whether an assignment event belongs to the selected student.

    EduPage normally exposes the raw ``user_meno`` value as a string in
    ``TimelineEvent.recipient``. Support an account object as well so a future
    API version can provide a stable person ID without another integration
    change. Class names only rule out other classes: teaching groups are
    attributed through the student's own timetable groups and subjects, so
    siblings in the same class cannot claim each other's group tasks.

    ``include_unverified_groups`` preserves the existing permissive behavior
    for display surfaces. Event triggers disable that fallback while still
    allowing exact student, school-wide and verified class/group recipients.
    """
    status = event_match_status(
        event,
        student_id,
        student_name,
        student_class_names,
        student_group_names=student_group_names,
        student_subject_names=student_subject_names,
    )
    if status == EVENT_MATCH:
        return True
    if status == EVENT_NO_MATCH:
        return False
    return include_unverified_groups
