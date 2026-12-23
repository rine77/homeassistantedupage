"""Tests for the EduPage config flow (with and without 2FA) and reauth.

Uses pytest-homeassistant-custom-component helpers. The edupage_api calls are
mocked so no live network or credentials are required.
"""

from unittest.mock import AsyncMock, MagicMock, patch
from types import SimpleNamespace
from custom_components.homeassistantedupage import _async_update_listener
from custom_components.homeassistantedupage import const as edupage_const
from custom_components.homeassistantedupage.config_flow import EdupageConfigFlow

import pytest
import voluptuous as vol

from inspect import signature
from homeassistant import config_entries, data_entry_flow
from homeassistant.core import HomeAssistant
from edupage_api.exceptions import NotParentException

from custom_components.homeassistantedupage.const import (
    CONF_EXPERIMENTAL_HOMEWORK_SOURCE,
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

def _subject(subject_id: int, name: str):
    return SimpleNamespace(subject_id=subject_id, name=name)


def _coordinator_with_subjects(hass: HomeAssistant, entry_id: str, subjects):
    coordinator = MagicMock()
    coordinator.data = {"subjects": subjects}
    hass.data[DOMAIN][entry_id] = coordinator
    return coordinator


async def _options_menu(hass: HomeAssistant, entry_id: str):
    result = await hass.config_entries.options.async_init(entry_id)
    assert result["type"] is data_entry_flow.FlowResultType.MENU
    assert result["step_id"] == "init"
    return result


async def _open_options_step(hass: HomeAssistant, entry_id: str, step: str):
    menu = await _options_menu(hass, entry_id)
    result = await hass.config_entries.options.async_configure(
        menu["flow_id"], {"next_step_id": step}
    )
    assert result["type"] is data_entry_flow.FlowResultType.FORM
    assert result["step_id"] == step
    return result


async def test_options_menu_offers_general_settings_and_subjects(
        hass: HomeAssistant,
        config_entry,
):
    """The options dialog starts with the two configuration areas."""
    menu = await _options_menu(hass, config_entry.entry_id)

    assert menu["menu_options"] == ["general", "subjects"]


def test_options_flow_is_constructed_with_config_entry(config_entry):
    """HA 2023.11 only exposes config_entry via OptionsFlowWithConfigEntry."""
    flow = EdupageConfigFlow.async_get_options_flow(config_entry)

    assert isinstance(flow, config_entries.OptionsFlowWithConfigEntry)
    assert flow._config_entry is config_entry


async def test_options_general_defaults_timetable_days_and_canteen(
        hass: HomeAssistant,
        config_entry,
):
    """General settings keep their existing defaults."""
    _coordinator_with_subjects(hass, config_entry.entry_id, [])

    result = await _open_options_step(
        hass, config_entry.entry_id, "general"
    )
    validated = result["data_schema"]({})

    assert validated[CONF_TIMETABLE_DAYS] == 14
    assert validated[CONF_FETCH_CANTEEN] is True
    assert validated[CONF_EXPERIMENTAL_HOMEWORK_SOURCE] is False
    assert CONF_SUBJECT_IDS not in validated


async def test_options_general_stores_timetable_days_and_canteen(
        hass: HomeAssistant,
        config_entry,
):
    """Timetable horizon and canteen fetching are stored in options."""
    _coordinator_with_subjects(hass, config_entry.entry_id, [])

    result = await _open_options_step(
        hass, config_entry.entry_id, "general"
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_TIMETABLE_DAYS: 21, CONF_FETCH_CANTEEN: False},
    )

    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    assert config_entry.options == {
        CONF_TIMETABLE_DAYS: 21,
        CONF_FETCH_CANTEEN: False,
    }


async def test_options_general_stores_and_removes_experimental_flag(
        hass: HomeAssistant,
        config_entry,
):
    """The field-test flag is opt-in and removed when switched off."""
    _coordinator_with_subjects(hass, config_entry.entry_id, [])

    result = await _open_options_step(
        hass, config_entry.entry_id, "general"
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_TIMETABLE_DAYS: 14,
            CONF_FETCH_CANTEEN: True,
            CONF_EXPERIMENTAL_HOMEWORK_SOURCE: True,
        },
    )
    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    assert config_entry.options[CONF_EXPERIMENTAL_HOMEWORK_SOURCE] is True

    result = await _open_options_step(
        hass, config_entry.entry_id, "general"
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_TIMETABLE_DAYS: 14,
            CONF_FETCH_CANTEEN: True,
            CONF_EXPERIMENTAL_HOMEWORK_SOURCE: False,
        },
    )
    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    assert CONF_EXPERIMENTAL_HOMEWORK_SOURCE not in config_entry.options


async def test_options_general_preserves_subject_ids_and_unrelated_options(
        hass: HomeAssistant,
        config_entry,
):
    """General settings only replace their own two keys."""
    hass.config_entries.async_update_entry(
        config_entry,
        options={
            CONF_SUBJECT_IDS: ["1", "2"],
            CONF_TIMETABLE_DAYS: 14,
            CONF_FETCH_CANTEEN: True,
            "unrelated": {"nested": [1]},
        },
    )
    _coordinator_with_subjects(hass, config_entry.entry_id, [])

    result = await _open_options_step(
        hass, config_entry.entry_id, "general"
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_TIMETABLE_DAYS: 21, CONF_FETCH_CANTEEN: False},
    )

    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    assert config_entry.options == {
        CONF_SUBJECT_IDS: ["1", "2"],
        CONF_TIMETABLE_DAYS: 21,
        CONF_FETCH_CANTEEN: False,
        "unrelated": {"nested": [1]},
    }


async def test_options_general_preserves_explicit_empty_subject_selection(
        hass: HomeAssistant,
        config_entry,
):
    """An explicitly empty subject selection survives general edits."""
    hass.config_entries.async_update_entry(
        config_entry, options={CONF_SUBJECT_IDS: []}
    )
    _coordinator_with_subjects(
        hass, config_entry.entry_id, [_subject(1, "Mathematics")]
    )

    result = await _open_options_step(
        hass, config_entry.entry_id, "general"
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_TIMETABLE_DAYS: 7, CONF_FETCH_CANTEEN: True},
    )

    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    assert config_entry.options == {
        CONF_SUBJECT_IDS: [],
        CONF_TIMETABLE_DAYS: 7,
        CONF_FETCH_CANTEEN: True,
    }


async def test_options_general_never_overwrites_subject_ids_when_subjects_recover(
        hass: HomeAssistant,
        config_entry,
):
    """Subjects appearing while the general dialog is open change nothing."""
    hass.config_entries.async_update_entry(
        config_entry, options={CONF_SUBJECT_IDS: ["1", "2"]}
    )
    coordinator = _coordinator_with_subjects(hass, config_entry.entry_id, [])

    result = await _open_options_step(
        hass, config_entry.entry_id, "general"
    )
    coordinator.data = {
        "subjects": [
            _subject(1, "Mathematics"),
            _subject(2, "English"),
        ]
    }
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_TIMETABLE_DAYS: 21, CONF_FETCH_CANTEEN: False},
    )

    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    assert config_entry.options == {
        CONF_SUBJECT_IDS: ["1", "2"],
        CONF_TIMETABLE_DAYS: 21,
        CONF_FETCH_CANTEEN: False,
    }


async def test_options_general_validates_timetable_days_range(
        hass: HomeAssistant,
        config_entry,
):
    """The timetable horizon must stay between 1 and 28 days."""
    _coordinator_with_subjects(hass, config_entry.entry_id, [])

    result = await _open_options_step(
        hass, config_entry.entry_id, "general"
    )
    schema = result["data_schema"]

    with pytest.raises(vol.Invalid):
        schema({CONF_TIMETABLE_DAYS: 0})
    with pytest.raises(vol.Invalid):
        schema({CONF_TIMETABLE_DAYS: 29})
    assert schema({CONF_TIMETABLE_DAYS: 1})[CONF_TIMETABLE_DAYS] == 1
    assert schema({CONF_TIMETABLE_DAYS: 28})[CONF_TIMETABLE_DAYS] == 28


async def test_options_subjects_default_to_all_available_subjects(
        hass: HomeAssistant,
        config_entry,
):
    """Existing entries default to all currently available subjects."""
    _coordinator_with_subjects(
        hass,
        config_entry.entry_id,
        [_subject(1, "Mathematics"), _subject(2, "English")],
    )

    result = await _open_options_step(
        hass, config_entry.entry_id, "subjects"
    )
    validated = result["data_schema"]({})

    assert set(validated[CONF_SUBJECT_IDS]) == {"1", "2"}
    assert CONF_TIMETABLE_DAYS not in validated


async def test_options_subjects_store_selected_subjects(
        hass: HomeAssistant,
        config_entry,
):
    """The selected subject IDs are stored in the config entry options."""
    _coordinator_with_subjects(
        hass,
        config_entry.entry_id,
        [_subject(1, "Mathematics"), _subject(2, "English")],
    )

    result = await _open_options_step(
        hass, config_entry.entry_id, "subjects"
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_SUBJECT_IDS: ["2"]},
    )

    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    assert config_entry.options == {CONF_SUBJECT_IDS: ["2"]}


async def test_options_subjects_allow_empty_selection(
        hass: HomeAssistant,
        config_entry,
):
    """Users may disable all per-subject grade sensors."""
    _coordinator_with_subjects(
        hass, config_entry.entry_id, [_subject(1, "Mathematics")]
    )

    result = await _open_options_step(
        hass, config_entry.entry_id, "subjects"
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_SUBJECT_IDS: []},
    )

    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    assert config_entry.options == {CONF_SUBJECT_IDS: []}


async def test_options_subjects_keep_dynamic_behaviour_when_default_unchanged(
        hass: HomeAssistant,
        config_entry,
):
    """Saving the prefilled default keeps the dynamic all-subjects mode."""
    _coordinator_with_subjects(
        hass,
        config_entry.entry_id,
        [_subject(1, "Mathematics"), _subject(2, "English")],
    )

    result = await _open_options_step(
        hass, config_entry.entry_id, "subjects"
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_SUBJECT_IDS: ["1", "2"]},
    )

    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    assert CONF_SUBJECT_IDS not in config_entry.options


async def test_options_subjects_write_selection_when_changed_without_existing_selection(
        hass: HomeAssistant,
        config_entry,
):
    """Any deviation from the prefilled default becomes an explicit selection."""
    _coordinator_with_subjects(
        hass,
        config_entry.entry_id,
        [_subject(1, "Mathematics"), _subject(2, "English")],
    )

    result = await _open_options_step(
        hass, config_entry.entry_id, "subjects"
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_SUBJECT_IDS: ["2"]},
    )

    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    assert config_entry.options == {CONF_SUBJECT_IDS: ["2"]}


async def test_options_subjects_keep_selection_when_no_subjects_offered(
        hass: HomeAssistant,
        config_entry,
):
    """An empty subject list must not erase a saved selection."""
    hass.config_entries.async_update_entry(
        config_entry, options={CONF_SUBJECT_IDS: ["2"]}
    )
    _coordinator_with_subjects(hass, config_entry.entry_id, [])

    result = await _open_options_step(
        hass, config_entry.entry_id, "subjects"
    )
    validated = result["data_schema"]({})
    assert CONF_SUBJECT_IDS not in validated
    assert edupage_const.CONF_NO_SUBJECT_SENSORS not in validated

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {}
    )

    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    assert config_entry.options == {CONF_SUBJECT_IDS: ["2"]}


async def test_options_subjects_keep_dynamic_behaviour_with_empty_offer(
        hass: HomeAssistant,
        config_entry,
):
    """With nothing offered and no saved selection, the default stays dynamic."""
    _coordinator_with_subjects(hass, config_entry.entry_id, [])

    result = await _open_options_step(
        hass, config_entry.entry_id, "subjects"
    )
    validated = result["data_schema"]({})
    assert CONF_SUBJECT_IDS not in validated
    assert validated[edupage_const.CONF_NO_SUBJECT_SENSORS] is False

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], validated
    )

    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    assert CONF_SUBJECT_IDS not in config_entry.options


async def test_options_subjects_allow_explicit_empty_selection_with_empty_offer(
        hass: HomeAssistant,
        config_entry,
):
    """An explicitly requested empty selection is possible even with no offer."""
    _coordinator_with_subjects(hass, config_entry.entry_id, [])

    result = await _open_options_step(
        hass, config_entry.entry_id, "subjects"
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {edupage_const.CONF_NO_SUBJECT_SENSORS: True},
    )

    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    assert config_entry.options == {CONF_SUBJECT_IDS: []}


async def test_options_subjects_preserve_temporarily_missing_subject(
        hass: HomeAssistant,
        config_entry,
):
    """A subject absent from the current list keeps its saved selection."""
    hass.config_entries.async_update_entry(
        config_entry, options={CONF_SUBJECT_IDS: ["1", "2"]}
    )
    _coordinator_with_subjects(
        hass, config_entry.entry_id, [_subject(1, "Mathematics")]
    )

    result = await _open_options_step(
        hass, config_entry.entry_id, "subjects"
    )
    validated = result["data_schema"]({})
    assert set(validated[CONF_SUBJECT_IDS]) == {"1"}

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_SUBJECT_IDS: ["1"]},
    )

    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    assert config_entry.options[CONF_SUBJECT_IDS] == ["1", "2"]


async def test_options_subjects_keep_preserved_selection_when_subject_returns(
        hass: HomeAssistant,
        config_entry,
):
    """A missing subject returning while the dialog is open changes nothing."""
    hass.config_entries.async_update_entry(
        config_entry, options={CONF_SUBJECT_IDS: ["1", "2"]}
    )
    coordinator = _coordinator_with_subjects(
        hass, config_entry.entry_id, [_subject(1, "Mathematics")]
    )

    result = await _open_options_step(
        hass, config_entry.entry_id, "subjects"
    )
    coordinator.data = {
        "subjects": [
            _subject(1, "Mathematics"),
            _subject(2, "English"),
        ]
    }
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_SUBJECT_IDS: ["1"]},
    )

    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    assert config_entry.options[CONF_SUBJECT_IDS] == ["1", "2"]


async def test_options_subjects_remove_explicitly_deselected_subject(
        hass: HomeAssistant,
        config_entry,
):
    """A currently offered subject can still be deselected explicitly."""
    hass.config_entries.async_update_entry(
        config_entry, options={CONF_SUBJECT_IDS: ["1", "2"]}
    )
    _coordinator_with_subjects(
        hass,
        config_entry.entry_id,
        [_subject(1, "Mathematics"), _subject(2, "English")],
    )

    result = await _open_options_step(
        hass, config_entry.entry_id, "subjects"
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_SUBJECT_IDS: ["1"]},
    )

    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    assert config_entry.options[CONF_SUBJECT_IDS] == ["1"]


async def test_options_subjects_keep_deselection_when_source_empties(
        hass: HomeAssistant,
        config_entry,
):
    """A visible deselection is kept even if the source empties before saving."""
    hass.config_entries.async_update_entry(
        config_entry, options={CONF_SUBJECT_IDS: ["1", "2"]}
    )
    coordinator = _coordinator_with_subjects(
        hass,
        config_entry.entry_id,
        [_subject(1, "Mathematics"), _subject(2, "English")],
    )

    result = await _open_options_step(
        hass, config_entry.entry_id, "subjects"
    )
    assert set(result["data_schema"]({})[CONF_SUBJECT_IDS]) == {"1", "2"}

    coordinator.data = {"subjects": []}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_SUBJECT_IDS: ["1"]},
    )

    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    assert config_entry.options[CONF_SUBJECT_IDS] == ["1"]


async def test_options_subjects_keep_snapshot_after_validation_error(
        hass: HomeAssistant,
        config_entry,
):
    """A rejected submission keeps the offer captured when the form opened."""
    hass.config_entries.async_update_entry(
        config_entry, options={CONF_SUBJECT_IDS: ["1"]}
    )
    coordinator = _coordinator_with_subjects(
        hass,
        config_entry.entry_id,
        [_subject(1, "Mathematics"), _subject(2, "English")],
    )

    result = await _open_options_step(
        hass, config_entry.entry_id, "subjects"
    )
    coordinator.data = {"subjects": [_subject(3, "History")]}

    with pytest.raises(vol.Invalid):
        await hass.config_entries.options.async_configure(
            result["flow_id"],
            {CONF_SUBJECT_IDS: ["9"]},
        )

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_SUBJECT_IDS: ["2"]},
    )

    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    assert config_entry.options[CONF_SUBJECT_IDS] == ["2"]


async def test_options_subjects_snapshot_ignores_newly_offered_subjects(
        hass: HomeAssistant,
        config_entry,
):
    """A subject appearing after opening is not part of the frozen offer."""
    _coordinator_with_subjects(
        hass, config_entry.entry_id, [_subject(1, "Mathematics")]
    )

    result = await _open_options_step(
        hass, config_entry.entry_id, "subjects"
    )
    coordinator = hass.data[DOMAIN][config_entry.entry_id]
    coordinator.data = {
        "subjects": [
            _subject(1, "Mathematics"),
            _subject(2, "English"),
        ]
    }

    with pytest.raises(vol.Invalid):
        await hass.config_entries.options.async_configure(
            result["flow_id"],
            {CONF_SUBJECT_IDS: ["2"]},
        )

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_SUBJECT_IDS: ["1"]},
    )

    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    assert CONF_SUBJECT_IDS not in config_entry.options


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