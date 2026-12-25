# Securability pattern tags

Shared by `securability-engineering` (do not emit these shapes) and `securability-engineering-review` (tag the weakness when you find one). A match is a lead, not a verdict: first check that the input is untrusted and no control elsewhere covers it.

| Pattern | Principle / attribute violated | Tag | Correct shape |
|---|---|---|---|
| String-built SQL / shell / format strings touching user input | Integrity — input handling at boundary (FIASSE v1.0.4 S4.4.1, S4.3) | "Trust boundary input handling" | Parameterized query / `subprocess` arg list / format with placeholders |
| Trusting `req.body.user_id`, `X-Tenant-ID` or unverified JWT claims for authorization decisions | Integrity — Derived Integrity (FIASSE v1.0.4 S4.4.1.2) | "Derived Integrity violation" | Take user and tenant from the authenticated session or a token whose signature, issuer, audience and expiry were verified. Look up revocable roles server-side at decision time, or mitigate the stale-token window (v5.0.0-8.3.2) |
| Spreading `req.body` / `**request.json` directly into ORM update | Integrity — Request Surface Minimization (FIASSE v1.0.4 S4.4.1.1) | "Mass assignment" | Explicit allow-list of named fields → typed DTO → mapped update |
| `os.path.join(base, user_input)` / template path concatenation | Integrity — boundary canonicalization (FIASSE v1.0.4 S4.4.1) | "Path canonicalization gap" | Resolve absolute path, assert it's under `base`, reject otherwise |
| `jwt.decode(token)` with default algorithms, no `aud` or `iss`, or `exp` not required | Authenticity (FIASSE v1.0.4 S3.2.2.3) | "Token verification under-specified" | `jwt.decode(token, key, algorithms=['RS256'], audience=..., issuer=..., options={"require": ["exp"]})` |
| `print(...)` / `console.log(...)` / `fmt.Println(...)` for security events | Accountability + Observability (FIASSE v1.0.4 S2.5, S3.2.1.4) | "Unstructured audit trail" | Structured logger emitting `{event, actor, target, outcome, request_id}` |
| `try: ... except: pass` / silent failure paths | Observability (FIASSE v1.0.4 S3.2.1.4); Resilience (FIASSE v1.0.4 S3.2.3.3) | "Silent failure" | Specific exception types; log with context; re-raise or return typed error |
| Bare `except:` / `catch (e)` returning raw exception text | Resilience; Confidentiality (FIASSE v1.0.4 S3.2.3.3, S3.2.2.1) | "Specific exception handling missing" | Named exception types, generic public message, internal log with detail |
| Module-level globals (DB connection, app, config) created at import | Modifiability + Testability (FIASSE v1.0.4 S3.2.1.2, S3.2.1.3) | "Import-time side effects" | Factory function / DI container / fixture-injected dependencies |
| `request.body.read()` / `io.ReadAll(r.Body)` with no size cap | Availability + Resilience (FIASSE v1.0.4 S3.2.3.1, S3.2.3.3) | "Unbounded resource consumption" | Bounded reader; explicit `max_size`; 413 on overflow |
| A password compared as plaintext or as a fast hash (`password == stored`) | Confidentiality; Authenticity (FIASSE v1.0.4 S3.2.2.1, S3.2.2.3) | "Weak password verification" | Store with a password-hashing function (Argon2id, scrypt, bcrypt, PBKDF2) and check with that library's verify function (v5.0.0-11.4.2) |
| Non-constant-time comparison of a token, API key or MAC | Authenticity; Confidentiality | "Timing-side-channel comparison" | `hmac.compare_digest` or the language equivalent |
| Hardcoded secrets, connection strings, or API keys | Confidentiality (FIASSE v1.0.4 S3.2.2.1) | "Secret in code" | Env var / secret manager; pass via injected config |
| `any` / `interface{}` / `dynamic` on the trust-boundary surface | Analyzability + Integrity | "Trust-boundary type erasure" | Concrete typed DTO / Pydantic model / typed struct |
| `setTimeout` / `time.sleep` as a substitute for actual rate limiting | Availability (FIASSE v1.0.4 S3.2.3.1) | "Sleep-based throttling" | Real rate limiter (token bucket / fixed window) keyed by actor |
| External call without timeout (`requests.get(url)`, `http.Client{}`) | Availability + Resilience | "Unbounded external call" | Explicit `timeout=` / configured `Client` with timeouts |
| Logging the full request body / response body / token by default | Confidentiality + Accountability (sensitive data in audit) | "PII in audit log" | Log structured event with IDs only; redact body and credential fields |
| Health and metrics endpoints absent; readiness and liveness derived from external probes only | Observability (FIASSE v1.0.4 S3.2.1.4) | "External-only instrumentation" | Instrumentation built into the code, exposed through a standard health and metrics API |
