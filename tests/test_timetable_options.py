"""Tests for the timetable horizon and canteen fetch options."""

from inspect import signature
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import AsyncMock, MagicMock

from homeassistant import config_entries
from homeassistant.core import HomeAssistant

from custom_components import homeassistantedupage as integration
from custom_components.homeassistantedupage.const import (
    CONF_EXPERIMENTAL_HOMEWORK_SOURCE,
    CONF_FETCH_CANTEEN,
    CONF_PHPSESSID,
    CONF_STUDENT_ID,
    CONF_STUDENT_NAME,
    CONF_SUBDOMAIN,
    CONF_TIMETABLE_DAYS,
    DOMAIN,
)


async def test_setup_entry_passes_timetable_options(
        hass: HomeAssistant, monkeypatch
):
    """Options reach both _collect_data and the coordinator."""
    args = {
        "version": 1,
        "minor_version": 1,
        "domain": DOMAIN,
        "title": "Edupage (Max)",
        "data": {
            "username": "user",
            CONF_SUBDOMAIN: "school",
            CONF_PHPSESSID: "sess",
            CONF_STUDENT_ID: 123,
            CONF_STUDENT_NAME: "Max",
        },
        "source": "user",
        "entry_id": "options-entry",
        "unique_id": "options-unique",
        "discovery_keys": set(),
        "options": {
            CONF_TIMETABLE_DAYS: 21,
            CONF_FETCH_CANTEEN: False,
            CONF_EXPERIMENTAL_HOMEWORK_SOURCE: True,
        },
    }
    if "subentries_data" in signature(config_entries.ConfigEntry).parameters:
        args["subentries_data"] = {}
    entry = config_entries.ConfigEntry(**cast(Any, args))
    entry._async_set_state(
        hass, config_entries.ConfigEntryState.SETUP_IN_PROGRESS, None
    )

    api = MagicMock()
    api.login = AsyncMock(return_value=None)
    api.current_session_id.return_value = "sess"
    monkeypatch.setattr(integration, "Edupage", MagicMock(return_value=api))
    monkeypatch.setattr(
        integration,
        "_select_verified_student_context",
        AsyncMock(return_value=SimpleNamespace(person_id=123, name="Max")),
    )
    captured = {}

    async def fake_collect(
        edupage,
        student,
        student_name,
        *,
        timetable_days=14,
        fetch_canteen=True,
        experimental_homework_source=False,
    ):
        captured["timetable_days"] = timetable_days
        captured["fetch_canteen"] = fetch_canteen
        captured["experimental_homework_source"] = experimental_homework_source
        return {"student": {"id": 123, "name": "Max"}, "notifications": []}

    monkeypatch.setattr(integration, "_collect_data", fake_collect)
    monkeypatch.setattr(
        integration, "_setup_services", AsyncMock(return_value=None)
    )
    monkeypatch.setattr(
        hass.config_entries,
        "async_forward_entry_setups",
        AsyncMock(return_value=None),
    )

    assert await integration.async_setup_entry(hass, entry) is True

    assert captured == {
        "timetable_days": 21,
        "fetch_canteen": False,
        "experimental_homework_source": True,
    }
    coordinator = hass.data[DOMAIN][entry.entry_id]
    assert coordinator.timetable_days == 21
    assert coordinator.fetch_canteen is False
    assert coordinator.experimental_homework_source is True
