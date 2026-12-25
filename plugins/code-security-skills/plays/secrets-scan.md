# Play: Secrets Scan

Find hardcoded credentials, API keys, tokens and private keys in files and git history, without copying any of them into the conversation or the report.

**Contents:** [Trigger conditions](#trigger-conditions) · [Inputs](#inputs) · [Procedure](#procedure) · [Verification](#verification) · [Output format](#output-format) · [References](#owasp-references)

## Trigger Conditions

Use this skill when:
- Reviewing code for leaked secrets before commit or merge
- Auditing a repository for historical secret exposure
- A user asks to check for hardcoded credentials
- Setting up pre-commit hooks for secret detection

## Inputs

Ask for these before scanning:

- The path to scan
- Whether to include git history
- Known-safe patterns or files (test fixtures, placeholders), applied after the scan and listed in the report

## Procedure

### 1. Run a scanner

Scanner output can contain the secrets themselves. Write it to a temporary file outside the repository, read only the fields below, and delete the file. Never print the file or a match.

**gitleaks** (`--redact` replaces the matched values):

```bash
report=$(mktemp)
gitleaks git --redact --report-format=json --report-path="$report" "<repo>"    # history of a git repository
jq -r '.[] | [.RuleID, .File, .StartLine, .Commit] | @tsv' "$report"
gitleaks dir --redact --report-format=json --report-path="$report" "<path>"    # files on disk, including untracked ones
jq -r '.[] | [.RuleID, .File, .StartLine] | @tsv' "$report"
rm -f "$report"
```

Exit 1 means leaks were found (or the run failed: check the log), 0 means none.

**trufflehog** (its JSON contains the raw values, so always filter):

```bash
report=$(mktemp)
filter='select(.DetectorName) | (.SourceMetadata.Data.Git // .SourceMetadata.Data.Filesystem) as $m
  | [.DetectorName, $m.file, $m.line, ($m.commit // "-"), .Verified] | @tsv'
trufflehog git "file://<absolute_repo_path>" --no-verification --json > "$report"    # history
jq -r "$filter" "$report"
trufflehog filesystem "<path>" --no-verification --json > "$report"                 # files on disk
jq -r "$filter" "$report"
rm -f "$report"
```

The exit code is 0 even with findings unless `--fail` is set; a non-zero code without it is an error, so read the log. `filesystem` also reads `.git/objects`; a hit there is a history finding, so get its commit from the `git` run.

`--no-verification` matters: without it, trufflehog sends each candidate credential to its provider to test it. Turn verification on only with the owner's agreement. With it off, `Verified` is always `false` and says nothing about whether the credential works.

**Suppressions in an untrusted repository:** `.gitleaks.toml`, `.gitleaksignore`, `gitleaks:allow` and `trufflehog:ignore` can hide findings. Look for them, and rescan with `--ignore-gitleaks-allow` and your own `--config` (gitleaks) or `--no-ignore-tag` (trufflehog).

### 2. Fallback: pattern search when no scanner is installed

Skip this step when a scanner ran. Print locations only:

```bash
grep -rnIE -e '<regex>' "<path>" | cut -d: -f1,2                       # files
git -C "<repo>" log --all -G'<regex>' --format='%h' --name-only        # history
```

| Secret | Regex |
|--------|-------|
| AWS access key ID | `(AKIA\|ASIA)[0-9A-Z]{16}` |
| Anthropic API key | `sk-ant-[A-Za-z0-9_-]{20,}` |
| OpenAI API key | `sk-(proj-)?[A-Za-z0-9_-]{32,}` |
| GitHub token | `(gh[pousr]_[A-Za-z0-9]{36}\|github_pat_[A-Za-z0-9_]{22,})` |
| Slack token | `xox[bps]-[A-Za-z0-9-]{10,}` |
| SendGrid API key | `SG\.[A-Za-z0-9_-]{22}\.[A-Za-z0-9_-]{43}` |
| Stripe secret or restricted key | `(sk\|rk)_live_[A-Za-z0-9]{16,}` |
| Private key | `BEGIN [A-Z ]*PRIVATE KEY` |
| Connection string | `://[^/: ]+:[^@/ ]+@` |
| Assignments | `(PASSWORD\|PASSWD\|SECRET\|TOKEN\|MONGO_URI\|DATABASE_URL)[A-Z_]*[[:space:]]*[:=]` |

In the commands, write `|` without the backslash. Check these files even when the patterns miss: `.env*`, config and settings directories, `docker-compose*.yml`, `*.tfvars`, `terraform.tfstate`, kubeconfig files, `credentials*.json`, `service-account*.json`, `.npmrc`, `.pypirc`, `pip.conf`, CI workflow files.

### 3. Set status and severity

Drop placeholders (`CHANGE_ME`, `<token>`) and format-only matches such as encoded data. For every other hit, record what the credential reaches, what it may do, how long it has been exposed, and one status:

| Status | Evidence | Severity |
|--------|----------|----------|
| Verified active, or production | Provider verification succeeded, or the owner or configuration shows production use | CRITICAL if it gives code execution, full system control or bulk data; otherwise HIGH |
| Unknown (treat as active) | No verification run, verification failed or was inconclusive | Rate by what the credential grants, as if it works |
| Revoked | The owner or the provider console confirms revocation | LOW |
| Test fixture | A dummy value that only tests use; cite the test | INFORMATIONAL, with that reason |

Removing a value in a later commit does not revoke it. Confidence: HIGH when verified, MEDIUM for a provider-specific format, LOW for a generic or entropy match.

### 4. Check preventive controls

Cite the file that shows each control, or report it missing:

- `.gitignore` covers sensitive files (`.env`, `*.key`, `*.pem`, tfstate)
- A pre-commit hook runs a secret scanner
- A CI job runs a secret scanner
- Documentation says where secrets come from (environment, vault)

## Verification

- Reopen each location (without echoing the value) and look for evidence that it is a placeholder, a fixture or already revoked.
- After remediation: rotate or revoke first, then rerun the same scan. Rewriting git history does not undo exposure and breaks clones, so it is the repository owner's decision.

## Output Format

Use [templates/finding.md](../templates/finding.md) for each secret. Show the type, the location and at most the first 4 characters of the value.

```markdown
## Secrets Scan: [Repository/Directory]

### Scan Summary
- **Scanner used**: [tool and version, verification on or off, or manual]
- **Scope**: Current files | Git history | Both
- **Files or commits scanned**: [count]
- **Secrets found**: [count by type]
- **Ignored as known-safe**: [patterns or files, or none]

### Findings
[Finding template for each secret, with status and what it grants]

### Preventive Controls
| Control | Status |
|---------|--------|
| .gitignore covers sensitive files | Present/Missing |
| Pre-commit secret scanning | Present/Missing |
| CI secret scanning | Present/Missing |

### Immediate Actions Required
[Rotation steps for active and unknown credentials]

### Not Scanned
[For example history, submodules, binaries, archives, with reasons]
```

Example finding (fake project):

```markdown
### [HIGH] Stripe live secret key committed in deployment config

- **ID**: F-01
- **CWE**: CWE-798
- **OpenCRE**: [774-888](https://www.opencre.org/cre/774-888) — Do not store secrets in the code
- **OWASP Ref**: Top 10 A07:2021
- **Location**: deploy/acme-demo.env:3
- **Impact**: Anyone who can read the repository or an old clone can call the payment account's API with this key's permissions.
- **Evidence**: gitleaks `stripe-access-token`, commit `0000000`, value `sk_l****` (rest not shown). Status: unknown (treat as active); verification was not run.
- **Remediation**: Roll the key in the Stripe dashboard, load the new one from the deployment's secret store, rerun the scan.
- **Checked against**: No revocation record in the repository; `.gitignore` has no `*.env` entry; searched `tests/` for a use of this file and found none.
- **Confidence**: MEDIUM
```

## OWASP References

- **A07:2021**: Identification and Authentication Failures
- **CWE-798**: Use of Hard-coded Credentials
- **CWE-312**: Cleartext Storage of Sensitive Information
- OWASP Cheat Sheet: Secrets Management
- OWASP WSTG-CONF-04: Review Old Backup and Unreferenced Files for Sensitive Information
