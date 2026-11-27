import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = REPO_ROOT / ".github" / "scripts"


class FallbackScriptTests(unittest.TestCase):
    def test_empty_discovery_payload_is_valid(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "discover.json"
            subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS / "write_empty_discovery.py"),
                    "--output",
                    str(output),
                    "--error",
                    "test timeout",
                ],
                check=True,
            )
            payload = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(payload["inventory"], [])
            self.assertEqual(payload["shard_failure"]["error"], "test timeout")

    def test_skipped_results_follow_selected_batches(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            plan = root / "plan.json"
            output = root / "results.json"
            jsonl = root / "results.jsonl"
            plan.write_text(
                json.dumps(
                    {
                        "batch_size": 1,
                        "batches": [
                            {"start_index": 0, "end_index": 0},
                            {"start_index": 1, "end_index": 1},
                        ],
                        "plan": [
                            {"action": "sync", "target_full_path": "group/one"},
                            {"action": "sync", "target_full_path": "group/two"},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS / "write_skipped_results.py"),
                    "--plan",
                    str(plan),
                    "--output",
                    str(output),
                    "--jsonl",
                    str(jsonl),
                    "--batch-start",
                    "1",
                    "--batch-stride",
                    "1",
                    "--reason",
                    "timed out",
                ],
                check=True,
            )
            payload = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(payload["processed_batches"], 1)
            self.assertEqual(payload["counts"]["skipped"], 1)
            self.assertEqual(payload["results"][0]["target_full_path"], "group/two")
            self.assertEqual(len(jsonl.read_text(encoding="utf-8").splitlines()), 1)


if __name__ == "__main__":
    unittest.main()
