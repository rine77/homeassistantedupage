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
    }
    assert set(steps["subjects"]["data"]) == {
        "subject_ids",
        "no_subject_sensors",
    }
    assert "no_subject_sensors" in steps["subjects"].get(
        "data_description", {}
    )
