"""Focused native Google quota and budget tests."""

import json
import os
import runpy
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

NS = runpy.run_path(str(Path(__file__).with_name("rotate-accounts.py")), run_name="rotate_accounts_test")
G = NS["run_once"].__globals__
NOW = G["now"]


class GoogleQuota(unittest.TestCase):
    def test_failed_refresh_revokes_all_google_seats_without_changing_other_families(self):
        with TemporaryDirectory() as temp:
            path = Path(temp, "budget.json")
            seat = {"google-ai-ultra": self.budget(self.report()), "anthropic": {"cap": 10}}
            path.write_text(json.dumps({"perSession": seat, "panes": {"free": seat}, "freeSessions": {"suffix": seat}}))

            def unavailable():
                raise ValueError("missing usage response")

            with patch.dict(G, {"BUDGET": str(path), "DB": ":memory:", "DRY": False,
                                "codex_policy_caps": lambda db: {}, "fetch_usage": unavailable, "log": lambda msg: None}):
                NS["run_once"]()
            result = json.loads(path.read_text())
            for value in (result["perSession"], result["panes"]["free"], result["freeSessions"]["suffix"]):
                self.assertEqual(value["google-ai-ultra"], {"phase": "unknown", "cap": 0})
                self.assertEqual(value["anthropic"], {"cap": 10})

    def report(self, used=0.25, **window):
        return {"provider": "google-ai-ultra", "fetchedAt": NOW * 1000, "limits": [{
            "scope": {"provider": "google-ai-ultra", "modelId": "gemini-4-neon"},
            "amount": {"usedFraction": used}, "status": "ok",
            "window": {"resetsAt": (NOW + 60) * 1000}, **window}]}

    def budget(self, *reports, **usage):
        return NS["google_budget"]({"reports": reports, **usage}, NOW)

    def test_current_native_windows_obey_reserve_and_earliest_expiry(self):
        native = self.report(.20)
        shared = self.report(scope={"provider": "google-ai-ultra", "shared": True},
                             window={"resetsAt": (NOW + 15) * 1000}, amount={"remainingFraction": .11})
        native["limits"].extend(shared["limits"])
        budget = self.budget(native)
        self.assertEqual((budget["cap"], budget["remainingPct"], budget["validUntil"]), (2, 11, NOW + 15))
        native["limits"][1]["amount"] = {"remainingFraction": .10}
        self.assertEqual((self.budget(native)["cap"], self.budget(native)["phase"]), (0, "reserve reached"))

    def test_unknown_data_never_borrows_a_sibling_or_legacy_window(self):
        self.assertEqual(self.budget(accountsWithoutUsage=[{"provider": "google-ai-ultra"}])["cap"], 4)
        legacy = dict(self.report(), provider="google-antigravity")
        for reports in [[], [legacy], [dict(self.report(), limits=[])],
                        [dict(self.report(), metadata={"stale": True})],
                        [dict(self.report(), fetchedAt=(NOW - NS["GOOGLE_MAX_AGE_S"]) * 1000)],
                        [self.report(window={"resetsAt": NOW * 1000})],
                        [self.report(scope={"provider": "google-ai-ultra", "modelId": "gemini-4-carbon"})],
                        [self.report(scope={"provider": "google-ai-ultra", "shared": True, "tier": "flash"})],
                        [self.report(amount={"usedTokens": 30})], [self.report(amount={"usedFraction": False})],
                        [self.report(), self.report(status="unknown")]]:
            with self.subTest(reports=reports):
                self.assertEqual(self.budget(*reports), {"cap": 0, "phase": "unknown"})
        self.assertEqual(self.budget(self.report(), accountsWithoutUsage=[{"provider": "google-ai-ultra"}])["cap"], 0)

    def test_headroom_honors_expiry_and_no_session_exemption(self):
        with TemporaryDirectory() as temp:
            agent = Path(temp, ".omp", "agent")
            agent.mkdir(parents=True)
            path = agent / "rotate-budget.json"
            (agent / "usage-snapshot.json").write_text('{"reports": []}')
            (agent / "incidents-status.json").write_text(json.dumps(
                {"checkedAt": NOW, "broken": [], "invalid": [], "proposed": []}))
            free = next(iter(NS["FREE_SESSIONS"]))
            cwd = Path(temp, free.lstrip("/"))
            cwd.mkdir()

            def run(cwd, pane):
                return subprocess.check_output(["bash", str(Path(__file__).resolve().with_name("headroom.sh"))],
                                               cwd=cwd, env={**os.environ, "HOME": temp, "HC_TERMINAL_ID": pane},
                                               text=True, stderr=subprocess.DEVNULL)

            self.assertIn("google-ai-ultra: max 0", run(temp, "other"))
            for quota, expected in [(self.budget(self.report()), 2),
                                    (dict(self.budget(self.report()), validUntil=NOW - 1), 0),
                                    (self.budget(), 0)]:
                with patch.dict(G, {"BUDGET": str(path), "omp": lambda *args: "0", "log": lambda *args: None,
                                    "DRY": False}):
                    NS["apply_budget"]({"anthropic": False, "openai-codex": False}, "native", [("free", "working", str(cwd))], quota)
                for directory, pane in [(temp, "other"), (temp, "free"), (cwd, "other")]:
                    self.assertIn(f"google-ai-ultra: max {expected} concurrent Google roles", run(directory, pane))


if __name__ == "__main__":
    unittest.main()
