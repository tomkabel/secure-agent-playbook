---
title: 'MASVS-RESILIENCE: Resilience Against Reverse-Engineering'
masvs_group: MASVS-RESILIENCE
group_overview: true
controls:
- MASVS-RESILIENCE-1
- MASVS-RESILIENCE-2
- MASVS-RESILIENCE-3
- MASVS-RESILIENCE-4
---

# MASVS-RESILIENCE — Resilience Against Reverse-Engineering

MASVS-RESILIENCE covers defenses against reverse-engineering, tampering, and runtime attacks: root/jailbreak detection, anti-debugging, anti-tamper, code obfuscation. **This play inspects static signals only** (build flags, library presence, manifest declarations); true resilience verification requires runtime and binary testing.

## What this group covers

- Debug/release build hygiene (debuggable, ProGuard/R8, symbols)
- Root/jailbreak detection presence
- Anti-debug code paths
- Anti-tamper / integrity checks

## Controls

- `MASVS-RESILIENCE-1` — The app validates the integrity of the platform.
- `MASVS-RESILIENCE-2` — The app implements anti-tampering mechanisms.
- `MASVS-RESILIENCE-3` — The app implements anti-static analysis mechanisms.
- `MASVS-RESILIENCE-4` — The app implements anti-dynamic analysis techniques.

See the individual control files for the description and `mastg_tests`.
