import importlib.util
from pathlib import Path
from types import ModuleType


def _load_scanner() -> ModuleType:
    path = Path(__file__).resolve().parents[1] / "scripts" / "secret_scan.py"
    spec = importlib.util.spec_from_file_location("secret_scan", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


scanner = _load_scanner()


def test_flags_key_shaped_strings() -> None:
    fake_key = "sk-" + "a1B2" * 6  # built at runtime so this file stays clean
    assert scanner._findings(f"api_key = '{fake_key}'", []) == ["sk- key"]


def test_flags_tavily_keys() -> None:
    fake_key = "tvly-" + "dev-a1B2" * 3  # built at runtime so this file stays clean
    assert scanner._findings(f"TAVILY_API_KEY={fake_key}", []) == ["Tavily key"]


def test_flags_real_values_without_printing_them() -> None:
    assert scanner._findings("url=https://secret-host.example", ["secret-host.example"]) == [
        "a real secret value"
    ]


def test_ignores_docs_mentioning_the_prefix() -> None:
    assert scanner._findings("Search the repo for `sk-` and other key patterns.", []) == []
