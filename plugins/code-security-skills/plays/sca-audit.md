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
- Whether the project is trusted, and whether any dependency data or runtime metadata sent by the selected scanner is confidential
- (Optional) Severity threshold: lowest severity to list. Default: none, list all. If set, state how many results it hid, per severity
- (Optional) Ignore list: CVEs to suppress, each with a documented justification

## Procedure

### 1. Identify dependency manifests

| Ecosystem | Manifest | Lockfile |
|-----------|----------|----------|
| Node.js | package.json | package-lock.json, npm-shrinkwrap.json, yarn.lock, pnpm-lock.yaml |
| Python | requirements.txt, setup.py, pyproject.toml | Pipfile.lock, poetry.lock, uv.lock |
| Go | go.mod | go.sum |
| Java/Kotlin | pom.xml, build.gradle | gradle.lockfile |
| Ruby | Gemfile | Gemfile.lock |
| Rust | Cargo.toml | Cargo.lock |
| .NET | *.csproj, packages.config | packages.lock.json |
| PHP | composer.json | composer.lock |

Scan lockfiles where they exist: they record the resolved versions, including transitive dependencies. A requirements.txt counts as a lockfile only if it pins every dependency, transitive ones included, with `==`.

A manifest that allows a version range and has no committed lockfile is a finding: the build can resolve versions that nobody scanned. A scanner may report the range's lowest version as installed (`osv-scanner --no-resolve` does), so mark results from such a manifest as unconfirmed. A requirement with no version can be extracted and then skipped by the advisory lookup. Reconcile the package inventory below with each manifest or lockfile.

### 2. Run the scan

**What leaves the machine:**

| Tool | Sent or fetched |
|------|-----------------|
| osv-scanner | Package names and versions to OSV.dev; for manifests, also to deps.dev. Nothing with `--offline` |
| npm audit | Package names and versions, and runtime metadata in the default user-agent header (npm, Node, platform and architecture), and the full lockfile tree and additional runtime metadata on clients using Quick Audit, to the approved registry. Advisory processing can also fetch package metadata. |
| pip-audit | Package names and versions to PyPI (`-s osv`: to OSV) |
| govulncheck | Module lookups against vuln.go.dev, which show which modules you use; Go may also download modules |
| trivy | Downloads its database and matches locally; `--offline-scan` stops dependency lookups and `--skip-db-update` reuses a cached database |

If any data listed for an online check is confidential, get the user's approval for that data and service before sharing it. This applies to the OSV JSON scan and manual API fallback, ecosystem scanners, registry and source-host lookups, and license checks (deps.dev). Approval can cover all requests and pages for a named check and service. Otherwise use cached databases or locally available metadata, and list each check that cannot run offline under **Not Checked**.

For an offline OSV scan, download the databases once and pass `--offline` to the JSON scan below:

```bash
osv-scanner scan source --offline --download-offline-databases --lockfile="<lockfile>"   # fetches whole databases
```

Offline with no cached database for an ecosystem, osv-scanner 2.8.0 prints an error, exits 127 and still shows a "0 vulnerabilities" summary. Treat that as not scanned.

**Inputs osv-scanner 2.8.0 reads:** lockfiles, `go.mod` (not `go.sum`), and of the other manifests only requirements.txt, pom.xml, packages.config and *.csproj. Any other file (package.json, pyproject.toml, setup.py, build.gradle, Gemfile, Cargo.toml, composer.json) makes the whole run exit 127 with no report: leave it out and list it under Not Checked.

**Ignore files** in the repository (`osv-scanner.toml`, `.trivyignore`) hide results. List each entry with its reason under Not Checked, or disable them with `--config=<empty file>` (osv-scanner) and `--ignorefile=` (trivy).

**Untrusted repository:** scan those inputs, manifests with `--no-resolve`, with osv-scanner only, from outside the repository. Skip npm audit even in staging. Ecosystem tools run in the project can read its configuration, build or download packages. Add `--config="$empty" --no-resolve` to the OSV command below, with `empty` pointing to a fresh empty file outside the repository.

**Commands.** Use osv-scanner first; add an ecosystem tool where it adds evidence. Set `osv_report=$(mktemp)` and keep reports out of the repository.

**osv-scanner** (multi-ecosystem; repeat `--lockfile` for several files):

```bash
(
  : > "$osv_report" || exit 1
  status=0
  osv-scanner scan source --lockfile="<lockfile>" --all-packages --format=json --output-file="$osv_report" || status=$?
  case "$status" in
    0|1) ;;
    *) printf 'OSV scan incomplete (exit %s); reconcile inputs under Not Checked.\n' "$status" >&2; exit 1 ;;
  esac
  if ! jq -es 'length == 1 and (.[0].results | type == "array" and length > 0 and
      all(.[]; (.source.path | type == "string") and (.packages | type == "array" and
        all(.[]; (.package.name | type == "string" and length > 0)))) and
      any(.[]; .packages | length > 0))' "$osv_report" >/dev/null; then
    printf 'OSV scan incomplete (missing or invalid package inventory).\n' >&2
    exit 1
  fi

  printf 'Package inventory (source, ecosystem, name, version, status)\n'
  jq -r '.results[] | .source.path as $source | .packages[] | .package
    | [$source, .ecosystem, .name, (.version // ""),
       (if (.version // "") == "" then "Not Checked (no version)" else "version reported" end)]
    | @tsv' "$osv_report" || exit 1

  printf 'Advisory groups\n'
  jq -r '.results[].packages[] | .package as $p | . as $e | .groups[]? as $g
    | [$p.name, $p.version, ($g.ids|join(",")), ($g.aliases|join(",")), ($g.max_severity | if . == "" then "unrated" else . end),
       ([$e.vulnerabilities[] | select(.id as $i | $g.ids | index($i)) | .affected[]
         | select(.package.name==$p.name) | .ranges[]? | select(.type!="GIT") | .events[].fixed // empty] | unique | join(","))]
    | @tsv' "$osv_report"
)
```

Advisory columns: package, installed version, advisory ID, aliases, CVSS score, fixed versions. Several fixed versions belong to different release branches: take the one for the installed branch. Exit 0 means no findings for versions checked. Exit 1 means findings, 128 means no packages found, and other codes mean errors.

Compare the inventory with **every input file**, including referenced requirements and lockfiles for the selected build. Use the scanner diagnostics to identify local, unsupported or otherwise skipped packages. Put each missing or unversioned package and its source under **Not Checked**, along with any inputs or packages whose coverage cannot be established. A version in the inventory is extraction evidence, so confirm that the scanner could look it up and that it represents the resolved version before claiming coverage.

**npm audit** (Node.js):

Use `https://registry.npmjs.org/` by default. For a private registry, obtain explicit approval for its exact HTTPS base URL and record it in `private_registry_approved`. Obtain separate approval to send confidential dependency names and versions to the selected registry, including runtime details in the user-agent header and the full dependency tree and additional metadata if the installed client can use Quick Audit. Apply both gates before starting npm.

Run under an operator-controlled network policy that allows outbound registry traffic only to the approved HTTPS origin (scheme, host and port). If the approved private registry has a base path, the policy must also limit requests to that path and its descendants. Verify the policy covers npm and any subprocesses, proxies and every redirect hop. If the policy is missing or unverified, list npm audit under **Not Checked**. A registry flag sets the initial destination. The network policy enforces the boundary. The recipe uses direct or transparently proxied connectivity. If the registry requires an explicit forward proxy in npm configuration or the environment, record this recipe as **Not Checked**.

Use Bash for the setup and the npm audit block below. Leave the OSV report in `osv_report`. Create a separate private destination for npm with `out=$(mktemp)`. Set `project` to the absolute directory containing the inputs to audit. For confidential inputs, first copy the manifest and build’s effective lockfile together into a fresh owner-only directory outside the live checkout. Reconcile and approve the copies as a pair. Point `project` at that stable private snapshot and keep it unchanged through the audit. Set `npm_bin` to an absolute path in a trusted npm installation (including its built-in npmrc), and `trusted` and `confidential` to the verified `true` or `false` values. Set `npm_node_dir` to the absolute trusted directory containing the matching `node` executable if it is outside `/usr/bin`. The recipe puts that directory first on its clean PATH. If a shrinkwrap exists, confirm which lockfile the build consumes and set `npm_lockfile` to that filename, even when only the shrinkwrap is present. If the build consumes neither file, record npm audit under Not Checked. npm 11 and earlier give shrinkwrap precedence. npm 12 uses package-lock.json. The recipe copies a selected shrinkwrap to the equivalent package-lock.json format in staging. Check the trusted npm client’s version before enabling network access. The staging recipe requires Node.js 8 or newer. Use npm 7 or newer with a version 2 or 3 lockfile, and require a client that supports the selected lockfile format. npm 6 is supported only for version 1. Record incompatible combinations under **Not Checked**. Treat `confidential` as true if any data the selected npm client may transmit is confidential, including data sent only on fallback. If confidentiality is unknown, leave it unset and skip npm. After staging and reconciling the private snapshot, obtain approval for those exact copies, the selected client’s disclosure and the registry before setting `metadata_approved=true`. Run the block in that same shell. It consumes the approval setting even when the audit is skipped or fails. Set `registry` and `private_registry_approved` for the approved private registry. Set `egress_origin` to the normalized authorized origin (lowercase hostname and no default port or trailing slash) only after verifying the network policy above, including any approved base-path restriction. The script checks the recorded origin. The operator-controlled policy enforces both origin and path on actual requests.

For a workspace audit, prepare the private snapshot even when the data is public. Include the root manifest, the effective version 2 or 3 lockfile, and each workspace manifest at its original relative path. Reconcile the declared workspaces, links and manifests against the build before setting `workspace_snapshot_verified=true`. Keep the snapshot unchanged through the audit. The recipe copies only those manifest files, excludes all npmrc files and enables workspace audit when the verified snapshot contains workspace entries. Verified snapshots with no workspace matches use root-only audit.

For a registry that requires bearer authentication, use an owner-approved read-only token scoped to the exact approved registry. The owner should run the recipe privately and set `npm_token_file` to the absolute path of an owner-only regular file containing just the token. Set `npm_token_file_approved` and `npm_token_registry_approved` to that exact file path and registry URL after the owner approves the pair for this run. The recipe consumes both approval settings. Keep the token and configuration out of agent inputs and reports. Unset that variable for unauthenticated audits. If the approved private registry uses an internal CA, set `npm_ca_file` to an absolute path to an operator-approved PEM bundle. Leave TLS verification enabled.

```bash
if (
  stage=
  trap 'if [ -n "$stage" ]; then rm -rf -- "$stage" || exit 1; fi' EXIT
  incomplete() {
    printf 'npm audit incomplete (%s). Record this scope under Not Checked.\n' "$1" >&2
    exit 1
  }
  umask 077
  [[ ${out:-} = /* && -f $out && ! -L $out ]] || incomplete 'private temporary report file required'
  if [ -n "${osv_report:-}" ] && [[ $out -ef $osv_report ]]; then
    incomplete 'npm and OSV must use separate report files'
  fi
  : > "$out" || incomplete 'cannot clear report'
  [[ ${npm_bin:-} = /* && -x $npm_bin ]] || incomplete 'trusted npm required'
  node_dir=${npm_node_dir:-/usr/bin}
  [[ $node_dir = /* && $node_dir != *:* && -x $node_dir/node ]] || incomplete 'trusted Node runtime required'
  registry=${registry:-https://registry.npmjs.org/}
  if [[ ! $registry =~ ^(https://([a-zA-Z0-9][a-zA-Z0-9.-]*|\[[0-9A-Fa-f:.]+\])(:[0-9]+)?)(/[a-zA-Z0-9._~/-]*)?$ ]]; then
    incomplete 'unsupported registry URL'
  fi
  registry_path=${registry#"${BASH_REMATCH[1]}"}
  [[ ! $registry_path =~ (^|/)\.\.?(/|$) && $registry_path != *//* ]] || incomplete 'registry path is not canonical'
  registry_origin=$(env -i "$node_dir/node" -e 'process.stdout.write(new (require("url").URL)(process.argv[1]).origin)' "$registry" 2>/dev/null) ||
    incomplete 'invalid HTTPS registry origin'
  [ "${egress_origin:-}" = "$registry_origin" ] || incomplete 'egress policy unverified'
  registry_is_private=false
  if [[ $registry_origin != https://registry.npmjs.org || ( -n $registry_path && $registry_path != / ) ]]; then
    registry_is_private=true
    [ "${private_registry_approved:-}" = "$registry" ] || incomplete 'private registry approval missing'
  fi
  [ "${trusted:-}" = true ] || incomplete 'project trust unverified'
  [[ ${project:-} = /* ]] || incomplete 'absolute project path required'
  project=$(cd -P -- "$project" && pwd -P) || incomplete 'project inaccessible'
  scratch_root=$(cd -P -- "${TMPDIR:-/tmp}" && pwd -P) || incomplete 'scratch location inaccessible'
  [[ $scratch_root/ != "${project%/}/"* ]] || incomplete 'scratch location inside project'
  stage=$(mktemp -d "$scratch_root/sca-npm.XXXXXXXXXX") || incomplete 'cannot create private staging directory'
  lockfile=${npm_lockfile:-}
  if [[ -e $project/npm-shrinkwrap.json || -L $project/npm-shrinkwrap.json ]]; then
    [ -n "$lockfile" ] || incomplete 'confirm the lockfile used by the build'
  fi
  lockfile=${lockfile:-package-lock.json}
  case $lockfile in package-lock.json|npm-shrinkwrap.json) ;; *) incomplete 'unsupported lockfile name' ;; esac
  for file in package.json "$lockfile"; do
    [[ -f $project/$file && ! -L $project/$file ]] || incomplete 'regular manifest and lockfile required'
  done
  cp -- "$project/package.json" "$stage/package.json" &&
    cp -- "$project/$lockfile" "$stage/package-lock.json" || incomplete 'cannot stage audit inputs'
  cmp -s -- "$project/package.json" "$stage/package.json" &&
    cmp -s -- "$project/$lockfile" "$stage/package-lock.json" || incomplete 'audit inputs changed while staging'
  case ${confidential:-} in
    false) ;;
    true) [ "${metadata_approved:-}" = true ] || incomplete 'metadata approval missing' ;;
    *) incomplete 'metadata confidentiality unverified' ;;
  esac
  cd -- "$stage" || incomplete 'cannot enter staging directory'
  workspace_count=$(jq -ers 'if length != 1 then error("invalid manifest") else
      .[0] | if type != "object" then error("invalid manifest")
      else (.workspaces // [] | if type == "object" then .packages else . end
        | if type == "array" and all(.[]; type == "string" and length > 0)
          then length else error("invalid workspaces") end) end end' package.json) ||
    incomplete 'invalid manifest or workspace declarations'
  workspace_paths=$(jq -rs --argjson count "$workspace_count" '
    def installed: test("(^|/)node_modules/");
    def workspace: (test("[\u0000-\u001f\u007f]") | not)
      and (split("/") | all(.[]; . != "" and . != "." and . != ".." and . != "node_modules"));
    if length != 1 then error("invalid lockfile") else .[0] |
      if .lockfileVersion == 1 and $count == 0 then
        if all(recurse(.dependencies[]?); all(.version?, .resolved?; strings | startswith("file:") | not))
        then empty else error("local dependency") end
      elif .lockfileVersion == 2 or .lockfileVersion == 3 then
        .packages as $packages |
        [$packages | to_entries[] | select(.key != "" and (.key | installed | not)) | .key] as $paths |
        if ($packages[""] | type == "object") and
          ($count > 0 or ($paths | length == 0)) and
          all($paths[]; . as $path | workspace and
            any($packages | to_entries[]; (.key | installed) and .value.link == true and .value.resolved == $path)) and
          all($packages | to_entries[] | select(.key != "");
            .key as $key | .value | type == "object" and
            if .link == true then ($key | installed) and (.resolved as $path | $paths | index($path) != null)
            else ((.link // false) == false) and ((.resolved // "") | startswith("file:") | not) end)
        then $paths[] else error("unsupported workspace or local dependency") end
      else error("unsupported lockfile") end end
    ' package-lock.json) || incomplete 'invalid input or unsupported workspace, local dependency or lockfile layout'
  audit_root=$stage
  workspace_args=(--workspaces=false)
  if (( workspace_count )); then
    [ "${workspace_snapshot_verified:-}" = true ] || incomplete 'workspace snapshot unverified'
  fi
  if [ -n "$workspace_paths" ]; then
    workspace_args=(--workspaces=true --include-workspace-root=true)
    audit_root=$stage/project
    mkdir -- "$audit_root" && mv -- package.json package-lock.json "$audit_root/" ||
      incomplete 'cannot stage workspace root'
    while IFS= read -r workspace; do
      directory=$(cd -P -- "$project/$workspace" && pwd -P) || incomplete 'workspace path inaccessible'
      file=$directory/package.json
      [[ $directory = "$project/$workspace" && -f $file && ! -L $file ]] ||
        incomplete 'workspace manifest must be regular and within the snapshot'
      mkdir -p -- "$audit_root/$workspace" &&
        cp -- "$file" "$audit_root/$workspace/package.json" &&
        cmp -s -- "$file" "$audit_root/$workspace/package.json" || incomplete 'cannot stage workspace manifest'
    done <<< "$workspace_paths"
  fi
  registry_base="$registry_origin${registry_path%/}/"
  env -i "$node_dir/node" - "$registry_base" "$audit_root" <<'NODE' || incomplete 'cannot reconcile dependency versions and origins'
const fs = require('fs')
const URL = require('url').URL
const path = require('path').posix
const readJSON = file => JSON.parse(fs.readFileSync(path.join(process.argv[3], file), 'utf8').replace(/^\uFEFF/, ''))
const lock = readJSON('package-lock.json')
const registry = new URL(process.argv[2])
const root = readJSON('package.json')
const packages = new Map(Object.entries(lock.packages || {}))
const manifests = new Map(packages)
manifests.set('', root)
const legacyPaths = new Map()
function visitLegacy(dependencies, parent = '', trail = []) {
  for (const [name, entry] of Object.entries(dependencies || {})) {
    const install = parent ? parent + '/node_modules/' + name : 'node_modules/' + name
    packages.set(install, entry)
    manifests.set(install, {dependencies: entry.requires})
    legacyPaths.set(install, [...trail, name])
    visitLegacy(entry.dependencies, install, [...trail, name])
  }
}
if (lock.lockfileVersion === 1) visitLegacy(lock.dependencies)
function installation(parent, name) {
  while (true) {
    if (path.basename(parent) !== 'node_modules') {
      const candidate = path.join(parent, 'node_modules', name)
      if (packages.has(candidate)) return candidate
    }
    if (!parent) return undefined
    parent = path.dirname(parent)
    if (parent === '.') parent = ''
  }
}
const alternateSources = new Set()
for (const [parent, manifest] of manifests) {
  const effective = Object.assign({}, manifest.peerDependencies, manifest.devDependencies,
    manifest.dependencies, manifest.optionalDependencies)
  for (const [name, spec] of Object.entries(effective)) {
    if (typeof spec === 'string' && /^(?:https?:|git[+:@]|ssh:|github:|gitlab:|bitbucket:|file:|npm:)|\.tgz$/i.test(spec)) {
      alternateSources.add(installation(parent, name))
    }
  }
}
const overrideArchives = new Set()
function collectOverrideArchives(value) {
  if (value && typeof value === 'object') {
    for (const child of Object.values(value)) collectOverrideArchives(child)
  } else if (typeof value === 'string') {
    const spec = value.startsWith('$') ? Object.assign({}, root.devDependencies,
      root.peerDependencies, root.dependencies, root.optionalDependencies)[value.slice(1)] : value
    if (typeof spec === 'string' && /^https?:/i.test(spec)) overrideArchives.add(new URL(spec).href)
  }
}
collectOverrideArchives(root.overrides)
for (const [install, entry] of packages) {
  if (entry.link || !/(?:^|\/)node_modules\//.test(install)) continue
  const parts = install.split(/(?:^|\/)node_modules\//)
  const name = parts[parts.length - 1]
  let reason
  if (!entry.version || typeof entry.version !== 'string') reason = 'no recorded version'
  else if (!/^\d+\.\d+\.\d+(?:[-+][\w.+-]+)?$/.test(entry.version)) reason = 'non-registry version or locator'
  else if (alternateSources.has(install) || (entry.name && entry.name !== name)) {
    reason = 'non-registry or aliased dependency spec'
  } else if (!entry.resolved) reason = 'no resolved artifact in lockfile'
  else {
    let artifact
    try { artifact = new URL(entry.resolved) } catch (error) {}
    if (!artifact || artifact.origin !== registry.origin || artifact.username || artifact.password ||
        !artifact.pathname.startsWith(registry.pathname) || artifact.search || artifact.hash) {
      reason = 'resolved outside the approved registry or from an unverified locator'
    } else if (overrideArchives.has(artifact.href)) {
      console.log(JSON.stringify({verify_provenance: legacyPaths.get(install) || install,
        reason: 'artifact matches an archive override declaration'}))
    }
  }
  if (reason) console.log(JSON.stringify({not_checked: legacyPaths.get(install) || install, reason}))
}
NODE
  lock_version=$(jq -er '.lockfileVersion' "$audit_root/package-lock.json") || incomplete 'cannot read lockfile version'
  touch user.npmrc global.npmrc || incomplete 'cannot create clean config files'
  if [ -n "${npm_token_file:-}" ]; then
    set +x
    if [[ ${npm_token_registry_approved:-} != "$registry" || ${npm_token_file_approved:-} != "$npm_token_file" ]]; then
      incomplete 'registry token approval does not match the file and registry'
    fi
    [[ $npm_token_file = /* && -f $npm_token_file && -O $npm_token_file && ! -L $npm_token_file ]] ||
      incomplete 'registry token file must be owner-controlled'
    mode=$(stat -c '%a' -- "$npm_token_file" 2>/dev/null) ||
      mode=$(stat -f '%Lp' "$npm_token_file") || incomplete 'cannot check token file permissions'
    [[ $mode =~ ^[0-7]{3,4}$ ]] && (( (8#$mode & 077) == 0 )) ||
      incomplete 'registry token file must be owner-only'
    token=$(cat -- "$npm_token_file") || incomplete 'cannot read registry token'
    [[ $token =~ ^[A-Za-z0-9._~+/-]+=*$ ]] || incomplete 'unsupported registry token format'
    printf '//%s%s/:_authToken=%s\n' "${registry_origin#https://}" "${registry_path%/}" "$token" > user.npmrc ||
      incomplete 'cannot stage registry token'
    unset token
  fi
  ca_args=()
  if [ -n "${npm_ca_file:-}" ]; then
    [ "$registry_is_private" = true ] || incomplete 'custom CA requires an approved private registry'
    [[ $npm_ca_file = /* && -f $npm_ca_file && ! -L $npm_ca_file ]] ||
      incomplete 'approved CA bundle must be an absolute regular file'
    cp -- "$npm_ca_file" "$stage/registry-ca.pem" || incomplete 'cannot stage approved CA bundle'
    ca_args=(--cafile="$stage/registry-ca.pem")
  fi
  status=0
  (cd -- "$audit_root" && env -i PATH="$node_dir:/usr/bin:/bin" HOME="$stage" TMPDIR="$stage" \
    "$npm_bin" audit --prefix="$audit_root" "${workspace_args[@]}" --package-lock-only --ignore-scripts --json --audit-level=info \
    --registry="$registry" --strict-ssl=true "${ca_args[@]}" --userconfig="$stage/user.npmrc" --globalconfig="$stage/global.npmrc" \
    --cache="$stage/cache" --no-update-notifier --fetch-retries=0) \
    > audit.json 2> audit.stderr || status=$?
  if [ -s audit.stderr ]; then
    diagnostics=$(mktemp "${out}.stderr.XXXXXXXX") || incomplete 'cannot create private diagnostics'
    cp -- audit.stderr "$diagnostics" || incomplete 'cannot save private diagnostics'
    printf 'Private npm diagnostics: %q\n' "$diagnostics" >&2
  fi
  if jq -es --argjson status "$status" 'length == 1 and (.[0] |
      .auditReportVersion == 2 and (has("error") | not) and
      (.vulnerabilities | type == "object" and all(.[];
        (.name | type == "string" and length > 0) and
        (.nodes | type == "array" and length > 0 and all(.[]; type == "string")) and
        (.via | type == "array" and length > 0 and all(.[];
          type == "string" or (type == "object" and (.url | type == "string") and (.range | type == "string")))) and
        (.fixAvailable | type == "boolean" or type == "object"))) and
      (.vulnerabilities | length) == .metadata.vulnerabilities.total and
      $status == (if .metadata.vulnerabilities.total == 0 then 0 else 1 end))' audit.json >/dev/null 2>&1; then
    report_format=modern
  elif [ "$lock_version" -eq 1 ] && jq -es --argjson status "$status" 'length == 1 and (.[0] |
      .auditReportVersion == null and (has("error") | not) and
      (.advisories | type == "object" and all(.[];
        (.module_name | type == "string" and length > 0) and
        (.url | type == "string") and (.vulnerable_versions | type == "string") and
        (.patched_versions | type == "string") and (.findings | type == "array" and length > 0 and
          all(.[]; (.version | type == "string" and length > 0) and
            (.paths | type == "array" and length > 0 and all(.[]; type == "string")))))) and
      (.metadata.vulnerabilities | type == "object" and length > 0 and all(.[]; type == "number" and . >= 0)) and
      (((.metadata.vulnerabilities | [.[]] | add) > 0) == ((.advisories | length) > 0)) and
      ($status == (if (.advisories | length) == 0 then 0 else 1 end)))' audit.json >/dev/null 2>&1; then
    report_format=legacy
  else
    error_code=$(jq -r '.error.code // empty | strings' audit.json 2>/dev/null) || error_code=
    case $error_code in
      E401|E403|ENEEDAUTH) reason='registry denied audit access' ;;
      ECONNREFUSED|ECONNRESET|ENOTFOUND|EAI_AGAIN|ETIMEDOUT|EHOSTUNREACH|ENETUNREACH)
        reason='registry connection failed' ;;
      CERT_HAS_EXPIRED|SELF_SIGNED_CERT_IN_CHAIN|DEPTH_ZERO_SELF_SIGNED_CERT|UNABLE_TO_VERIFY_LEAF_SIGNATURE|ERR_TLS_CERT_ALTNAME_INVALID)
        reason='registry TLS check failed' ;;
      *) reason='npm failed or returned an invalid report' ;;
    esac
    incomplete "$reason (exit $status)"
  fi
  cp -- audit.json "$out" || incomplete 'cannot save report'
  if [ "$report_format" = modern ]; then
    jq -r '.vulnerabilities[] | [.name, (.nodes|join(",")), ([.via[]|objects|.url + " " + .range]|join("; ")), (.fixAvailable|tostring)] | @tsv' "$out"
  else
    jq -r '.advisories[] | . as $advisory | .findings[] |
      [$advisory.module_name, .version, (.paths|join(",")),
       $advisory.url, $advisory.vulnerable_versions, $advisory.patched_versions] | @tsv' "$out"
  fi
); then
  unset metadata_approved npm_token_file_approved npm_token_registry_approved
else
  npm_audit_status=$?
  unset metadata_approved npm_token_file_approved npm_token_registry_approved
  (exit "$npm_audit_status")
fi
```

Staging excludes the original project, user and global npmrc files and the inherited environment. The isolated user configuration contains only the optional approved token. The optional approved CA bundle is passed as a separate argument. The registry must support the client’s audit and metadata endpoints. The recipe removes its staging directory on exit. When npm emits stderr, the recipe saves it to a private file beside the report and prints its location. Review that file privately for skipped packages or incomplete coverage, record only a sanitized reason, and remove it when finished. Treat each `not_checked` entry as a preliminary coverage gap and reconcile it with the selected lockfile and the audit. Report it under **Not Checked** if independent evidence does not establish coverage. If validation succeeds, an empty modern vulnerabilities object or legacy advisories object in the saved report means npm found no vulnerabilities for the dependency versions it checked. A nonempty object retains findings even when npm exits 1. A missing or invalid report, a transport error or an unsupported layout leaves coverage incomplete. A legacy report cannot establish coverage for a newer lockfile. Registry advisories establish coverage only for artifacts the registry covers. For each locked package, confirm the actual package name and version used for the advisory lookup, and independently match the locked artifact to that release in approved registry metadata or equivalent trusted evidence. Match the published integrity digest where available and check the artifact locator, including mirrors and scoped registry paths. A matching origin or base path alone cannot establish this identity. Investigate each `verify_provenance` entry to determine whether an override was effective. Record any package whose artifact identity or advisory coverage remains unverified under **Not Checked**.

If a local dependency or unsupported workspace layout prevents staging, keep npm audit under **Not Checked** for that lockfile. Audit the registry packages separately using the exact names and resolved versions from the build’s effective lockfile. Use cached npm advisories or the per-package OSV lookup below after the applicable disclosure approval. Record that evidence per package, and list local, unmapped or unversioned entries as **Not Checked** until independent evidence establishes their coverage.

For npm 6 reports, read each advisory’s URL and affected and patched versions from `.advisories`. Reconcile scoped names, Git dependencies and omitted inputs separately because old npm clients can scrub them. For modern reports, the advisory ID is the end of `.via[].url`. `.fixAvailable` describes npm's proposed upgrade. Its object form names a direct dependency and version. Use the affected range in `.via[].range` or osv-scanner to identify the fixed release. Read the installed version from `.packages["<node>"].version` in the selected lockfile, or follow the dependency path in `.dependencies` in a version 1 lockfile.

**pip-audit** (Python, fully pinned file; these flags stop pip from resolving or building anything):

```bash
(
  pip_report=$(mktemp) || { printf 'Cannot create private report.\n' >&2; exit 1; }
  printf 'Private report: %q\n' "$pip_report"
  pip_status=0
  pip-audit -r requirements.txt --no-deps --disable-pip --format=json --output="$pip_report" || pip_status=$?
  if ! jq -es --argjson status "$pip_status" '
      length == 1 and (.[0] | (has("error") | not) and
      (.dependencies | type == "array" and all(.[]; (.name | type == "string") and
        (if has("vulns") then
          (.version | type == "string" and length > 0) and
          (.vulns | type == "array" and all(.[];
          (.id | type == "string" and length > 0) and
          (.aliases | type == "array" and all(.[]; type == "string")) and
          (.fix_versions | type == "array" and all(.[]; type == "string"))))
        else
          (.skip_reason | type == "string" and length > 0)
        end))) and
      $status == (if any(.dependencies[]; (.vulns // [] | length > 0)) then 1 else 0 end))
    ' "$pip_report" >/dev/null; then
    printf 'pip-audit incomplete (exit %s). Record this scope under Not Checked.\n' "$pip_status" >&2
    exit 1
  fi
  jq -r '.dependencies[] | .name as $n | .version as $v | .vulns[]? | [$n, $v, .id, (.aliases|join(",")), (.fix_versions|join(","))] | @tsv' "$pip_report" || { printf 'Cannot render pip-audit findings.\n' >&2; exit 1; }
  jq -r '.dependencies[] | select(.skip_reason) | [.name, .skip_reason] | @tsv' "$pip_report"    # not audited
)
```

List every skipped or unrepresented package under Not Checked. The recipe retains findings when exit 1 agrees with a valid report. Without those two flags pip-audit resolves with pip, which can run package build code.

**govulncheck** (Go; reads the source, so it also answers reachability):

```bash
(
  go_report=$(mktemp) || { printf 'Cannot create private report.\n' >&2; exit 1; }
  printf 'Private report: %q\n' "$go_report"
  govulncheck -format json ./... > "$go_report" &&
  jq -rs '[.[] | select(.finding) | .finding] | group_by([.osv, .trace[0].module])[] | . as $g
    | ([$g[] | select(.trace[0].function)] | first) as $c | ($c // $g[0]) as $f
    | [$f.osv, $f.trace[0].module, $f.trace[0].version, ($f.fixed_version // "-"),
       (if $c then "reachable" else "not reachable" end), ($c.trace[0].function // "-"),
       ($c.trace[-1].position // null | if . then "\(.filename):\(.line)" else "-" end)] | @tsv' "$go_report"
)
```

govulncheck emits module, package and symbol findings for one advisory, so group by advisory ID and affected module. A module row is `reachable` if any of its findings has a function. If you summarize across modules, report an advisory as reachable when any module row is reachable and retain every affected module and fixed version. Columns: advisory ID, module, installed version, fixed version, state, affected function, call site. CVE and GHSA aliases are in the `.osv.aliases` of the matching record. Record a nonzero JSON-mode exit under Not Checked. With `-format json` the exit code is 0 even with findings; in text mode 3 means vulnerabilities in called code.

**trivy** (multi-ecosystem, also images; excludes development dependencies unless `--include-dev-deps`):

```bash
(
  report=$(mktemp) || exit 1
  trap 'rm -f -- "$report"' EXIT
  if ! trivy fs --format json --scanners vuln --disable-telemetry --skip-version-check \
      --list-all-pkgs --output "$report" "<project_path>"; then
    printf 'Trivy scan incomplete (scanner failed). Record the affected scope under Not Checked.\n' >&2
    exit 1
  fi
  if ! jq -es 'length == 1 and (.[0] | .SchemaVersion == 2 and
      (.Results | type == "array" and length > 0 and
        all(.[]; (.Target | type == "string" and length > 0) and
          (if has("Packages") then (.Packages | type == "array") else true end) and
          (if has("Vulnerabilities") then (.Vulnerabilities | type == "array" and
            all(.[]; (.VulnerabilityID | type == "string" and length > 0))) else true end)) and
        any(.[]; .Packages | type == "array" and length > 0)))' "$report" >/dev/null; then
    printf 'Trivy scan incomplete (invalid report or no package inventory). Record the affected scope under Not Checked.\n' >&2
    exit 1
  fi
  jq -r '.Results[] | .Target as $target |
    (.Packages[]? | ["Package", $target, .Name, .Version] | @tsv),
    (.Vulnerabilities[]? | ["Advisory", $target, .PkgName, .InstalledVersion,
      .VulnerabilityID, .FixedVersion, .Severity] | @tsv)' "$report"
)
```

Trivy exits 0 even with findings in this invocation. Compare the listed targets and packages with the intended inputs, and review diagnostics for skipped or failed analysis. Put any gaps under **Not Checked**. To scan without online dependency lookups or database updates, use a populated cache with `--offline-scan --skip-db-update --skip-java-db-update`.

**No scanner available:** ask the user to install one. Apply the confidentiality rule above before using the OSV API. Query each exact lockfile version. Start with an unset or empty `page_token`. After each valid page, pass its `next_page_token` as `page_token` in the next request for the same package and version. Count a package as checked only after a valid page has no continuation token. An empty response object (`{}`) or empty `vulns` array on the final page means no advisories on that page.

```bash
(
  page=$(mktemp) || exit 1
  trap 'rm -f -- "$page"' EXIT
  request=$(jq -n --arg name "<name>" --arg ecosystem "<ecosystem>" \
    --arg version "<version>" --arg token "${page_token:-}" '
    {package: {name: $name, ecosystem: $ecosystem}, version: $version}
    + (if $token == "" then {} else {page_token: $token} end)') || exit 1
  if ! http=$(curl --fail --silent --show-error --max-time 60 --output "$page" \
      --write-out '%{http_code}' --json "$request" https://api.osv.dev/v1/query) ||
      [ "$http" != 200 ] ||
      ! jq -es 'length == 1 and (.[0] | type == "object" and
        (keys - ["next_page_token", "vulns"] | length == 0) and
        (if has("vulns") then (.vulns | type == "array" and
          all(.[]; (.id | type == "string" and length > 0))) else true end) and
        (if has("next_page_token") then (.next_page_token | type == "string") else true end))' "$page" >/dev/null; then
    printf 'OSV query incomplete. Record the package and version under Not Checked.\n' >&2
    exit 1
  fi
  cat "$page"
)
```

Under **Not Checked**, list each package and version whose lookup failed, returned an invalid response, was skipped, or stopped before the last page (including a repeated continuation token). Retain any advisories already validated from earlier pages.

### 3. Analyze results

For each vulnerability:

1. **Determine reachability** and record one state with its evidence:

   | State | Evidence required |
   |-------|-------------------|
   | `reachable` | A call path from this project to the affected function, cited as file:line |
   | `not reachable` | The affected function is known and no call to it exists; cite the search or tool output, including calls made inside other dependencies |
   | `unknown` | Anything else, including an import with no function-level data |

   `unknown` never lowers severity. For Go, use the govulncheck state per advisory and module; `not reachable` holds only for the scanned build, not for calls through reflection, behind other build tags or only from tests (`-test`).
2. **Set severity**: start from the advisory's rating. If it has none, use the rating of its CVE or GHSA alias; if there is none, rate from the advisory text, mark it `unrated by source` and never omit it. Move a rating only for a stated reason about this deployment, such as the input the affected function receives or a `not reachable` result.
3. **Identify the fix**: the fixed version, whether it is a major bump, and whether a direct dependency or a transitive one must change.

Run osv-scanner even when another tool is used: of these, only it shows `MAL-` IDs. A `MAL-` ID, or an advisory describing malware or embedded malicious code (CWE-506), means the release is malicious: report it as CRITICAL, remove it, and rotate credentials that were present where it was installed or run.

### 4. Check dependency health

Report a flag only with the evidence in this table.

| Check | Test | Result |
|-------|------|--------|
| Typosquat | A direct dependency's name differs from a widely used package by one character, separator or scope, and `npm view <name> time.created repository.url` (or the registry page) shows a new release history or a different or missing source repository | `Finding` for review, confidence LOW |
| License | Only if the user gives an allowed list: `osv-scanner scan source --licenses="MIT,Apache-2.0" --lockfile=<lockfile>` (SPDX IDs; uses deps.dev) | List each package outside it |
| Maintenance | The registry marks the package deprecated (`npm view <name> deprecated`), its source repository is archived, or an advisory has no fixed version | Flag with the source. Release age alone is not a flag |
| End of life | A runtime or base-image version (Dockerfile `FROM`, `engines`, `.python-version`, `go` directive) is past the vendor's end-of-life date | Flag with the vendor page |
| Unused | No import, script or configuration uses a direct dependency (cite the search) | Flag for removal |

Apply the confidentiality rule in step 2 to registry, source-host and license lookups. For an approved `npm view` lookup, use the same verified egress policy, trusted npm and isolated configuration, cache and environment as the audit. Run it from a fresh private directory outside the project with a minimal `package.json` containing `{}` and no project npmrc. An approved lookup can retrieve `dist.integrity` and `dist.tarball` for the exact locked package and version to establish provenance. Match the returned metadata against the locked artifact before relying on it for dependency-health findings. Record unresolved provenance under **Not Checked**. Pass `--prefix` with that directory’s absolute path, `--workspaces=false` and `--registry="$registry"` for the approved registry. For an authenticated lookup, the owner creates the same scoped token entry in the fresh private user configuration and removes it with the temporary directory. If the registry needs an internal CA, use the same approved CA bundle and keep `--strict-ssl=true`.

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
- **Vulnerabilities found**: [X critical, Y high, Z medium, W low; note any `unrated by source`]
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
[Manifests without a lockfile, unversioned or skipped packages, incomplete lookups and scans, files no scanner read, ignore-file entries and ignored CVEs with reasons; OS packages, servers, DBMS and vendored or CDN-loaded scripts unless scanned]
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
