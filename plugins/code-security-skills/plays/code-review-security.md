# Play: Security Code Review

This play reviews a codebase, pull request diff or module for vulnerabilities in injection handling, authentication, authorization, cryptography, data handling and configuration, in any language, and maps each finding to CWE, OWASP (Top 10 2021, ASVS 5.0) and OpenCRE.

Contents: [Trigger conditions](#trigger-conditions) · [Inputs](#inputs) · [Procedure](#procedure) · [Verification](#6-verification) · [Output format](#output-format) · [References](#references)

## Trigger conditions

- Reviewing a pull request or diff for security issues
- A request for a security review of code
- Auditing a file, module or feature
- A pre-merge security gate

## Inputs

- Diff, files or codebase to review
- (Optional) Language and framework
- (Optional) ASVS level to verify against (L1, L2 or L3)
- (Optional) Areas of concern

## Procedure

### 1. Scope and context

Record language and framework, the trust boundary of the code (server, client, library, CLI, infrastructure), the data it handles (PII, credentials, financial, health) and its exposure (internet, internal, local). These set the severity of everything below.

### 2. Scanner pass

Run a SAST scan before reading, with the output written outside the reviewed tree:

```bash
semgrep scan --metrics=off --config p/owasp-top-ten --json --output <temp file> <path>
# opengrep takes the same arguments, but has no --metrics option:
opengrep scan --config p/owasp-top-ten --json --output <temp file> <path>
```

`p/owasp-top-ten` is a registry ruleset: the scanner contacts semgrep.dev to download it. Where that is not allowed or there is no network, point `--config` at a local rule folder.

Read the result before using it:

- Exit 0 means the scan ran, with or without hits. With `--error`, exit 1 means hits. Any other non-zero exit is a failed scan.
- `errors` lists rules or files that could not be processed, and `paths.scanned` lists what was read. Files in scope but not scanned go to Not checked.
- Each entry in `results` has `check_id`, `path`, `start.line` and `extra.message`. It is a lead: read the code path and report it only if it holds.
- A clean result does not clear any group below. Search the scope for `nosemgrep`, which hides hits.

Record the tool, version, ruleset and exit code. If no scanner ran, write "SAST not run" and the reason under Not checked. For Go code, `govulncheck ./...` reports known vulnerabilities in dependencies; full dependency review is the sca-audit skill.

### 3. Systematic review by weakness class

Work through the groups in this order. If an ASVS level is given, open the cited `../data/asvs/V<section>.md` files, check each requirement up to that level (third column) and list the results under Coverage. In each, a finding needs the file and line of the flaw and the control you looked for and did not find. Where applicable, include the path from attacker-controlled input or an unauthenticated caller. Also report victim-data leaks without either condition when you show the data flow across a trust boundary and how the leaked data can be accessed, such as passwords written to accessible logs. The CWE in a heading names the group; tag each finding with the most specific CWE.

#### A. Injection (A03:2021, CWE-74)

> OpenCRE: [161-451](https://www.opencre.org/cre/161-451) Output encoding and injection prevention
> ASVS: V1.1 Encoding and Sanitization Architecture, V1.2 Injection Prevention, V1.3 Sanitization, V1.4 Memory, String, and Unmanaged Code, V1.5 Safe Deserialization, V2.2 Input Validation, V5.3 File Storage

| Check | Finding when |
|-------|--------------|
| SQL, NoSQL, LDAP, XPath (CWE-89, CWE-90, CWE-643, CWE-943) | Untrusted data becomes part of the query text, including ORM raw-query and dynamic identifier or sort-order APIs |
| OS command (CWE-78) | Untrusted input can alter command structure or be interpreted as a dangerous program option. Shell reachability alone is not injection when arguments are safely quoted. |
| XSS (CWE-79) | Untrusted HTML reaches a context without suitable encoding or sanitization. Rich text rendered as markup after approval by an appropriate sanitizer is not by itself a finding. For untrusted `href` values, validate against an explicit allowlist of permitted URL schemes because attribute encoding does not make `javascript:` safe. Retain context-appropriate HTML, attribute and script encoding checks. |
| Server-side template (CWE-1336) | Untrusted data is compiled as a template, not passed to one as a value |
| Code and expression evaluation (CWE-94, CWE-95) | Untrusted data reaches `eval`, `exec`, a script or expression engine, or dynamic class or module loading (v5.0.0-1.3.2) |
| File upload (CWE-434, A04:2021) | Type and content are not checked on the server (v5.0.0-5.2.2), or an uploaded file can execute server-side (v5.0.0-5.3.1). Also check active content served to browsers under ASVS v5.0.0-3.2.1. |
| Response header (CWE-113) | CR or LF from input reaches a response header unencoded |

CWE-943 and CWE-1336 are not in the official A03:2021 list.

#### B. Authentication and session (A07:2021, CWE-287)

> OpenCRE: [633-428](https://www.opencre.org/cre/633-428) Authentication
> ASVS: V6 Authentication (V6.2 Password Security, V6.3 General Authentication Security, V6.4 Authentication Factor Lifecycle and Recovery), V7 Session Management, V9.1 Token Source and Integrity, V9.2 Token Content

| Check | Finding when |
|-------|--------------|
| Route coverage | A route or handler intended to be protected is reachable without its required authentication. Determine whether the route is intended to be public before reporting it. |
| Credentials in code (CWE-798) | A usable password, key or token is in source, tests shipped with the build, or configuration. Report the location and type, never the value |
| Session lifecycle | No new session token at authentication, or logout or account disable leaves sessions valid, or a password or factor change offers no way to end the other sessions |
| Self-contained tokens | Signature, algorithm allowlist, expiry, issuer or audience is not checked where the token is accepted |
| Abuse of login and recovery | No limit on attempts, or reset tokens that are predictable, reusable or long-lived |

#### C. Authorization and request forgery (A01:2021, CWE-862)

> OpenCRE: [724-770](https://www.opencre.org/cre/724-770) Technical application access control
> ASVS: V8 Authorization (V8.1–V8.4, mainly V8.2 General Authorization Design and V8.3 Operation Level Authorization), V3.5 Browser Origin Separation

| Check | Finding when |
|-------|--------------|
| Function-level (CWE-862, CWE-863) | A privileged action is not restricted on the server, or is restricted only in the client or the UI route |
| Object and tenant level (CWE-639) | A record is read or changed without checking the access policy that applies to that object. A tenant condition alone is insufficient when users are restricted to their own records. |
| Writable fields | Request data is bound to an object so that a caller can set role, owner, price or similar fields |
| Path traversal (CWE-22) | Untrusted data forms a file path and the resolved path is not confirmed to stay under the intended directory |
| CSRF (CWE-352) | A state-changing request authenticated by cookie or other ambient credential has no anti-forgery token, origin check or required non-safelisted header, or uses a safe method such as GET |

#### D. Cryptography (A02:2021, CWE-327)

> OpenCRE: [002-801](https://www.opencre.org/cre/002-801) Use approved cryptographic algorithms for generation, seeding and verification
> ASVS: V11 Cryptography (V11.1–V11.7), V12 Secure Communication (V12.1–V12.3)

| Check | Finding when |
|-------|--------------|
| Purpose of each primitive | A broken algorithm or mode (MD5, SHA-1, DES, RC4, ECB) protects something. A checksum with no security role is not a finding |
| Password storage | Passwords are not stored with a password key derivation function (Argon2id, scrypt, bcrypt, PBKDF2) with current work factors |
| Keys, IVs, nonces | Hardcoded, reused where the mode requires uniqueness, or from a non-cryptographic random generator |
| Transport | Certificate or host name verification is disabled, or sensitive data can travel without TLS |

#### E. Data exposure (A01:2021, CWE-200)

> OpenCRE: use the CRE returned for the finding's CWE ([templates/finding.md](../templates/finding.md))
> ASVS: V14 Data Protection (V14.1–V14.3), V16 Security Logging and Error Handling (V16.5 for errors), V13.4 Unintended Information Leakage

| Check | Finding when |
|-------|--------------|
| Responses | The serialized object carries fields this caller must not see |
| Errors (CWE-209, A04:2021) | Stack traces, queries or internal paths reach the client |
| URLs and client storage | Credentials, session tokens or personal data are placed in query strings or client storage |

Tag each finding in this group with the Top 10 category of its own CWE.

#### F. Security misconfiguration (A05:2021)

> OpenCRE: [233-748](https://www.opencre.org/cre/233-748) Configuration hardening
> ASVS: V13 Configuration (V13.1–V13.4), V3.3 Cookie Setup, V3.4 Browser Security Mechanism Headers, v5.0.0-1.5.1 (XML parsers)

Evidence is the setting and the file or environment that applies it in production. A development-only value is not a finding unless it can reach production.

| Check | Finding when |
|-------|--------------|
| Debug and admin surface | Debug mode, debug endpoints or default accounts are active |
| CORS | An origin can read protected response data or perform actions it should not be authorized to perform. Reflection or loose matching alone is not sufficient. |
| Browser headers and cookies | A header or cookie attribute that the application needs is set neither in code nor by the proxy |
| XML parsing (CWE-611) | External entities or DTDs are resolved for untrusted XML |

#### G. Deserialization and data integrity (A08:2021, CWE-502)

> OpenCRE: [831-563](https://www.opencre.org/cre/831-563) Avoid deserialization logic
> ASVS: V1.5 Safe Deserialization, V9.1 Token Source and Integrity

| Check | Finding when |
|-------|--------------|
| Deserialization | Untrusted bytes reach a dangerous deserializer that can execute code or create unsafe objects before a returned-object type check. Require a type allowlist before object creation or use a safe deserializer. |
| Integrity of client-held data | Cookies, tokens, webhooks or downloaded code are trusted without an authenticated integrity check. A digest alone is insufficient unless the digest is trusted. Require a signature, MAC or otherwise trusted digest. |

#### H. Server-side request forgery (A10:2021, CWE-918)

> OpenCRE: [657-084](https://www.opencre.org/cre/657-084) (SSRF) When depending on internal server input, use validation sanitization and whitelisting
> ASVS: V1.3 Sanitization (v5.0.0-1.3.6), V13.2 Backend Communication Configuration (v5.0.0-13.2.4, 13.2.5), V15.3 Defensive Coding (v5.0.0-15.3.2)

| Check | Finding when |
|-------|--------------|
| Destination | Untrusted data sets or completes a URL or host that the server fetches (webhooks, imports, previews, image or PDF rendering) and no allowlist limits scheme, host and port |
| Validation versus connection | The address is checked, then resolved again for the connection, or redirects are followed without the same check |
| Reach | State what the server can reach from there: loopback, private ranges, cloud metadata (169.254.169.254) |

#### I. Security logging (A09:2021, CWE-778)

> ASVS: V16 Security Logging and Error Handling (V16.1–V16.5)

| Check | Finding when |
|-------|--------------|
| Security events | Login, authorization failure or a sensitive action leaves no log entry |
| Log content (CWE-532) | Passwords and tokens are written to logs, or other personal data is logged without applicable privacy justification and safeguards. |
| Log injection (CWE-117) | CR or LF from input reaches a log line unencoded |

### 4. Framework-specific checks

| Framework | Look for |
|-----------|----------|
| React/Next.js | `dangerouslySetInnerHTML`, server actions and API routes without their own authorization, request data in server-side `fetch` |
| Express/Node | Deep merge of request bodies (prototype pollution), user-controlled regular expressions, missing body size limits |
| Django | `raw()`, `extra()`, `mark_safe`, `csrf_exempt`, `DEBUG`, `SECRET_KEY` |
| Flask | `render_template_string`, `\|safe`, client-side session trusted with a weak key, debugger enabled |
| Spring | SpEL on input, exposed actuator endpoints, entity binding from requests, disabled CSRF with cookie sessions |
| Rails | `params.permit!`, `html_safe`, string conditions in `where`, `render` with a user-chosen template |
| Go net/http | Server and client timeouts, `text/template` used for HTML, check-then-use on files, integer conversion before allocation or bounds checks |

### 5. Diff-specific analysis (pull requests)

- Read changed lines with their callers and the control that protects them.
- Treat every removed or loosened check, validator, middleware, decorator or config value as a lead.
- Compare each new route, job or consumer with its siblings for authentication, authorization and validation.
- For a new dependency, run the sca-audit skill or record it under Not checked.
- Report pre-existing flaws outside the diff separately, so that they do not block the merge by accident.

### 6. Verification

1. For each finding, reopen the source-to-sink path and look for what defeats it: a framework default, middleware, validator, the only caller, a build that excludes the file. Drop or downgrade what does not hold, and set confidence from what you confirmed.
2. After a fix, repeat the check that found the issue (same scanner command, same code path or test) and record the result. Confirm that the fix covers sibling call sites.

## Output format

Use [templates/finding.md](../templates/finding.md) for every finding, and its severity and confidence definitions. Exposure, required privileges and the sensitivity of the reachable data move a rating up or down.

```markdown
## Security Code Review: [Target]

### Scope
- **Files reviewed**: [count or list]
- **Language/Framework**: [detected]
- **Review type**: Full | PR diff | Targeted
- **SAST**: [tool, version, ruleset, exit code] | SAST not run: [reason]

### Coverage
| Group | Status | Note |
|-------|--------|------|
| A Injection ... I Logging (one row each), and ASVS requirements if a level was given | Finding / No finding / N/A / Not tested | [finding IDs, or reason] |

### Findings
[One templates/finding.md block per issue, sorted by severity]

### Positive observations
[Controls that are in place, with location]

### Summary
| Severity | Count |
|----------|-------|
| CRITICAL | N |
| HIGH | N |
| MEDIUM | N |
| LOW | N |
| INFORMATIONAL | N |

### Not checked
[Files, groups, scanners and runtime behavior not examined, and why]
```

### Example finding

The target and values are fictitious.

```markdown
### [HIGH] SQL injection in order search

- **ID**: F-01
- **CWE**: CWE-89
- **CVE**: none (first-party code)
- **OpenCRE**: [732-873](https://www.opencre.org/cre/732-873) — Lock/precompile queries (parameterization) to avoid injection attacks
- **OWASP Ref**: Top 10 A03:2021, ASVS v5.0.0-1.2.4
- **Location**: shop-example/api/orders.py:42
- **Impact**: Any signed-in customer can read other customers' orders.
- **Evidence**: `db.execute("SELECT * FROM orders WHERE ref = '" + request.args["ref"] + "'")`
- **Remediation**: `db.execute("SELECT * FROM orders WHERE ref = %s AND owner_id = %s", (request.args["ref"], user.id))`
- **Checked against**: no input validator or query wrapper on this route (shop-example/api/orders.py:30-48, shop-example/api/middleware.py:1-60)
- **Confidence**: HIGH
```

## References

- OWASP Top 10 (2021)
- OWASP ASVS v5.0, bundled in `../data/asvs/V<section>.md`
- OWASP Code Review Guide
- OWASP Cheat Sheet Series
- [OpenCRE](https://www.opencre.org)
- [CWE](https://cwe.mitre.org)
