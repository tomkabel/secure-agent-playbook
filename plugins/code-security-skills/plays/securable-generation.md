# Securable Generation: Full Loop Play

Deliver code from a feature request through five dependent steps: enhance the requirements, generate, review, enhance, re-review. It runs only in Full Loop Mode (`--full-loop`, "end-to-end securable" or an explicit reference to this play); otherwise `securability-engineering` generates in one pass.

Contents: [Trigger conditions](#trigger-conditions) · [Inputs](#inputs) · [Procedure](#procedure) · [Verification](#verification) · [Output](#output) · [References](#references)

## Trigger conditions

- The user passes `--full-loop`, asks for "end-to-end securable" or a "full securability loop", or names this play

## Inputs

- Feature text or spec
- Language and framework
- Data sensitivity and exposure (internet-facing, internal, local)
- Target paths the code may create or change
- ASVS level, if the user has a preference; otherwise `prd-securability-enhancement` chooses it (its step 2)

Ask for what is missing. If nobody can answer, state the assumption and carry it into the report.

## Procedure

The loop needs the skills `prd-securability-enhancement`, `securability-engineering` and `securability-engineering-review`. Before step 1, check that all are installed. If one is missing, name it and stop. Do not imitate its output, the SSEM scorecard in particular.

### 1. Enhance the requirements

- **Input**: feature text and the other inputs
- **Do**: run `prd-securability-enhancement`, passing it any assumption made because nobody could answer, for its Open Gaps and Assumptions
- **Output**: enhanced requirements with ASVS level and coverage matrix
- **Exit**: every feature has testable acceptance criteria and open questions are listed

### 2. Generate

- **Input**: the enhanced requirements
- **Do**: run `securability-engineering` in Default Mode
- **Output**: code and its Securability Notes
- **Exit**: the project's tests and linter have run, or are listed as not run

### 3. Review

- **Input**: the code from step 2
- **Do**: run `securability-engineering-review` on the target paths
- **Output**: SSEM scores, recommendations and security findings
- **Exit**: each attribute has a score or `N/A, not inspected`

### 4. Enhance

- **Input**: the recommendations and security findings
- **Do**: fix security findings first, then HIGH recommendations, inside the target paths only; list fixes outside them as open
- **Output**: the diff and updated Securability Notes
- **Exit**: each security finding and HIGH recommendation is changed or listed as open with the reason, and tests and linter have run again or are listed as not run

### 5. Re-review

- **Input**: the diff and the step 3 report
- **Do**: run `securability-engineering-review` again on what changed, re-scoring only the changed attributes
- **Output**: before and after scores and the state of each item
- **Exit**: the loop ends. Run one more enhance and re-review pass only if the user asks

## Verification

- Close a finding only when the check that found it no longer reports it.
- Run the acceptance criteria from step 1 as tests where possible; list each one not run.
- A score that fell after step 4 is a regression: report it under Open Findings, do not average it away.

## Output

One Markdown document with these sections:

1. **Enhanced Requirements**: the step 1 result
2. **Final Code**: the code after step 4, with its Securability Notes
3. **SSEM Scorecard**: before and after scores, with the evidence and `N/A` reasons
4. **Remediation Diff**: the step 4 diff
5. **Open Findings**: security findings and recommendations of any priority still open, with reasons, and any score regression
6. **Not Checked**: tests, tools, criteria and assumptions that were not verified

## References

- Skills: `securability-engineering`, `prd-securability-enhancement`, `securability-engineering-review`
- `../data/fiasse/` (FIASSE v1.0.4 principles and SSEM attributes)
- `../data/asvs/` (OWASP ASVS 5.0)
