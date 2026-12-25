# Play: API Security Review

Review a REST, GraphQL, gRPC or SOAP API and its gateway against the OWASP API Security Top 10 (2023), and report evidenced findings, a status for each of the ten categories and the endpoints that were not tested.

Contents: [Trigger conditions](#trigger-conditions) · [Inputs](#inputs) · [Preconditions for active requests](#preconditions-for-active-requests) · [Procedure](#procedure) · [Discovery](#1-discovery) · [Ten categories](#2-assess-the-ten-categories) · [Gateway and platform](#3-gateway-and-platform-configuration) · [Scanners](#4-scanners) · [Verification](#5-verification) · [Output](#output) · [References](#references)

## Trigger Conditions

- An OpenAPI or SOAP definition, GraphQL schema, protobuf service or API codebase is to be reviewed.
- API authentication or authorization is to be audited, including before a release.
- API gateway configuration (Kong, nginx, Envoy, AWS API Gateway) is to be reviewed.
- A user asks to test an API for security issues.

## Inputs

- API definition or documentation, if any
- Source: routes, controllers, middleware, authorization and token handling, outbound clients
- Gateway, proxy, WAF and deployment configuration
- Data sensitivity, tenancy model, intended roles, which endpoints are public
- Earlier assessment reports, if any

## Preconditions for active requests

Send no requests until the user names the target host and confirms written authorization from its owner and a non-production environment, and you have test accounts and an agreed request limit. Without all of these, review source and configuration only and mark every dynamic check `Not tested`.

With them:

- Send requests only to the named host, with the test accounts and their data. Stay within the limit and count what you send.
- Do not run load, brute-force, enumeration or internal-address probing loops. Judge rate limits, size limits and SSRF from code and configuration, plus at most one benign request per check.
- Stop and tell the user if a response contains another real person's data.

## Procedure

### 1. Discovery

Build the inventory from three sources and compare them: route registrations in code (decorators, router calls, controller annotations, resolvers, RPC service definitions), API definitions, and gateway or proxy routes. An operation that appears in one source and not in another is an API9 lead. Include old versions, webhooks, file upload and download, batch operations, admin, debug, health and metrics routes.

Record one row per operation:

| Endpoint | Method | Auth | Object owner check | Input | Response fields | Rate limit |
|----------|--------|------|--------------------|-------|-----------------|------------|
| Path or operation name | Verb | Mechanism and required role, or none | file:line, or none found, or no object | Parameters and body properties | Properties returned | Where set and value, or none found |

List the authentication mechanisms (self-contained tokens, opaque tokens, OAuth 2.0, API keys, session cookies, mTLS, Basic), where each is verified, and which routes skip that check. Trace sensitive data: where it enters, where it is stored, which responses, logs and third parties receive it.

### 2. Assess the ten categories

For each category, apply every check to the inventory. Examples of vulnerable and fixed code are in [the examples file](../references/api-security-examples.md). CWE and ASVS v5.0 references are starting points; cite the one that matches the flaw you found.

#### API1:2023 Broken object level authorization

CWE-639, CWE-862 · ASVS v5.0.0-8.2.2, v5.0.0-8.4.1 · [Example](../references/api-security-examples.md#api12023-broken-object-level-authorization)

| Check | Finding when | Evidence |
|-------|--------------|----------|
| Every operation that takes an object ID (path, query, body, header, GraphQL argument) | Object is loaded or changed without an owner, tenant or permission condition | Handler and data access lines; no policy in middleware or database |
| Batch, export, search, file download and nested resources | Some IDs in the list, or the child object, are not checked against the caller | The query and the missing condition |
| Source of the tenant or user ID | A request-supplied ID is used without checking that the verified identity is authorized for that tenant or user | Lines that read and use the ID, plus the missing or ineffective authorization check |

**Common false positive**: the check sits in a scoped repository, ORM default scope, policy layer or database row-level security. Follow the call to the query before reporting. Public objects need no owner check.

**Safe active check**: create an object as test user A, then request that one ID once as test user B. Success is a finding; unguessable IDs lower the likelihood but do not replace the check.

#### API2:2023 Broken authentication

CWE-287, CWE-307, CWE-347, CWE-521 · ASVS V6, V7, V9, V10, V11 · [Example](../references/api-security-examples.md#api22023-broken-authentication)

| Check | Finding when | Evidence |
|-------|--------------|----------|
| Token signature and algorithm (v5.0.0-9.1.1, 9.1.2, 9.1.3) | Claims used without verification, `none` accepted, algorithm or key taken from the token header without an allowlist | Verification call and its options |
| Token claims (v5.0.0-9.2.1, 9.2.3) | Expiry or audience not enforced; issuer not pinned | Verification options; absence in middleware |
| Signing secrets | Symmetric secret is short, default or committed to the repository | Configuration or source line, value redacted |
| Logout and revocation (v5.0.0-7.4.1, 7.4.2, 7.4.3) | A session or refresh token works after logout or account disable, or there is no option to end other sessions after a password or factor change | Logout, disable and credential-change handlers; token lookup |
| Login, recovery, OTP and token endpoints (v5.0.0-6.3.1) | No rate limit, delay or lockout on password or code guessing | Route middleware and gateway plugin configuration |
| Password rules (v5.0.0-6.2.1, 6.2.4, 6.2.5) | Minimum below 8 characters (15 is recommended), no check against common passwords, or any composition rule | Validator configuration |
| Password storage (v5.0.0-11.4.2) | Plain, reversible or fast unsalted hash | Hashing call and parameters |
| Sensitive account changes (v5.0.0-7.5.1) | Email, password, phone or MFA change without re-authentication | Change handlers |
| OAuth (v5.0.0-10.2.1, 10.4.1, 10.4.6) | No PKCE with the code grant, redirect URI not matched exactly, client has no CSRF protection on the callback | Authorization server and client configuration |
| Credential transport (v5.0.0-14.2.1) | Token or API key accepted in a URL | Parameter binding |
| Cookie flags (v5.0.0-3.3.1, 3.3.2, 3.3.4) | Session cookie lacks `Secure`, the `__Host-` or `__Secure-` name prefix, `HttpOnly` or a suitable `SameSite` value | Cookie configuration or `Set-Cookie` header |

**Common false positive**: verification, lockout or rate limiting is done by the gateway or identity provider, not the application. Check that the application cannot be reached around it.

**Safe active check**: with a test account, send one request with a token whose signature you altered; it must be rejected.

#### API3:2023 Broken object property level authorization

CWE-915, CWE-213 · ASVS v5.0.0-8.2.3, v5.0.0-15.3.1, v5.0.0-15.3.3 · [Example](../references/api-security-examples.md#api32023-broken-object-property-level-authorization)

| Check | Finding when | Evidence |
|-------|--------------|----------|
| Response serialization | A property the caller's role should not read (hash, secret, internal flag, another user's personal data) is returned | Serializer or query projection; model fields |
| Request binding on create and update | The body is bound to the model without a field allowlist, so role, owner, price or status can be set | Binding line and writable model fields |
| GraphQL fields | A sensitive field has no field-level authorization and is reachable through any query path | Schema and resolver |

**Common false positive**: a global serializer, response schema or ORM setting already drops or protects the property. Confirm on the path that builds this response.

**Safe active check**: read one object you own and compare the returned properties with what the role needs.

#### API4:2023 Unrestricted resource consumption

CWE-770 · ASVS v5.0.0-2.4.1, v5.0.0-4.3.1, v5.0.0-5.2.1, v5.0.0-15.2.2 · [Example](../references/api-security-examples.md#api42023-unrestricted-resource-consumption)

| Check | Finding when | Evidence |
|-------|--------------|----------|
| Rate limit per client on each costly or public operation | None in application or gateway, or keyed on a value the client controls | Middleware and gateway configuration |
| Body, upload and decompressed size | No maximum, or far above what the operation needs | Parser and proxy settings |
| Page size and batch length | Client value used without an upper bound | Handler line |
| GraphQL depth, aliases, batching and cost | No query allowlist, depth limit, amount limit or cost analysis; or aliases or batching repeat a guarded operation in one request | Server setup |
| Timeouts and concurrency for queries, outbound calls and jobs | Unlimited | Client, pool and worker configuration |
| Memory, process and file-descriptor limits | None set for the runtime | Container, serverless or service unit configuration |
| Paid downstream actions (email, SMS, model or third-party calls) | No per-account quota or spending cap | Call site and provider configuration |

**Common false positive**: the limit is enforced by a CDN, WAF or gateway outside the repository. Ask for that configuration; report `Not tested` if you cannot see it.

**Safe active check**: one request with a page size just above the documented maximum; the response must reject or clamp it. Rate-limit headers alone never support a `No finding`. Confirm enforcement in application or gateway configuration. Keep this separate from the oversized-page-size check. Missing headers prove nothing.

#### API5:2023 Broken function level authorization

CWE-862, CWE-863 · ASVS v5.0.0-8.2.1, v5.0.0-8.3.1 · [Example](../references/api-security-examples.md#api52023-broken-function-level-authorization)

| Check | Finding when | Evidence |
|-------|--------------|----------|
| Role or permission check on every privileged operation and method | A route, verb, mutation or RPC is reachable by a lower role | Route table with the middleware of each route |
| Default for new routes | Access is allowed unless a check is added | Router or framework security configuration |
| Unused HTTP methods and method override (v5.0.0-4.1.4) | A verb reaches a handler that the authorization rule does not cover | Rule and handler mapping |
| Source of the role | Read from a client-controlled header, body or unverified claim | Line that reads it |

**Common false positive**: authorization is applied to a route group, controller class or filter chain, not the handler. Resolve the effective chain.

**Safe active check**: with an ordinary test user, send one read-only request to an administrator route; the call must be refused (401, 403 or 404) with no administrator data or effect.

#### API6:2023 Unrestricted access to sensitive business flows

CWE-799, CWE-837 · ASVS v5.0.0-2.3.2, v5.0.0-2.3.3, v5.0.0-2.3.4, v5.0.0-2.4.1, v5.0.0-2.4.2 · [Example](../references/api-security-examples.md#api62023-unrestricted-access-to-sensitive-business-flows)

First name the flows where automation causes harm: purchase, reservation, voucher, referral, sign-up, posting, bulk scraping. Ask the user for the business limits.

| Check | Finding when | Evidence |
|-------|--------------|----------|
| Per-account and per-item limits | A stated business limit is not enforced on the server | Handler and rule |
| Atomicity of limit, stock and single-use checks | Check and write are separate, so parallel requests pass together | Transaction, lock or constraint absent |
| Anti-automation on the flow | A harmful flow can be scripted with no challenge, velocity rule or review | Middleware, fraud or WAF configuration |
| Price, discount and quantity | Client values are trusted | Server calculation or its absence |

**Common false positive**: a database unique constraint, queue or fraud service enforces the rule. An unlimited flow with no business harm is not a finding.

**Safe active check**: none by repetition. Send one request with a quantity above the limit, using test stock.

#### API7:2023 Server-side request forgery

CWE-918 · ASVS v5.0.0-1.3.6, v5.0.0-13.2.4, v5.0.0-13.2.5 · [Example](../references/api-security-examples.md#api72023-server-side-request-forgery)

| Check | Finding when | Evidence |
|-------|--------------|----------|
| Every outbound request whose URL, host or path comes from input or stored user data (webhooks, imports, previews, image fetch, XML) | No allowlist of scheme, host and port | Source-to-request path |
| How the destination is checked | String prefix or substring match, deny list only, redirects followed, or address checked before a second DNS resolution | Validation and client options |
| Network egress | The service can reach metadata or internal services it does not need | Security group, network policy, metadata service settings |
| Response handling | The fetched body or error detail goes back to the caller | Return path |

**Common false positive**: the host is a constant and input fills only an encoded path segment or parameter.

**Safe active check**: only if the user provides a listener they control, submit its URL once and see whether the server calls it. Do not probe internal or metadata addresses.

#### API8:2023 Security misconfiguration

CWE-942, CWE-209, CWE-489 · ASVS v5.0.0-3.4.2, v5.0.0-12.1.1, v5.0.0-13.4.2, v5.0.0-15.2.1, v5.0.0-16.5.1 · [Example](../references/api-security-examples.md#api82023-security-misconfiguration)

| Check | Finding when | Evidence |
|-------|--------------|----------|
| CORS | `Origin` reflected or loosely matched with credentials allowed, or `null` trusted | CORS configuration |
| Errors and debug mode | Stack traces, queries or secrets in responses; debug enabled in production settings | Error handler and environment configuration |
| Transport | Plain HTTP accepted by the API, TLS below 1.2, outbound certificate checks disabled | Listener and client settings |
| Headers | `Strict-Transport-Security` missing or with `max-age` under one year (v5.0.0-3.4.1), missing `X-Content-Type-Options: nosniff` (v5.0.0-3.4.4), or wrong `Content-Type` (v5.0.0-4.1.1) | Header configuration or one response |
| Defaults and exposure | Default credentials, introspection (v5.0.0-4.3.2), console or documentation open where not intended (v5.0.0-13.4.5) | Configuration lines |
| Patch level (v5.0.0-15.2.1) | A component is past its documented update or remediation time frame, or runs with a known unpatched vulnerability | Versions and advisory or scan output |
| Caching of sensitive responses (v5.0.0-14.3.2) | No `Cache-Control: no-store` | Header configuration or one response |
| Proxy and application request parsing (v5.0.0-4.2.1) | They can disagree on where a request ends (request smuggling) | Server versions, protocol and header handling settings |

**Common false positive**: a development setting that production configuration overrides. A wildcard `Access-Control-Allow-Origin` on public data without credentials is usually intended.

**Safe active check**: one request with a foreign `Origin` header and one with a malformed body; read the headers and error text.

#### API9:2023 Improper inventory management

CWE-1059 · ASVS v5.0.0-13.4.5, v5.0.0-15.2.3 · [Example](../references/api-security-examples.md#api92023-improper-inventory-management)

| Check | Finding when | Evidence |
|-------|--------------|----------|
| Compare code, definition and gateway routes | A live operation is undocumented or unowned | Diff of the three lists |
| Old versions | A retired version is still routed, has no retirement date, or has weaker authentication, authorization or limits | Route configuration and version policy |
| Non-production hosts | They are exposed to the internet or hold production data | DNS, ingress and deployment configuration |
| Third-party data flows | The recipient is undocumented or unapproved, or the data types sent are not recorded | Outbound call and payload |

**Common false positive**: the route exists in code but is not registered or deployed. Confirm the registration.

**Safe active check**: one request to each old version of one read-only operation, compared with the current version.

#### API10:2023 Unsafe consumption of APIs

CWE-20, CWE-345, CWE-502, CWE-611 · ASVS v5.0.0-1.5.1, v5.0.0-1.5.2, v5.0.0-12.3.2 · [Example](../references/api-security-examples.md#api102023-unsafe-consumption-of-apis)

| Check | Finding when | Evidence |
|-------|--------------|----------|
| Data from partners and third parties | Used in queries, commands, HTML or decisions without the validation applied to user input | Response handling path |
| Parsers | XML resolves external entities; native deserialization of external data | Parser construction and load call |
| Webhooks | No signature check or replay protection, signature computed over a parsed or re-serialized body, or compared with non-constant-time equality | Handler |
| Outbound transport | No TLS or certificate verification, redirects followed to hosts not on an allowlist (credentials or the request body can follow), no timeout or response size limit | Client configuration |

**Common false positive**: the library verifies the signature or disables entities by default in the version in use. Check the version and its documented default.

**Safe active check**: with a test webhook secret, send one unsigned event; it must be rejected without side effects.

### 3. Gateway and platform configuration

First confirm that clients cannot reach the service without passing the gateway. Then check each route, not only global settings. For other gateways, find the same controls: authentication, rate limit, size limit, TLS and trusted headers.

#### 3.1 Kong

| Setting | Expected | Finding when |
|---------|----------|--------------|
| Authentication plugin (`jwt`, `key-auth`, `openid-connect`) | On every non-public route or its service | A route has none; `config.anonymous` is set and nothing rejects that consumer; `jwt` lacks `exp` in `config.claims_to_verify` and the backend does not check expiry; `key-auth` is the only authentication of a user |
| `rate-limiting`: `config.minute` or another period, `config.limit_by` | A value the backend can sustain, keyed on an identity the client cannot choose | Plugin absent on login or costly routes |
| `rate-limiting`: `config.policy` | `redis` (or `cluster`, not in hybrid or Konnect deployments) when the limit must hold across nodes | `local` (default) on several nodes, where each counts alone |
| `rate-limiting`: `config.fault_tolerant` | `false` where the limit is a security control | `true` (default) lets requests pass when the counter store fails |
| `request-size-limiting`: `config.allowed_payload_size`, `config.size_unit` | Close to the largest legitimate body | Absent, or left at the default of 128 megabytes |

#### 3.2 nginx

| Directive | Expected | Finding when |
|-----------|----------|--------------|
| `limit_req_zone` in `http`, `limit_req` in `http`, `server` or `location` | A zone and an applied `limit_req` cover login and costly locations | Zone never applied, or a lower-level `limit_req` replaces the inherited one with a weaker zone |
| `client_max_body_size` | Per location; default is `1m` | `0` (check disabled) or far above need |
| `ssl_protocols` | `TLSv1.2 TLSv1.3` only | Older versions listed, or the directive is absent on nginx older than 1.27.3, whose default includes TLS 1.0 and 1.1 |
| `proxy_set_header` for identity and client address headers | Overwritten by the proxy | Client values pass through or are appended and the application trusts them (v5.0.0-4.1.3) |

#### 3.3 AWS API Gateway (REST API)

| Setting | Expected | Finding when |
|---------|----------|--------------|
| Method `AuthorizationType` | `AWS_IAM`, `COGNITO_USER_POOLS` or `CUSTOM` (Lambda authorizer) on non-public methods | `NONE` with no restricting resource policy and no check in the integration |
| `ApiKeyRequired` | Used for usage plans only | An API key is the only authentication or authorization |
| Stage `MethodSettings`: `ThrottlingRateLimit`, `ThrottlingBurstLimit` with `HttpMethod: '*'`, `ResourcePath: '/*'`, or per method | Set from backend capacity; throttling is best-effort, not a hard ceiling | No method, stage or usage plan limit, so only account-level limits apply |
| WAF web ACL on the stage, with a rate-based rule | Present on public stages that need it | Not associated with the stage, or no rate-based rule |
| `DisableExecuteApiEndpoint` | `true` when a custom domain carries controls such as mutual TLS | Clients can bypass them through the default `execute-api` endpoint |

### 4. Scanners

Scanner output is a lead. Confirm each result in code, or with one benign request under the preconditions, before reporting it. Record the tool version, command and scope. If a tool is not installed or cannot run, record the scan as `Not tested` with the reason.

**OWASP ZAP API scan** (only under the preconditions). The scan sends at least one request for every operation in the definition, including `POST`, `PUT` and `DELETE`, even with `-S`. Scan a copy of the definition with the state-changing operations you have not agreed to removed. Do not use operation count as a bound for outgoing requests or hosts. OpenAPI import can follow redirects, including to another host, even with `-S`. Enforce the request limit and host restriction on every actual outgoing request, including redirects. If those safeguards are unavailable, do not run the scan.

```bash
mkdir -p zap && cp openapi.json zap/ && chmod -R a+rwX zap   # the container user writes here
export ZAP_AUTH_HEADER_VALUE="Bearer <test account token>"
docker run --rm -e ZAP_AUTH_HEADER_VALUE -v "$PWD/zap:/zap/wrk:rw" ghcr.io/zaproxy/zaproxy:stable \
  zap-api-scan.py -t openapi.json -f openapi -S -O https://staging.api.example.test -J report.json -r report.html
```

`-O` overrides the server named in the definition but does not redirect SOAP imports. For SOAP, check and change the SOAP definition target to the agreed test host before scanning, or do not scan. `-f` also takes `soap` or `graphql`; for GraphQL, pass the endpoint URL to `-t` and a local schema with `--schema`. `-S` skips the active scan and must remain in this procedure. Remove it only under separate, explicit authorization and constraints for active scanning. Dropping it sends many attack payloads. A target on the scanning machine needs `--network host`.

Exit codes: 0 pass, 1 at least one FAIL, 2 warnings only, 3 the scan failed. In `zap/report.json`, read `site[].alerts[]`: `name`, `riskcode`, `confidence`, `cweid`, `instances`. ZAP ratings are not report severities. A clean run says little about API1, API3, API5 and API6, which need knowledge of who may do what.

**Semgrep** (source only, sends no requests to the target; downloads rules from the Semgrep registry):

```bash
semgrep scan --config p/security-audit --metrics=off --json --output semgrep.json src/
```

It exits 0 when it finds issues unless `--error` is given, so read `results[]`, and `errors[]` for files it could not scan.

### 5. Verification

For each finding:

1. Try to disprove it: reopen the lines, resolve the effective middleware and gateway chain, check the common false positive for the category, and confirm the route is deployed.
2. Set severity and confidence as defined in [templates/finding.md](../templates/finding.md). Severity goes up with unauthenticated reach, cross-tenant access, write access or bulk extraction, and down when it needs a privileged account or a value the attacker cannot obtain. A source-only result that depends on unseen configuration is not `HIGH` confidence.
3. After a fix, repeat the same check and confirm that legitimate requests still work.

## Output

Assemble the report with [templates/report.md](../templates/report.md), and write each finding in the format of [templates/finding.md](../templates/finding.md). Add these sections:

- **API inventory**: the discovery table and the authentication mechanisms.
- **Risk matrix**: all ten rows, each with `Finding`, `No finding`, `N/A` or `Not tested` (with the reason), and the highest severity.
- **Endpoints not tested**: each one with the reason, including all dynamic checks when the preconditions were not met.

| Category | Status | Highest severity | Evidence or reason |
|----------|--------|------------------|--------------------|
| API1:2023 Broken object level authorization | No finding | - | Owner condition in every object query |
| API2:2023 Broken authentication | Finding | HIGH | F-01 |
| API3:2023 Broken object property level authorization | No finding | - | Explicit field lists on all serializers |
| API4:2023 Unrestricted resource consumption | Not tested | - | Gateway configuration not provided |
| API5:2023 Broken function level authorization | No finding | - | Role check on each admin route |
| API6:2023 Unrestricted access to sensitive business flows | N/A | - | No flow where automation causes harm |
| API7:2023 Server-side request forgery | N/A | - | No outbound request takes input |
| API8:2023 Security misconfiguration | No finding | - | Production settings reviewed |
| API9:2023 Improper inventory management | No finding | - | Code and definition routes match |
| API10:2023 Unsafe consumption of APIs | N/A | - | No external API or webhook |

Example finding (fictitious target):

```markdown
### [HIGH] Access tokens issued for another service are accepted

- **ID**: F-01
- **CWE**: CWE-287
- **OWASP Ref**: API2:2023, ASVS v5.0.0-9.2.3
- **Location**: src/auth/verify.js:18
- **Impact**: A holder of a token that the same issuer signed for another service can call the orders API as that token's subject.
- **Evidence**: `jwt.verify(token, publicKey, { algorithms: ["RS256"], issuer: "https://id.example.test" })` sets no `audience`.
- **Remediation**: Add `audience: "orders-api"` to the verify options and have the issuer set that `aud` value.
- **Checked against**: No `aud` check in src/auth/ or in the middleware at src/app.js:12-30; gateway route in kong.yml:8-20 has no token plugin.
- **Confidence**: HIGH
```

## References

- OWASP API Security Top 10 2023: <https://api-security.owasp.org/editions/2023/en/0x11-t10/>
- OWASP ASVS v5.0: V4 API and Web Service, V6 Authentication, V8 Authorization, V9 Self-contained Tokens
- ZAP API scan: <https://www.zaproxy.org/docs/docker/api-scan/>
- [API security examples](../references/api-security-examples.md)
