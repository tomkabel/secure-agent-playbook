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

Use Gitleaks for ref-checked history coverage. The recipe also supports TruffleHog as a second detector. It runs from a private directory outside the repository so repository configuration cannot choose detector rules. Use absolute local paths, and set either input to an empty string to omit that scope. Keep the temporary directory outside both inputs.

Scanner reports and diagnostics can contain credentials. The recipe prints only finding metadata and coverage status. If a run fails, inspect the diagnostics privately before cleanup on a rerun. Never print or attach the raw files.

```bash
(
  set -o pipefail
  export GIT_NO_REPLACE_OBJECTS=1
  scanner=gitleaks                       # or trufflehog
  repo="<absolute_repo_path>"            # Git history
  path="<absolute_path>"                 # working-tree directory, including untracked files
  tmp=$(mktemp -d) || exit 1
  trap 'chmod -R u+rwX -- "$tmp"; find "$tmp" -depth -delete' EXIT
  cd "$tmp" || exit 1

  scan() {
    local area=$1 mode=$2 target=$3 report status=0
    local map_path='def location:
      if $area == "files" and startswith("files/") then $root + "/" + ltrimstr("files/") else . end;'
    shift 3
    report="$area.json"
    case "$scanner" in
      gitleaks)
        gitleaks "$mode" --redact --ignore-gitleaks-allow --config=default.toml \
          --no-banner --no-color --log-level=warn --exit-code=10 \
          --report-format=json --report-path="$report" "$@" "$target" > "$area.log" 2>&1 || status=$?
        jq -es --argjson status "$status" --rawfile log "$area.log" '
          length == 1 and (.[0] | type == "array" and
            all(.[]; (.RuleID | type == "string") and (.File | type == "string") and
              (.StartLine | type == "number")) and
            (($status == 0 and length == 0 and $log == "") or
             ($status == 10 and length > 0 and (length as $count | $log | test("^[^\\n]* WRN leaks found: \($count)\\n?$")))))' "$report" >/dev/null 2>&1 &&
        jq -r --arg area "$area" --arg root "${path%/}" "$map_path"'
          .[] | [.RuleID, (.File | location), .StartLine, (.Commit // "-"), (.Date // "-")] | @tsv' "$report"
        ;;
      trufflehog)
        # Omit --no-update here if your package wrapper already passes it.
        trufflehog "$mode" "$target" "$@" --no-verification --no-update --no-ignore-tag \
          --fail-on-scan-errors --json > "$report" 2> "$area.log" || status=$?
        [ "$status" -eq 0 ] &&
          jq -es --slurpfile hits "$report" '
            all(.[]; (.level | startswith("info"))) and
            ([.[] | select(.msg == "finished scanning")] | length == 1 and
              (.[0] | (.verified_secrets | type == "number") and (.unverified_secrets | type == "number") and
                ((.verified_secrets + .unverified_secrets == 0) == ($hits | length == 0)))) and
            all($hits[]; (.DetectorName | type == "string") and
              ((.SourceMetadata.Data.Git // .SourceMetadata.Data.Filesystem).file | type == "string") and
              (.Verified | type == "boolean"))' "$area.log" >/dev/null 2>&1 &&
          jq -r --arg area "$area" --arg root "${path%/}" "$map_path"'
            (.SourceMetadata.Data.Git // .SourceMetadata.Data.Filesystem) as $m
            | [.DetectorName, ($m.file | location), $m.line, ($m.commit // "-"), ($m.timestamp // "-"), .Verified] | @tsv' "$report"
        ;;
      *) return 1 ;;
    esac
  }

  result=0
  printf '[extend]\nuseDefault = true\n' > default.toml || exit 1
  if [ -z "$repo" ] && [ -z "$path" ]; then
    printf 'No secrets scan scope requested.\n' >&2
    exit 1
  fi
  if [ "$scanner" = gitleaks ]; then
    printf 'Gitleaks excludes .gitleaks.toml; record those files under Not Scanned unless checked separately.\n' >&2
  fi
  if [ -n "$repo" ]; then
    if (git -C "$repo" for-each-ref --format="%(objectname) %(refname)" > source.refs &&
        git -C "$repo" rev-parse --verify HEAD > source.head &&
        git clone -q --mirror --no-local --reject-shallow -- "$repo" history.git &&
        git -C history.git for-each-ref --format="%(objectname) %(refname)" > mirror.refs &&
        git -C history.git rev-parse --verify HEAD > mirror.head &&
        cmp -s source.refs mirror.refs && cmp -s source.head mirror.head &&
        [ "$(git -C history.git rev-parse --is-shallow-repository)" = false ]) > history-setup.log 2>&1; then
      printf 'Git history findings\n'
      if [ "$scanner" = gitleaks ] && scan history git history.git --log-opts="--all -m"; then
        printf 'Git history: completed on verified local refs and HEAD\n'
      elif [ "$scanner" = trufflehog ] && scan history git "file://$tmp/history.git" --bare; then
        printf 'Git history: partial (TruffleHog ref and merge coverage unverified)\n' >&2
        result=1
      else
        printf 'Git history: incomplete (scanner status, diagnostics or report)\n' >&2
        result=1
      fi
    else
      printf 'Git history: not scanned (mirror setup or ref verification failed)\n' >&2
      result=1
    fi
  fi

  if [ -n "$path" ]; then
    if (mkdir files && tar -C "$path" --exclude=.git --exclude=.gitleaksignore -cf - . |
        tar -xf - -C files) > files-setup.log 2>&1; then
      printf 'Working tree findings\n'
      mode=dir
      [ "$scanner" != trufflehog ] || mode=filesystem
      if scan files "$mode" files; then
        printf 'Working tree: scanner completed on the isolated copy\n'
      else
        printf 'Working tree: incomplete (scanner status, diagnostics or report)\n' >&2
        result=1
      fi
    else
      printf 'Working tree: not scanned (copy setup failed)\n' >&2
      result=1
    fi
  fi
  exit "$result"
)
```

A run can complete with findings. Gitleaks uses exit 10 for findings and must emit one JSON array consistent with its exit status. TruffleHog uses exit 0 with or without findings in this invocation. Its empty JSON stream is valid only with a successful exit and a diagnostic summary reporting zero detections. Warnings, errors and invalid reports leave the affected scope incomplete.

The Git comparison checks ref names and object IDs, including remote-tracking refs and tags, and checks `HEAD` separately. Use a stable checkout for both scans. Record the verified ref scope and any omissions in **Not Scanned**. This scan does not recover reflog-only or dangling commits, history absent from the local repo, or submodule histories. Reconcile the working-tree scope with scanner exclusions such as symlinks, binary files and archives. The copy excludes Git metadata and Gitleaks ignore files, and the scanner flags disable inline ignore tags. The default Gitleaks rules also exclude `.gitleaks.toml`. List those files in the working tree and any scanned history under **Not Scanned**, unless a separate check covered them.

TruffleHog's `--no-verification` keeps candidate credentials from being sent to their providers. Turn verification on only with the owner's agreement. With it off, `Verified` is always `false` and says nothing about whether the credential works.

### 2. Fallback: pattern search when no scanner is installed

Use this for unscanned scope. Print locations only; put one expression from the table between the `EOF` lines (there, write `|` without the backslash):

```bash
re=$(cat <<'EOF'
<regex>
EOF
)
(
  set -o pipefail
  (grep -rHnIZE -e "$re" -- "<path>" || [ "$?" -eq 1 ]) |
    while IFS= read -r -d '' file && IFS= read -r hit; do
      printf '%q\t%s\n' "$file" "${hit%%:*}"
    done
)
git -C "<repo>" log --all -E -G"$re" --format='%h' --name-only     # history
```

The file command uses Bash and grep with `-Z` for NUL-delimited filenames. Add `-i` to both commands for the last two rows.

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

Drop placeholders (`CHANGE_ME`, `<token>`) and format-only matches such as encoded data. For every other hit, record what the credential reaches, what it may do, how long it has been exposed (from the commit date), and one status. To confirm that a reported line exists, print only a fixed marker (for history, pipe `git show <commit>:<file>` into the same `sed`). Derive the credential type from scanner metadata or a trusted fixture, since the assignment name can contain sensitive data too.

```bash
sed -n '<line>s/.*/<redacted line>/p' "<file>"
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
- **Git history coverage**: [complete, partial, failed or not requested, with verified refs/HEAD and commit count if available]
- **Working-tree coverage**: [complete, partial, failed or not requested, with directories and file count if available]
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
