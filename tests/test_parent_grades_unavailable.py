"""Parent grade sections stay unavailable when child attribution is unproven.

The EduPage grade/text-grade responses carry no child identity. A verified
``/user`` child selection therefore cannot prove which child a later grade
response belongs to. For parent accounts grades, text assessments and derived
averages are withheld (never shown as a fresh empty list or old restored
values), while the remaining sections keep updating. Direct student accounts
are unchanged.
"""

import json
import logging
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
import requests_mock
from edupage_api import Edupage as SdkEdupage
from homeassistant.core import State
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from custom_components.homeassistantedupage import _collect_data
from custom_components.homeassistantedupage.homeassistant_edupage import (
    Edupage as Wrapper,
)
from custom_components.homeassistantedupage.sensor import (
    EduPageSubjectSensor,
    EduPageTermAverageSensor,
    EduPageTextAssessmentSensor,
)

SCHOOL = "school-a"
CHILD_ID = 42
SIBLING_ID = 43


class _FakeHass:
    async def async_add_executor_job(self, func, *args, **kwargs):
        return func(*args, **kwargs)


def _account_page():
    return (
        f'<div class="account-box selected box-ok">'
        f'<a data-rowid="edupage;{SCHOOL};synthetic-parent;Rodic" '
        f'data-edupage="{SCHOOL}"></a>'
        f'<ul class="circles">'
        f'<li>Child A <a data-uid="{CHILD_ID}"></a></li>'
        f'<li>Child B <a data-uid="{SIBLING_ID}"></a></li>'
        f"</ul></div>"
    )


def _user_page(marker):
    payload = {
        "userid": "synthetic-parent-Rodic",
        "loggedChild": marker,
        "dbi": {
            "students": {
                str(marker): {
                    "firstname": "Synthetic",
                    "lastname": "Child",
                    "numberinclass": 1,
                    "classid": 7,
                    "gender": "F",
                    "datefrom": "2020-01-01",
                }
            },
            "subjects": {},
            "classes": {},
            "teachers": {},
            "parents": {},
            "classrooms": {},
        },
        "items": [],
        "userProps": {},
    }
    return f"userhome({json.dumps(payload)});"


def _grade_page(child_id):
    return (
        ".znamkyStudentViewer("
        + json.dumps(
            {
                "vsetkyVcelicky": [
                    {
                        "VcelickaID": 9000 + child_id,
                        "p_text": f"foreign-assessment-{child_id}",
                        "p_typ": "praise",
                        "p_datum": "2026-12-14 08:00:00",
                        "PredmetID": "1",
                        "predmet_meno": "Maths",
                    }
                ],
                "vsetkyZnamky": [
                    {
                        "udalostid": str(child_id),
                        "datum": "2026-12-14 08:00:00",
                        "data": "5",
                    }
                ],
                "vsetkyUdalosti": {
                    "edupage": {
                        str(child_id): {
                            "p_meno": f"foreign-grade-{child_id}",
                            "PredmetID": "1",
                            "p_typ_udalosti": "1",
                            "p_vaha": "20",
                        }
                    }
                },
            }
        )
        + ");\r\n\t\t});\r\n\t\t</script>"
    )


def _parent_wrapper():
    api = SdkEdupage()
    api.is_logged_in = True
    api.subdomain = SCHOOL
    api.username = "synthetic-parent"
    api.data = {"userid": "synthetic-parent-Rodic"}
    wrapper = Wrapper.__new__(Wrapper)
    wrapper.hass = _FakeHass()
    wrapper.api = api
    wrapper.sessionid = "synthetic-session"
    wrapper.verify_server_marker = False
    wrapper.grades_attributable = True
    return wrapper


async def test_parent_sibling_switch_withholds_grades_and_updates_other_data():
    """A sibling grade response is never fetched for the configured child."""
    wrapper = _parent_wrapper()
    with requests_mock.Mocker(session=wrapper.api.session) as http:
        http.get(f"https://{SCHOOL}.edupage.org/portal/", text=_account_page())
        http.get(f"https://{SCHOOL}.edupage.org/login/switchchild", text="OK")
        http.get(
            f"https://{SCHOOL}.edupage.org/user",
            response_list=[
                {"text": _user_page(CHILD_ID)},
                {"text": _user_page(SIBLING_ID)},
            ],
        )
        http.get(
            f"https://{SCHOOL}.edupage.org/znamky/",
            text=_grade_page(SIBLING_ID),
        )

        student = wrapper._select_student_context(CHILD_ID, SCHOOL)
        assert student.person_id == CHILD_ID
        assert wrapper.grades_attributable is False

        wrapper.get_classes = AsyncMock(return_value=[])
        wrapper.get_subjects = AsyncMock(return_value=["Maths"])
        wrapper.get_notifications = AsyncMock(side_effect=[["update-1"], ["update-2"]])
        wrapper.get_timetable = AsyncMock(return_value=[])
        wrapper.get_meals = AsyncMock(return_value=None)
        wrapper.get_timetable_changes = AsyncMock(return_value=[])
        wrapper.get_missing_teachers = AsyncMock(return_value=[])
        wrapper.get_next_ringing_time = AsyncMock(return_value=None)

        first = await _collect_data(wrapper, student, student.name)

        sibling = wrapper._select_student_context(SIBLING_ID, SCHOOL)
        assert sibling.person_id == SIBLING_ID
        assert wrapper.grades_attributable is False
        second = await _collect_data(wrapper, sibling, sibling.name)

        assert not any("/znamky/" in request.url for request in http.request_history)

    assert first["grades_attributable"] is False
    assert first["grades"] == []
    assert first["text_grades"] == []
    assert first["grades_per_term"] == {}
    assert first["data_ok"]["grades"] is False
    assert first["data_ok"]["text_grades"] is False
    assert first["data_ok"]["grades_per_term"] is False
    assert first["data_ok"]["school_year"] is False
    assert first["data_ok"]["subjects"] is True
    assert first["data_ok"]["notifications"] is True
    assert first["notifications"] == ["update-1"]
    assert second["notifications"] == ["update-2"]
    assert second["grades_attributable"] is False


class _Grade:
    def __init__(self, value, title="foreign-grade"):
        self.grade_n = value
        self.subject_id = 1
        self.subject_name = "Maths"
        self.title = title
        self.date = datetime(2026, 12, 14, 8, 0)
        self.max_points = None
        self.importance = None
        self.class_grade_avg = None
        self.percent = None
        self.comment = "foreign-comment"
        self.teacher = None


def _withheld_data(grades, text_grades):
    return {
        "student": {"id": CHILD_ID, "name": "Synthetic Child"},
        "grades": grades,
        "grades_attributable": False,
        "text_grades": text_grades,
        "grades_per_term": {"first": grades, "second": grades},
        "school_year": 2026,
        "data_ok": {
            "grades": True,
            "text_grades": True,
            "grades_per_term": True,
            "school_year": True,
        },
    }


def _coordinator(hass, data):
    coordinator = DataUpdateCoordinator(
        hass,
        logging.getLogger("test"),
        name="test",
        config_entry=None,
    )
    coordinator.data = data
    coordinator.last_update_success = True
    return coordinator


def test_parent_grade_sensors_are_unavailable_and_hide_old_values(hass):
    """Grades, text assessments and averages expose no foreign/restored values."""
    foreign_grade = _Grade(5, title="foreign-grade-43")
    foreign_text = SimpleNamespace(
        grade_id=9043,
        comment="foreign-assessment-43",
        grade_type="praise",
        date=datetime(2026, 12, 14, 8, 0),
        subject_id=1,
        subject_name="Maths",
    )
    coordinator = _coordinator(
        hass, _withheld_data([foreign_grade], [foreign_text])
    )
    subject = EduPageSubjectSensor(
        coordinator, CHILD_ID, "Synthetic Child", "Maths", 1, [foreign_grade]
    )
    average = EduPageTermAverageSensor(coordinator, CHILD_ID, "Synthetic Child", "first")
    assessments = EduPageTextAssessmentSensor(coordinator, CHILD_ID, "Synthetic Child")

    restored = State(
        "sensor.example",
        "2",
        {
            "grade_1_grade_n": "5",
            "grade_1_title": "old-grade",
            "latest": {"text": "old-assessment"},
            "assessments": [{"text": "old-assessment"}],
            "assessments_count": 1,
        },
    )
    for entity in (subject, average, assessments):
        entity._apply_restored(restored)
        assert entity.available is False
        assert entity.state is None
        attrs = entity.extra_state_attributes
        assert attrs == {"data_stale": True}
        serialized = json.dumps(attrs, default=str)
        assert "foreign-grade" not in serialized
        assert "foreign-assessment" not in serialized
        assert "old-grade" not in serialized
        assert "old-assessment" not in serialized

    # Other sections keep updating while grade sections stay unavailable.
    coordinator.data = {
        **_withheld_data([foreign_grade], [foreign_text]),
        "notifications": [SimpleNamespace(event_id=1, event_type="homework",
                                          text="new-homework",
                                          timestamp=datetime(2026, 12, 14, 9, 0),
                                          additional_data={})],
    }
    from custom_components.homeassistantedupage.sensor import (
        EduPageNotificationSensor,
    )

    notifications = EduPageNotificationSensor(
        coordinator, CHILD_ID, "Synthetic Child", []
    )
    assert notifications.state == 1
    assert notifications.available is True
    assert subject.available is False
    assert subject.state is None
    assert average.available is False
    assert average.state is None
    assert assessments.available is False
    assert assessments.state is None


def test_parent_grade_event_enrichment_is_withheld(hass):
    """Timeline events keep working without attaching withheld grade values."""
    from custom_components.homeassistantedupage.event import EduPageEventEntity

    coordinator = _coordinator(hass, _withheld_data([_Grade("5", "foreign-grade-43")], []))
    entity = EduPageEventEntity(coordinator, CHILD_ID, "Synthetic Child")
    event = SimpleNamespace(event_id=43, additional_data={})

    assert entity._grade_for_event(event) is None


async def test_student_account_keeps_grade_sections():
    """Direct student accounts still fetch and publish their own grades."""
    edupage = MagicMock()
    edupage.grades_attributable = True
    edupage.get_grades = AsyncMock(return_value=[_Grade("1")])
    edupage.get_text_grades = AsyncMock(return_value=[])
    edupage.get_subjects = AsyncMock(return_value=[])
    edupage.get_notifications = AsyncMock(return_value=[])
    edupage.get_timetable = AsyncMock(return_value=[])
    edupage.get_meals = AsyncMock(return_value=None)
    edupage.get_timetable_changes = AsyncMock(return_value=[])
    edupage.get_missing_teachers = AsyncMock(return_value=[])
    edupage.get_next_ringing_time = AsyncMock(return_value=None)
    edupage.get_school_year = AsyncMock(return_value=2026)
    edupage.get_grades_for_term = AsyncMock(return_value=[])

    data = await _collect_data(
        edupage, SimpleNamespace(person_id=1, name="Student"), "Student"
    )

    assert data["grades_attributable"] is True
    assert data["data_ok"]["grades"] is True
    assert data["grades"][0].grade_n == "1"
    edupage.get_grades.assert_awaited_once()
