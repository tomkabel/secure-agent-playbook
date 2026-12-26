---
title: "LLM09 Misinformation"
owasp_llm_id: "LLM09"
when_to_use:
  - reviewing LLM apps used in high-stakes domains (medical, legal, financial)
  - assessing grounding and fact-checking mechanisms in LLM outputs
  - evaluating code generation features for hallucinated packages
  - auditing user-facing AI applications for overreliance risks
threats:
  - hallucinated facts presented as authoritative
  - fabricated legal cases, medical advice, or technical references
  - hallucinated software packages weaponized for supply chain attacks
  - reputational and legal liability from incorrect AI outputs
summary: "LLMs generate false or misleading information that appears credible (hallucination), causing security breaches when fabricated packages are weaponized, legal liability from incorrect advice, and reputational damage from authoritative-sounding misinformation."
aisvs_version: "1.01"
aisvs_mappings:
  - section: "C7.2"
    title: "Hallucination Detection & Mitigation"
    requirements: ["7.2.1", "7.2.2", "7.2.3"]
  - section: "C7.4"
    title: "Source Attribution & Citation Integrity"
    requirements: ["7.4.1", "7.4.2", "7.4.3"]
  - section: "C11.1"
    title: "Model Alignment, Safety, and Robustness Testing and Training"
    requirements: ["11.1.2", "11.1.5"]
  - section: "C11.2"
    title: "Membership-Inference and Model-Inversion Mitigation"
    requirements: ["11.2.3"]
  - section: "C12.3"
    title: "Model, Data, and Performance Drift Detection"
    requirements: ["12.3.2", "12.3.3"]
---

# LLM09:2025 Misinformation

## Description

This vulnerability addresses how LLMs generate false or misleading information that appears credible, potentially causing security breaches, reputational damage, and legal liability. Key causes include hallucination (models fabricate content by filling training data gaps using statistical patterns) and overreliance (users place excessive trust in LLM outputs without verification).

## Common Examples

1. **Factual inaccuracies** — Air Canada's chatbot provided incorrect travel information, resulting in successful litigation against the airline.
2. **Unsupported claims** — ChatGPT generated fictitious legal cases that were cited in actual court proceedings.
3. **Misrepresentation of expertise** — Chatbots misrepresent complexity regarding health matters, falsely suggesting legitimate debate around unproven treatments.
4. **Unsafe code generation** — LLMs recommend non-existent or insecure code libraries, introducing vulnerabilities when developers trust suggestions without scrutiny.

## Prevention and Mitigation

| # | Strategy | Description |
|---|----------|-------------|
| 1 | Retrieval-Augmented Generation | Retrieve verified information from trusted external databases to reduce hallucinations. |
| 2 | Model fine-tuning | Apply techniques like parameter-efficient tuning and chain-of-thought prompting. |
| 3 | Cross-verification | Implement fact-checking processes with trained human reviewers. |
| 4 | Automatic validation | Validate outputs programmatically in high-stakes environments. |
| 5 | Risk communication | Clearly convey limitations and misinformation potential to users. |
| 6 | Secure coding practices | Verify all LLM-suggested packages and libraries exist and are trustworthy before use. |
| 7 | UI design | Label AI-generated content, integrate filters, specify field-of-use limitations. |
| 8 | Training and education | Educate users on LLM limitations and importance of independent verification. |

## Example Attack Scenarios

1. **Package hallucination attack** — Attackers identify hallucinated package names suggested by coding assistants, then publish malicious packages using those names. Developers unknowingly integrate compromised code.
2. **Medical chatbot liability** — A company deploys a diagnosis chatbot without ensuring accuracy. Poor guidance causes patient harm, leading to successful litigation.

## AISVS Controls (1.01)

Cite a requirement as `v1.01-Cx.y.z`.

| AISVS Section | Control | Key Requirements |
|---------------|---------|------------------|
| [C7.2 Hallucination Detection & Mitigation](../aisvs/C7.2.md) | Estimate answer reliability, fall back at low confidence and verify high-risk responses | 7.2.1, 7.2.2, 7.2.3 |
| [C7.4 Source Attribution & Citation Integrity](../aisvs/C7.4.md) | Tie RAG answers and citations to retrieved sources | 7.4.1, 7.4.2, 7.4.3 |
| [C11.1 Model Alignment, Safety, and Robustness Testing and Training](../aisvs/C11.1.md) | Run alignment tests on model updates and track harmful-content regressions | 11.1.2, 11.1.5 |
| [C11.2 Membership-Inference and Model-Inversion Mitigation](../aisvs/C11.2.md) | Calibrate outputs to reduce overconfident predictions | 11.2.3 |
| [C12.3 Model, Data, and Performance Drift Detection](../aisvs/C12.3.md) | Detect hallucinations and monitor hallucination rates over time | 12.3.2, 12.3.3 |

## Related Frameworks

- CWE-1357 — Reliance on Insufficiently Trustworthy Component

## References

- [OWASP Top 10 for LLM Applications](https://genai.owasp.org)
- [AI Package Hallucinations — Lasso Security](https://www.lasso.security/blog/ai-package-hallucinations)
- [Air Canada Chatbot Misinformation — BBC](https://www.bbc.com/travel/article/20240222-air-canada-chatbot-misinformation-]
