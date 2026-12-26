---
title: 'MASVS-PRIVACY: User Privacy'
masvs_group: MASVS-PRIVACY
group_overview: true
controls:
- MASVS-PRIVACY-1
- MASVS-PRIVACY-2
- MASVS-PRIVACY-3
- MASVS-PRIVACY-4
---

# MASVS-PRIVACY — User Privacy

MASVS-PRIVACY covers data minimization, consent, and transparent handling of personal data — distinct from MASVS-STORAGE's focus on technical confidentiality. **This play covers PRIVACY only partially from source**: declared permissions, third-party SDK presence, and manifest claims are statically observable; actual data flow at runtime needs dynamic testing.

## What this group covers

- Permission minimization (only what's needed)
- Third-party SDK disclosure (analytics, ads, attribution)
- User consent and tracking-transparency declarations
- Runtime data-handling discipline (the deferred part)

## Controls

- `MASVS-PRIVACY-1` — The app minimizes access to sensitive data and resources.
- `MASVS-PRIVACY-2` — The app prevents identification of the user.
- `MASVS-PRIVACY-3` — The app is transparent about data collection and usage.
- `MASVS-PRIVACY-4` — The app offers user control over their data.

See the individual control files for the description and `mastg_tests`.
