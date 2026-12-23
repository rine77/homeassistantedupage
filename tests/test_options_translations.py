"""Translation coverage for the split EduPage options dialog."""

import json
from pathlib import Path

import pytest

COMPONENT = (
    Path(__file__).resolve().parents[1]
    / "custom_components"
    / "homeassistantedupage"
)
TRANSLATION_FILES = sorted(
    [COMPONENT / "strings.json", *(COMPONENT / "translations").glob("*.json")]
)


@pytest.mark.parametrize(
    "path", TRANSLATION_FILES, ids=lambda path: str(path.name)
)
def test_options_dialog_translations_cover_menu_and_steps(path):
    """Every locale names both settings areas and their fields."""
    data = json.loads(path.read_text(encoding="utf-8"))
    steps = data["options"]["step"]

    assert set(steps["init"]["menu_options"]) == {"general", "subjects"}
    assert steps["init"]["title"]
    assert steps["general"]["title"]
    assert steps["subjects"]["title"]
    assert set(steps["general"]["data"]) == {
        "timetable_days",
        "fetch_canteen",
        "experimental_homework_source",
    }
    assert set(steps["subjects"]["data"]) == {
        "subject_ids",
        "no_subject_sensors",
    }
    assert "no_subject_sensors" in steps["subjects"].get(
        "data_description", {}
    )

@pytest.mark.parametrize(
    ("language", "general_label", "subjects_label"),
    [
        ("en", "General settings", "Subject selection"),
        ("de", "Allgemeine Einstellungen", "Fächerauswahl"),
    ],
)
async def test_options_menu_labels_resolve_through_home_assistant(
        hass, language, general_label, subjects_label
):
    """HA serves the labels under the key the options menu frontend requests."""
    from homeassistant.helpers.translation import async_get_translations

    translations = await async_get_translations(
        hass, language, "options", integrations=["homeassistantedupage"]
    )

    if not any(
        key.startswith("component.homeassistantedupage.")
        for key in translations
    ):
        pytest.skip(
            "this HA test harness does not expose custom integration "
            "translations"
        )

    prefix = (
        "component.homeassistantedupage.options.step.init.menu_options"
    )
    assert translations[f"{prefix}.general"] == general_label
    assert translations[f"{prefix}.subjects"] == subjects_label
