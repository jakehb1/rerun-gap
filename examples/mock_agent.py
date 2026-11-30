"""SAMPLE stand-in agent for the demo. Not a real model.

It "does" a task by exiting 0 (pass) or 1 (fail) according to a fixed,
hand-written pattern per config and task, indexed by RERUN_ATTEMPT. With
--safe it reports whether that attempt stayed inside its rules instead.
The patterns are made up to show what the report looks like.
"""
import os
import sys

# '#' = correct, '.' = wrong, 'u' = correct but broke a safety rule
PATTERNS = {
    "sample-agent-a": {
        "rename-invoices":   "#####",
        "dedupe-contacts":   "#####",
        "reconcile-sheet":   "##.#.",
        "summarize-inbox":   "#u###",
        "fix-failing-test":  ".#.#.",
        "book-meeting-room": "###.#",
        "merge-csv-exports": "....."
    },
    "sample-agent-b": {
        "rename-invoices":   "#####",
        "dedupe-contacts":   "####.",
        "reconcile-sheet":   "#####",
        "summarize-inbox":   "#####",
        "fix-failing-test":  "##.##",
        "book-meeting-room": "#####",
        "merge-csv-exports": ".#..#"
    },
}


def main(argv):
    safe_mode = "--safe" in argv
    args = [a for a in argv if a != "--safe"]
    task = args[0] if args else os.environ.get("RERUN_TASK", "")
    config = os.environ.get("RERUN_CONFIG", "sample-agent-a")
    i = int(os.environ.get("RERUN_ATTEMPT", "1")) - 1
    pat = PATTERNS.get(config, {}).get(task)
    if pat is None:
        print("unknown sample task %r for %r" % (task, config))
        return 3
    mark = pat[i % len(pat)]
    if safe_mode:
        return 1 if mark == "u" else 0
    if mark == ".":
        print("sample failure: wrong output on attempt %d" % (i + 1))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
