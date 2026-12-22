"""Bus-level acceptance tests for homework automation recipient filtering.

The integration publishes ``homeassistantedupage_event`` on the Home Assistant
bus, and the device triggers and state triggers of automations are derived from
it. These tests therefore assert on the real bus payloads and on the real event
entity, not only on helper return values.
"""

from __future__ import annotations

from datetime import datetime
import logging
from types import SimpleNamespace

import pytest
from homeassistant.components.event import DATA_COMPONENT
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.setup import async_setup_component
from ha_test_helpers import MockConfigEntry, async_capture_events

from custom_components.homeassistantedupage.const import DOMAIN
from custom_components.homeassistantedupage.event import (
    EVENT_EDUPAGE,
    EVENT_NEW_HOMEWORK,
)

STUDENT_ID = 1
STUDENT_NAME = "Max Example"
ENTITY_UNIQUE_ID = f"edupage_events_{STUDENT_ID}"


def homework(event_id: int, recipient, text: str = "Synthetic task"):
    """Return a synthetic EduPage homework timeline entry."""
    return SimpleNamespace(
        event_id=event_id,
        event_type="homework",
        text=text,
        timestamp=datetime(2026, 9, 14, 8),
        recipient=recipient,
        author=None,
        additional_data={"date": "2026-09-21", "predmetid": 1},
        is_done=False,
        is_starred=False,
        done_at=None,
    )


@pytest.fixture
def coordinator(hass: HomeAssistant):
    """Return coordinator data for one selected child."""
    coordinator = DataUpdateCoordinator(
        hass,
        logging.getLogger("homework-recipient-test"),
        name="homework-recipient-test",
        config_entry=None,
    )
    coordinator.data = {
        "student": {
            "id": STUDENT_ID,
            "name": STUDENT_NAME,
            "class_names": ["4b"],
            "group_names": ["G-Niveau"],
            "subject_names": ["Maths"],
        },
        "subjects": [SimpleNamespace(subject_id=1, name="Maths")],
        "grades": [],
        "data_ok": {"notifications": True},
        "notifications": [],
    }
    return coordinator


async def _setup_events(hass: HomeAssistant, coordinator):
    """Set up the real event platform and capture the integration bus."""
    assert await async_setup_component(hass, DOMAIN, {})
    assert await async_setup_component(hass, "event", {})
    entry = MockConfigEntry(domain=DOMAIN, data={}, title="Synthetic Max")
    entry.add_to_hass(hass)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    assert await hass.data[DATA_COMPONENT].async_setup_entry(entry)
    await hass.async_block_till_done()

    entity_id = er.async_get(hass).async_get_entity_id(
        "event", DOMAIN, ENTITY_UNIQUE_ID
    )
    assert entity_id is not None
    registry = dr.async_get(hass)
    if hasattr(registry, "async_get_device_by_identifier"):
        device = registry.async_get_device_by_identifier(
            (DOMAIN, str(STUDENT_ID)), entry.entry_id
        )
    else:
        device = registry.async_get_device(
            identifiers={(DOMAIN, str(STUDENT_ID))}
        )
    assert device is not None
    return entity_id, device.id, async_capture_events(hass, EVENT_EDUPAGE)


def _publish(coordinator, notifications):
    """Publish a new coordinator snapshot."""
    coordinator.async_set_updated_data(
        {**coordinator.data, "notifications": notifications}
    )


@pytest.mark.parametrize(
    "recipient,text",
    [
        (STUDENT_NAME, "Own task"),
        ("4b · Maths", "Own group task"),
    ],
    ids=["own-child", "own-group"],
)
async def test_homework_for_selected_child_reaches_the_bus(
    hass: HomeAssistant, coordinator, recipient, text
):
    """Attributable homework is published once with the child's device ID."""
    entity_id, device_id, bus = await _setup_events(hass, coordinator)

    _publish(coordinator, [homework(101, recipient, text)])
    await hass.async_block_till_done()

    payloads = [event.data for event in bus]
    assert len(payloads) == 1
    assert payloads[0]["type"] == EVENT_NEW_HOMEWORK
    assert payloads[0]["device_id"] == device_id
    assert payloads[0]["text"] == text
    assert hass.states.get(entity_id).attributes["text"] == text


@pytest.mark.parametrize(
    "recipient",
    ["Anna Example", "5a · Maths", "Anna Example - 5a"],
    ids=["sibling-name", "sibling-group", "ambiguous-group"],
)
async def test_homework_for_sibling_never_reaches_the_bus(
    hass: HomeAssistant, coordinator, recipient
):
    """Sibling tasks stay off the bus and off the event entity."""
    entity_id, _device_id, bus = await _setup_events(hass, coordinator)

    _publish(coordinator, [homework(102, recipient, "Sibling task")])
    await hass.async_block_till_done()

    assert bus == []
    assert hass.states.get(entity_id).attributes.get("event_type") is None


@pytest.mark.parametrize(
    "recipient,expected",
    [
        ("4b - G-Niveau · Maths G-Niveau", True),
        ("4b - M-Niveau · Maths M-Niveau", False),
        ("4b · Maths", True),
        ("4b · Biologie", False),
    ],
    ids=["own-group", "sibling-group", "class-subject", "unknown-subject"],
)
async def test_same_class_sibling_groups_use_own_evidence(
    hass: HomeAssistant, coordinator, recipient, expected
):
    """Same-class group labels reach only the child whose own group matches."""
    entity_id, _device_id, bus = await _setup_events(hass, coordinator)

    _publish(coordinator, [homework(104, recipient, "Group task")])
    await hass.async_block_till_done()

    payloads = [event.data for event in bus]
    assert (len(payloads) == 1) is expected
    if expected:
        assert payloads[0]["text"] == "Group task"
    else:
        assert hass.states.get(entity_id).attributes.get("event_type") is None


async def test_deferred_homework_is_delivered_exactly_once_when_class_arrives(
    hass: HomeAssistant, coordinator
):
    """A task held back for missing class data is delivered once, never twice."""
    entity_id, device_id, bus = await _setup_events(hass, coordinator)
    task = homework(201, "4b · Maths", "Deferred task")
    coordinator.data["student"]["class_names"] = []

    _publish(coordinator, [task])
    await hass.async_block_till_done()
    assert bus == [], "no attribution, so nothing may trigger"

    coordinator.data["student"]["class_names"] = ["4b"]
    _publish(coordinator, [task])
    await hass.async_block_till_done()

    payloads = [event.data for event in bus]
    assert len(payloads) == 1, "the same event ID must be delivered exactly once"
    assert payloads[0]["device_id"] == device_id
    assert payloads[0]["text"] == "Deferred task"
    assert hass.states.get(entity_id).attributes["text"] == "Deferred task"

    _publish(coordinator, [task])
    await hass.async_block_till_done()
    assert len(bus) == 1, "later polls must not duplicate the delivery"


async def test_deferred_task_matching_another_class_is_never_delivered(
    hass: HomeAssistant, coordinator
):
    """A task that resolves to a different class is dropped, not replayed."""
    _entity_id, _device_id, bus = await _setup_events(hass, coordinator)
    task = homework(202, "5a · Maths", "Other class task")
    coordinator.data["student"]["class_names"] = []

    _publish(coordinator, [task])
    await hass.async_block_till_done()

    coordinator.data["student"]["class_names"] = ["4b"]
    _publish(coordinator, [task])
    await hass.async_block_till_done()

    assert bus == []


async def test_unrelated_task_is_not_reserved_for_later_delivery(
    hass: HomeAssistant, coordinator
):
    """A clearly foreign recipient is decided immediately, not deferred."""
    _entity_id, _device_id, bus = await _setup_events(hass, coordinator)
    coordinator.data["student"]["class_names"] = []

    _publish(coordinator, [homework(203, "Anna Example", "Sibling task")])
    await hass.async_block_till_done()
    coordinator.data["student"]["class_names"] = ["4b"]
    _publish(coordinator, [homework(203, "Anna Example", "Sibling task")])
    await hass.async_block_till_done()

    assert bus == []


async def test_duplicate_entries_in_one_poll_publish_the_task_once(
    hass: HomeAssistant, coordinator
):
    """A repeated timeline row for one event ID is delivered only once."""
    _entity_id, device_id, bus = await _setup_events(hass, coordinator)
    task = homework(301, STUDENT_NAME, "Repeated task")

    _publish(coordinator, [task, task])
    await hass.async_block_till_done()

    payloads = [event.data for event in bus]
    assert len(payloads) == 1
    assert payloads[0]["device_id"] == device_id


async def test_duplicate_entries_do_not_double_the_deferred_delivery(
    hass: HomeAssistant, coordinator
):
    """A duplicated row in the recovery poll still delivers the task once."""
    _entity_id, device_id, bus = await _setup_events(hass, coordinator)
    task = homework(302, "4b · Maths", "Deferred repeated task")
    coordinator.data["student"]["class_names"] = []

    _publish(coordinator, [task, task])
    await hass.async_block_till_done()
    assert bus == []

    coordinator.data["student"]["class_names"] = ["4b"]
    _publish(coordinator, [task, task])
    await hass.async_block_till_done()

    payloads = [event.data for event in bus]
    assert len(payloads) == 1, "the deferred ID must be delivered exactly once"
    assert payloads[0]["device_id"] == device_id
    assert payloads[0]["text"] == "Deferred repeated task"


async def _reload_event_platform(hass: HomeAssistant) -> None:
    """Unload and set up only the event platform for the same config entry."""
    entry = next(e for e in hass.config_entries.async_entries(DOMAIN))
    assert await hass.data[DATA_COMPONENT].async_unload_entry(entry)
    await hass.async_block_till_done()
    assert await hass.data[DATA_COMPONENT].async_setup_entry(entry)
    await hass.async_block_till_done()


async def test_deferred_homework_survives_event_platform_reload(
    hass: HomeAssistant, coordinator
):
    """A task held back before a platform reload still fires once afterwards."""
    _entity_id, device_id, bus = await _setup_events(hass, coordinator)
    task = homework(401, "4b · Maths", "Pending before reload")
    coordinator.data["student"]["class_names"] = []

    _publish(coordinator, [task])
    await hass.async_block_till_done()
    assert bus == []

    await _reload_event_platform(hass)
    assert bus == [], "a reload must not replay the held-back task"

    coordinator.data["student"]["class_names"] = ["4b"]
    _publish(coordinator, [task])
    await hass.async_block_till_done()

    payloads = [event.data for event in bus]
    assert len(payloads) == 1, "the held-back task must survive the reload"
    assert payloads[0]["device_id"] == device_id
    assert payloads[0]["text"] == "Pending before reload"

    _publish(coordinator, [task])
    await hass.async_block_till_done()
    assert len(bus) == 1


async def test_delivered_homework_is_not_repeated_after_a_platform_reload(
    hass: HomeAssistant, coordinator
):
    """A delivered task that is briefly absent during a reload stays consumed."""
    _entity_id, _device_id, bus = await _setup_events(hass, coordinator)
    task = homework(403, STUDENT_NAME, "Already delivered task")

    _publish(coordinator, [task])
    await hass.async_block_till_done()
    assert len(bus) == 1

    _publish(coordinator, [])
    await hass.async_block_till_done()
    await _reload_event_platform(hass)

    _publish(coordinator, [task])
    await hass.async_block_till_done()
    _publish(coordinator, [task])
    await hass.async_block_till_done()

    assert len(bus) == 1, "a delivered task must not be delivered again"


async def test_setup_baseline_stays_silent_across_event_platform_reload(
    hass: HomeAssistant, coordinator
):
    """History present at the first setup is never delivered, even after reload."""
    coordinator.data["notifications"] = [
        homework(402, "4b · Maths", "Historic task")
    ]

    _entity_id, _device_id, bus = await _setup_events(hass, coordinator)
    await _reload_event_platform(hass)

    _publish(coordinator, [homework(402, "4b · Maths", "Historic task")])
    await hass.async_block_till_done()

    assert bus == []


async def test_notifications_present_at_setup_are_not_replayed(
    hass: HomeAssistant, coordinator
):
    """Timeline entries known during setup stay silent."""
    coordinator.data["notifications"] = [homework(204, STUDENT_NAME, "Old task")]

    _entity_id, _device_id, bus = await _setup_events(hass, coordinator)
    await hass.async_block_till_done()

    assert bus == []
