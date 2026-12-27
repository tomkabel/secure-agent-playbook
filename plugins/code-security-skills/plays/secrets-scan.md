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

Use Gitleaks for ref-checked history coverage or TruffleHog as a second detector. Use Bash, GNU utilities, trusted local scanner installations and a trusted `PATH`. Set either absolute input directory to an empty string to omit that scope. The recipe stages its inputs outside both directories and does not use repository-supplied detector rules.

The scanner prints opaque finding references for each scope. Paths and raw results stay in private scratch storage. To resolve references before cleanup, the owner can run the recipe in a private terminal outside the agent session with `lookup=yes`. At the prompt, use a second private terminal to enter the scratch directory printed in the first. For `history-3` or `files-3`, inspect the third record in `history.json` or `files.json` respectively. For example, the owner can run `jq '.[2] | {File, StartLine, Commit}' history.json` for Gitleaks or `jq -s '.[2].SourceMetadata.Data | (.Git // .Filesystem) | {file, line, commit}' files.json` for TruffleHog. A `files/` prefix refers to the copy of the working-tree input. Press Enter in the first terminal when finished. Keep the lookup and any raw diagnostics out of the agent session and reports.

```bash
(
  set +x
  set -o pipefail
  umask 077
  export GIT_NO_REPLACE_OBJECTS=1 GIT_ALLOW_PROTOCOL=file
  scanner=gitleaks                       # or trufflehog or patterns
  repo="<absolute_repo_path>"            # Git history
  path="<absolute_path>"                 # working-tree directory, including untracked files
  lookup=no                              # yes only in the owner's private terminal
  re=$(cat <<'PATTERN'                   # used only for patterns
<regex>
PATTERN
)
  pattern_flags=()                       # use (-i) for case-insensitive patterns

  fail_setup() {
    printf 'Secrets scan incomplete (scratch or input setup failed).\n' >&2
    exit 1
  }
  if [ -z "$repo" ] && [ -z "$path" ]; then
    printf 'No secrets scan scope requested.\n' >&2
    exit 1
  fi
  for scope in repo path; do
    [ -n "${!scope}" ] || continue
    [[ ${!scope} = /* ]] || fail_setup
    IFS= read -r -d '' "$scope" < <(realpath -zm -- "${!scope}" 2>/dev/null) || fail_setup
  done
  tmp=
  for parent in /tmp /var/tmp; do
    parent=$(realpath -e -- "$parent" 2>/dev/null) || continue
    if { [ -n "$repo" ] && [[ $parent/ = "${repo%/}/"* ]]; } ||
       { [ -n "$path" ] && [[ $parent/ = "${path%/}/"* ]]; }; then
      continue
    fi
    tmp=$(mktemp -d -- "$parent/secrets-scan.XXXXXXXX" 2>/dev/null) && break
  done
  [ -n "$tmp" ] || fail_setup
  # shellcheck disable=SC2329
  cleanup() {
    local status=$?
    if [ "$status" -eq 0 ] || [ "$status" -eq 2 ]; then
      if (chmod -R u+rwX -- "$tmp" && find "$tmp" -depth -delete) >/dev/null 2>&1; then
        return
      fi
      printf 'Secrets scan scratch cleanup failed.\n' >&2
    fi
    printf 'Private scan directory retained: %q\n' "$tmp" >&2
  }
  trap cleanup EXIT
  cd -- "$tmp" 2>/dev/null || fail_setup
  export TMPDIR="$tmp"

  pattern_scan() {
    local area=$1 file hit line commit first=0 count=0 status=0
    if [ "$area" = files ]; then
      grep -rHnIZoE "${pattern_flags[@]}" -e "$re" -- files > files.matches || status=$?
      [ "$status" -le 1 ] || return 1
      while IFS= read -r -d '' file && IFS= read -r hit; do
        line=${hit%%:*}
        printf 'files-%s\t%q\t%s\n' "$((++count))" "$file" "$line" >&3 || return 1
        printf 'files-%s\tpattern\t%s\n' "$count" "$line" || return 1
      done < files.matches
    else
      git --no-pager -C history.git log --all -m --root -E "${pattern_flags[@]}" -G"$re" \
        --format='%x00%H' --name-only -z > history.matches || return 1
      while IFS= read -r -d '' file; do
        if [ -z "$file" ]; then
          IFS= read -r -d '' commit || return 1
          [[ $commit =~ ^([a-f0-9]{40}|[a-f0-9]{64})$ ]] || return 1
          first=1
          continue
        fi
        if [ "$first" -eq 1 ]; then
          file=${file#$'\n'}
          first=0
        fi
        printf 'history-%s\t%q\t%s\n' "$((++count))" "$file" "$commit" >&3 || return 1
        printf 'history-%s\tpattern\t%s\n' "$count" "$commit" || return 1
      done < history.matches
    fi
  }

  scan() {
    local area=$1 mode=$2 target=$3 report status=0
    # shellcheck disable=SC2016
    local public_metadata='def detector: type == "string" and test("^[A-Za-z0-9_-]+\\z");
      def line: type == "number" and . >= 0 and floor == .;
      def commit: . == null or . == "" or (type == "string" and test("^([a-f0-9]{40}|[a-f0-9]{64})\\z"));
      def date: . == null or . == "" or (type == "string" and test("^[0-9TZ:+. -]{10,40}\\z"));
      def present: if . == null or . == "" then "-" else . end;
      def ref: $area + "-" + ((.key + 1) | tostring);'
    shift 3
    report="$area.json"
    case "$scanner" in
      gitleaks)
        gitleaks "$mode" --redact --ignore-gitleaks-allow --config=default.toml \
          --no-banner --no-color --log-level=warn --exit-code=10 \
          --report-format=json --report-path="$report" "$@" "$target" > "$area.log" 2>&1 || status=$?
        jq -sr --arg area "$area" --argjson status "$status" --rawfile log "$area.log" "$public_metadata"'
          if length == 1 and (.[0] | type == "array" and
            all(.[]; (.RuleID | detector) and (.File | type == "string") and
              (.StartLine | line) and (.Commit | commit) and (.Date | date)) and
            (($status == 0 and length == 0 and $log == "") or
             ($status == 10 and length > 0 and (length as $count | $log | test("^[^\\n]* WRN leaks found: \($count)\\n?$")))))
          then .[0] | to_entries[] | [ref, (.value | .RuleID, .StartLine, (.Commit | present), (.Date | present))] | @tsv
          else error("incomplete report") end' "$report"
        ;;
      trufflehog)
        set -- "$mode" "$target" "$@" --no-verification --no-ignore-tag --fail-on-scan-errors --json
        trufflehog "$@" --no-update > "$report" 2> "$area.log" || status=$?
        if [ "$status" -eq 1 ] && [ ! -s "$report" ] &&
          printf "trufflehog: error: flag 'no-update' cannot be repeated, try --help\n" | cmp -s - "$area.log"; then
          # The trusted wrapper already supplies --no-update.
          status=0
          trufflehog "$@" > "$report" 2> "$area.log" || status=$?
        fi
        [ "$status" -eq 0 ] &&
          jq -sr --arg area "$area" --slurpfile hits "$report" "$public_metadata"'
            def location: .SourceMetadata.Data | if $area == "history" then .Git else .Filesystem end;
            if all(.[]; (.level | type == "string" and test("^info(-[0-9]+)?\\z")) and
              (.msg | type == "string")) and
              ([.[] | select(.msg == "finished scanning")] | length == 1 and
                (.[0] | .verified_secrets == 0 and (.unverified_secrets == ($hits | length)))) and
              all($hits[]; (.DetectorName | detector) and .Verified == false and
                (location | (.file | type == "string") and (.line | line) and
                  (.commit | commit) and (.timestamp | date)))
            then $hits | to_entries[] | [ref, .value.DetectorName,
              (.value | location | .line, (.commit | present), (.timestamp | present))] | @tsv
            else error("incomplete report") end' "$area.log"
        ;;
      patterns) pattern_scan "$area" 3> "$area.locations" ;;
      *) return 1 ;;
    esac
  }

  result=0
  if [ "$scanner" = patterns ] && { [ -z "$re" ] || [ "$re" = "<regex>" ]; }; then
    printf 'No fallback pattern supplied.\n' >&2
    exit 1
  fi
  if [ "$scanner" = gitleaks ]; then
    printf '[extend]\nuseDefault = true\n' 2> config.log > default.toml || fail_setup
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
      history_target=history.git
      history_flags=(--log-opts="--all -m")
      if [ "$scanner" = trufflehog ]; then
        history_target="file://$tmp/history.git"
        history_flags=(--bare)
      fi
      if scan history git "$history_target" "${history_flags[@]}" 2> history-report.log > history.findings &&
        cat history.findings 2>> history-report.log; then
        case "$scanner" in
          trufflehog)
            printf 'Git history: partial (TruffleHog ref and merge coverage unverified)\n' >&2
            result=2 ;;
          patterns)
            printf 'Git history: pattern search completed (partial coverage)\n' ;;
          *)
            printf 'Git history: completed on verified local refs and HEAD\n' ;;
        esac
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
      if scan files "$mode" files 2> files-report.log > files.findings &&
        cat files.findings 2>> files-report.log; then
        if [ "$scanner" = patterns ]; then
          printf 'Working tree: pattern search completed (partial coverage)\n'
        else
          printf 'Working tree: scanner completed on the isolated copy\n'
        fi
      else
        printf 'Working tree: incomplete (scanner status, diagnostics or report)\n' >&2
        result=1
      fi
    else
      printf 'Working tree: not scanned (copy setup failed)\n' >&2
      result=1
    fi
  fi

  if [ "$lookup" = yes ] && [ "$result" -ne 1 ]; then
    if ! (printf 'Private lookup directory: %q\nPress Enter after lookup.\n' "$tmp" && IFS= read -r) \
      2>/dev/null <>/dev/tty >&0; then
      printf 'Secrets scan incomplete (private terminal lookup failed).\n' >&2
      result=1
    fi
  fi
  exit "$result"
)
```

Exit `0` means the requested scanner or pattern search completed. Report pattern searches as partial coverage. Exit `2` means TruffleHog history ran and its report and diagnostics passed validation, with ref and merge coverage unverified. Exit `1` means at least one requested scope or setup, diagnostic or report check was incomplete, even if the other scope completed or was partial. Findings alone do not change the exit status. Gitleaks uses exit 10 for findings and must emit one JSON array consistent with its status. TruffleHog runs with `--no-verification` and accepts an empty result stream only with a successful exit and a diagnostic summary reporting zero detections. The first invocation supplies `--no-update` explicitly. Only the exact early duplicate `no-update` parser diagnostic with exit 1 and an empty result stream triggers a single retry. On a trusted wrapper installation that diagnostic means the wrapper supplies the flag, so the retry omits the explicit copy and replaces the attempt's output. Both invocations keep `--no-verification`.

The recipe deletes scratch storage on exit `0` and `2` and retains it on failure. The error output gives its directory once. It can contain scanned files, history, raw reports and logs, including unredacted data. Inspect them in an owner-local terminal outside the agent session. After inspection, remove the directory by assigning its path to `scratch` in that terminal and running `chmod -R u+rwX -- "$scratch" && rm -r -- "$scratch"`. Keep paths and diagnostics out of any report, including when documenting incomplete coverage.

The Git comparison checks ref names and object IDs, including remote-tracking refs and tags, and checks `HEAD` separately. Use a stable checkout for both scans. Record the verified ref scope and any omissions in **Not Scanned**. This scan does not recover reflog-only or dangling commits, history absent from the local repo, or submodule histories. Reconcile the working-tree scope with scanner exclusions such as symlinks, binary files and archives. The copy excludes Git metadata and Gitleaks ignore files, and the scanner flags disable inline ignore tags. The default Gitleaks rules also exclude `.gitleaks.toml`. List those files in the working tree and any scanned history under **Not Scanned**, unless a separate check covered them.

TruffleHog's `--no-verification` keeps candidate credentials from being sent to their providers. Turn verification on only with the owner's agreement. With it off, `Verified` is always `false` and says nothing about whether the credential works.

### 2. Fallback: pattern search when no scanner is installed

When no scanner is installed, set `scanner=patterns` and put one expression from the table between the `PATTERN` lines (write `|` without the backslash). Set `pattern_flags=(-i)` for the last two rows. Run the same recipe for the requested scopes. Each invocation assigns new finding references, so record the scope and scan run alongside the reference.

In the private lookup directory, `files.locations` maps each working-tree reference to a shell-quoted copy path and line. `history.locations` maps each history reference to a shell-quoted path and commit for a diff that matched the pattern. The history search reports matching commit/path pairs. It does not identify individual matches within a diff. Treat the mapping as private data.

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

Drop placeholders (`CHANGE_ME`, `<token>`) and format-only matches such as encoded data. For every other hit, record what the credential reaches, what it may do, how long it has been exposed (from the commit date), and one status. The owner can use the private lookup in step 1 to confirm the reported location and share a redacted assessment of the finding. Derive the credential type from scanner metadata or a trusted fixture, since the assignment name can contain sensitive data too.

| Status | Evidence | Severity |
|--------|----------|----------|
| Verified active, or production | Provider verification succeeded, or the owner or configuration shows production use | CRITICAL if it gives code execution, full system control or bulk data; otherwise HIGH |
| Unknown (treat as active) | No verification run, verification failed or was inconclusive | Rate by what the credential grants, as if it works |
| Revoked | The owner or the provider console confirms revocation | LOW |
| Test fixture | A dummy value that only tests use; cite the test | INFORMATIONAL, with that reason |

Removing a value in a later commit does not revoke it. Confidence: HIGH when verified, MEDIUM for a provider-specific format, LOW for a generic or entropy match.

### 4. Check preventive controls

Record whether each control is present. Use a fixed control name or an opaque reference for supporting evidence:

- `.gitignore` covers sensitive files (`.env`, `*.key`, `*.pem`, tfstate)
- A pre-commit hook runs a secret scanner
- A CI job runs a secret scanner
- Documentation says where secrets come from (environment, vault)

## Verification

- Before reporting an individual finding, have the owner corroborate it through the private lookup in step 1 and share only the opaque reference and a redacted assessment. Use `lookup=yes` in the owner's private terminal for the run that supplies reportable findings.
- If `lookup=no` already removed the reference map, treat that run's hits as leads. Repeat the same scan privately with `lookup=yes` on the same stable input, and use only references corroborated in the new run. If private lookup is unavailable, record the verification gap and withhold individual uncorroborated findings.
- After remediation: rotate or revoke first, then rerun the same scan. Rewriting git history does not undo exposure and breaks clones, so it is the repository owner's decision.

## Output Format

Use [templates/finding.md](../templates/finding.md) for each secret. Use the finding type and opaque reference in the Location field. Keep raw paths, detector values, excerpts and diagnostics out of the entire report, including scope and exclusions. Use an operator-approved label for the input.

```markdown
## Secrets Scan: [Scope label]

### Scan Summary
- **Scanner used**: [tool and version, verification on or off, or manual]
- **Git history coverage**: [complete, partial, failed or not requested, with verified refs/HEAD and commit count if available]
- **Working-tree coverage**: [complete, partial, failed or not requested, with file count if available]
- **Secrets found**: [count by type]
- **Ignored as known-safe**: [approved labels or count, or none]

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
### [HIGH] Stripe live secret key committed

- **ID**: F-01
- **CWE**: CWE-798
- **OpenCRE**: [774-888](https://www.opencre.org/cre/774-888) — Do not store secrets in the code
- **OWASP Ref**: Top 10 A07:2021
- **Location**: history-1, line 3
- **Impact**: Anyone who can read the repository or an old clone can call the payment account's API with this key's permissions.
- **Evidence**: gitleaks `stripe-access-token`, commit `0000000`. Status: unknown (treat as active); verification was not run.
- **Remediation**: Roll the key in the Stripe dashboard, load the new one from the deployment's secret store, rerun the scan.
- **Checked against**: Owner reported no revocation record.
- **Confidence**: MEDIUM
```

## OWASP References

- **A07:2021**: Identification and Authentication Failures
- **CWE-798**: Use of Hard-coded Credentials
- **CWE-312**: Cleartext Storage of Sensitive Information
- OWASP Cheat Sheet: Secrets Management
- OWASP WSTG-CONF-04: Review Old Backup and Unreferenced Files for Sensitive Information
