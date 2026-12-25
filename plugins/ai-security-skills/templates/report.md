# Security Assessment Report Template

## Report: [Target Name]

**Date**: YYYY-MM-DD
**Assessor**: Claude Code (agent-security-playbook)
**Scope**: [What was assessed — repo, service, architecture, agent config]
**Skills Used**: [List of skills invoked]

---

## Executive Summary

[2-3 sentences: what was tested, highest-severity finding, overall risk posture]

## Findings Summary

| # | Severity | Title | CWE | OpenCRE | OWASP Ref | Status |
|---|----------|-------|-----|---------|-----------|--------|
| 1 | CRITICAL | ... | CWE-XXX | [CRE-ID](https://www.opencre.org/cre/CRE-ID) | ... | Open |
| 2 | HIGH | ... | CWE-XXX | [CRE-ID](https://www.opencre.org/cre/CRE-ID) | ... | Open |

## Findings Detail

[Include full findings using templates/finding.md format]

## Coverage

Status values: `Finding`, `No finding`, `N/A`, `Not tested`.

| File or component | Checks | Status | Reason if N/A or not tested |
|-------------------|--------|--------|-----------------------------|
| ... | ... | ... | ... |

## Not Checked

[Files, checks and tests that were skipped, and why. Include scanners that did not run.]

## Standards Coverage

Fill this table from the CRE links of the findings. Leave a cell blank when no mapping was confirmed.

| CRE ID | Requirement | CWE | ASVS | WSTG | NIST 800-53 | Findings |
|--------|-------------|-----|------|------|-------------|----------|
| [CRE-ID](https://www.opencre.org/cre/CRE-ID) | ... | CWE-XXX | V#.#.# | WSTG-XXX-## | XX-## | #1, #2 |

## Recommendations

[Prioritized list of next steps, ordered by risk reduction impact]
