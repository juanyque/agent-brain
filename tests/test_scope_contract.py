from __future__ import annotations

import fnmatch
import json
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
OPERATING_MODEL = REPO_ROOT / "model" / "OPERATING-MODEL.json"


class ScopeContractTests(unittest.TestCase):
    def test_boyscouter_catalog_is_in_scope_without_private_bot_state(self) -> None:
        scope = json.loads(OPERATING_MODEL.read_text(encoding="utf-8"))["scope"]

        def allowed(path: str) -> bool:
            return any(fnmatch.fnmatch(path, rule) for rule in scope["allow"]) and not any(
                fnmatch.fnmatch(path, rule) for rule in scope["deny"]
            )

        catalog = REPO_ROOT / "bots" / "boyscouter"
        for item in catalog.iterdir():
            if item.is_file() and item.suffix in {".md", ".py", ".json"}:
                self.assertTrue(allowed(item.relative_to(REPO_ROOT).as_posix()), item.name)
        for private in ("bots/boyscouter/.env", "bots/boyscouter/state/private.json", "bots/local/SOUL.md"):
            self.assertFalse(allowed(private), private)

    def test_public_bootstrap_is_inside_governed_scope(self) -> None:
        model = json.loads(OPERATING_MODEL.read_text(encoding="utf-8"))

        self.assertIn("bootstrap-zero.sh", model["scope"]["allow"])


if __name__ == "__main__":
    unittest.main()
