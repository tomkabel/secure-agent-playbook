# Play: Software Composition Analysis Audit

Find dependencies with known vulnerabilities or known-malicious releases, decide whether this project can reach the affected code, and report each with a fixed version.

**Contents:** [Trigger conditions](#trigger-conditions) · [Inputs](#inputs) · [Procedure](#procedure) · [Verification](#verification) · [Output format](#output-format) · [References](#owasp-references)

## Trigger Conditions

Use this skill when:
- Reviewing a project's dependency files (package.json, requirements.txt, go.mod, pom.xml, Gemfile, Cargo.toml, etc.)
- A user asks to check for vulnerable dependencies
- Performing a pre-deployment security review
- Triaging a Dependabot/Renovate alert

## Inputs

- Project root directory (must contain dependency manifests and/or lockfiles)
- Whether the project is trusted, and whether its package names are confidential
- (Optional) Severity threshold: lowest severity to list. Default: none, list all. If set, state how many results it hid, per severity
- (Optional) Ignore list: CVEs to suppress, each with a documented justification

## Procedure

### 1. Identify dependency manifests

| Ecosystem | Manifest | Lockfile |
|-----------|----------|----------|
| Node.js | package.json | package-lock.json, yarn.lock, pnpm-lock.yaml |
| Python | requirements.txt, setup.py, pyproject.toml | Pipfile.lock, poetry.lock, uv.lock |
| Go | go.mod | go.sum |
| Java/Kotlin | pom.xml, build.gradle | gradle.lockfile |
| Ruby | Gemfile | Gemfile.lock |
| Rust | Cargo.toml | Cargo.lock |
| .NET | *.csproj, packages.config | packages.lock.json |
| PHP | composer.json | composer.lock |

Scan lockfiles where they exist: they record the resolved versions, including transitive dependencies. A requirements.txt counts as a lockfile only if it pins every dependency, transitive ones included, with `==`.

A manifest that allows a version range and has no committed lockfile is a finding: the build can resolve versions that nobody scanned. A scanner may report the range's lowest version as installed (`osv-scanner --no-resolve` does), so mark results from such a manifest as unconfirmed.

### 2. Run the scan

**What leaves the machine:**

| Tool | Sent or fetched |
|------|-----------------|
| osv-scanner | Package names and versions to OSV.dev; for manifests, also to deps.dev. Nothing with `--offline` |
| npm audit | The dependency tree, to the configured npm registry |
| pip-audit | Package names and versions to PyPI (`-s osv`: to OSV) |
| govulncheck | Module lookups against vuln.go.dev, which show which modules you use; Go may also download modules |
| trivy | Downloads its database and matches locally; `--offline-scan` stops dependency lookups and `--skip-db-update` reuses a cached database |

If package names are confidential, download the databases once and then scan offline:

```bash
osv-scanner scan source --offline --download-offline-databases --lockfile=<lockfile>   # fetches whole databases
osv-scanner scan source --offline --lockfile=<lockfile>
```

Offline with no cached database for an ecosystem, osv-scanner 2.8.0 prints an error, exits 127 and still shows a "0 vulnerabilities" summary. Treat that as not scanned.

**Untrusted repository:** scan lockfiles (and manifests with `--no-resolve`) with osv-scanner only, from outside the repository. Do not run npm, pip-audit, govulncheck, Gradle, Maven or other ecosystem tools in it: they read project configuration and some build or download packages. An `osv-scanner.toml` next to the lockfile can silently suppress advisories, so pass your own empty config:

```bash
empty=$(mktemp)
osv-scanner scan source --config="$empty" --no-resolve --lockfile=<path> --format=json
```

**Commands.** Use osv-scanner first; add an ecosystem tool where it adds evidence. Set `out=$(mktemp)` and keep reports out of the repository.

**osv-scanner** (multi-ecosystem; repeat `--lockfile` for several files):

```bash
osv-scanner scan source --lockfile=<lockfile> --format=json --output-file="$out"
jq -r '.results[].packages[] | .package as $p | . as $e | .groups[] as $g
  | [$p.name, $p.version, ($g.ids|join(",")), ($g.aliases|join(",")), $g.max_severity,
     ([$e.vulnerabilities[] | select(.id as $i | $g.ids | index($i)) | .affected[]
       | select(.package.name==$p.name) | .ranges[]?.events[].fixed // empty] | unique | join(","))]
  | @tsv' "$out"
```

Columns: package, installed version, advisory ID, aliases, CVSS score, fixed versions. Several fixed versions belong to different release branches: take the one for the installed branch. Exit 0: nothing found. 1: vulnerabilities found. 128: no packages found, so nothing was scanned. Any other code: error.

**npm audit** (Node.js):

```bash
npm audit --package-lock-only --json > "$out"
jq -r '.vulnerabilities[] | [.name, (.nodes|join(",")), ([.via[]|objects|.url + " " + .range]|join("; ")), (.fixAvailable|tostring)] | @tsv' "$out"
```

The advisory ID is the end of `.via[].url`, the fixed version is in `.fixAvailable` (`true`, `false` or an object). The report has no installed version: read `.packages["<node>"].version` in package-lock.json. Exit 1 means vulnerabilities at or above `--audit-level`, or an error; check that the JSON has `.vulnerabilities`.

**pip-audit** (Python, fully pinned file; these flags stop pip from resolving or building anything):

```bash
pip-audit -r requirements.txt --no-deps --disable-pip --format=json --output="$out"
jq -r '.dependencies[] | .name as $n | .version as $v | .vulns[]? | [$n, $v, .id, (.aliases|join(",")), (.fix_versions|join(","))] | @tsv' "$out"
```

Exit 1: vulnerabilities found, or an error. Without those two flags pip-audit resolves with pip, which can run package build code.

**govulncheck** (Go; reads the source, so it also answers reachability):

```bash
govulncheck -format json ./... > "$out"
jq -r 'select(.finding) | .finding | [.osv, .trace[0].module, .trace[0].version, .fixed_version, (.trace[0].function // "-"),
  (.trace[-1].position | if . then "\(.filename):\(.line)" else "-" end)] | @tsv' "$out" | sort -u
```

Columns: advisory ID, module, installed version, fixed version, affected function, call site. CVE and GHSA aliases are in the `.osv.aliases` of the matching record. With `-format json` the exit code is 0 even with findings; in text mode 3 means vulnerabilities in called code.

**trivy** (multi-ecosystem, also images; excludes development dependencies unless `--include-dev-deps`):

```bash
trivy fs --format json --scanners vuln --output "$out" <project_path>
jq -r '.Results[]?.Vulnerabilities[]? | [.PkgName, .InstalledVersion, .VulnerabilityID, .FixedVersion, .Severity] | @tsv' "$out"
```

Exit code is 0 even with findings unless `--exit-code 1` is set.

**No scanner available:** ask the user to install one (osv-scanner, for example). If that is not possible, query OSV for each exact version in the lockfile (this sends the name and version), list every package you did not query as `Not tested`, and do not answer from memory:

```bash
curl -s https://api.osv.dev/v1/query -d '{"package":{"name":"<name>","ecosystem":"<npm|PyPI|Go|...>"},"version":"<version>"}'
```

### 3. Analyze results

For each vulnerability:

1. **Determine reachability** and record one state with its evidence:

   | State | Evidence required |
   |-------|-------------------|
   | `reachable` | A call path from this project to the affected function, cited as file:line |
   | `not reachable` | The affected function is known and no call to it exists; cite the search or tool output, including calls made inside other dependencies |
   | `unknown` | Anything else, including an import with no function-level data |

   `unknown` never lowers severity. For Go, use govulncheck: a finding with an affected function and call site is `reachable`; one without is `not reachable` in the scanned build, unless the code calls it through reflection or behind other build tags.
2. **Set severity**: start from the advisory's rating and move it only for a stated reason about this deployment, such as the input the affected function receives or a `not reachable` result.
3. **Identify the fix**: the fixed version, whether it is a major bump, and whether a direct dependency or a transitive one must change.

A `MAL-` advisory ID means the package release is malicious: report it as CRITICAL, remove it, and rotate credentials that were present where it was installed or run.

### 4. Check dependency health

Report a flag only with the evidence in this table.

| Check | Test | Result |
|-------|------|--------|
| Typosquat | A direct dependency's name differs from a widely used package by one character, separator or scope, and `npm view <name> time.created repository.url` (or the registry page) shows a new release history or a different or missing source repository | `Finding` for review, confidence LOW |
| License | Only if the user gives an allowed list: `osv-scanner scan source --licenses="MIT,Apache-2.0" --lockfile=<lockfile>` (SPDX IDs; uses deps.dev) | List each package outside it |
| Maintenance | The registry marks the package deprecated (`npm view <name> deprecated`), its source repository is archived, or an advisory has no fixed version | Flag with the source. Release age alone is not a flag |

Run registry lookups from outside the project directory so that its `.npmrc` does not redirect them.

## Verification

- Reopen each finding's lockfile entry and call site. Look for an override or resolution that already replaces the version, a development-only dependency, or a guard on the affected input.
- After an upgrade, rerun the same scan command and report which advisories are gone and which are new.

## Output Format

Use [templates/finding.md](../templates/finding.md) for Critical and High findings.

```markdown
## SCA Audit: [Project Name]

### Scan Summary
- **Ecosystems**: [Node.js, Python, etc.]
- **Total dependencies**: [N direct, M transitive]
- **Scanner used**: [tool, version, online or offline]
- **Vulnerabilities found**: [X critical, Y high, Z medium, W low]
- **Hidden by threshold**: [none, or count per severity]

### Critical & High Findings
[Finding template for each, sorted by severity]

### Medium & Low Findings
| Package | Version | CVE | Severity | Fixed In | Reachability (reachable / not reachable / unknown) |
|---------|---------|-----|----------|----------|------------|

### Dependency Health
[Flags from step 4, each with its evidence]

### Remediation Commands
[Exact commands, e.g. `npm install package@version`]

### Not Checked
[Manifests without a lockfile, ecosystems or files no scanner covered, ignored CVEs with justification]
```

Example finding (fake project):

```markdown
### [HIGH] Prototype pollution in minimist 1.2.5 reachable from the import job

- **ID**: F-01
- **CWE**: CWE-1321
- **CVE**: CVE-2021-44906
- **OpenCRE**: [042-550](https://www.opencre.org/cre/042-550) — Protect against mass parameter assignment attack
- **OWASP Ref**: Top 10 A06:2021
- **Location**: package-lock.json:15
- **Impact**: A customer who sets import options can add properties to `Object.prototype` in the worker process. Rated HIGH, below the advisory's 9.8: no code that turns a polluted property into code execution was found.
- **Evidence**: osv-scanner: `minimist 1.2.5, GHSA-xvch-5gv4-984h, fixed in 1.2.6`. `src/jobs/import.js:12` passes the customer's option string, split on spaces, to `minimist()`: reachable.
- **Remediation**: `npm install minimist@1.2.6`, then rerun the scan.
- **Checked against**: No key filtering between `src/routes/import.js:30` and `src/jobs/import.js:12`; no `overrides` entry in package.json.
- **Confidence**: HIGH
```

## OWASP References

- **A06:2021**: Vulnerable and Outdated Components
- OWASP Dependency-Check
- OWASP Software Component Verification Standard (SCVS)
- OWASP Cheat Sheet: Vulnerable Dependency Management
