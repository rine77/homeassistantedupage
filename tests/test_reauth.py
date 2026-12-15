"""Tests for the reauthentication trigger when the stored PHPSESSID expires.

``async_setup_entry`` must start a reauthentication flow via
``entry.async_start_reauth()`` — not the nonexistent
``hass.config_entries.async_reauth()`` — in two situations:

* the stored session is found expired during initial setup;
* the stored session expires during a later coordinator refresh.

``async_start_reauth()`` is a ``@callback`` returning ``None`` that schedules its
own task, so it must be **called, not awaited** — awaiting it raises
``TypeError: 'NoneType' object can't be awaited``. These tests therefore use
``Mock`` rather than ``AsyncMock`` and assert on the call, not the await.
"""

from inspect import signature
from unittest.mock import AsyncMock, Mock, patch

from homeassistant import config_entries
from homeassistant.core import HomeAssistant

from custom_components.homeassistantedupage import async_setup_entry
from custom_components.homeassistantedupage.const import (
    CONF_PHPSESSID,
    CONF_STUDENT_ID,
    CONF_STUDENT_NAME,
    DOMAIN,
)
from custom_components.homeassistantedupage.homeassistant_edupage import (
    Edupage,
    EdupageSessionExpired,
)


def _student():
    s = AsyncMock()
    s.person_id = 1
    s.name = "Test"
    return s


def _entry():
    data = {
        "username": "user",
        "subdomain": "s",
        CONF_PHPSESSID: "p",
        CONF_STUDENT_ID: 1,
        CONF_STUDENT_NAME: "Test",
    }
    kwargs = dict(
        version=1,
        minor_version=1,
        domain="homeassistantedupage",
        title="Edupage (Test)",
        data=data,
        source="user",
        entry_id="reauth-test-entry",
        unique_id="reauth-test-unique",
        discovery_keys=set(),
        options={},
    )
    if "subentries_data" in signature(config_entries.ConfigEntry).parameters:
        kwargs["subentries_data"] = {}
    return config_entries.ConfigEntry(**kwargs)


async def test_expired_session_during_setup_starts_reauth(hass: HomeAssistant):
    entry = _entry()
    reauth = Mock()
    entry.async_start_reauth = reauth

    with patch.object(
        Edupage,
        "login",
        new=AsyncMock(side_effect=EdupageSessionExpired("expired")),
    ):
        result = await async_setup_entry(hass, entry)

    assert result is False
    reauth.assert_called_once()


async def test_expired_session_during_child_context_selection_starts_reauth(hass):
    entry = _entry()
    entry._async_set_state(
        hass,
        config_entries.ConfigEntryState.SETUP_IN_PROGRESS,
        None,
    )
    reauth = Mock()
    entry.async_start_reauth = reauth

    with (
        patch.object(Edupage, "login", new=AsyncMock(return_value=True)),
        patch.object(
            Edupage,
            "_select_student_context",
            side_effect=EdupageSessionExpired("expired during child switch"),
        ),
        patch.object(
            hass.config_entries,
            "async_forward_entry_setups",
            new=AsyncMock(return_value=None),
        ) as forward,
    ):
        result = await async_setup_entry(hass, entry)

    assert result is False
    reauth.assert_called_once()
    forward.assert_not_awaited()
    assert entry.entry_id not in hass.data[DOMAIN]


async def test_expired_session_during_refresh_starts_reauth(hass: HomeAssistant):
    entry = _entry()
    entry._async_set_state(
        hass,
        config_entries.ConfigEntryState.SETUP_IN_PROGRESS,
        None,
    )
    reauth = Mock()
    entry.async_start_reauth = reauth

    login_calls = {"n": 0}

    async def flaky_login(self, username, subdomain, sessionid):
        login_calls["n"] += 1
        if login_calls["n"] > 2:
            raise EdupageSessionExpired("expired during refresh")
        return None

    login_p = patch.object(Edupage, "login", new=flaky_login)
    context_p = patch.object(
        Edupage,
        "_select_student_context",
        return_value=_student(),
    )
    fwd_p = patch.object(
        hass.config_entries,
        "async_forward_entry_setups",
        new=AsyncMock(return_value=None),
    )
    login_p.start()
    context_p.start()
    fwd_p.start()
    coordinator = None
    try:
        result = await async_setup_entry(hass, entry)

        assert result is True
        reauth.assert_not_called()

        coordinator = hass.data[DOMAIN][entry.entry_id]
        initial_data = coordinator.data
        await coordinator.async_request_refresh()

        reauth.assert_called_once()
        assert coordinator.last_update_success is False
        assert coordinator.data is initial_data
    finally:
        if coordinator is not None:
            await coordinator.async_shutdown()
        fwd_p.stop()
        context_p.stop()
        login_p.stop()
