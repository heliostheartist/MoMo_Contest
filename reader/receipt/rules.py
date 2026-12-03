"""Spoken or typed split description -> structured split rules.

The model only converts the description into JSON; this module validates names, item indexes and amounts, and turns
anything ambiguous into a question for the user instead of guessing.
"""
import unicodedata
from typing import Optional

from . import llm
from .messages import msg, vnd
from .resources import prompt, render, schema


def name_key(name: str) -> str:
    """Case-, accent- and đ-insensitive key so "Bình", "binh" and "BÌNH" are the same member."""
    decomposed = unicodedata.normalize("NFD", name.strip().lower())
    return "".join(c for c in decomposed if unicodedata.category(c) != "Mn").replace("đ", "d")


def _items_listing(items: list[dict]) -> str:
    return "\n".join(f"{item['index']}. {item['name']} ({vnd(item['amount'])} đ)" for item in items)


def parse(text: str, items: list[dict], members: list[str], total: int, model: Optional[str] = None) -> dict:
    user_prompt = render(
        "split_rules_user",
        items=_items_listing(items),
        total=f"{vnd(total)} đ",
        members_line=f"Members already entered: {', '.join(members)}" if members else "",
        description=text.strip(),
    )
    data, _ = llm.call(model or llm.default_model(), prompt("split_rules"), [], user_prompt, schema("split_rules"))
    return validate(data, items, members, total)


class _People:
    """Members keyed by normalized name; the largest prepaid amount seen for a person wins."""

    def __init__(self) -> None:
        self._by_key: dict[str, dict] = {}

    def add(self, name: str, prepaid: int = 0) -> Optional[str]:
        key = name_key(name)
        if not key:
            return None
        person = self._by_key.setdefault(key, {"name": name.strip(), "prepaid": 0})
        person["prepaid"] = max(person["prepaid"], prepaid)
        return person["name"]

    @property
    def members(self) -> list[dict]:
        return list(self._by_key.values())

    def __bool__(self) -> bool:
        return bool(self._by_key)


def validate(data: dict, items: list[dict], members: list[str], total: int) -> dict:
    questions = [q for q in data.get("unclear", []) if q.strip()]
    people = _People()
    for name in members:
        people.add(name)
    for member in data.get("members", []):
        if member.get("prepaid", 0) < 0:
            questions.append(msg("RULES_INVALID_PREPAID", name=member["name"]))
        people.add(member["name"], max(0, int(member.get("prepaid", 0))))

    item_names = {item["index"]: item["name"] for item in items}
    rules = []
    for entry in data.get("items", []):
        if entry["index"] not in item_names:
            questions.append(msg("RULES_UNKNOWN_ITEM", index=entry["index"]))
            continue
        eaters = [people.add(e) for e in entry.get("eaters", []) if name_key(e)]
        if eaters:
            rules.append({"index": entry["index"], "name": item_names[entry["index"]], "eaters": eaters})

    prepaid = sum(person["prepaid"] for person in people.members)
    if total and prepaid > total:
        questions.append(msg("RULES_PREPAID_EXCEEDS_TOTAL", prepaid=f"{vnd(prepaid)} đ", total=f"{vnd(total)} đ"))
    if not people:
        questions.append(msg("RULES_NO_MEMBERS"))
    return {
        "members": people.members,
        "items": rules,
        "extra_charges_split": data.get("extra_charges_split"),
        "questions": questions,
        "ready": not questions,
    }
