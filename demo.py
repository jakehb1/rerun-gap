"""Offline demo: run 7 SAMPLE tasks 5 times each under two SAMPLE configs
using a scripted stand-in agent, then report. No model, no API key."""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "examples", "sample-results.jsonl")


def main():
    if os.path.exists(OUT):
        os.remove(OUT)
    py = sys.executable
    for cfg in ("sample-agent-a", "sample-agent-b"):
        subprocess.run([py, "-m", "rerungap", "run", "--tasks", "examples/sample-tasks.json",
                        "-n", "5", "--config", cfg, "--out", OUT],
                       cwd=ROOT, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("$ rerun-gap report examples/sample-results.jsonl -k 3 --min-pass-hat 0.8\n", flush=True)
    r = subprocess.run([py, "-m", "rerungap", "report", OUT, "-k", "3", "--min-pass-hat", "0.8"], cwd=ROOT)
    print("(exit code %d)" % r.returncode)
    return 0


if __name__ == "__main__":
    sys.exit(main())
