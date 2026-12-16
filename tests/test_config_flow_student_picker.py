"""Config-flow student picker: only the account's own children may be offered.

The picker asked ``api.get_students()``, which is the DBI student list
("students in your class"). For a parent account that list is a *class* roster,
while the child-context verification resolves the chosen id against
``api.get_children()``. Both sets are not the same, so a classmate could be
offered and selected; setup then rejects it *before* the child switch with
"Unable to establish the configured EduPage child context". That is a different
message and a different place than the failure reported after a switch
("Unable to verify the configured EduPage child context"), so this picker
contract is tracked on its own.

These tests pin the picker contract, independent of #185:

* own children of the configured school are selectable,
* a classmate is not,
* a single (student) account keeps working through ``get_students()``,
* children of a *different* school are not selectable.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from homeassistant import config_entries, data_entry_flow

from custom_components.homeassistantedupage.const import DOMAIN
from edupage_api.exceptions import NotParentException, RequestError

SUBDOMAIN = "demo"
CHILD_A = 4242
CHILD_B = 4711
CLASSMATE = 9001
OTHER_SCHOOL_CHILD = 5555


def _entry_data():
    return {"username": "user", "password": "pw", "subdomain": SUBDOMAIN}


def _account(person_id, name, subdomain=SUBDOMAIN):
    return SimpleNamespace(person_id=person_id, name=name, subdomain=subdomain)


def _api(students, children=None):
    api = MagicMock()
    api.is_logged_in = True
    api.login.return_value = None
    api.session.cookies.get_dict.return_value = {"PHPSESSID": "phpsess_123"}
    api.get_students.return_value = students
    if children is None:
        api.get_children.side_effect = NotParentException()
    else:
        api.get_children.return_value = children
    return api


def _picked_ids(result):
    schema = result["data_schema"].schema
    key = next(k for k in schema if getattr(k, "schema", None) == "student")
    return set(schema[key].container)


async def _run_picker(hass, api):
    with patch(
        "custom_components.homeassistantedupage.config_flow.Edupage",
        return_value=api,
    ):
        init = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        return await hass.config_entries.flow.async_configure(
            init["flow_id"], user_input=_entry_data()
        )


async def test_picker_offers_only_the_accounts_own_children(hass):
    """A classmate from the class roster must not be selectable."""
    api = _api(
        students=[
            _account(CHILD_A, "Child A"),
            _account(CHILD_B, "Child B"),
            _account(CLASSMATE, "Classmate"),
        ],
        children=[
            _account(CHILD_A, "Child A"),
            _account(CHILD_B, "Child B"),
        ],
    )
    result = await _run_picker(hass, api)

    assert result["type"] is data_entry_flow.FlowResultType.FORM
    assert result["step_id"] == "select_student"
    assert _picked_ids(result) == {CHILD_A, CHILD_B}


async def test_picker_keeps_single_accounts_working(hass):
    """A student account has no children; the roster source stays valid."""
    api = _api(students=[_account(CLASSMATE, "Only Student")])
    result = await _run_picker(hass, api)

    assert result["step_id"] == "select_student"
    assert _picked_ids(result) == {CLASSMATE}


async def test_picker_excludes_children_of_other_schools(hass):
    """Children of another school belong to a different config entry."""
    api = _api(
        students=[
            _account(CHILD_A, "Child A"),
            _account(OTHER_SCHOOL_CHILD, "Other school child", "other"),
            _account(CLASSMATE, "Classmate"),
        ],
        children=[
            _account(CHILD_A, "Child A"),
            _account(OTHER_SCHOOL_CHILD, "Other school child", "other"),
        ],
    )
    result = await _run_picker(hass, api)

    assert result["step_id"] == "select_student"
    assert _picked_ids(result) == {CHILD_A}


async def test_picker_does_not_fall_back_to_the_roster_on_empty_children(hass):
    """An empty child list aborts; it must never show the class roster."""
    api = _api(
        students=[_account(CLASSMATE, "Classmate")],
        children=[],
    )
    result = await _run_picker(hass, api)

    assert result["type"] is data_entry_flow.FlowResultType.ABORT
    assert result["reason"] == "no_students_found"


async def test_picker_does_not_fall_back_to_the_roster_on_child_error(hass):
    """A failing child lookup aborts instead of offering the class roster."""
    api = _api(students=[_account(CLASSMATE, "Classmate")], children=[])
    api.get_children.side_effect = RequestError("boom")
    result = await _run_picker(hass, api)

    assert result["type"] is data_entry_flow.FlowResultType.ABORT
    assert result["reason"] == "cannot_connect"
