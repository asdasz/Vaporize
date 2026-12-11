"""Every extra language (a folder in data/locales) translates every English key, with the same placeholders."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

LOCALES = Path(__file__).resolve().parent.parent / "data" / "locales"
NAMESPACES = ("ui", "cards", "classes", "keywords", "log", "error", "prompt")
PLACEHOLDER = re.compile(r"\{(\w+)\}")


def _flatten(node: Any, prefix: str = "") -> dict[str, Any]:
    if isinstance(node, dict):
        out: dict[str, Any] = {}
        for key, value in node.items():
            out.update(_flatten(value, f"{prefix}{key}."))
        return out
    if isinstance(node, list):
        return {f"{prefix}{i}": v for i, v in enumerate(node)}
    return {prefix[:-1]: node}


def _load(lang: str, ns: str) -> dict[str, Any]:
    return _flatten(json.loads((LOCALES / lang / f"{ns}.json").read_text(encoding="utf-8")))


def test_every_language_has_a_name() -> None:
    for folder in LOCALES.iterdir():
        if folder.is_dir():
            assert json.loads((folder / "ui.json").read_text(encoding="utf-8"))["language"]["name"]


def test_translations_cover_every_key_with_the_same_placeholders() -> None:
    langs = [f.name for f in LOCALES.iterdir() if f.is_dir() and f.name != "en"]
    assert "pl" in langs
    for lang in langs:
        for ns in NAMESPACES:
            en, other = _load("en", ns), _load(lang, ns)
            missing = sorted(set(en) - set(other))
            assert not missing, f"{lang}/{ns}.json is missing {missing[:10]}"
            for key, text in other.items():
                if key not in en or not isinstance(text, str):
                    continue
                extra = set(PLACEHOLDER.findall(text)) - set(PLACEHOLDER.findall(str(en[key])))
                assert not extra, f"{lang}/{ns}.json {key}: unknown placeholders {extra}"
