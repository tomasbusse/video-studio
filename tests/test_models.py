"""models.json is the only price list: every route must name a known model, and every price must be a number."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "models.json").read_text(encoding="utf-8"))


def test_every_route_names_a_model_that_is_listed_and_not_retired():
    for route in DATA["routes"]:
        assert route["model"] in DATA["models"], route
        assert route["model"] not in DATA["retired"], route
        if "alternative" in route:
            assert route["alternative"] in DATA["models"], route


def test_every_price_is_a_number_and_not_negative():
    for name, model in DATA["models"].items():
        for key in ("usd_per_second", "usd_per_million_tokens"):
            for res, price in model.get(key, {}).items():
                assert isinstance(price, (int, float)) and price >= 0, (name, res, price)


def test_a_route_with_a_resolution_has_a_price_for_it():
    for route in DATA["routes"]:
        prices = DATA["models"][route["model"]].get("usd_per_second", {})
        if "resolution" in route and prices:
            assert route["resolution"] in prices, route


def test_retired_models_have_no_price_entry_left():
    for name in DATA["retired"]:
        assert name not in DATA["models"], name


def test_the_lesson_film_target_is_set():
    assert 0 < DATA["targets"]["lesson_film_3min_usd"] <= DATA["targets"]["default_task_cap_usd"]
