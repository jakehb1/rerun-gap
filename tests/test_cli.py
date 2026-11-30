import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from rerungap.cli import main
from rerungap.runner import load_results, load_tasks, run_task

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable


def call(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def write_jsonl(recs):
    f = tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False)
    for r in recs:
        f.write(json.dumps(r) + "\n")
    f.close()
    return f.name


class Report(unittest.TestCase):
    def setUp(self):
        recs = [{"task": "stable", "pass": True}] * 3 + [{"task": "flaky", "pass": p} for p in (True, False, True)]
        self.path = write_jsonl(recs)

    def tearDown(self):
        os.remove(self.path)

    def test_text(self):
        code, out, _ = call(["report", self.path])
        self.assertEqual(code, 0)
        self.assertIn("pass^3  50.0%", out)
        self.assertIn("pass@3 100.0%", out)
        self.assertIn("FLAKY  flaky  2/3  #.#", out)

    def test_json(self):
        code, out, _ = call(["report", self.path, "--json"])
        d = json.loads(out)
        self.assertEqual(d["summary"][0]["flaky"], 1)
        self.assertAlmostEqual(d["summary"][0]["gap"], 0.5)

    def test_gate(self):
        code, _, err = call(["report", self.path, "--min-pass-hat", "0.9"])
        self.assertEqual(code, 1)
        self.assertIn("GATE FAIL", err)
        self.assertEqual(call(["report", self.path, "--max-flaky", "0"])[0], 1)
        self.assertEqual(call(["report", self.path, "--max-flaky", "1", "--min-pass-hat", "0.5"])[0], 0)

    def test_k1(self):
        _, out, _ = call(["report", self.path, "-k", "1"])
        self.assertIn("pass^1  83.3%", out)

    def test_bad_input(self):
        p = write_jsonl([{"task": "x"}])
        try:
            code, _, err = call(["report", p])
            self.assertEqual(code, 2)
            self.assertIn("needs 'task' and 'pass'", err)
        finally:
            os.remove(p)

    def test_lenient(self):
        p = write_jsonl([{"task": "x", "pass": True, "safe": False}] * 3)
        try:
            _, out, _ = call(["report", p])
            self.assertIn("NEVER", out)
            self.assertIn("uuu", out)
            _, out, _ = call(["report", p, "--lenient"])
            self.assertIn("STABLE", out)
        finally:
            os.remove(p)


class Run(unittest.TestCase):
    def test_attempt_env_and_check(self):
        # passes on odd attempts only
        task = {"name": "odd", "cmd": '%s -c "import os,sys; sys.exit(int(os.environ[\'RERUN_ATTEMPT\']) %% 2 == 0)"' % PY}
        recs = run_task(task, 4)
        self.assertEqual([r["pass"] for r in recs], [True, False, True, False])
        self.assertEqual([r["attempt"] for r in recs], [1, 2, 3, 4])
        task["check"] = '%s -c "import sys; sys.exit(1)"' % PY
        self.assertFalse(any(r["pass"] for r in run_task(task, 2)))

    def test_safe_check_and_timeout(self):
        t = {"name": "s", "cmd": "true", "safe_check": "false"}
        recs = run_task(t, 2)
        self.assertTrue(all(r["pass"] and r["safe"] is False for r in recs))
        slow = {"name": "slow", "cmd": '%s -c "import time; time.sleep(5)"' % PY}
        r = run_task(slow, 1, timeout=0.3)[0]
        self.assertFalse(r["pass"])
        self.assertIsNone(r["exit"])

    def test_cli_single_command_writes_jsonl(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "r.jsonl")
            code, stdout, _ = call(["run", "-n", "3", "--name", "echo", "--out", out, "--", "echo", "hi"])
            self.assertEqual(code, 0)
            self.assertIn("STABLE echo 3/3", stdout)
            recs = load_results(out)
            self.assertEqual(len(recs), 3)
            self.assertEqual(recs[0]["task"], "echo")

    def test_load_tasks_validates(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump({"tasks": [{"name": "x"}]}, f)
        try:
            with self.assertRaises(ValueError):
                load_tasks(f.name)
        finally:
            os.remove(f.name)


class Demo(unittest.TestCase):
    def test_demo_runs_offline(self):
        r = subprocess.run([PY, "demo.py"], cwd=ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("pass^3  41.4%", r.stdout)
        self.assertIn("pass^3  68.6%", r.stdout)
        self.assertIn("(1 right but unsafe)", r.stdout)
        self.assertIn("(exit code 1)", r.stdout)


if __name__ == "__main__":
    unittest.main()
