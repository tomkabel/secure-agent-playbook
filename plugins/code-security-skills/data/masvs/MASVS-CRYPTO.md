---
title: 'MASVS-CRYPTO: Cryptography'
masvs_group: MASVS-CRYPTO
group_overview: true
controls:
- MASVS-CRYPTO-1
- MASVS-CRYPTO-2
---

# MASVS-CRYPTO — Cryptography

MASVS-CRYPTO covers correct use of cryptography — algorithm choice, mode, key/IV management. Mobile apps frequently roll their own crypto or use defaults that include broken algorithms (DES, MD5), insecure modes (ECB), or hard-coded keys, all of which fully compromise the confidentiality the crypto was supposed to provide.

## What this group covers

- Algorithm and key length selection
- Mode/padding choice
- Key generation, storage, and rotation
- IV/nonce randomness

## Controls

- `MASVS-CRYPTO-1` — The app employs current strong cryptography and uses it according to industry best practices.
- `MASVS-CRYPTO-2` — The app performs key management according to industry best practices.

See the individual control files for the description and `mastg_tests`.
