# Security Assessment Report: SCA Audit Sample

This sample is synthetic: the application, its files and its line numbers are invented. The package versions, advisory data and scanner results are those osv-scanner 2.8.0 returned on 2026-12-25 for a lockfile resolved from the three dependencies below. A later scan will differ.

**Date**: 2026-12-25
**Assessor**: Claude Code (agent-security-playbook)
**Scope**: `acme-demo-api`, a Node.js/Express service with `express` 4.18.2, `jsonwebtoken` 8.5.1 and `lodash` 4.17.20 as direct dependencies: `package.json`, `package-lock.json` and the call sites under `src/`
**Skills Used**: `sca-audit`

---

## Executive Summary

The lockfile holds 82 packages, 9 of them with published advisories. The two highest are rated HIGH: `body-parser` 1.20.1, where an unauthenticated request can stop the process or exhaust it, and `jsonwebtoken` 8.5.1, which accepts key types that do not match the algorithm. Upgrading the three direct dependencies cleared every advisory in a rescan of the lockfile.

## Findings Summary

| # | Severity | Title | CWE | OpenCRE | OWASP Ref | Status |
|---|----------|-------|-----|---------|-----------|--------|
| F-01 | HIGH | Denial of service in body-parser 1.20.1 | CWE-405, CWE-248 | [660-052](https://www.opencre.org/cre/660-052) | A06:2021 | Open |
| F-02 | HIGH | Weak key type checks in jsonwebtoken 8.5.1 | CWE-327 | [742-431](https://www.opencre.org/cre/742-431) | A06:2021 | Open |
| F-03 | MEDIUM | Open redirect and XSS in express 4.18.2 | CWE-601, CWE-79 | [232-217](https://www.opencre.org/cre/232-217) | A06:2021 | Open |
| F-04 | MEDIUM | Denial of service in qs 6.11.0 | CWE-20, CWE-248 | | A06:2021 | Open |
| F-05 | LOW | Code injection and other flaws in lodash 4.17.20, not reachable | CWE-94 | [422-005](https://www.opencre.org/cre/422-005) | A06:2021 | Open |
| F-06 | LOW | ReDoS in path-to-regexp 0.1.7, not reachable | CWE-1333 | | A06:2021 | Open |
| F-07 | LOW | Cookie field injection in cookie 0.5.0, not reachable | CWE-74 | | A06:2021 | Open |
| F-08 | LOW | XSS in send 0.18.0, not reachable | CWE-79 | | A06:2021 | Open |
| F-09 | LOW | XSS in serve-static 1.15.0, not reachable | CWE-79 | | A06:2021 | Open |

## Findings Detail

### [HIGH] Denial of service in body-parser 1.20.1

- **ID**: F-01
- **CWE**: CWE-405, CWE-248
- **CVE**: CVE-2024-45590, CVE-2026-111181, CVE-2026-12590
- **OpenCRE**: [660-052](https://www.opencre.org/cre/660-052) — Validate max input/file sizes
- **OWASP Ref**: Top 10 A06:2021
- **Location**: package-lock.json:35
- **Impact**: An unauthenticated client can end the process with one compressed request that has trailing bytes, or exhaust it with crafted URL-encoded bodies.
- **Evidence**: osv-scanner: `body-parser 1.20.1`, GHSA-27r3-jxmh-p828 (fixed in 1.20.9), GHSA-qwcr-r2fm-qrc7 (fixed in 1.20.3), GHSA-v422-hmwv-36x6 (LOW, fixed in 1.20.6). `src/app.js:11` mounts `express.json()` and `src/app.js:12` mounts `express.urlencoded({ extended: true })` for every route: reachable.
- **Remediation**: `body-parser` comes from `express`, which pins 1.20.1. Upgrade the parent: `npm install express@^4.22.3` resolves `body-parser` 1.20.9.
- **Checked against**: No `inflate: false` on either parser (src/app.js:11-12); no `overrides` entry in package.json.
- **Confidence**: HIGH

---

### [HIGH] Weak key type checks in jsonwebtoken 8.5.1

- **ID**: F-02
- **CWE**: CWE-327
- **CVE**: CVE-2022-23539, CVE-2022-23540, CVE-2022-23541
- **OpenCRE**: [742-431](https://www.opencre.org/cre/742-431) — Use approved cryptographic algorithms
- **OWASP Ref**: Top 10 A06:2021, ASVS v5.0.0-9.1.2
- **Location**: package-lock.json:453
- **Impact**: If the verification key is of a legacy or mismatched type, such as a DSA key used with RS256, tokens are accepted with weaker signature protection than intended.
- **Evidence**: osv-scanner: `jsonwebtoken 8.5.1`, GHSA-8cf7-32gw-wr33 (HIGH), GHSA-hjrf-2m68-5959 and GHSA-qwph-4952-7xr6 (MODERATE), all fixed in 9.0.0. `src/auth/verify.js:7` calls `jwt.verify(token, process.env.JWT_KEY)` without an `algorithms` option: reachable. The type of `JWT_KEY` is set at deployment and is not in the repository, so the advisory rating is kept.
- **Remediation**: `npm install jsonwebtoken@^9.0.3`, and pass the expected algorithm: `jwt.verify(token, key, { algorithms: ["RS256"] })`. Version 9 rejects key types that do not match the algorithm, so test token verification with the deployed key.
- **Checked against**: No `algorithms` option and no key type check in src/auth/.
- **Confidence**: MEDIUM

---

### Medium and low findings

| ID | Package | Version | CVE | Severity | Fixed In | Reachability (reachable / not reachable / unknown) |
|----|---------|---------|-----|----------|----------|-----------------------------------------------------|
| F-03 | express | 4.18.2 | CVE-2024-29041, CVE-2024-43796 | MEDIUM | 4.20.0 | reachable: `src/routes/login.js:18` calls `res.redirect(req.query.next)` |
| F-04 | qs | 6.11.0 | CVE-2025-15284, CVE-2026-2391, CVE-2026-82417, CVE-2026-110816 | MEDIUM | 6.16.1 | unknown: `express` and `body-parser` use it to parse input; affected functions not traced |
| F-05 | lodash | 4.17.20 | CVE-2020-28500, CVE-2021-23337, CVE-2025-13465, CVE-2026-4800 | LOW (advisory: HIGH) | 4.18.0 | not reachable: `src/config/load.js:3` imports `merge` only; no `template`, `unset`, `omit`, `pullAt`, `trim` or `toNumber` call in `src/`, and no installed package depends on `lodash` |
| F-06 | path-to-regexp | 0.1.7 | CVE-2024-45296, CVE-2024-52798, CVE-2026-4867 | LOW (advisory: HIGH) | 0.1.13 | not reachable: no route in `src/routes/` has two parameters in one path segment |
| F-07 | cookie | 0.5.0 | CVE-2024-47764 | LOW | 0.7.0 | not reachable: no `res.cookie` or `cookie.serialize` call in `src/` |
| F-08 | send | 0.18.0 | CVE-2024-43799 | LOW | 0.19.0 | not reachable: no `res.sendFile` or `res.download` call in `src/` |
| F-09 | serve-static | 1.15.0 | CVE-2024-43800 | LOW | 1.16.0 | not reachable: `express.static` is not mounted |

## Coverage

Status values: `Finding`, `No finding`, `N/A`, `Not tested`.

| File or component | Checks | Status | Reason if N/A or not tested |
|-------------------|--------|--------|-----------------------------|
| package.json, package-lock.json | Known vulnerabilities and malicious releases (osv-scanner) | Finding | |
| package.json | Version range without a lockfile | No finding | |
| Direct dependencies | Typosquat by name | No finding | |
| Direct dependencies | Deprecation and archived source | Not tested | Registry and repository pages were not queried |
| Direct dependencies | License | N/A | No allowed license list was given |

## Not Checked

- Deprecation and archived source repositories of the dependencies.
- Function-level reachability of the `qs` advisories.
- The running service: no request was sent to it.
- The container image and operating system packages.

## Standards Coverage

Filled from the CRE links of the findings; a blank cell means no mapping was confirmed. OpenCRE links ASVS 4.0 requirement numbers, so the ASVS column holds the 5.0 requirement chosen from the bundled data.

| CRE ID | Requirement | CWE | ASVS | WSTG | NIST 800-53 | Findings |
|--------|-------------|-----|------|------|-------------|----------|
| [660-052](https://www.opencre.org/cre/660-052) | Validate max input/file sizes | CWE-405 | | WSTG-BUSL-09 | | F-01 |
| [742-431](https://www.opencre.org/cre/742-431) | Use approved cryptographic algorithms | CWE-327 | v5.0.0-9.1.2 | WSTG-CRYP-04 | | F-02 |
| [232-217](https://www.opencre.org/cre/232-217) | Whitelist redirected/forwarded URLs | CWE-601 | v5.0.0-3.7.2 | WSTG-CLNT-04 | | F-03 |
| [422-005](https://www.opencre.org/cre/422-005) | Sanitize/sandbox user input where template-injection is a threat | CWE-94 | v5.0.0-1.3.7 | WSTG-INPV-18 | | F-05 |

## Recommendations

1. Upgrade the three direct dependencies: `npm install express@^4.22.3 jsonwebtoken@^9.0.3 lodash@^4.18.1`. `jsonwebtoken` 9 is a major upgrade; test token verification.
2. Validate the `next` parameter at `src/routes/login.js:18` against a list of local paths.
3. Run `osv-scanner scan source --lockfile=package-lock.json` in CI.

Rescan after step 1: osv-scanner reported no issues for the new lockfile (`body-parser` 1.20.9, `cookie` 0.7.2, `path-to-regexp` 0.1.13, `qs` 6.16.3, `send` 0.19.2, `serve-static` 1.16.3).
