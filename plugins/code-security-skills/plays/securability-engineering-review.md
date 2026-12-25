# Play: Securable Code Analysis (FIASSE v1.0.4 / SSEM)

Score how well code supports the ten SSEM attributes of FIASSE v1.0.4, with evidence for every score and a prioritised set of changes. It is not a vulnerability review; for that use the `code-review-security` skill.

Contents: [Trigger conditions](#trigger-conditions) · [Inputs](#inputs) · [Scoring](#scoring) · [Procedure](#procedure) · [Verification](#verification) · [Output](#output) · [References](#references)

## Trigger conditions

- A securability or SSEM assessment of a codebase, module or merge request
- A baseline of securable attributes for a project
- A FIASSE or SSEM compliance question

## Inputs

- Code: files, modules, a merge request or the whole codebase
- Language and framework, system type, data sensitivity, exposure, lifecycle stage, team context
- Optional: architecture or data-flow notes, prior analysis reports, dependency manifests and lockfiles, target attributes

Ask for missing context. If none is available, state the assumptions in the report. Never invent coverage, architecture or operational controls.

## Scoring

The 0-10 scores, the anchors, the equal weighting and the priority levels are defined by this playbook. FIASSE v1.0.4 defines the attributes and Appendix A measures, not a 0-10 scale. Scores are uncalibrated reviewer judgement: compare only runs of the same skill version, and do not read them as a statement of assurance.

### Anchors

| Score | Anchor |
|-------|--------|
| 10 | Exemplary implementation |
| 8 | Strong implementation with minor issues |
| 6 | Adequate implementation with notable gaps |
| 4 | Weak implementation with significant issues |
| 2 | Minimal or poor implementation |

Interpolate between anchors when the evidence justifies it.

An attribute is `N/A, not inspected` when you did not read the code that would show it. Give the reason. It is left out of every average.

### Arithmetic

- Pillar score = simple average of its scored attributes. State how many it covers, for example `6.3 (3 of 4 attributes)`. A pillar with no scored attribute is `N/A, not inspected`.
- Overall SSEM score = simple average of the scored pillars. State how many pillars and attributes it covers.
- Weights are equal: each pillar 1/3; each attribute 1/4 within Maintainability and 1/3 within Trustworthiness and Reliability.

### Grades

| Score | Grade |
|-------|-------|
| 9.0-10.0 | Excellent |
| 8.0-8.9 | Good |
| 7.0-7.9 | Adequate |
| 6.0-6.9 | Fair |
| below 6.0 | Poor |

### Recommendation priority

Priority says how much a change moves the scores. It is not severity.

| Priority | The weakness |
|----------|--------------|
| HIGH | holds an attribute or a pillar at 4 or lower, or lowers a pillar score by 1.5 points or more |
| MEDIUM | lowers an attribute by 1 point or more and is not HIGH |
| LOW | lowers an attribute by less than 1 point, including observations with no measurable effect |

## Procedure

### 1. Establish scope

Record the files or merge request under review and the context from [Inputs](#inputs).

### 2. Sample large codebases

Beyond a few thousand lines, read in this order and record every path read:

1. Trust boundaries: HTTP handlers, queue consumers, RPC servers, file ingestion, CLI parsing
2. Auth, authorization, crypto, session, secrets handling and audit logging
3. Data access: query construction, ORM use, path joining, deserialization
4. Architectural seams: public interfaces, dependency wiring, configuration loading, feature flags
5. Health endpoints, metrics, tracing, scheduled jobs
6. Two or three representative business modules

Score an attribute only from what you read and name the sampled paths in its assessment. Do not extrapolate to unread code. For a very large repository, narrow the scope to one service or package and say so.

### 3. Inspect the code and run the tools

Open the files, trace flows from each boundary and sample the tests. Score what the code does, not what documents claim.

Run these optional tools when they are available. Record the command and result, or `tool not run` with the reason.

- Dependencies: `osv-scanner scan source -L <lockfile>`
- Complexity and analyzability: the project's own linter with its own configuration

### 4. Score each attribute

| Attribute (FIASSE v1.0.4) | Look at | It is a weakness when | Evidence to record |
|---|---|---|---|
| Analyzability (S3.2.1.1) | Unit size, branching, naming, structure | A security decision cannot be followed without tracing hidden state or several concerns mixed in one unit | file:line, linter output |
| Modifiability (S3.2.1.2) | Coupling, shared mutable state, where auth, crypto and validation live, configuration | One security rule must be changed in several places, or import-time globals bind the implementation | The duplicated or coupled sites |
| Testability (S3.2.1.3) | Injection points; tests of boundary and security paths | A security control cannot be exercised without real infrastructure or editing the code, or has no failure-case test | Test file, or the search that found none |
| Observability (S3.2.1.4) | Logs, metrics and health signals built into the code | A failure path emits nothing, or operators depend on external probes to see state | The silent path, file:line |
| Confidentiality (S3.2.2.1) | Secrets, sensitive data in logs, errors and responses, access scope, encryption in transit and at rest | Data reaches a party or store that does not need it | The data flow, source to sink |
| Accountability (S3.2.2.2) | Records of auth events, authorization decisions and state changes | An action cannot be traced to actor, target, time and outcome | A log statement, or the action that has none |
| Authenticity (S3.2.2.3) | Authentication, token and session verification, service-to-service identity | An identity or token is accepted without verification, or algorithm, issuer or audience is not pinned | The verification call and its options |
| Availability (S3.2.3.1) | Size limits, timeouts, pools, rate limits, concurrency | Input or a slow dependency can consume a resource without bound | The call or read with no limit |
| Integrity (S3.2.3.2) | Input handling at boundaries (S4.4.1), query construction, fields taken from requests (S4.4.1.1), origin of server-owned state (S4.4.1.2) | Client input sets state the server owns, or reaches an interpreter unparameterised | The path from input to sink |
| Resilience (S3.2.3.3) | Exception handling, resource disposal, behaviour when a dependency fails | An error is swallowed, leaks internals, leaves partial state or fails open | The handler, file:line |

Measurement ideas per attribute are in `data/fiasse/SA.*.md` (Appendix A).

### 5. Tag the weaknesses

Name the principle each weakness violates, using the [pattern tags](../references/securability-patterns.md).

### 6. Apply the Four Question Framework (FIASSE v1.0.4 S4.2.1)

For each HIGH recommendation, write one line that answers "what can go wrong?" and "what are we going to do about it?". When several weaknesses share a root cause, recommend the architectural fix instead of line patches.

### 7. Assess dependency stewardship (FIASSE v1.0.4 S4.5, S4.6)

| Look at | It is a weakness when | Evidence |
|---|---|---|
| Manifest and lockfile | Versions are unpinned or no lockfile is committed | File and line |
| `osv-scanner` result | A direct or transitive dependency has a known advisory | Advisory ID and version |
| Release and maintainer activity, when you can check it | The package is archived or advisories stay unfixed | Source and date checked |
| Reason for inclusion | A non-trivial dependency duplicates the standard library or has no evident use | The import sites |

### 8. Separate the attackable weaknesses

A weakness that an attacker can exploit is also written as a finding with [templates/finding.md](../templates/finding.md), with the severity and confidence defined there. It goes in the "Security findings" part, and the recommendation refers to its ID. For a full vulnerability review, point the user to the `code-review-security` skill.

## Verification

- Reopen the cited lines for every HIGH recommendation, every security finding and every score of 4 or lower. Look for an existing control, an unreachable path or test-only code. Drop or downgrade what does not hold.
- After a fix, repeat the check that found the weakness. Re-score only the changed attributes and show before and after, with the recomputed pillar and overall scores.
- Confirm before delivery:
  - [ ] All ten attributes have a score with a file path or pattern as evidence, or `N/A, not inspected`
  - [ ] Averages are shown with the number of attributes they cover
  - [ ] Every cited path and line was read
  - [ ] Each recommendation names the change, so a reader can open a pull request from it
  - [ ] Scores differ where the evidence differs; identical scores everywhere mean the attributes were not judged separately

## Output

Use the report shape in the "Output format" section of the `securability-engineering-review` skill.

## References

- [Pattern tags](../references/securability-patterns.md)
- [templates/finding.md](../templates/finding.md)
- [FIASSE v1.0.4](https://github.com/OWASP/FIASSE/blob/v1.0.4/docs/securable_framework.md)
- `data/fiasse/` for attribute definitions and Appendix A measures
