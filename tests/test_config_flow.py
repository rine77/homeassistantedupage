"""Tests for the EduPage config flow (with and without 2FA) and reauth.

Uses pytest-homeassistant-custom-component helpers. The edupage_api calls are
mocked so no live network or credentials are required.
"""

from unittest.mock import AsyncMock, MagicMock, patch
from types import SimpleNamespace
from custom_components.homeassistantedupage import _async_update_listener

import pytest
import voluptuous as vol

from inspect import signature
from homeassistant import config_entries, data_entry_flow
from homeassistant.core import HomeAssistant
from edupage_api.exceptions import NotParentException

from custom_components.homeassistantedupage.const import (
    CONF_FETCH_CANTEEN,
    CONF_PHPSESSID,
    CONF_STUDENT_ID,
    CONF_STUDENT_NAME,
    CONF_SUBDOMAIN,
    CONF_SUBJECT_IDS,
    CONF_TIMETABLE_DAYS,
    DOMAIN,
)


def _entry_data():
    # The initial (user) step input: the user types username/password/subdomain.
    return {
        "username": "user",
        "password": "pw",
        "subdomain": "mshviezdoslavova1",
    }


def _stored_entry_data():
    # The persisted config-entry data: no password is stored, only the
    # account identity and the session.
    return {
        "username": "user",
        "subdomain": "mshviezdoslavova1",
    }


def _student():
    s = MagicMock()
    s.person_id = 123
    s.name = "Max Kovaľ"
    return [s]


def _api_logged_in():
    api = MagicMock()
    api.is_logged_in = True
    api.login.return_value = None  # no 2FA required
    api.session.cookies.get_dict.return_value = {"PHPSESSID": "phpsess_123"}
    api.get_students.return_value = _student()
    # A student account has no children: the picker falls back to the roster.
    api.get_children.side_effect = NotParentException()
    return api


def _fake_reload_result(self, _entry, data_updates=None, reason=None):
    """Patch target for async_update_reload_and_abort: return a real abort."""
    return self.async_abort(reason=reason)


@pytest.fixture
async def config_entry(hass):
    """A config entry holding a stored (password-free) session, registered on hass.

    Uses the public config_entries.async_add API (with setup stubbed out for the
    whole test) so the entry is registered without depending on a plugin-specific
    mock_config_entry fixture or on Home Assistant's private _entries internals.
    """
    entry = config_entries.ConfigEntry(
        version=1,
        minor_version=1,
        domain=DOMAIN,
        title="Edupage (Max Kovaľ)",
        data={
            **_stored_entry_data(),
            CONF_PHPSESSID: "old",
            CONF_STUDENT_ID: 123,
            CONF_STUDENT_NAME: "Max Kovaľ",
        },
        source="user",
        entry_id="test_entry",
        unique_id="test_unique_id",
        discovery_keys=set(),
        **(
            {"subentries_data": {}}
            if "subentries_data" in signature(config_entries.ConfigEntry).parameters
            else {}
        ),
        options={},
    )
    hass.data.setdefault(DOMAIN, {})
    with patch(
        "homeassistant.config_entries.ConfigEntries.async_setup",
        return_value=AsyncMock(return_value=True),
    ):
        await hass.config_entries.async_add(entry)
        # Keep the patch active while the test runs so the background task
        # triggered by async_add does not attempt a real integration setup.
        yield entry


async def test_async_step_user_without_2fa(hass: HomeAssistant):
    """A normal login (no 2FA) advances to the student-selection step."""
    api = _api_logged_in()

    with patch(
        "custom_components.homeassistantedupage.config_flow.Edupage",
        return_value=api,
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], user_input=_entry_data()
        )

    assert result["step_id"] == "select_student"
    assert result["type"] is data_entry_flow.FlowResultType.FORM


async def test_async_step_user_with_2fa(hass: HomeAssistant):
    """When 2FA is required the flow asks for the confirmation code first."""
    api = MagicMock()
    second_factor = MagicMock()
    second_factor.finish_with_code = AsyncMock(return_value=None)
    api.is_logged_in = False
    api.login.return_value = second_factor

    with patch(
        "custom_components.homeassistantedupage.config_flow.Edupage",
        return_value=api,
    ):
        init = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result = await hass.config_entries.flow.async_configure(
            init["flow_id"], user_input=_entry_data()
        )

    # api.login returned a second-factor object -> two_factor step is shown.
    assert result["step_id"] == "two_factor"
    assert result["type"] is data_entry_flow.FlowResultType.FORM


async def test_reauth_success_aborts_and_reloads_entry(hass: HomeAssistant, config_entry):
    """Reauthentication prompts for the password, updates the PHPSESSID and reloads."""
    entry_id = config_entry.entry_id
    hass.data.setdefault(DOMAIN, {})

    api = _api_logged_in()

    recorded = {}

    def _fake_reload(self, _entry, data_updates=None, reason=None):
        # Capture the exact arguments so we can assert the update+reload path.
        recorded["entry_id"] = _entry.entry_id
        recorded["data_updates"] = data_updates
        recorded["reason"] = reason
        return self.async_abort(reason=reason)

    with patch(
        "custom_components.homeassistantedupage.config_flow.Edupage",
        return_value=api,
    ), patch(
        "homeassistant.config_entries.ConfigFlow.async_update_reload_and_abort",
        _fake_reload,
    ):
        init = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_REAUTH, "entry_id": entry_id},
        )
        # The stored password is not used: the user is prompted to re-enter it.
        assert init["type"] is data_entry_flow.FlowResultType.FORM
        assert init["step_id"] == "reconfigure"
        result = await hass.config_entries.flow.async_configure(
            init["flow_id"],
            user_input={
                "username": "user",
                "password": "pw",
                "subdomain": "mshviezdoslavova1",
            },
        )

    assert result["type"] is data_entry_flow.FlowResultType.ABORT
    # A valid session produces the success reason.
    assert result["reason"] == "reauth_successful"
    # The reload-and-abort path was actually invoked.
    assert recorded == {
        "entry_id": entry_id,
        "data_updates": {CONF_PHPSESSID: "phpsess_123"},
        "reason": "reauth_successful",
    }


async def test_reconfigure_uses_reload(hass: HomeAssistant, config_entry):
    """Reconfiguration prompts for the password and ends in a reload."""
    entry_id = config_entry.entry_id
    hass.data.setdefault(DOMAIN, {})

    api = _api_logged_in()

    with patch(
        "custom_components.homeassistantedupage.config_flow.Edupage",
        return_value=api,
    ), patch(
        "homeassistant.config_entries.ConfigFlow.async_update_reload_and_abort",
        _fake_reload_result,
    ):
        init = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": entry_id},
        )
        # The reconfigure flow also asks the user to re-enter the password.
        assert init["step_id"] == "reconfigure"
        result = await hass.config_entries.flow.async_configure(
            init["flow_id"],
            user_input={
                "username": "user",
                "password": "pw",
                "subdomain": "mshviezdoslavova1",
            },
        )

    assert result["type"] is data_entry_flow.FlowResultType.ABORT
    assert result["reason"] == "reconfigured"

async def test_options_flow_defaults_to_all_available_subjects(
        hass: HomeAssistant,
        config_entry,
):
    """Existing entries default to all currently available subjects."""
    maths = SimpleNamespace(subject_id=1, name="Mathematics")
    english = SimpleNamespace(subject_id=2, name="English")
    coordinator = MagicMock()
    coordinator.data = {"subjects": [maths, english]}
    hass.data[DOMAIN][config_entry.entry_id] = coordinator

    result = await hass.config_entries.options.async_init(
        config_entry.entry_id
    )

    assert result["type"] is data_entry_flow.FlowResultType.FORM
    assert result["step_id"] == "init"

    validated = result["data_schema"]({})
    assert set(validated[CONF_SUBJECT_IDS]) == {"1", "2"}


async def test_options_flow_stores_selected_subjects(
        hass: HomeAssistant,
        config_entry,
):
    """The selected subject IDs are stored in the config entry options."""
    maths = SimpleNamespace(subject_id=1, name="Mathematics")
    english = SimpleNamespace(subject_id=2, name="English")
    coordinator = MagicMock()
    coordinator.data = {"subjects": [maths, english]}
    hass.data[DOMAIN][config_entry.entry_id] = coordinator

    result = await hass.config_entries.options.async_init(
        config_entry.entry_id
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_SUBJECT_IDS: ["2"]},
    )

    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    assert config_entry.options == {
        CONF_SUBJECT_IDS: ["2"],
        CONF_TIMETABLE_DAYS: 14,
        CONF_FETCH_CANTEEN: True,
    }


async def test_options_flow_allows_empty_selection(
        hass: HomeAssistant,
        config_entry,
):
    """Users may disable all per-subject grade sensors."""
    maths = SimpleNamespace(subject_id=1, name="Mathematics")
    coordinator = MagicMock()
    coordinator.data = {"subjects": [maths]}
    hass.data[DOMAIN][config_entry.entry_id] = coordinator

    result = await hass.config_entries.options.async_init(
        config_entry.entry_id
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_SUBJECT_IDS: []},
    )

    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    assert config_entry.options == {
        CONF_SUBJECT_IDS: [],
        CONF_TIMETABLE_DAYS: 14,
        CONF_FETCH_CANTEEN: True,
    }

async def test_options_flow_defaults_timetable_days_and_canteen(
        hass: HomeAssistant,
        config_entry,
):
    """Existing entries keep 14 timetable days and canteen fetching."""
    coordinator = MagicMock()
    coordinator.data = {"subjects": []}
    hass.data[DOMAIN][config_entry.entry_id] = coordinator

    result = await hass.config_entries.options.async_init(
        config_entry.entry_id
    )

    validated = result["data_schema"]({})
    assert validated[CONF_TIMETABLE_DAYS] == 14
    assert validated[CONF_FETCH_CANTEEN] is True


async def test_options_flow_stores_timetable_days_and_canteen(
        hass: HomeAssistant,
        config_entry,
):
    """Timetable horizon and canteen fetching are stored in options."""
    coordinator = MagicMock()
    coordinator.data = {"subjects": []}
    hass.data[DOMAIN][config_entry.entry_id] = coordinator

    result = await hass.config_entries.options.async_init(
        config_entry.entry_id
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_TIMETABLE_DAYS: 21,
            CONF_FETCH_CANTEEN: False,
        },
    )

    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    assert config_entry.options == {
        CONF_TIMETABLE_DAYS: 21,
        CONF_FETCH_CANTEEN: False,
    }


async def test_options_flow_validates_timetable_days_range(
        hass: HomeAssistant,
        config_entry,
):
    """The timetable horizon must stay between 1 and 28 days."""
    coordinator = MagicMock()
    coordinator.data = {"subjects": []}
    hass.data[DOMAIN][config_entry.entry_id] = coordinator

    result = await hass.config_entries.options.async_init(
        config_entry.entry_id
    )
    schema = result["data_schema"]

    with pytest.raises(vol.Invalid):
        schema({CONF_TIMETABLE_DAYS: 0})
    with pytest.raises(vol.Invalid):
        schema({CONF_TIMETABLE_DAYS: 29})
    assert schema({CONF_TIMETABLE_DAYS: 1})[CONF_TIMETABLE_DAYS] == 1
    assert schema({CONF_TIMETABLE_DAYS: 28})[CONF_TIMETABLE_DAYS] == 28


async def test_options_flow_keeps_subject_selection_when_no_subjects_offered(
        hass: HomeAssistant,
        config_entry,
):
    """An empty subject list must not erase a saved selection."""
    hass.config_entries.async_update_entry(
        config_entry, options={CONF_SUBJECT_IDS: ["2"]}
    )
    coordinator = MagicMock()
    coordinator.data = {"subjects": []}
    hass.data[DOMAIN][config_entry.entry_id] = coordinator

    result = await hass.config_entries.options.async_init(
        config_entry.entry_id
    )
    validated = result["data_schema"](
        {CONF_TIMETABLE_DAYS: 21, CONF_FETCH_CANTEEN: False}
    )
    assert CONF_SUBJECT_IDS not in validated

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_TIMETABLE_DAYS: 21, CONF_FETCH_CANTEEN: False},
    )

    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    assert config_entry.options == {
        CONF_SUBJECT_IDS: ["2"],
        CONF_TIMETABLE_DAYS: 21,
        CONF_FETCH_CANTEEN: False,
    }


async def test_options_flow_preserves_temporarily_missing_subject(
        hass: HomeAssistant,
        config_entry,
):
    """A subject absent from the current list keeps its saved selection."""
    hass.config_entries.async_update_entry(
        config_entry, options={CONF_SUBJECT_IDS: ["1", "2"]}
    )
    coordinator = MagicMock()
    coordinator.data = {
        "subjects": [SimpleNamespace(subject_id=1, name="Mathematics")]
    }
    hass.data[DOMAIN][config_entry.entry_id] = coordinator

    result = await hass.config_entries.options.async_init(
        config_entry.entry_id
    )
    validated = result["data_schema"]({})
    assert set(validated[CONF_SUBJECT_IDS]) == {"1"}

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_SUBJECT_IDS: ["1"]},
    )

    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    assert config_entry.options[CONF_SUBJECT_IDS] == ["1", "2"]


async def test_options_flow_removes_explicitly_deselected_subject(
        hass: HomeAssistant,
        config_entry,
):
    """A currently offered subject can still be deselected explicitly."""
    hass.config_entries.async_update_entry(
        config_entry, options={CONF_SUBJECT_IDS: ["1", "2"]}
    )
    coordinator = MagicMock()
    coordinator.data = {
        "subjects": [
            SimpleNamespace(subject_id=1, name="Mathematics"),
            SimpleNamespace(subject_id=2, name="English"),
        ]
    }
    hass.data[DOMAIN][config_entry.entry_id] = coordinator

    result = await hass.config_entries.options.async_init(
        config_entry.entry_id
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_SUBJECT_IDS: ["1"]},
    )

    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    assert config_entry.options[CONF_SUBJECT_IDS] == ["1"]


async def test_options_flow_keeps_selection_when_subjects_appear_after_open(
        hass: HomeAssistant,
        config_entry,
):
    """A hidden field must not start overwriting data when subjects arrive."""
    hass.config_entries.async_update_entry(
        config_entry, options={CONF_SUBJECT_IDS: ["1", "2"]}
    )
    coordinator = MagicMock()
    coordinator.data = {"subjects": []}
    hass.data[DOMAIN][config_entry.entry_id] = coordinator

    result = await hass.config_entries.options.async_init(
        config_entry.entry_id
    )
    assert CONF_SUBJECT_IDS not in result["data_schema"]({})

    coordinator.data = {
        "subjects": [
            SimpleNamespace(subject_id=1, name="Mathematics"),
            SimpleNamespace(subject_id=2, name="English"),
        ]
    }
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_TIMETABLE_DAYS: 14, CONF_FETCH_CANTEEN: True},
    )

    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    assert config_entry.options[CONF_SUBJECT_IDS] == ["1", "2"]


async def test_options_flow_keeps_deselection_when_subject_source_empties(
        hass: HomeAssistant,
        config_entry,
):
    """A visible field keeps the submitted deselection if subjects vanish."""
    hass.config_entries.async_update_entry(
        config_entry, options={CONF_SUBJECT_IDS: ["1", "2"]}
    )
    coordinator = MagicMock()
    coordinator.data = {
        "subjects": [
            SimpleNamespace(subject_id=1, name="Mathematics"),
            SimpleNamespace(subject_id=2, name="English"),
        ]
    }
    hass.data[DOMAIN][config_entry.entry_id] = coordinator

    result = await hass.config_entries.options.async_init(
        config_entry.entry_id
    )
    assert set(result["data_schema"]({})[CONF_SUBJECT_IDS]) == {"1", "2"}

    coordinator.data = {"subjects": []}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_SUBJECT_IDS: ["1"]},
    )

    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    assert config_entry.options[CONF_SUBJECT_IDS] == ["1"]


def _mark_entry_loaded(hass, entry):
    """The listener only acts on an entry that is fully set up."""
    from homeassistant.config_entries import ConfigEntryState

    entry._async_set_state(hass, ConfigEntryState.LOADED, None)


async def test_options_update_listener_reloads_entry(
        hass: HomeAssistant,
        config_entry,
):
    """Changing options reloads the config entry."""
    _mark_entry_loaded(hass, config_entry)
    with patch.object(
            hass.config_entries,
            "async_reload",
            new=AsyncMock(return_value=True),
    ) as reload_mock:
        await _async_update_listener(hass, config_entry)

    reload_mock.assert_awaited_once_with(config_entry.entry_id)

async def test_reauth_triggered_by_entry_opens_a_form(hass: HomeAssistant, config_entry):
    """HA's real reauth path passes the stored entry data as user input.

    The stored data contains no password, so the flow must not read
    ``user_input[CONF_PASSWORD]`` on the first step: it has to show the form.
    """
    from homeassistant import data_entry_flow

    entry_id = config_entry.entry_id
    hass.data.setdefault(DOMAIN, {})
    api = _api_logged_in()

    recorded = {}

    def _fake_reload(self, _entry, data_updates=None, reason=None):
        recorded["data_updates"] = data_updates
        recorded["reason"] = reason
        return self.async_abort(reason=reason)

    with patch(
        "custom_components.homeassistantedupage.config_flow.Edupage",
        return_value=api,
    ), patch(
        "homeassistant.config_entries.ConfigFlow.async_update_reload_and_abort",
        _fake_reload,
    ):
        # This is exactly what the integration does on an expired session.
        config_entry.async_start_reauth(hass)
        await hass.async_block_till_done()

        flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
        assert flows, "no reauth flow was started"
        flow = next(
            item
            for item in flows
            if item["context"].get("source") == config_entries.SOURCE_REAUTH
        )
        assert flow["step_id"] == "reconfigure"

        result = await hass.config_entries.flow.async_configure(
            flow["flow_id"],
            user_input={
                "username": "user",
                "password": "pw",
                "subdomain": "mshviezdoslavova1",
            },
        )

    assert result["type"] is data_entry_flow.FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert recorded["data_updates"] == {CONF_PHPSESSID: "phpsess_123"}
    # The password must never be written into the entry data.
    assert "password" not in (recorded["data_updates"] or {})
