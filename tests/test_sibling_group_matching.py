"""Sibling teaching-group attribution tests for issue #194.

Synthetic data only. Two children share a class; group labels distinguish
them. The safe rule is: person-ID or class contradiction (only with known
class metadata) is ``NO_MATCH``; a verified group/subject is ``MATCH``;
everything else is ``UNKNOWN`` so display surfaces stay visible while
automation triggers stay silent.
"""

from types import SimpleNamespace

import pytest

from custom_components.homeassistantedupage.assignment_helpers import (
    EVENT_MATCH,
    EVENT_NO_MATCH,
    EVENT_UNKNOWN,
    event_match_details,
    event_match_status,
    event_matches_student,
)

CLASS = ["6a"]


def _event(recipient):
    return SimpleNamespace(recipient=recipient)


def _status(
    recipient,
    *,
    classes=CLASS,
    groups=(),
    subjects=(),
    name="Child A",
    student_id=1,
):
    return event_match_status(
        _event(recipient),
        student_id,
        name,
        list(classes),
        student_group_names=list(groups),
        student_subject_names=list(subjects),
    )


def _triggers(recipient, **kwargs):
    classes = kwargs.pop("classes", CLASS)
    groups = kwargs.pop("groups", ())
    subjects = kwargs.pop("subjects", ())
    return event_matches_student(
        _event(recipient),
        1,
        "Child A",
        list(classes),
        student_group_names=list(groups),
        student_subject_names=list(subjects),
        include_unverified_groups=False,
    )


def test_same_class_other_group_is_unknown_not_a_false_match():
    """The sibling's M-Niveau task must not match a G-Niveau child."""
    child_a = {"groups": ["G-Niveau"], "subjects": ["Mathe"]}
    child_b = {"groups": ["M-Niveau"], "subjects": ["Mathe"]}
    recipient = "6a - M-Niveau · Mathe M-Niveau"

    assert _status(recipient, **child_a) == EVENT_UNKNOWN
    assert _status(recipient, **child_b) == EVENT_MATCH
    assert _triggers(recipient, **child_a) is False
    assert _triggers(recipient, **child_b) is True


def test_fach_match_never_overrides_an_unverified_group():
    """A subject hit alone is not enough when the label has a group part."""
    assert (
        _status(
            "6a - M-Niveau · Mathe M-Niveau",
            groups=["G-Niveau"],
            subjects=["Mathe"],
        )
        == EVENT_UNKNOWN
    )
    assert (
        _status(
            "6a - M-Niveau · Mathe M-Niveau",
            groups=[],
            subjects=["Mathe"],
        )
        == EVENT_UNKNOWN
    )


def test_subject_only_recipient_is_matched_by_subject_evidence():
    """Class + subject without a group part may use the subject as evidence."""
    assert _status("6a · Geschichte", subjects=["Geschichte"]) == EVENT_MATCH
    assert _status("6a · Geschichte", groups=["G-Niveau"]) == EVENT_UNKNOWN
    assert _status("6a · Geschichte") == EVENT_UNKNOWN


def test_hyphenated_group_names_are_not_split_into_shared_tokens():
    """M-Niveau and G-Niveau share no token when '-' stays inside the word."""
    child_g = _status(
        "6a - G-Niveau · Mathe G-Niveau",
        groups=["G-Niveau"],
        subjects=["Mathe"],
    )
    child_m = _status(
        "6a - M-Niveau · Mathe M-Niveau",
        groups=["M-Niveau"],
        subjects=["Mathe"],
    )
    assert child_g == EVENT_MATCH
    assert child_m == EVENT_MATCH
    assert (
        _status(
            "6a - M-Niveau · Mathe M-Niveau",
            groups=["G-Niveau"],
            subjects=["Mathe"],
        )
        == EVENT_UNKNOWN
    )


def test_plain_class_recipient_matches_both_siblings():
    """Class-wide tasks still belong to both children in the same class."""
    for recipient in ("6a", "6a+6b", "6a, 6b"):
        assert _status(recipient) == EVENT_MATCH
        assert _status(recipient, classes=["6a"]) == EVENT_MATCH


def test_class_contradiction_takes_precedence_over_group_evidence():
    """A foreign class label is NO_MATCH even if its group label matches."""
    assert (
        _status(
            "6b - M-Niveau · Mathe M-Niveau",
            groups=["M-Niveau"],
            subjects=["Mathe"],
        )
        == EVENT_NO_MATCH
    )
    assert (
        _status(
            "6b - G-Niveau · Mathe G-Niveau",
            groups=["G-Niveau"],
            subjects=["Mathe"],
        )
        == EVENT_NO_MATCH
    )


def test_class_list_recipient_is_not_a_contradiction_for_a_member():
    """A shared class list is checked against the child's class names."""
    assert (
        _status(
            "6a+6b - G-Niveau · Englisch G-Niveau",
            groups=["G-Niveau"],
            subjects=["Englisch"],
        )
        == EVENT_MATCH
    )
    assert (
        _status(
            "6c+6d - G-Niveau · Englisch G-Niveau",
            groups=["G-Niveau"],
            subjects=["Englisch"],
        )
        == EVENT_NO_MATCH
    )


def test_missing_class_metadata_never_produces_no_match_for_a_group_label():
    """Without class metadata an unverified group label stays UNKNOWN."""
    assert (
        _status(
            "6a - M-Niveau · Mathe M-Niveau",
            classes=[],
            groups=["G-Niveau"],
            subjects=["Mathe"],
        )
        == EVENT_UNKNOWN
    )
    assert (
        _status(
            "6b · Geschichte",
            classes=[],
            subjects=["Geschichte"],
        )
        == EVENT_UNKNOWN
    )
    # Even positive group evidence cannot verify the class label itself.
    assert (
        _status(
            "6a - G-Niveau · Mathe G-Niveau",
            classes=[],
            groups=["G-Niveau"],
            subjects=["Mathe"],
        )
        == EVENT_UNKNOWN
    )


def test_year_wide_group_label_without_class_needs_full_group_evidence():
    """'AES G-Niveau Klasse 6' needs AES covered by own data."""
    recipient = "AES G-Niveau Klasse 6"

    assert (
        _status(recipient, classes=["6a"], groups=["G-Niveau"])
        == EVENT_UNKNOWN
    )
    assert (
        _status(recipient, classes=["6a"], groups=["AES G-Niveau"])
        == EVENT_MATCH
    )
    assert (
        _status(
            recipient,
            classes=["6a"],
            groups=["G-Niveau"],
            subjects=["AES"],
        )
        == EVENT_MATCH
    )
    # "Klasse 6" is a year, not a class contradiction.
    assert (
        _status(recipient, classes=["6a"], groups=["M-Niveau"])
        == EVENT_UNKNOWN
    )
    assert _status(recipient, classes=["6a"]) == EVENT_UNKNOWN


def test_qualified_labels_do_not_match_a_shorter_evidence_label():
    """'Mathe' must not swallow the longer sibling label 'Mathe M-Niveau'."""
    assert _status("6a - Mathe M-Niveau", groups=["Mathe"]) == EVENT_UNKNOWN
    assert _status("6a · Mathe M-Niveau", subjects=["Mathe"]) == EVENT_UNKNOWN
    assert (
        _status("6a - Mathe M-Niveau", groups=["Mathe M-Niveau"])
        == EVENT_MATCH
    )
    assert (
        _status("6a · Mathe M-Niveau", subjects=["Mathe M-Niveau"])
        == EVENT_MATCH
    )


def test_structural_words_are_covered_but_foreign_tokens_are_not():
    """Only structure, numbers or own subject/group tokens cover extras."""
    assert (
        _status("G-Niveau Klasse 6", groups=["G-Niveau"]) == EVENT_MATCH
    )
    assert (
        _status("6a - G-Niveau Klasse 6", groups=["G-Niveau"])
        == EVENT_MATCH
    )
    for recipient in ("4b - Mathe Blau", "4b Mathe Blau"):
        assert (
            _status(recipient, classes=["4b"], groups=["Mathe"])
            == EVENT_UNKNOWN
        )
        assert (
            _status(recipient, classes=["4b"], groups=["Mathe Blau"])
            == EVENT_MATCH
        )
    assert (
        _status("4b - Mathe", classes=["4b"], groups=["Mathe"])
        == EVENT_MATCH
    )


def test_failed_timetable_evidence_is_unknown_not_no_match():
    """A failed timetable fetch must never cascade into NO_MATCH."""
    recipient = "6a - M-Niveau · Mathe M-Niveau"

    assert (
        _status(recipient, classes=["6a"], groups=[], subjects=[])
        == EVENT_UNKNOWN
    )
    assert (
        _status(recipient, classes=[], groups=[], subjects=[])
        == EVENT_UNKNOWN
    )
    assert (
        _triggers(recipient, classes=["6a"], groups=[], subjects=[]) is False
    )


def test_group_numbers_are_distinguishing_unless_bound_to_year_words():
    """A bare number is a group qualifier, not structure."""
    for recipient in ("4b - Mathe 1", "4b Mathe 1"):
        assert (
            _status(recipient, classes=["4b"], groups=["Mathe"])
            == EVENT_UNKNOWN
        )
        assert (
            _status(recipient, classes=["4b"], groups=["Mathe 1"])
            == EVENT_MATCH
        )
    assert (
        _status("4b - Mathe 2", classes=["4b"], groups=["Mathe 1"])
        == EVENT_UNKNOWN
    )
    assert (
        _status("AES G-Niveau Klasse 6", classes=["6a"], groups=["AES G-Niveau"])
        == EVENT_MATCH
    )
    assert (
        _status("G-Niveau 6 Klasse", groups=["G-Niveau"]) == EVENT_MATCH
    )


def test_slj_label_matches_exact_group_and_not_only_the_subject():
    """Subject 'SLJ' alone does not prove group membership 'gramatika'."""
    recipient = "SLJ 4.A - gramatika"
    classes = ["4.A"]

    assert (
        _status(recipient, classes=classes, subjects=["SLJ"])
        == EVENT_UNKNOWN
    )
    # The subject prefix also has to be covered by the student's own data.
    assert (
        _status(recipient, classes=classes, groups=["gramatika"])
        == EVENT_UNKNOWN
    )
    assert (
        _status(
            recipient,
            classes=classes,
            groups=["gramatika"],
            subjects=["SLJ"],
        )
        == EVENT_MATCH
    )


def test_class_contradiction_requires_known_class_names():
    """A failed class lookup must not turn a class mismatch into NO_MATCH."""
    assert (
        _status(
            "6b · Geschichte",
            classes=[],
            subjects=["Geschichte"],
        )
        == EVENT_UNKNOWN
    )


def test_person_name_mismatch_remains_no_match():
    """A sibling's plain name is still rejected when class metadata exists."""
    assert _status("Other Child", name="Child A") == EVENT_NO_MATCH
    assert _status("Other Child", name="Child A", classes=[]) == EVENT_NO_MATCH


def test_details_report_unverified_group_reason():
    """Diagnostics can count unverified group recipients separately."""
    status, reason = event_match_details(
        _event("6a - M-Niveau · Mathe M-Niveau"),
        1,
        "Child A",
        CLASS,
        student_group_names=["G-Niveau"],
        student_subject_names=["Mathe"],
    )
    assert status == EVENT_UNKNOWN
    assert reason == "group_unverified"


@pytest.mark.parametrize(
    "recipient,expected",
    [
        ("6a - G-Niveau", EVENT_MATCH),
        # Group evidence alone does not cover the foreign subject "Mathe".
        ("6a - G-Niveau · Mathe G-Niveau", EVENT_UNKNOWN),
        ("6a · Geschichte", EVENT_MATCH),
        ("6a · Biologie", EVENT_UNKNOWN),
        ("6a - M-Niveau · Mathe M-Niveau", EVENT_UNKNOWN),
    ],
)
def test_missing_evidence_is_visible_but_not_triggered(recipient, expected):
    """The default permissive contract keeps unknown recipients visible."""
    kwargs = {
        "groups": ["G-Niveau"],
        "subjects": ["Geschichte"],
    }
    assert _status(recipient, **kwargs) == expected
    assert event_matches_student(
        _event(recipient),
        1,
        "Child A",
        CLASS,
        student_group_names=["G-Niveau"],
        student_subject_names=["Geschichte"],
    ) is True
