---
title: 'MASVS-AUTH: Authentication and Authorization'
masvs_group: MASVS-AUTH
group_overview: true
controls:
- MASVS-AUTH-1
- MASVS-AUTH-2
- MASVS-AUTH-3
---

# MASVS-AUTH — Authentication and Authorization

MASVS-AUTH covers how the mobile app authenticates users to remote endpoints and to local resources (biometric unlock, device credentials). Failures here lead to account takeover, local-bypass of locked features, and unprotected sensitive operations.

## What this group covers

- Protocol-level authentication (OAuth, OIDC, JWT)
- Local authentication (biometric/device credential)
- Additional authentication for sensitive operations
- Authorization enforcement on both client and server

## Controls

- `MASVS-AUTH-1` — The app uses secure authentication and authorization protocols and follows the relevant best practices.
- `MASVS-AUTH-2` — The app performs local authentication securely according to the platform best practices.
- `MASVS-AUTH-3` — The app secures sensitive operations with additional authentication.

See the individual control files for the description and `mastg_tests`.
