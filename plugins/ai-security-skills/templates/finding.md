# Finding Template

Use this structure for all security findings produced by skills.

```markdown
### [SEVERITY] Title

- **ID**: F-01, F-02, … (unique within this report)
- **CWE**: CWE-XXX (if applicable)
- **CVE**: CVE-YYYY-NNNNN (if applicable)
- **OpenCRE**: [CRE-ID](https://www.opencre.org/cre/CRE-ID) — requirement name
- **OWASP Ref**: Top 10 A01:2021, ASVS v5.0.0-8.2.1, MASVS-STORAGE-1, MASWE-0001, MASTG-TEST-0200, LLM01, etc.
- **Location**: file_path:line_number, component name, or owner-provided opaque reference for a sensitive location
- **Impact**: What an attacker can achieve (1-2 sentences)
- **Evidence**: Code snippet, command output, or proof-of-concept. For sensitive evidence, use redacted scanner or configuration evidence with its verification status and a safe location or opaque reference. Include the owner’s redacted disposition when private inspection is needed and available
- **Remediation**: Specific fix with code example
- **Checked against**: Controls you searched for and did not find, with file:line of the search or an owner-provided opaque reference if the location is sensitive
- **Assessor**: Harness and specialist role, when known
- **Confidence**: HIGH | MEDIUM | LOW (how certain is this finding)
```

### Resolving OpenCRE Links

When you have a CWE, look up its OpenCRE mapping via the API:

```
GET https://www.opencre.org/rest/v1/standard/CWE/sectionid/{cwe-number}
```

This returns the CRE ID and linked standards (ASVS, WSTG, NIST 800-53, cheat sheets). Include the CRE link in findings to give readers one-click access to all related standards and remediation guidance.

If the API is unavailable, omit the OpenCRE line. Do not guess an ID.

## Severity Definitions

| Severity | CVSS Range | Criteria |
|----------|-----------|----------|
| CRITICAL | 9.0-10.0 | Remote code execution, full system compromise, mass data breach |
| HIGH | 7.0-8.9 | Privilege escalation, significant data exposure, auth bypass |
| MEDIUM | 4.0-6.9 | Limited data exposure, requires user interaction or specific conditions |
| LOW | 0.1-3.9 | Information disclosure, minor misconfigurations |
| INFORMATIONAL | N/A | Best practice recommendations, defense-in-depth suggestions |

## Confidence Levels

| Level | Meaning |
|-------|---------|
| HIGH | Confirmed via code path analysis, PoC, or tool output |
| MEDIUM | Strong indicators but not fully confirmed — needs manual verification |
| LOW | Heuristic match or pattern-based — may be false positive |
