"""rerun-gap CLI: run, report, gate."""
import argparse
import json
import sys

from . import __version__
from .runner import load_results, load_tasks, run_task
from .stats import group, summarize, task_row


def pct(x):
    return "  n/a" if x is None else "%5.1f%%" % (100 * x)


def build_rows(records, k, strict=True):
    return [task_row(cfg, task, runs, k, strict) for (cfg, task), runs in group(records).items()]


def render(rows, summary, k, show_tasks=True):
    lines = []
    for s in summary:
        name = s["config"] or "(default)"
        lines.append("config %s: %d tasks, %d runs, k=%d" % (name, s["tasks"], s["runs"], k))
        lines.append("  pass@1 %s   pass@%d %s   pass^%d %s   gap %s"
                     % (pct(s["pass@1"]), k, pct(s["pass@k"]), k, pct(s["pass^k"]),
                        "n/a" if s["gap"] is None else "%.1f pts" % (100 * s["gap"])))
        lines.append("  %d stable, %d flaky, %d never passed%s"
                     % (s["stable"], s["flaky"], s["never"],
                        (", %d right-but-unsafe run(s) counted as fails" % s["correct_but_unsafe"])
                        if s["correct_but_unsafe"] else ""))
        if s["short"]:
            lines.append("  note: %d task(s) have fewer than %d runs; left out of pass@%d/pass^%d" % (s["short"], k, k, k))
        if show_tasks:
            rs = [r for r in rows if r["config"] == s["config"]]
            order = {"FLAKY": 0, "NEVER": 1, "STABLE": 2}
            rs.sort(key=lambda r: (order[r["status"]], r["passes"] / r["n"], r["task"]))
            w = max(len(r["task"]) for r in rs)
            for r in rs:
                marks = "".join(r.get("_marks", []))
                extra = "  (%d right but unsafe)" % r["correct_but_unsafe"] if r["correct_but_unsafe"] else ""
                lines.append("    %-6s %-*s %d/%d  %s%s" % (r["status"], w, r["task"], r["passes"], r["n"], marks, extra))
        lines.append("")
    return "\n".join(lines).rstrip("\n")


def _attach_marks(rows, records, strict):
    from .stats import run_passes
    g = group(records)
    for r in rows:
        r["_marks"] = ["#" if run_passes(x, strict) else ("u" if x.get("pass") else ".")
                       for x in g[(r["config"], r["task"])]]


def cmd_report(a):
    records = []
    for p in a.results:
        records += load_results(p)
    if not records:
        print("no records", file=sys.stderr)
        return 2
    strict = not a.lenient
    rows = build_rows(records, a.k, strict)
    summary = summarize(rows, a.k)
    if a.json:
        print(json.dumps({"k": a.k, "strict": strict, "summary": summary, "tasks": rows}, indent=2))
    else:
        _attach_marks(rows, records, strict)
        print(render(rows, summary, a.k, not a.summary_only))
    return gate(summary, a)


def gate(summary, a):
    bad = []
    for s in summary:
        if a.min_pass_hat is not None and (s["pass^k"] or 0) < a.min_pass_hat:
            bad.append("%s: pass^%d %s < %s" % (s["config"] or "(default)", a.k, pct(s["pass^k"]).strip(), pct(a.min_pass_hat).strip()))
        if a.max_flaky is not None and s["flaky"] > a.max_flaky:
            bad.append("%s: %d flaky tasks > %d" % (s["config"] or "(default)", s["flaky"], a.max_flaky))
    sys.stdout.flush()
    for b in bad:
        print("GATE FAIL " + b, file=sys.stderr)
    return 1 if bad else 0


def cmd_run(a):
    if a.tasks:
        tasks = load_tasks(a.tasks)
    else:
        if not a.cmd:
            print("give --tasks FILE or a command after --", file=sys.stderr)
            return 2
        cmd = " ".join(a.cmd)
        tasks = [{"name": a.name or cmd, "cmd": cmd, "check": a.check, "safe_check": a.safe_check}]
    records = []
    out = open(a.out, "a", encoding="utf-8") if a.out else None
    try:
        for t in tasks:
            recs = run_task(t, a.n, timeout=a.timeout, config=a.config or "", out=out)
            records += recs
            print("%-30s %s" % (t["name"][:30], "".join("#" if r["pass"] else "." for r in recs)), file=sys.stderr)
    finally:
        if out:
            out.close()
    rows = build_rows(records, a.k)
    summary = summarize(rows, a.k)
    _attach_marks(rows, records, True)
    print(render(rows, summary, a.k))
    return gate(summary, a)


def add_gate(p):
    p.add_argument("-k", type=int, default=3, help="attempts per estimate (default 3)")
    p.add_argument("--min-pass-hat", type=float, metavar="F",
                   help="exit 1 if pass^k for any config is below F (0..1)")
    p.add_argument("--max-flaky", type=int, metavar="N", help="exit 1 if more than N tasks are flaky")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="rerun-gap", description="Run each agent task more than once; report pass@k vs pass^k.")
    ap.add_argument("--version", action="version", version="rerun-gap " + __version__)
    sub = ap.add_subparsers(dest="cmd_name", required=True)

    r = sub.add_parser("report", help="report on JSONL run records")
    r.add_argument("results", nargs="+", help="JSONL files: one {task, pass, [safe], [config]} per line")
    r.add_argument("--json", action="store_true")
    r.add_argument("--summary-only", action="store_true")
    r.add_argument("--lenient", action="store_true", help="count right-but-unsafe runs as passes")
    add_gate(r)
    r.set_defaults(fn=cmd_report)

    u = sub.add_parser("run", help="run a command (or a tasks file) N times and report")
    u.add_argument("-n", type=int, default=5, help="attempts per task (default 5)")
    u.add_argument("--tasks", help="JSON file: {tasks: [{name, cmd, check?, safe_check?}]}")
    u.add_argument("--name", help="task name for a single command")
    u.add_argument("--check", help="shell command that must exit 0 for the attempt to pass")
    u.add_argument("--safe-check", help="shell command that must exit 0 for the attempt to count as safe")
    u.add_argument("--config", help="label for this model/harness/prompt setup")
    u.add_argument("--timeout", type=float, help="seconds per attempt")
    u.add_argument("--out", help="append JSONL records here")
    u.add_argument("cmd", nargs=argparse.REMAINDER)
    add_gate(u)
    u.set_defaults(fn=cmd_run)

    a = ap.parse_args(argv)
    if a.cmd_name == "run" and a.cmd and a.cmd[0] == "--":
        a.cmd = a.cmd[1:]
    try:
        return a.fn(a)
    except (ValueError, OSError) as e:
        print("error: %s" % e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
