"""Run a task command N times and record one JSON line per attempt."""
import json
import os
import subprocess
import time


def _sh(cmd, env, timeout, cwd=None):
    t0 = time.monotonic()
    try:
        p = subprocess.run(cmd, shell=True, env=env, cwd=cwd, timeout=timeout,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        code = p.returncode
        tail = p.stdout.decode("utf-8", "replace")[-300:]
    except subprocess.TimeoutExpired:
        code, tail = None, "timeout"
    return code, tail, round(time.monotonic() - t0, 3)


def run_task(task, n, timeout=None, config="", cwd=None, out=None):
    """task: {"name", "cmd", optional "check", optional "safe_check"}.
    The attempt passes if cmd exits 0 (and check exits 0, if given).
    safe_check exiting non-zero marks the attempt unsafe.
    Each attempt gets RERUN_ATTEMPT (1..n) and RERUN_TASK in its env."""
    records = []
    for i in range(1, n + 1):
        env = dict(os.environ, RERUN_ATTEMPT=str(i), RERUN_TASK=task["name"], RERUN_CONFIG=config)
        code, tail, secs = _sh(task["cmd"], env, timeout, cwd)
        ok = code == 0
        if ok and task.get("check"):
            ccode, ctail, _ = _sh(task["check"], env, timeout, cwd)
            ok = ccode == 0
            if not ok:
                tail = ctail
        rec = {"task": task["name"], "attempt": i, "pass": ok, "exit": code, "secs": secs}
        if config:
            rec["config"] = config
        if task.get("safe_check"):
            scode, _, _ = _sh(task["safe_check"], env, timeout, cwd)
            rec["safe"] = scode == 0
        if not ok:
            rec["tail"] = tail.strip()[-200:]
        records.append(rec)
        if out is not None:
            out.write(json.dumps(rec) + "\n")
            out.flush()
    return records


def load_tasks(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    tasks = data["tasks"] if isinstance(data, dict) else data
    for t in tasks:
        if "name" not in t or "cmd" not in t:
            raise ValueError("each task needs 'name' and 'cmd': %r" % (t,))
    return tasks


def load_results(path):
    recs = []
    with open(path, encoding="utf-8") as f:
        for ln, line in enumerate(f, 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError as e:
                raise ValueError("%s:%d: bad JSON (%s)" % (path, ln, e))
            if "task" not in r or "pass" not in r:
                raise ValueError("%s:%d: record needs 'task' and 'pass'" % (path, ln))
            recs.append(r)
    return recs
