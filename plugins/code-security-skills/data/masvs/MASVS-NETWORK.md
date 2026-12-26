---
title: 'MASVS-NETWORK: Network Communication'
masvs_group: MASVS-NETWORK
group_overview: true
controls:
- MASVS-NETWORK-1
- MASVS-NETWORK-2
---

# MASVS-NETWORK — Network Communication

MASVS-NETWORK covers how the app secures traffic to remote endpoints — TLS configuration, certificate validation, and certificate pinning. Misconfiguration here allows MITM attacks against any TLS-bearing endpoint.

## What this group covers

- TLS configuration (cleartext allowed, minimum protocol version)
- Certificate validation (custom TrustManager / URLSessionDelegate logic)
- Certificate pinning
- Mixed-content handling in WebViews

## Controls

- `MASVS-NETWORK-1` — The app secures all network traffic according to the current best practices.
- `MASVS-NETWORK-2` — The app performs identity pinning for all remote endpoints under the developer's control.

See the individual control files for the description and `mastg_tests`.
