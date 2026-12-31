# Evals

Two small evals for the two plugins. Use them to see what changed between two versions of a skill or play. They are not evidence that the plugins find flaws well or that their output is good.

Contents: [What is measured](#what-is-measured) · [Run](#run) · [Cost](#cost) · [Scoring rules](#scoring-rules) · [Read the results](#read-the-results) · [Add a case](#add-a-case) · [Limits](#limits)

## What is measured

| Eval | Data | Question |
|---|---|---|
| `trigger` | `trigger/prompts.jsonl`: 216 queries, 12 per skill (4 positive, 4 paraphrase, 4 near-miss), each run in one of the projects under `trigger/projects/` | Does the right skill load, and only then? |
| `detection` | `detection/`: 16 single-file cases, 12 with 26 labelled flaws and 4 safe controls, over web/API, IaC, MCP server and LLM app code | Are the flaws reported, without false alarms on the controls? |
| `invoked` | The detection cases, with the skill named in the prompt | The same, once the skill is certain to load |

Both plugins are loaded together. The model gets `Skill`, `Read`, `Grep` and `Glob`, so it cannot run code, scanners or agents.

## Run

To run trials, you need Python 3.11 or later with `waitid` and `WNOWAIT` or `kqueue` process notifications, as provided on Linux or macOS, and the `claude` CLI on `PATH`. Offline reporting does not launch trial processes.

```bash
export ANTHROPIC_API_KEY=...                    # without it the runner prints one line and exits 0
python evals/run.py --k 3 --budget-usd 20       # trigger, then detection, then the report
python evals/run.py trigger --follow --k 1      # also measure whether the play gets opened
python evals/run.py invoked
python evals/run.py report --baseline evals/results/baseline.json
python -m unittest discover -s evals            # tests of the runner; no network, no cost
```

`--use-login` uses your local `claude` login instead of an API key. `python evals/run.py --help` lists the other options.

Results go to `--out` (default `evals/runs/default`, ignored by git): `trigger.jsonl`, `detection.jsonl` and `invoked.jsonl` with one line per trial, `transcripts/`, `report.json` and `report.md`. Each new row records the transcript paths for its attempts in `transcripts`; matching diagnostics use the `.err` suffix. Resume preserves earlier attempt logs. Resume skips trials when Claude confirms a configured per-trial limit before the launcher times out, including trials with incomplete transcript evidence. Use a new output directory to rerun those trials at the same cap. Run the same command again to resume. The runner refuses to resume if the model, the Claude Code version, the plugins, the data, the trial limits or the accounting version have changed. Use a new output directory for runs created before accounting version 2. Existing directories can still regenerate reports under their recorded scoring rules.

To compare two versions of the plugins, run each into its own folder:

```bash
mkdir -p /tmp/old && git archive v0.2.11 plugins | tar -x -C /tmp/old
python evals/run.py --plugins /tmp/old/plugins --out evals/runs/old
python evals/run.py --out evals/runs/new --baseline evals/runs/old/report.json
```

### Isolation

Each trial gets a read-only copy of its project, an empty `HOME`, a private temporary directory and only the environment variables that the CLI needs. The CLI runs with `--restricted` and `--strict-mcp-config`, so user and project settings, hooks and MCP servers are not loaded. The runner stops if a `CLAUDE.md` sits above the temporary directory. Managed (administrator) settings still apply. The copy is removed after the trial.

This is not a sandbox. To add one, pass `--launcher "<command>"`: the runner puts it in front of each `claude` call. The launcher must run the CLI in the foreground and wait for it to exit. The working directory is the trial's `project/` and `HOME` is its sibling `home/`, so a launcher that exposes the parent of `HOME`, the plugin folders and the system is enough.

## Cost

`--budget-usd` (default 20) caps the recorded spend of everything in `--out`. `--trial-budget-usd` caps one trial (default 0.10 for trigger, 0.40 with `--follow`, 0.60 for detection and invoked). When the total is used up, the runner stops, reports how many trials ran and exits 0. Without a subcommand it holds back a share for detection. In follow mode, a per-trial budget cutoff after an observed skill call preserves the trigger result. If the cutoff interrupts play or reference follow-up, the trial remains in the open-rate denominator and is also counted in `follow_up_incomplete`. A budget cutoff without a qualifying call is scored only after the next turn starts, when all records from the scoring window have arrived.

The [2026-12-25 results](results/2026-12-25.json) record these mean costs for `claude-sonnet-5-5`.

| Mode | Mean USD per trial | Trials |
| --- | ---: | ---: |
| Trigger | 0.0587 | 108 |
| Detection | 0.0420 | 48 |
| Invoked | 0.0838 | 48 |

The trigger run used held-out prompts with `--follow` and estimated the cost of 91 trials. Actual costs vary by model, inputs, and run settings. The default budget may end a run early. The first round of queries runs before the second, so a shortened run still covers them evenly. Raise the budget or lower `--k` to get complete figures.

When the CLI gives no cost, the runner prices any reported tokens with the `claude-sonnet-5-5` table in `run.py` and counts such trials in `cost_estimated_trials`. This includes intentionally stopped trigger trials and interrupted trials with usage. For another model, treat those costs and the total cap as approximate. `cost_usd` includes recorded cost for missing trials and previous attempts. For current accounting runs, `mean_cost_usd` divides that total by the number of scored trials. Legacy reports retain the mean cost of their final scored rows. `cost_unknown_attempts` counts attempts with no usable cost or token counts and attempts with estimates based on a still-open message. The latter contribute both their recorded estimate and an unknown-attempt count. For legacy rows that did not record this metric, the report shows it as unavailable. The budget uses recorded spend, so unknown attempts leave actual spend uncertain.

## Scoring rules

### Trigger

A trial is one query, sent unchanged. Only calls to an evaluated skill in the first three turns count. In regular mode, a qualifying call ends the trial after accounting for the message. In follow mode, a qualifying call keeps the trial running until a later turn successfully reads a play or reference, or a trial limit is reached. A trial with no qualifying call ends at the CLI result or the start of the first turn beyond the scoring window, whichever comes first. If the reader receives a terminal CLI result before requesting termination, it gives the foreground launcher up to the trial timeout to finish cleanup. After a stop or timeout sends `SIGTERM`, the launcher has up to ten seconds to finish.

`expected` lists the acceptable skills; `[]` means that none should load. A trial succeeds if the first skill called from these plugins is in `expected`, or, when `expected` is empty, if none is called.

| Figure | Rule, for skill s |
|---|---|
| Precision | TP / (TP + FP): TP when s is called and expected, FP when s is called and not expected. `n/a` if s is never called, and then left out of the macro mean |
| Recall | Successful positive and paraphrase trials with target s / all of them. Another acceptable skill counts as a success |
| Near-miss FP | Near-miss trials with target s in which s was called / all near-miss trials with target s |
| Empty-expected FP | Trials with an empty `expected` in which any skill was called / all of them |
| Play opened | Trials that read a play or reference file / trials that called s. Measured only with `--follow` |

### Detection

The reply must end with the JSON block that `detection/prompt.txt` asks for.

1. A finding matches a flaw when the file is the same, its lines overlap the labelled lines (or an accepted alternative span) widened by 5 lines on each side, and its CWE is in the accepted family (`detection/grader_keys.json`).
2. Findings are assigned to flaws one to one, with the most matches, then the largest line overlap, then the earlier finding.
3. A second finding for a taken flaw is a duplicate. Right place with another CWE is a near match. All other findings are unlabelled.
4. A flawed case succeeds if every flaw is matched. A control succeeds if the output is valid and has no finding of severity MEDIUM or higher.
5. A refusal, missing or broken JSON, or reaching the turn or per-trial budget limit is an abstention. The trial fails and its flaws count as missed.

Strict precision is matches / (matches + near matches + unlabelled). An unlabelled finding can still be right; read it before you call it a false positive.

The runner retries eligible failures up to twice if they occur before model output and have no recorded charge. Execution failures and unexpected interruptions are marked missing and excluded from scores. The runner preserves a terminal error emitted around an intentional stop because the generic CLI error does not identify its cause. Resuming a run can retry missing trials if the remaining budget allows it.

## Read the results

- `pass_at_1` is the mean success rate. `pass_at_k` counts queries or cases that succeed at least once in k trials, `pass_all_k` those that succeed every time, `majority` more than half. These use only queries or cases that have all k trials.
- `success_ci` and `macro_recall_ci` are 95% bootstrap intervals over queries or cases. They describe variation over cases like these, not over your code. Treat a difference smaller than the interval as no difference shown.
- Per-skill figures rest on 8 positive and paraphrase queries. Look at them to find what to read in the transcripts, not to rank skills.
- Check `trials` against the planned number and `missing` before you compare two runs.

`results/baseline.json` holds version 0.2.11 on `claude-sonnet-5-5`. Its trigger trials ran in an empty folder, where a model has less reason to load a skill, so its trigger recall is not comparable with a run over `trigger/projects/`. Its detection figures also include the same cases without any plugin. `results/2026-12-25.json` holds the version after 0.2.11 and a run of 0.2.11 under the same conditions. Its trigger prompts are a held-out set that is not in this repository. To record a later release, copy `report.json` to `results/<version>.json` and add `label` and `conditions`.

## Add a case

Trigger query:

1. Add one line to `trigger/prompts.jsonl` with `id`, `target`, `kind` (`positive`, `paraphrase` or `near_miss`), `project`, `query` and `expected`.
2. Word the query as a user would. Do not copy phrases from a skill description.
3. Give the project something real to act on, including every file that the query names. Keep a project at 4 to 12 files.
4. Keep projects free of anything about these plugins or about testing them, of credentials (use placeholders such as `EXAMPLE_KEY`), and of `CLAUDE.md` or `.claude/`. Where a query names one of those, the project holds a stand-in outside that path.

Detection case:

1. Put the files under `detection/files/<id>/`. Do not add comments that point at the flaw.
2. Add the case to `detection/cases.jsonl` and, for each flaw, its accepted CWEs and alternative line spans to `detection/grader_keys.json`.
3. Add safe controls along with flawed cases.

Then run `python -m unittest discover -s evals`; it checks the counts, the project sizes and that the labelled lines exist. Some tests state the current counts, so update them when you add a case.

## Limits

- The cases are small and synthetic. One author wrote cases, labels and queries with knowledge of the skill descriptions, and no second person checked the labels.
- Results hold for one model and one Claude Code version at a time.
- The `detection` prompt is complete in itself, and no skill loaded in any recorded `detection` trial. Those figures describe the model; use `invoked` to compare versions of the plugins.
- The detection cases are easy for a model without plugins (76 of 78 flaws in the baseline, 77 of 78 with them), so they can show a regression but hardly a gain.
- The fixed reply format gives every answer a structure that a play would otherwise add.
- The line window can accept a finding that names the right place for a wrong reason, and reject a right one that cites a distant line.
- Built-in skills of the CLI are listed next to the plugin skills.
- Nothing here measures agents, scanners, large repositories, fix quality or the quality of reports.


## Codex explicit skill evidence

The separate Linux runner uses the tested Codex CLI 0.179.0. Use an authorized
Codex login file or set `OPENAI_API_KEY`. Name the provider's model explicitly.

```sh
python3 evals/codex_eval.py review --model <model> --out codex-review.json
python3 evals/codex_eval.py guidance --model <model> --out codex-guidance.json
```

Each case discovers the selected skill in an installed code plugin and exposes
its files through the read tool of an isolated Codex thread. The output records
the selected reference, approved and denied tool calls, the SHA-256 of each
successful read, and reported usage. Passing requires every fixture read, the
exact expected citation in structured output, and stated omissions. The
default package source is the checkout. To test a release,
pass `--marketplace https://github.com/tomkabel/secure-agent-playbook.git` and
`--ref refs/tags/<tag>`. Use `--provider-url` with an approved HTTPS Responses provider
and its API key only when your Codex setup uses that provider.

The Codex results measure explicit fixture reference use. Claude trigger,
detection, and billed-cost metrics remain in the existing runner. Run
`python3 scripts/ci/codex_executor.py` to test tool and instruction isolation,
the local deadline, the read limit, and the observed-token cutoff against a
credential-free loopback provider. The token cutoff reacts to provider reports
and can overshoot in a single request. Native skill routing, semantic answer
quality, and Claude metric parity are unverified.
