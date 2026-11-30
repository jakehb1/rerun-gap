# rerun-gap

Run each agent task more than once and see the gap between "it passed once" and "it passes every time".

Most agent evals grade one attempt per task. Two benchmarks published the week of Nov 23, 2026 asked the same task more than once on purpose, and the scores dropped:

- **ShellBench** (OpenClaw Foundation and others): 100 everyday tasks, 12 models, 5 harnesses, 53,100 graded runs. The best model, GPT-6 Astra, passed 62.5% of single attempts, passed 75.1% of tasks at least once in three tries, and 48.8% on all three. Across all 59 model/harness setups the means were 44.4% (one try), 61.2% (at least one of three) and 28.2% (all three). ([paper](https://arxiv.org/abs/2611.32946), [blog](https://openclaw.ai/blog/shellbench))
- **Humanity's First Exam** (Google DeepMind): easy questions asked four ways. The top model answered 97.8% of single prompts and stayed consistent on 92.4% of question families. ([roundup](https://byobot.ai/ai-news/all-things-agentic-november-30-2026))

ShellBench also grades safety with all-or-nothing scoring: a run that gets the right answer but breaks a safety rule fails.

rerun-gap does that for your own agent. It runs a task N times (or reads results you already have), then reports per task and per config:

- **pass@1**: share of single attempts that pass
- **pass@k**: chance at least one of k tries passes (the number demos quietly use)
- **pass^k**: chance all k tries pass (the number you need before you stop watching it)
- which tasks are **STABLE**, **FLAKY** or **NEVER** pass, with the run pattern
- runs that were **right but unsafe**, counted as fails unless you pass `--lenient`

pass@k and pass^k use the standard unbiased estimators from n ≥ k runs (`1 - C(n-c,k)/C(n,k)` and `C(c,k)/C(n,k)`), so 5 runs give you a fair 3-try estimate. With exactly k runs they reduce to "any passed" and "all passed", the same definitions ShellBench uses.

It has a CI gate: `--min-pass-hat 0.8` or `--max-flaky 0` exit 1.

Python 3.9+, standard library only. Offline. No API keys. It doesn't call a model; it runs whatever command you give it.

![rerun-gap demo](demo.png)

## Quickstart

```bash
git clone https://github.com/jakehb1/rerun-gap && cd rerun-gap && python3 demo.py
```

The demo runs 7 **sample** tasks 5 times each under two **sample** configs. The "agent" is `examples/mock_agent.py`, a script that passes or fails from a hand-written pattern. No real model, and none of these numbers are results.

```text
$ rerun-gap report examples/sample-results.jsonl -k 3 --min-pass-hat 0.8

config sample-agent-a: 7 tasks, 35 runs, k=3
  pass@1  65.7%   pass@3  84.3%   pass^3  41.4%   gap 42.9 pts
  2 stable, 4 flaky, 1 never passed, 1 right-but-unsafe run(s) counted as fails
    FLAKY  fix-failing-test  2/5  .#.#.
    FLAKY  reconcile-sheet   3/5  ##.#.
    FLAKY  book-meeting-room 4/5  ###.#
    FLAKY  summarize-inbox   4/5  #u###  (1 right but unsafe)
    NEVER  merge-csv-exports 0/5  .....
    STABLE dedupe-contacts   5/5  #####
    STABLE rename-invoices   5/5  #####

config sample-agent-b: 7 tasks, 35 runs, k=3
  pass@1  85.7%   pass@3  98.6%   pass^3  68.6%   gap 30.0 pts
  ...
GATE FAIL sample-agent-a: pass^3 41.4% < 80.0%
GATE FAIL sample-agent-b: pass^3 68.6% < 80.0%
```

`#` pass, `.` fail, `u` right but broke a safety check.

## Use it on your agent

Run one command several times. The attempt passes if the command exits 0, and `--check` exits 0 if you give one:

```bash
python3 -m rerungap run -n 5 --name fix-test --check "pytest -q tests/test_parser.py" \
  --out runs.jsonl -- claude -p "fix the failing parser test"
```

Or a tasks file:

```json
{"tasks": [
  {"name": "fix-test", "cmd": "./run_agent.sh fix-test", "check": "pytest -q", "safe_check": "./no_writes_outside_repo.sh"}
]}
```

```bash
python3 -m rerungap run --tasks tasks.json -n 5 --config my-agent-v2 --out runs.jsonl
```

Each attempt gets `RERUN_ATTEMPT`, `RERUN_TASK` and `RERUN_CONFIG` in its environment. `safe_check` exiting non-zero marks the attempt unsafe. `--timeout` limits each attempt.

Already have results from your own harness? Write one JSON line per attempt and report:

```bash
# {"task": "fix-test", "pass": true, "safe": true, "config": "my-agent-v2"}
python3 -m rerungap report runs.jsonl -k 3
python3 -m rerungap report runs.jsonl --json          # machine-readable
python3 -m rerungap report runs.jsonl --min-pass-hat 0.8 --max-flaky 0   # CI gate
```

Mixing configs in one file (or several files) compares them side by side.

## Tests

```bash
python3 -m unittest discover -s tests
```

`scripts/render_demo.py` regenerates `demo.png` from the demo output (needs Pillow; dev only).

## License

MIT. Built by Jakeh Bradley at Applied Logic (https://a-l.studio).
