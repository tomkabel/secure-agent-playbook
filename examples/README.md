# Examples

This directory holds two kinds of artifacts: **sample reports** (skill outputs) and **review fixtures** (skill inputs). Both are synthetic.

## Sample Reports

A skill output in the format of the [finding template](../plugins/code-security-skills/templates/finding.md) and [report template](../plugins/code-security-skills/templates/report.md). The application in it is invented; the advisory data is from a real scan of the listed versions.

| Example | Skill Used | Target |
|---------|-----------|--------|
| [sca-audit-sample.md](sca-audit-sample.md) | `sca-audit` | Node.js/Express project with known vulnerable dependencies |

## Review Fixtures

Skill inputs: small, intentionally vulnerable source trees for trying a skill by hand. Point the relevant agent or skill at the fixture directory.

| Fixture | Skill | Platform | Contents |
|---------|-------|----------|----------|
| [mobile-android-fixture/](mobile-android-fixture/) | `mobile-code-review` | Android | `AndroidManifest.xml`, `SecretStore.kt` |
| [mobile-ios-fixture/](mobile-ios-fixture/) | `mobile-code-review` | iOS | `Info.plist`, `NetworkClient.swift` |
| [mobile-flutter-fixture/](mobile-flutter-fixture/) | `mobile-code-review` | Cross-platform shell | `pubspec.yaml`, `lib/` |
