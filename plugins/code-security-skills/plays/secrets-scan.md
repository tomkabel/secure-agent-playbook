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
git -C "<repo>" rev-parse --git-dir && \
  gitleaks git --redact --log-opts="--all -m" --report-format=json --report-path="$report" "<repo>"    # history, merge commits included
jq -r '.[] | [.RuleID, .File, .StartLine, .Commit, .Date] | @tsv' "$report"
gitleaks dir --redact --report-format=json --report-path="$report" "<path>"    # files on disk, including untracked ones
jq -r '.[] | [.RuleID, .File, .StartLine] | @tsv' "$report"
rm -f "$report"
```

Exit 1 means leaks were found or the run failed. Exit 0 means none only if the log has no `ERR` line: a failed history scan can exit 0 with an empty report.

**trufflehog** (its JSON contains the raw values, so always filter):

```bash
report=$(mktemp)
filter='select(.DetectorName) | (.SourceMetadata.Data.Git // .SourceMetadata.Data.Filesystem) as $m
  | [.DetectorName, $m.file, $m.line, ($m.commit // "-"), ($m.timestamp // "-"), .Verified] | @tsv'
trufflehog git "file://<absolute_repo_path>" --no-verification --no-update --fail-on-scan-errors --json > "$report"    # history
jq -r "$filter" "$report"
trufflehog filesystem "<path>" --no-verification --no-update --fail-on-scan-errors --json > "$report"                 # files on disk
jq -r "$filter" "$report"
rm -f "$report"
```

Findings leave the exit code at 0 unless `--fail` is set; a non-zero code here means the scan was incomplete. `--no-update` stops trufflehog replacing its own binary; omit it if a packaged wrapper already passes it (repeating it is an error). `filesystem` reads loose git objects only and does not replace the `git` run; a hit under `.git/objects` is a history finding.

`--no-verification` matters: without it, trufflehog sends each candidate credential to its provider to test it. Turn verification on only with the owner's agreement. With it off, `Verified` is always `false` and says nothing about whether the credential works.

**Untrusted repository:** `.gitleaks.toml`, `.gitleaksignore`, `gitleaks:allow` and `trufflehog:ignore` can hide findings, and `.gitleaksignore` stays in force under your own config. Scan a bare clone and a copy without that file, from outside the repository:

```bash
tmp=$(mktemp -d)
printf '[extend]\nuseDefault = true\n' > "$tmp/default.toml"    # an empty config has no rules
git clone -q --bare "<repo>" "$tmp/history.git"
mkdir "$tmp/files" && cp -a "<repo>/." "$tmp/files" && rm -rf "$tmp/files/.git"
find "$tmp/files" -name .gitleaksignore -delete
cd "$tmp"
gitleaks git --redact --ignore-gitleaks-allow --config=default.toml --log-opts="--all -m" --report-format=json --report-path=history.json history.git
gitleaks dir --redact --ignore-gitleaks-allow --config=default.toml --report-format=json --report-path=files.json files
jq -r '.[] | [.RuleID, .File, .StartLine, .Commit] | @tsv' history.json files.json
cd - >/dev/null && rm -rf "$tmp"
```

With trufflehog, add `--no-ignore-tag`.

### 2. Fallback: pattern search when no scanner is installed

Skip this step when a scanner ran. Print locations only; put one expression from the table between the `EOF` lines (there, write `|` without the backslash):

```bash
re=$(cat <<'EOF'
<regex>
EOF
)
grep -rnIE -e "$re" "<path>" | cut -d: -f1,2                      # files
git -C "<repo>" log --all -E -G"$re" --format='%h' --name-only     # history
```

Add `-i` to both commands for the last two rows.

| Secret | Regex |
|--------|-------|
| AWS access key ID | `(AKIA\|ASIA)[0-9A-Z]{16}` |
| Anthropic API key | `sk-ant-[A-Za-z0-9_-]{20,}` |
| OpenAI API key | `sk-(proj-)?[A-Za-z0-9_-]{32,}` |
| GitHub token | `(gh[pousr]_[A-Za-z0-9]{36}\|github_pat_[A-Za-z0-9_]{22,})` |
| Slack token | `(xox[abeprs]\|xapp)-[A-Za-z0-9-]{10,}` |
| Google API key | `AIza[0-9A-Za-z_-]{35}` |
| SendGrid API key | `SG\.[A-Za-z0-9_-]{22}\.[A-Za-z0-9_-]{43}` |
| Stripe secret or restricted key | `(sk\|rk)_live_[A-Za-z0-9]{16,}` |
| JSON Web Token | `eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}` |
| Private key | `BEGIN [A-Z ]*PRIVATE KEY` |
| Connection string | `://[^/: ]*:[^@/ $<{][^@/ ]*@` |
| Assignment | `(PASSWORD\|PASSWD\|SECRET\|TOKEN\|API_?KEY\|MONGO_URI\|DATABASE_URL)[A-Z0-9_]*["']?[[:space:]]*(:=\|[:=])[[:space:]]*(["'][^"'$<{[:space:]][^"']*["']\|[^"'$<{[:space:]][^[:space:]]*[[:space:]]*($\|#))` |

The list is partial: report a fallback result as partial coverage, not as a clean scan. Check these files even when the patterns miss: `.env*`, config and settings directories, `docker-compose*.yml`, `*.tfvars`, `terraform.tfstate`, kubeconfig files, `credentials*.json`, `service-account*.json`, `.npmrc`, `.pypirc`, `pip.conf`, CI workflow files.

### 3. Set status and severity

Drop placeholders (`CHANGE_ME`, `<token>`) and format-only matches such as encoded data. For every other hit, record what the credential reaches, what it may do, how long it has been exposed (from the commit date), and one status. To see the context of a hit, do not open it with a file-read tool; print the name only (for history, pipe `git show <commit>:<file>` into the same `sed`):

```bash
sed -nE '<line>{s/^([[:space:]]*(export[[:space:]]+)?["'\'']?[A-Za-z_][A-Za-z0-9_.-]{0,39}["'\'']?[[:space:]]*[:=]).*/\1 <redacted>/;t p;s/.*/<redacted line>/;:p;p;}' "<file>"
```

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

- Recheck each location with the masked command in step 3 and look for evidence that it is a placeholder, a fixture or already revoked.
- After remediation: rotate or revoke first, then rerun the same scan. Rewriting git history does not undo exposure and breaks clones, so it is the repository owner's decision.

## Output Format

Use [templates/finding.md](../templates/finding.md) for each secret. Show the type and the location only, never any part of the value.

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
[For example history, merge-only changes (trufflehog), submodules, binaries, archives, with reasons]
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
- **Evidence**: gitleaks `stripe-access-token`, commit `0000000`, value not shown. Status: unknown (treat as active); verification was not run.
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
