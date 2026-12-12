"""The AI transparency page's numbers come from the evaluation files; the web copy must be current."""

import json

from happygut_api import ai_card


def test_web_copy_matches_the_evaluation_files():
    assert json.loads(ai_card.WEB.read_text(encoding="utf-8")) == json.loads(json.dumps(ai_card.build())), \
        "run: uv run python -m happygut_api.ai_card"


def test_card_names_the_configured_models_and_both_languages():
    card = ai_card.build()
    assert card["routes"]["explain"] == "openai/gpt-oss-20b"
    chosen = card["reading"][card["routes"]["read_text_en"]]
    assert set(chosen) == {"en", "bn"} and chosen["bn"]["meals"] > 0
    assert {"en", "bn"} <= set(card["red_flags"])
