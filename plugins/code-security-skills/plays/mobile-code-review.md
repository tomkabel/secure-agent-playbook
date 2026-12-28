# Play: Mobile Code Review

Source-only security review of native Android and iOS mobile application source code against all 8 [OWASP MASVS v2.1.0](https://mas.owasp.org/MASVS/) control groups, using extracted [MASTG](https://mas.owasp.org/MASTG/) Static Analysis content from `../data/mastg/` as the per-control verification recipe. MASVS-RESILIENCE findings carry a static-only notice; MASVS-PRIVACY-2/3 findings carry a runtime-data-flow caveat.

**Contents:** [Trigger conditions](#trigger-conditions) · [Inputs](#inputs) · [Procedure](#procedure) · [Verification](#verification) · [Output format](#output-format) · [References](#references)

## Trigger Conditions

Run this play when:

- A native mobile codebase or PR is under review (Android: Java/Kotlin/Gradle; iOS: Swift/Obj-C/Xcode)
- A `security-team-lead` assessment detects mobile artifacts during Phase 1 reconnaissance
- The user explicitly requests "review this mobile app for security"

Do **not** run when only built artifacts (APK/IPA) are present — flag and stop. Built-artifact static analysis is out of scope for this play.

## Inputs

- A mobile source tree (or PR diff against one)
- Optional: a target sensitivity statement (banking, healthcare, consumer, internal)
- Optional: a deployment-context statement (Play Store, App Store, enterprise distribution)

## Procedure

### 1. Scope & Context

Establish:

- Languages present (Java, Kotlin, Swift, Obj-C, Dart, JS)
- Platform(s) targeted (Android, iOS, cross-platform shell only)
- App type (consumer, banking, internal, B2B)
- Sensitive data handled (credentials, PII, financial, health)
- Exposure model (public app store, enterprise distribution, internal)

### 2. Platform Detection

Detect platform via fingerprints:

| Platform | Fingerprints |
|---|---|
| Android | `AndroidManifest.xml`, `build.gradle[.kts]`, `*.java`, `*.kt`, `src/main/AndroidManifest.xml`, `proguard-rules.pro` |
| iOS | `Info.plist`, `*.xcodeproj`, `*.xcworkspace`, `*.swift`, `*.m`, `*.mm`, `Podfile`, `Package.swift`, `*.entitlements` |
| Cross-platform shell | `pubspec.yaml` (Flutter), `package.json` with `react-native` dep, `capacitor.config.*` |

If only a cross-platform shell is detected and no native code of its own exists, declare **partial coverage** in the scope summary. Still review the shell's Android manifest, network security config, `Info.plist` and entitlements against the group tables, and report Dart or JS security issues found on the way.

### 3. Systematic Review by MASVS Group

**Optional scanner pass before the walk:** if opengrep or semgrep and a local Android or iOS rule folder are available, run it; do not fetch rules without the user's agreement.

```bash
(
  set -o pipefail
  tmp=$(mktemp -d) || exit 1
  trap 'find "$tmp" -depth -delete' EXIT
  cd "<source_dir>" || exit 1
  # Inventory the agreed source scope independently of scanner ignore rules.
  find . -name .git -prune -o \( -type f -o -type l \) -print0 |
    jq -Rs 'split("\u0000") | map(select(length > 0) | ltrimstr("./"))' > "$tmp/expected.json" || exit 1

  status=0
  opengrep scan --config "<rule_dir>" --strict --verbose --json --output="$tmp/report.json" . || status=$?
  if ! jq -es 'length == 1 and (.[0] |
      (.results | type == "array") and (.errors | type == "array") and
      (.paths.scanned | type == "array" and all(.[]; type == "string")) and
      ((.paths.skipped // []) | type == "array"))' "$tmp/report.json" >/dev/null; then
    printf 'Mobile scanner coverage incomplete (invalid report, exit %s).\n' "$status" >&2
    exit 1
  fi

  jq -r --slurpfile expected "$tmp/expected.json" '
    (.paths.scanned | map(ltrimstr("./")) | unique) as $scanned |
    (["Scanned paths", ($scanned | length)] | @tsv),
    (($expected[0] - $scanned)[] | ["Unscanned", .] | @tsv),
    (.paths.skipped[]? | ["Skipped", .path, .reason] | @tsv),
    (.errors[] | ["Scanner error", .level, (.type | tostring), .path] | @tsv),
    (.results[] | [.check_id, .path, .start.line] | @tsv)
  ' "$tmp/report.json" || exit 1

  if [ "$status" -ne 0 ] || ! jq -e --slurpfile expected "$tmp/expected.json" '
      (.paths.scanned | map(ltrimstr("./"))) as $scanned |
      ($scanned | length > 0) and ($expected[0] - $scanned | length == 0) and
      ((.paths.skipped // []) | length == 0) and (.errors | length == 0)
    ' "$tmp/report.json" >/dev/null; then
    printf 'Mobile scanner coverage incomplete (exit %s); reconcile paths and errors in the walkthrough.\n' "$status" >&2
    exit 1
  fi
)
```

Use an absolute path to the local rule folder and keep the temporary directory outside the source tree. Narrow the independent inventory to the agreed paths for a scoped review, and record the exclusions. With semgrep, use `semgrep scan --metrics=off` and the same other flags. Record the tool, version, rule folder and scan scope. A warning in `.errors` can mean only part of a file was analyzed, even when the path appears in `.paths.scanned`. Review errored, skipped and missing paths in the walkthrough or list them with reasons under **Not Covered**. Confirm each scanner lead in the source. Without a scanner or rules, search for the signals in the group tables below.

Walk the 8 groups in priority order. For each group, load the group overview from `../data/masvs/MASVS-<GROUP>.md` and the individual controls (`../data/masvs/MASVS-<GROUP>-<N>.md`). For each control:

1. Read the `mastg_tests:` list in the MASVS file.
2. For each MASTG test ID, load `../data/mastg/MASTG-TEST-####.md`. Use it only if its `platform` is a detected platform or `network`, it has a body (some files are empty placeholders), and it can be applied to source: `type` includes `static`, or a `v1`/`v1-fallback` test has a static analysis section. List other tests for a detected platform under Dynamic-Test Follow-Up (when they need a running app) and Not Covered.
3. Apply the test's static analysis section (V1) or Steps/Observation/Evaluation (V2) to the source tree; where a step says to reverse engineer the app, read the source and config files instead.
4. Emit findings citing the MASVS control + the MASTG test ID + version (annotate `[V1 — no V2 successor]` when the test's `upstream_version` is `v1` or `v1-fallback`).
5. If the control has no usable test (`mastg_tests:` is empty, or every listed test is missing or fails the conditions in item 2), assess it against its Description and the group's signal table, cite the MASVS control only, cap confidence at MEDIUM, and list the control in the report as not covered by a MASTG test. For PRIVACY controls on Android, also apply `MASTG-TEST-0254` (dangerous permissions) and cite it when it informed the finding.

**Play rule — RESILIENCE caveat:** Findings against any `MASVS-RESILIENCE-*` control are static-signal-only by physics. Append the RESILIENCE static-only notice and report a missing control (root, debugger, tamper or obfuscation protection) as a finding only if the sensitivity statement calls for resilience (MAS profile R), otherwise as INFORMATIONAL; cap confidence at MEDIUM unless backed by an unambiguous build-flag signal (e.g. a literal `android:debuggable="true"` in a release manifest, which stays HIGH). Append referenced MASTG test IDs to the dynamic-test follow-up list at the end of the report.

**Play rule — PRIVACY runtime caveat:** Findings against `MASVS-PRIVACY-2` or `MASVS-PRIVACY-3` (the data-handling-in-practice controls) cannot be fully assessed from source — they require runtime data-flow tracing. Cap confidence at LOW for any such finding that depends on data-flow inference. Append to the dynamic-test follow-up list.

**Play rule — MASTG cross-references in findings:** Each MASTG test you load may cite other MASTG entities via `@MASTG-<KIND>-####` strings in its body (e.g. `@MASTG-TECH-0056`, `@MASTG-TOOL-0073`). `../data/mastg/` extracts only `MASTG-TEST-*` — the other entities (TECH, TOOL, APP, KNOW, BEST, DEMO, …) live upstream only. Surface them per-finding so the reader can follow them at the OWASP MASTG source:

1. While walking the MASTG tests that inform a finding, extract every `@MASTG-([A-Z]+)-(\d+)` from each test body.
2. Discard any match where `KIND == TEST` — already cited in `OWASP Ref`.
3. Group the remaining IDs by `KIND` alphabetically and emit a `MASTG references:` bullet on the finding. Within each KIND, sort IDs numerically. Omit the bullet entirely when the informing tests carry no non-TEST refs.
4. Do not interpret what each KIND means and do not fabricate per-page URLs. Point readers to the upstream roots once at the top of the report (see Output Format).

Per-finding rendering shape:

    - **MASTG references**:
      - TECH: MASTG-TECH-0056, MASTG-TECH-0095
      - TOOL: MASTG-TOOL-0073

**CWE mapping via MASWE:**

1. Take the MASWE ID from the `weakness:` field of the test that informed the finding. A test without that field gives `CWE: unresolved`.
2. The bundled tests use MASWE's earlier (beta) numbering, and the current catalog reuses those numbers for other weaknesses. In the [current entries](https://github.com/OWASP/maswe/tree/main/weaknesses), find the one whose `mappings.maswe-beta` lists your ID and take its `mappings.cwe`. Print that entry's current ID in the report; its page on <https://mas.owasp.org/MASWE/> shows the same CWE. Do not open the entry that merely has the same number.
3. If that lookup is not possible (offline, or no entry lists the ID), write `CWE: unresolved (MASWE-NNNN)` and give the ID as `MASWE-NNNN (beta)`; with no test and therefore no ID, write `CWE: unresolved`. Do not pick a CWE from memory or by resemblance.

**OpenCRE:** resolve the CWE through the API lookup in [templates/finding.md](../templates/finding.md), and omit the line when there is no result.

#### A. MASVS-STORAGE

MASVS refs: `../data/masvs/MASVS-STORAGE.md`, `../data/masvs/MASVS-STORAGE-1.md`, `../data/masvs/MASVS-STORAGE-2.md`

| Check | Android signal | iOS signal |
|---|---|---|
| Secrets in default prefs | `SharedPreferences` for tokens | `NSUserDefaults` for tokens |
| KeyStore / Keychain misuse | Sensitive values stored without Android Keystore-backed encryption; KeyStore alias reuse | Missing/weak `kSecAttrAccessible*` |
| Backup leakage | `allowBackup` not set to `false` (it defaults to `true`) and no `dataExtractionRules`/`fullBackupContent` excluding sensitive files | `Documents/` data without `NSURLIsExcludedFromBackupKey` |
| External storage | `getExternalFilesDir` for secrets | App-group container for secrets |
| Logging | `Log.d` of secrets | `NSLog`/`print` of secrets |

#### B. MASVS-CRYPTO

MASVS refs: `../data/masvs/MASVS-CRYPTO.md`, `../data/masvs/MASVS-CRYPTO-1.md`, `../data/masvs/MASVS-CRYPTO-2.md`

| Check | Android signal | iOS signal |
|---|---|---|
| Weak algorithms | `Cipher.getInstance("DES")`, `MD5`, `SHA1` for security | `CC_MD5`, `CCCrypt(DES)` |
| Insecure mode | `AES/ECB`, or `Cipher.getInstance("AES")` with no mode (ECB by default) | `kCCOptionECBMode` |
| Hard-coded keys | `byte[] key = {...}` | `let key: [UInt8] = [...]` |
| Deterministic IV/nonce | `IvParameterSpec(new byte[16])` | `[UInt8](repeating: 0, count: 16)` |
| Weak RNG | `java.util.Random` for security values | `rand`, `random`, `*rand48` for security values |

#### C. MASVS-AUTH

MASVS refs: `../data/masvs/MASVS-AUTH.md`, `../data/masvs/MASVS-AUTH-1.md`, `../data/masvs/MASVS-AUTH-2.md`, `../data/masvs/MASVS-AUTH-3.md`

| Check | Android signal | iOS signal |
|---|---|---|
| Local auth bypass | JWT verified locally with hard-coded key | JWT decoded without signature verify |
| Biometric flags | `BIOMETRIC_WEAK` | `LAContext.evaluatePolicy(.deviceOwnerAuthentication)` without strong policy |
| OAuth public client | Missing PKCE | Missing PKCE |
| Biometric not bound to a key | `BiometricPrompt.authenticate` without a `CryptoObject`, or device-credential fallback on a sensitive operation | `LAContext` result used as the only gate, with no Keychain access-control item |
| Token storage | Tokens in `SharedPreferences` plaintext | Tokens in `NSUserDefaults` plaintext |

#### D. MASVS-NETWORK

MASVS refs: `../data/masvs/MASVS-NETWORK.md`, `../data/masvs/MASVS-NETWORK-1.md`, `../data/masvs/MASVS-NETWORK-2.md`

| Check | Android signal | iOS signal |
|---|---|---|
| Cleartext traffic | NSC permits cleartext; `usesCleartextTraffic="true"` with no NSC; no NSC, no `usesCleartextTraffic` attribute, and `targetSdk` 27 or lower | `NSAllowsArbitraryLoads` or a per-domain `NSExceptionAllowsInsecureHTTPLoads` true |
| Trust-all | Custom `TrustManager` accepting all | `URLSessionDelegate` accepts all `URLAuthenticationChallenge` |
| Pinning missing (domains the developer controls) | No `CertificatePinner`, NSC `<pin-set>` or custom validator | No `NSPinnedDomains` or custom `URLSession` validator |
| Mixed content | `WebView.setMixedContentMode(MIXED_CONTENT_ALWAYS_ALLOW)` | `WKWebView` configured to load mixed content |

#### E. MASVS-PLATFORM

MASVS refs: `../data/masvs/MASVS-PLATFORM.md`, `../data/masvs/MASVS-PLATFORM-1.md`, `../data/masvs/MASVS-PLATFORM-2.md`, `../data/masvs/MASVS-PLATFORM-3.md`

| Check | Android signal | iOS signal |
|---|---|---|
| Exported components | `android:exported="true"` without `permission` | URL schemes registered, no validation |
| Intent / deep link | `Intent.getStringExtra` flowing to SQL/file/web | `application(_:open:)` without origin check |
| WebView bridge | `addJavascriptInterface` exposing native methods | `WKUserContentController` accepting any-origin messages |
| Screen capture | Missing `FLAG_SECURE` on sensitive activities | Missing background blur on app switch |
| Pasteboard | `ClipboardManager` for secrets | `UIPasteboard.general` for secrets |

#### F. MASVS-CODE

MASVS refs: `../data/masvs/MASVS-CODE.md`, `../data/masvs/MASVS-CODE-1.md`, `../data/masvs/MASVS-CODE-2.md`, `../data/masvs/MASVS-CODE-3.md`, `../data/masvs/MASVS-CODE-4.md`

| Check | Android signal | iOS signal |
|---|---|---|
| Outdated SDK | `minSdk` admits an OS version that no longer gets security updates (cite the vendor page) | Deployment target admits such a version |
| Vulnerable libs | Outdated `dependencies {}` versions | Outdated `Podfile.lock` / `Package.resolved` |
| Dangerous APIs | `Runtime.exec`, `WebView.evaluateJavascript` with user input | `NSTask`, `String(format:)` with user-controlled format |
| Deserialization | Untrusted `ObjectInputStream`, JSON `@JsonTypeInfo` polymorphism | `NSKeyedUnarchiver` of untrusted input |
| Error handling | Stack traces in release logs | `print(error)` to OSLog in release |

Cross-reference: defer detailed library CVE analysis to `sca-audit`.

#### G. MASVS-RESILIENCE (static signals only)

MASVS refs: `../data/masvs/MASVS-RESILIENCE.md`, `../data/masvs/MASVS-RESILIENCE-1.md`, `../data/masvs/MASVS-RESILIENCE-2.md`, `../data/masvs/MASVS-RESILIENCE-3.md`, `../data/masvs/MASVS-RESILIENCE-4.md`
MASTG tests: the IDs in each RESILIENCE control's `mastg_tests:` list.

Useful starting-point signals while reading the MASTG content:

| Check | Android signal | iOS signal |
|---|---|---|
| Debuggable in release | `android:debuggable="true"` | `DEBUG` build configuration shipped |
| Obfuscation | Release build type has `minifyEnabled`/`isMinifyEnabled` false or absent | Symbols not stripped |
| Root/jailbreak detection | `RootBeer` / `SafetyNet` / Play Integrity absent | `IOSSecuritySuite` / `DTTJailbreakDetection` absent |
| Anti-debug / anti-tamper | `isDebuggerAttached` patterns absent | `ptrace(PT_DENY_ATTACH)` absent |

The RESILIENCE play rule at the top of §3 governs confidence and the dynamic-test follow-up list for every finding produced here.

#### H. MASVS-PRIVACY (partial — data-flow controls deferred)

MASVS refs: `../data/masvs/MASVS-PRIVACY.md`, `../data/masvs/MASVS-PRIVACY-1.md`, `../data/masvs/MASVS-PRIVACY-2.md`, `../data/masvs/MASVS-PRIVACY-3.md`, `../data/masvs/MASVS-PRIVACY-4.md`
MASTG tests: the PRIVACY controls have no `mastg_tests:` entries. On Android, use `MASTG-TEST-0254` (step 5 of the walk).

Useful starting-point signals while reading the MASTG content:

| Check | Android signal | iOS signal |
|---|---|---|
| Permission minimization | Manifest `<uses-permission>` declared but unused | `Info.plist` `Usage Description` keys with no code path |
| Sensitive permissions | `READ_CONTACTS` + `INTERNET` co-occurrence without justification | `NSContactsUsageDescription` + analytics SDK |
| Third-party SDKs | `firebase-analytics`, `facebook-sdk`, `appsflyer`, `adjust` declared | Same Pods/Packages declared |
| Tracking transparency | n/a | `App Tracking Transparency` framework usage |
| Data exfil paths | Telemetry to non-prod endpoints | Same |

The PRIVACY play rule at the top of §3 governs confidence for any finding against `MASVS-PRIVACY-2` or `MASVS-PRIVACY-3` and appends the MASTG test IDs to the dynamic-test follow-up list.

### 4. Diff-Specific Analysis (for PRs)

When invoked on a PR diff:

- Focus on changed lines plus 3 lines of context
- Verify that pinning, permissions, manifest flags, and crypto choices were not weakened (compare new vs. old)
- Verify that any new exported activity / URL scheme has matching permission / validation
- Verify that newly-added third-party SDKs do not silently bypass network-security config

### 5. Produce Findings

Populate [templates/finding.md](../templates/finding.md) exactly. The one mobile-specific extension is the `MASTG references:` bullet emitted per the cross-references play rule in §3. Per-field rules for mobile findings:

- **`CWE`** — mandatory; resolved via the MASWE mapping in §3, or `unresolved` as described there.
- **`CVE`** — N/A for source-code weaknesses unless an exploited library is a direct trigger.
- **`OpenCRE`** — from the template's API lookup; omit when there is no result.
- **`OWASP Ref`** — `MASVS-<GROUP>-<N>, MASWE-<NNNN>, MASTG-TEST-<NNNN> (dynamic verification recommended)`, with the current MASWE ID from §3 (or `MASWE-<NNNN> (beta)`), plus any overlapping ASVS requirement (form `v5.0.0-6.2.4`) or `Top 10 A##:2021`. Cite only the MASVS control when no bundled test informed the finding.
- **`ID`** — `F-01`, `F-02`, …, unique within the report.
- **`Location`, `Impact`, `Evidence`, `Remediation`, `Confidence`** — per the standard template.
- **`MASTG references`** — mobile-only extension. Emit per the cross-references play rule in §3. Omit when the informing tests carry no non-TEST `@MASTG-<KIND>-####` refs.

Report-level rules:

- **Sort** findings by severity: CRITICAL > HIGH > MEDIUM > LOW > INFORMATIONAL.
- **Deduplicate** cross-group findings — e.g. a hard-coded key affecting both CRYPTO and STORAGE: keep one finding, cite the most specific MASVS control in `OWASP Ref`, and note the secondary group in `Impact`.

## Verification

- Reopen the location of each CRITICAL and HIGH finding and search for a mitigating control: a manifest or config override, a build-variant file, a server-side check, or test-only code. Drop or downgrade what does not hold.
- After a fix, rerun the same scanner rule or signal search and reapply the same MASTG test.

## Output Format

```markdown
## Mobile Code Review: [Target]

### Scope
- **Platform**: Android | iOS | both | cross-platform shell (partial coverage)
- **App type**: [consumer | banking | internal | B2B]
- **Data sensitivity**: [credentials | PII | financial | health | none]
- **Source-only confirmed**: yes | no
- **Files reviewed**: [count]

> All `MASTG-*` IDs below cross-reference OWASP MASTG.
> Canonical content: <https://github.com/OWASP/mastg> · <https://mas.owasp.org/MASTG/>

### Findings
[Finding template for each issue, sorted by severity, with the per-field rules of step 5]

### Not Covered
[Controls with no MASTG test, files and checks skipped, and why]

### Positive Observations
[Security controls that ARE in place — acknowledge good practices]

### RESILIENCE Static-Only Notice
[Paragraph from the RESILIENCE block — confirms static signals only, defers runtime verification to dynamic testing]

### PRIVACY Static-Only Caveat
[Paragraph from the PRIVACY block — confirms declared-intent inspection only, defers data-flow tracing to dynamic testing]

### Dynamic-Test Follow-Up
[List of MASTG-TEST IDs recommended for dynamic testing]

### Summary
| Severity | Count |
|----------|-------|
| CRITICAL | N |
| HIGH | N |
| MEDIUM | N |
| LOW | N |
| INFORMATIONAL | N |
```

Example finding (fake app):

```markdown
### [MEDIUM] AcmeDemo permits cleartext HTTP to its API

- **ID**: F-01
- **CWE**: CWE-319
- **OpenCRE**: [636-854](https://www.opencre.org/cre/636-854) — Encrypt all communications
- **OWASP Ref**: MASVS-NETWORK-1, MASWE-0026, MASTG-TEST-0235 (dynamic verification recommended)
- **Location**: app/src/main/res/xml/network_security_config.xml:4
- **Impact**: An attacker on the same network can read and change traffic to `api.acme-demo.invalid`.
- **Evidence**: `<domain-config cleartextTrafficPermitted="true">` covers `api.acme-demo.invalid`; `ApiClient.kt:18` uses an `http://` base URL.
- **Remediation**: Set `cleartextTrafficPermitted="false"` and change the base URL to `https://`.
- **Checked against**: No build-variant override under `app/src/release/`; no scheme rewrite in the HTTP client (`ApiClient.kt:10-40`).
- **Confidence**: HIGH
- **MASTG references**:
  - TECH: MASTG-TECH-0017
```

## References

- [OWASP MASVS v2.1.0](https://mas.owasp.org/MASVS/) — Mobile Application Security Verification Standard
- [OWASP MASTG](https://mas.owasp.org/MASTG/) — Mobile Application Security Testing Guide (forward references only)
- [OWASP MAS Checklist](https://mas.owasp.org/checklists/)
- [OWASP ASVS v5.0](https://owasp.org/www-project-application-security-verification-standard/) — overlapping items (V11 Cryptography, V12 Secure Communication)
- [OpenCRE](https://www.opencre.org) — cross-standard linking for findings
