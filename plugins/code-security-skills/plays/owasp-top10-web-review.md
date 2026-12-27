# Play: OWASP Top 10 Web Security Review (play of the web-security-review skill)

This play assesses a whole web application against the OWASP Top 10 (2021) and produces evidence-backed findings, a status for each of the ten categories and a remediation order.

Contents: [Trigger conditions](#trigger-conditions) · [Inputs](#inputs) · [Procedure](#procedure) · [Verification](#6-verification) · [Output format](#output-format) · [References](#references)

## Trigger conditions

- Auditing a web application (monolith, microservices or serverless)
- A request for an "OWASP Top 10 review" or "web security assessment"
- Assessing a web framework or CMS deployment
- A pre-deployment security review of a web application

## Inputs

- Source code of frontend and backend
- Framework and language
- Deployment context (internet-facing, internal, cloud platform)
- Authentication and authorization design
- (Optional) Previous assessment or penetration test reports

## Procedure

### 1. Application mapping

Record framework, architecture (monolith, services, serverless; SPA or server-rendered), trust boundaries and exposure, data sensitivity, authentication method and data stores. List entry points (routes, webhooks, queues, uploads, admin interfaces) and, for each, which identity is required. This list is the coverage baseline for the checks below.

### 2. Testing rules

Default to source review. Send requests to a running system only with the owner's explicit authorization, on a named non-production target, with test accounts. Without that, the steps marked "Active" are `Not tested`.

### 3. Assess each risk

For each category give a status: `Finding`, `No finding`, `N/A` or `Not tested` (with a reason). A finding needs a location, the input or caller that triggers it and the missing control. The CWE lines are examples, not the full official lists; tag each finding with the most specific CWE.

#### A01: Broken access control

> CWE-22, CWE-200, CWE-201, CWE-284, CWE-285, CWE-352, CWE-425, CWE-601, CWE-639, CWE-862, CWE-863

| Check | Finding when |
|-------|--------------|
| Function-level access | An entry point intended to be protected lacks a server-side permission check, including APIs behind a hidden UI element. Compare each entry point with its intended access policy and do not flag intentionally public entry points such as a public homepage |
| Object and tenant access | A caller-supplied identifier selects data without checking the access policy that applies to that object |
| Privilege changes | A user can set their own role, permissions or tenant |
| Path traversal | Input forms a file path that can leave the intended directory |
| CSRF | A state-changing request with cookie or other ambient authentication has no anti-forgery control |
| CORS | An arbitrary or loosely matched origin can read protected data or perform unauthorized actions. Reflection after exact allowlist validation is acceptable |
| Redirects (CWE-601) | Input chooses a redirect to a destination outside application control without an allowlist (v5.0.0-3.7.2). A different hostname controlled by the application is not by itself a finding |

Active: with two test accounts, repeat each sensitive request without a session, as the other user and as a lower role. Each request must be refused only when the applicable access policy excludes that caller.

#### A02: Cryptographic failures

> CWE-261, CWE-296, CWE-319, CWE-321, CWE-326, CWE-327, CWE-338, CWE-916

| Check | Finding when |
|-------|--------------|
| Data inventory | Sensitive data is stored or sent in cleartext |
| Password storage | Not a password key derivation function (Argon2id, scrypt, bcrypt, PBKDF2) with current work factors |
| Algorithms and randomness | A broken algorithm or mode has a security role, or tokens come from a non-cryptographic generator |
| Keys | A key or secret is in source or version control (run the secrets-scan skill), or there is no way to rotate it |
| TLS | Certificate verification is disabled, plaintext is accepted, or versions below TLS 1.2 are enabled |

Active: check the certificate, protocol versions and redirect behavior of the test deployment.

#### A03: Injection

> CWE-74, CWE-78, CWE-79, CWE-88, CWE-89, CWE-90, CWE-91, CWE-94, CWE-564, CWE-643, CWE-917

| Check | Finding when |
|-------|--------------|
| Interpreters (SQL, NoSQL, ORM, OS shell, LDAP, XPath) | Untrusted input can alter command or query structure, or a JSON operator object is accepted where a value is expected (NoSQL: CWE-943, not in the official A03 list). Do not flag SQL fragments selected from a fixed allowlist when validation constrains input to those fragments |
| Code and expression evaluation (CWE-94, CWE-95, CWE-917) | Input reaches `eval`, a script engine or an EL or OGNL expression |
| Templates | Input is compiled as a server-side template |
| XSS | Untrusted input reaches HTML, script or URL context without context-appropriate encoding. Validate untrusted URL schemes against an explicit allowlist. HTML attribute encoding alone does not make a `javascript:` URL safe. A Content Security Policy is a second layer, not the fix |
| Headers and logs | CR or LF from input reaches a header or log line unencoded |

Active: send harmless marker payloads to each input and confirm how they are interpreted. Do not run destructive or data-extracting payloads.

#### A04: Insecure design

> CWE-73, CWE-183, CWE-209, CWE-213, CWE-235, CWE-256, CWE-257, CWE-266, CWE-269, CWE-280, CWE-434, CWE-444, CWE-501, CWE-522, CWE-799, CWE-807, CWE-841, CWE-927, CWE-1021, CWE-1173

| Check | Finding when |
|-------|--------------|
| Business flows | A step (payment, approval, verification) can be skipped, replayed or reordered |
| Concurrency | Parallel requests can spend, redeem or claim twice |
| Client-supplied facts | The server trusts a price, quantity, user ID or permission sent by the client |
| Abuse limits | An expensive or sensitive operation has no rate or quantity limit |
| Uploads | Type, size and storage location are not restricted on the server |
| Threat model | High-value flows have no documented threats or owner; report as INFORMATIONAL unless a flaw follows from it |

Active: replay and reorder the steps of high-value flows.

#### A05: Security misconfiguration

> CWE-11, CWE-13, CWE-15, CWE-260, CWE-315, CWE-520, CWE-526, CWE-537, CWE-541, CWE-547, CWE-611, CWE-614, CWE-756, CWE-776, CWE-942, CWE-1004, CWE-1032, CWE-1174

Work through the settings in step 5, plus:

| Check | Finding when |
|-------|--------------|
| XML external entities | A parser resolves external entities or DTDs for untrusted XML (CWE-611) |
| Error handling (CWE-537, CWE-756) | Stack traces, queries or internal paths reach the client; a CWE-209 message is tagged A04 |
| Unused surface | Sample applications, debug or admin endpoints or unneeded HTTP methods are exposed |

Active: trigger error cases, request debug and default paths, and inspect response headers. Search source and configuration for XML parser construction and check each one.

#### A06: Vulnerable and outdated components

> CWE-1104

Run the sca-audit skill, or record that no SCA scan was run; without a scan the status is `Not tested` unless a check here fails. Also a finding: a framework, runtime, OS image or database past end of support, component versions (including client-side copies) that are unknown or past the patch time frame, or a build that ignores its lockfile.

#### A07: Identification and authentication failures

> CWE-287, CWE-288, CWE-290, CWE-294, CWE-295, CWE-297, CWE-300, CWE-302, CWE-304, CWE-306, CWE-307, CWE-346, CWE-384, CWE-521, CWE-620, CWE-640, CWE-798, CWE-940

| Check | Finding when |
|-------|--------------|
| Password policy | Minimum length is under 8 characters (v5.0.0-6.2.1; 15 is recommended), new passwords are not checked against common (v5.0.0-6.2.4) or breached (v5.0.0-6.2.12, L2) passwords, or composition rules are imposed (v5.0.0-6.2.5) |
| Credential stuffing and brute force | Login, reset and MFA endpoints have no rate limit or equivalent defence (v5.0.0-6.3.1) |
| MFA | Sensitive accounts can sign in with one factor, or a fallback path skips the second |
| Sessions | No new token at login (v5.0.0-7.2.4), no invalidation at logout (v5.0.0-7.4.1), no expiry, the session identifier appears in a URL, or cookies without `Secure` and `HttpOnly` |
| Recovery | Reset tokens are predictable, reusable or long-lived, or an email change takes effect unverified |
| Tokens | For self-contained tokens whose format and trust boundary require these checks, signature, algorithm allowlist, expiry, issuer or audience is not verified. Do not require these checks for random reference tokens validated against server-side session state |

Credential stuffing is a source check of these defences. Do not try breached credentials. Active: read the threshold from code or documentation and confirm it with failed logins on a test account only if it fits the agreed request count (no block below the threshold proves nothing); reuse of a session after logout.

#### A08: Software and data integrity failures

> CWE-345, CWE-353, CWE-426, CWE-494, CWE-502, CWE-565, CWE-784, CWE-829, CWE-830, CWE-915

| Check | Finding when |
|-------|--------------|
| Deserialization | Untrusted data reaches a deserializer that can create arbitrary types |
| Client-held data | A cookie or token drives a security decision without integrity verification |
| Code and updates | Third-party or externally hosted scripts, plugins or updates are loaded without a signature, digest or Subresource Integrity |
| CI/CD | Untrusted contributions can run with secrets or deploy rights, or third-party build steps are unpinned |
| Dependency confusion | An internal package name can resolve from a public registry |

#### A09: Security logging and monitoring failures

> CWE-117, CWE-223, CWE-532, CWE-778

| Check | Finding when |
|-------|--------------|
| Events | Authentication results, authorization failures, sensitive actions, errors or warnings are not logged, or the entry lacks who, what, when and where |
| Content | Passwords or tokens are logged. Assess other personal data, such as usernames needed for actor context, against applicable privacy requirements |
| Integrity | Input can forge log entries, logs are stored only on the host that writes them, or the application's identity can alter or delete them |
| Alerting | No rule or owner reacts to repeated authentication or authorization failures. `Not tested` if monitoring is outside the material you have |

#### A10: Server-side request forgery

> CWE-918

| Check | Finding when |
|-------|--------------|
| Destination | Input sets a URL or host the server fetches, with no allowlist of scheme, host and port |
| Bypass | A redirect can reach a destination excluded by policy, the name is resolved again after validation, or validator and HTTP client parse the URL differently. Following redirects alone is not a finding when destinations remain within policy |
| Reach | State what is reachable: loopback, private services, cloud metadata (169.254.169.254), `file:` and other schemes |
| Response | A raw fetched response or error lets the caller obtain information they are not authorized to see |

Active: point the parameter at a listener you control; test internal addresses only if the authorization covers them.

### 4. Framework-specific checks

| Framework | Look for |
|-----------|----------|
| React/Next.js | `dangerouslySetInnerHTML`, request data in server-side fetches, server actions and API routes without authorization |
| Angular | `bypassSecurityTrust*` calls on untrusted values |
| Vue | `v-html`, templates compiled from input |
| Express | Deep merge of request bodies, missing body limits and rate limits |
| Django | `DEBUG`, `SECRET_KEY`, `raw()`, `csrf_exempt` |
| Flask | `render_template_string`, `\|safe`, debugger enabled |
| Ruby on Rails | `params.permit!`, `html_safe`, string conditions, user-chosen `render` |
| Spring Boot | Exposed actuator endpoints, SpEL on input, entity binding from requests |
| Laravel | Unguarded models, raw queries, `APP_DEBUG` |
| ASP.NET Core | `Html.Raw`, missing anti-forgery validation, unsafe JSON type handling |

### 5. Configuration review

Check the production values. A setting you cannot see is `Not tested`, not a pass. Container, Kubernetes and cloud resource settings belong to the iac-security-review skill; run it when such files are in scope.

| Setting | Expected |
|---------|----------|
| `Strict-Transport-Security` | Present on all HTTPS responses with `max-age` of at least one year |
| `Content-Security-Policy` | `object-src 'none'`, `base-uri 'none'` and a script allowlist, nonces or hashes (v5.0.0-3.4.3); `*` or an effective `'unsafe-inline'` as script source is no allowlist; `frame-ancestors` set |
| `X-Content-Type-Options` | `nosniff` |
| Session cookies | `Secure`, `HttpOnly`, a `SameSite` value that fits the login flow |
| CORS allowed origins | A fixed value or a validated allowlist; reflection is acceptable only after exact allowlist validation. `*` only where responses hold nothing sensitive |
| TLS | 1.2 or 1.3 only |
| Debug and error output | Off in production; generic error responses |
| Directory listing, `.git`, backup files | Not served |
| Default accounts and passwords | Removed or changed |
| Reverse proxy | Overwrites client-supplied forwarding headers; the application trusts them only from the proxy |
| Request limits | Body size, timeouts and rate limits set for public endpoints |
| Secrets (API keys, webhook secrets, OAuth client secrets) | From a secret store or protected environment, not from the repository |

### 6. Verification

1. Try to disprove each finding: reopen the cited lines and look for middleware, a framework default, a proxy setting, an unreachable path or test-only code. Drop or downgrade what does not hold.
2. After a fix, repeat the check that found the issue and record the result.

## Output format

Use [templates/finding.md](../templates/finding.md) for every finding, and its severity and confidence definitions.

```markdown
## Web Security Review: [Application Name]

### Application overview
- **Framework**: [React/Express, Django, Rails, etc.]
- **Deployment**: [Internet-facing, internal, cloud platform]
- **Architecture**: [Monolith, microservices, serverless]
- **Authentication**: [Session-based, JWT, OAuth]

### Risk matrix
| OWASP Ref | Risk | Status | Highest severity | Note |
|-----------|------|--------|------------------|------|
| A01 ... A10 (one row each) | [name] | Finding / No finding / N/A / Not tested | [severity or -] | [finding IDs, or reason] |

### Findings
[One templates/finding.md block per issue, sorted by severity]

### Positive controls observed
[Controls in place, with location]

### Recommendations
[Remediation order]

### Not checked
[Entry points, files, settings, scans and active tests not covered, and why]
```

## References

- [OWASP Top 10 (2021)](https://owasp.org/Top10/)
- OWASP ASVS v5.0, bundled in `../data/asvs/V<section>.md`: V3.4 Browser Security Mechanism Headers, V3.5 Browser Origin Separation, V6.2 Password Security, V6.3 General Authentication Security, V7.2 Fundamental Session Management Security, V7.4 Session Termination, V8.2 General Authorization Design, V13.4 Unintended Information Leakage
- OWASP Web Security Testing Guide (WSTG)
- OWASP Cheat Sheet Series
