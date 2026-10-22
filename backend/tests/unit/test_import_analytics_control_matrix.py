import json
from pathlib import Path
from uuid import UUID


def test_control_matrix_has_ten_reproducible_scenarios_and_real_catalogue_ids() -> None:
    path = (
        Path(__file__).parents[3]
        / "reference"
        / "import"
        / "import-analytics-control-matrix-v1.json"
    )
    payload = json.loads(path.read_text())
    assert payload["version"] == "import-analytics-control-matrix-v1"
    assert [row["id"] for row in payload["scenarios"]] == list(range(1, 11))
    assert {row["format"] for row in payload["scenarios"]} == {"xlsx", "csv", "docx"}
    assert all(UUID(value) for value in payload["identities"].values())
    final = payload["scenarios"][-1]["expected_user_a"]
    assert final == {
        "physical_items": 5,
        "unique_catalogue_ids": 3,
        "purchase_totals": {"RUB": "320.0000", "EUR": "5.0000"},
        "missing_purchase_prices": 1,
        "foreign_items_visible": 0,
    }
