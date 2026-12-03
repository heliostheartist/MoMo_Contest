"""Split-rule validation: the model output is checked by code and ambiguity becomes a question."""
from receipt.rules import name_key, validate

ITEMS = [{"index": 1, "name": "Pho", "amount": 55000}, {"index": 2, "name": "Tea", "amount": 11000}]


def data(**overrides):
    base = {"members": [], "items": [], "extra_charges_split": None, "unclear": []}
    base.update(overrides)
    return base


def test_name_key_ignores_case_accents_and_d_bar():
    assert name_key("Bình") == name_key("BINH") == name_key("  binh ")
    assert name_key("Đạt") == name_key("dat")


def test_valid_rules_are_ready_and_names_are_merged():
    out = validate(data(members=[{"name": "An", "prepaid": 100000}],
                        items=[{"index": 2, "eaters": ["An", "binh"]}]), ITEMS, ["Bình"], 140000)
    assert out["ready"] and [m["name"] for m in out["members"]] == ["Bình", "An"]
    assert out["items"][0]["eaters"] == ["An", "binh"] or out["items"][0]["eaters"] == ["An", "Bình"]


def test_unknown_item_becomes_a_question():
    out = validate(data(members=[{"name": "An", "prepaid": 0}], items=[{"index": 9, "eaters": ["An"]}]), ITEMS, [], 66000)
    assert not out["ready"] and out["items"] == [] and any("9" in q for q in out["questions"])


def test_prepaid_above_total_is_flagged():
    out = validate(data(members=[{"name": "An", "prepaid": 500000}]), ITEMS, [], 66000)
    assert not out["ready"]


def test_no_members_is_flagged_and_model_questions_are_kept():
    out = validate(data(unclear=["Ai trả?"]), ITEMS, [], 66000)
    assert out["questions"][0] == "Ai trả?" and len(out["questions"]) == 2


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("ok")
