# Securable Generation — Full Loop Play

## Intent

End-to-end securable code delivery loop: **PRD-enhance → generate → review → enhance → report**.

When activated (via `--full-loop`, "end-to-end securable", or an explicit reference), this play chains together three skills so a single user intent produces (1) a securability-enhanced requirements artifact, (2) generated code that satisfies those requirements, and (3) an SSEM scorecard validating the output.

In **Default Mode**, the `securability-engineering` skill alone handles single-shot code generation. This play is **only** for the opt-in full-loop flow.

## Procedure

Requires the sibling skills `prd-securability-enhancement` and `securability-engineering-review`. If either is missing, stop and say so.

1. **PRD enhancement**: run `prd-securability-enhancement` on the feature or spec. Keep the coverage matrix.
2. **Generation**: run `securability-engineering` in Default Mode with the enhanced PRD as input.
3. **Review**: run `securability-engineering-review` on the generated code. Record the findings and the score.
4. **Enhancement pass**: fix the findings, at most one pass unless the user asks for more.
5. **Re-review**: run step 3 again on the changed code. A finding is closed only if this run no longer reports it.
6. **Report**: emit the output below. List every finding that is still open.

## Output

One markdown document with these sections: Requirements (enhanced PRD), Generated Code, Review Before and After, Remediation Diff, Open Findings, Not Checked.

## References

- Triggering skill: [`plugins/code-security-skills/skills/securability-engineering/SKILL.md`](../skills/securability-engineering/SKILL.md)
- Dependent skills: `prd-securability-enhancement`, `securability-engineering-review`
- FIASSE v1.0.4: `data/fiasse/` (foundational principles + SSEM attributes)
- OWASP ASVS v5.0: `data/asvs/`
