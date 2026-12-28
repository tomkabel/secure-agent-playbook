# IaC Security Review

This play reviews Terraform/OpenTofu, Kubernetes (including Helm) and CloudFormation definitions: a scanner pass, then the checks a scanner cannot decide, then verification.

Contents: [Trigger conditions](#trigger-conditions) · [Inputs](#inputs) · [Procedure](#procedure) · [Verification](#phase-5-verification) · [Output format](#output-format) · [Benchmarks](#benchmark-references) · [References](#owasp-references)

## Trigger conditions

- Reviewing `.tf` or `.tofu` files
- Reviewing Kubernetes manifests or Helm charts
- Reviewing CloudFormation templates
- A pre-deployment gate for infrastructure changes
- Auditing cloud infrastructure definitions

## Inputs

- The IaC files, with variable files, Helm values and referenced modules where available
- Target cloud provider (AWS, Azure, GCP)
- (Optional) Compliance requirements (SOC 2, HIPAA, PCI DSS)

## Procedure

### Phase 1: Scope and context

Record:

- **IaC technology**: Terraform, Kubernetes, CloudFormation, Helm or mixed
- **Environment**: production, staging, development
- **Cloud provider**: AWS, Azure, GCP, several
- **Data sensitivity**: the data and services this infrastructure holds
- **Compliance**: regulatory requirements, if any

### Phase 2: Automated scan

Run a scanner when one is installed. Write output outside the reviewed tree.

```bash
# Terraform, Kubernetes, CloudFormation, Helm
trivy config --format json --output <temp file> <path>
# alternative or second opinion; writes <temp dir>/results_json.json
checkov -d <path> --skip-download -o json --output-file-path <temp dir>
# CloudFormation template validity (schema and syntax, not a security scan)
cfn-lint --format json --output-file <temp file> <template>
```

Trivy downloads its checks bundle on first use; `--skip-check-update` uses the cached copy. Pass the values the deployment uses (`--tf-vars`, `--helm-values`, `--cf-params`). A `Variable values were not found` warning means checks on those values are unconfirmed; review them by hand.

Read the results:

- **Trivy**: `Results[].Misconfigurations[]` has `ID`, `Severity`, `Message` and `CauseMetadata` (`StartLine`, `EndLine`; `Resource` for Terraform and CloudFormation, not Kubernetes). It exits 0 even with failures unless `--exit-code` is set. It logs `ERROR` for unparsed Terraform and still exits 0; unparsed Kubernetes or CloudFormation files can be skipped silently. Keep stderr, and compare `Results[].Target` with the files in scope.
- **Checkov**: `results_json.json` holds one report object, or an array with one per `check_type`; read `results.failed_checks[]` (`check_id`, `resource`, `file_path`, `file_line_range`), `results.skipped_checks` and `summary.parsing_errors` in each. Exit 1 means failed checks. It does not read `.tofu` files and needs the `helm` binary to render charts; both cases exit 0 with `resource_count` 0 and no `results`.
- **Suppressions**: search for `trivy:ignore`, `tfsec:ignore`, `checkov:skip`, `checkov.io/skip` (Kubernetes annotation), `checkov:` under CloudFormation `Metadata`, and for `.trivyignore*`, `trivy.yaml`, `.checkov.yaml` and `.checkov.yml`. Suppressed results can vanish from the output without a skip entry. Review each suppression, and any scanner config file in the reviewed tree, as a finding candidate.

Record tool and version. Map each result to file and line, confirm in source that the resource is affected (variables, overrides, modules), merge duplicates across tools and quote the scanner's rule ID. List results you could not confirm separately. A file in scope that no report covers, a file that did not parse and a scanner not run go to Not checked, not to No finding.

### Phase 3: Manual review

Use the checks from both the prompt file for the detected type and section 3.2; report as in Phase 4.

- Terraform and OpenTofu, any provider: `../data/secure-code-prompts/terraform.md`
- Kubernetes and Helm: `../data/secure-code-prompts/kubernetes.md`
- CloudFormation: `../data/secure-code-prompts/cloudformation.md`

#### 3.1 Baseline by domain

Scanners cover only part of these. Check every domain by hand, also after a scan, and search for secrets separately (secrets-scan skill). In priority order:

| Domain | Fails when |
|--------|------------|
| Identity and access | A policy or (Cluster)Role grants any permission, action, verb or resource the workload does not need, including specific non-wildcard grants. |
| Secrets | A literal credential is in code, variable defaults, manifests, ConfigMaps, UserData or outputs |
| Network | A management or data port accepts `0.0.0.0/0` or `::/0` |
| Encryption | A data store, volume or listener lacks encryption at rest or in transit |
| Storage | A bucket, share or snapshot allows public access, or data that must survive deletion has no backup or versioning |
| Logging | Control-plane, flow or access logs are off for an in-scope service |
| Resource exposure | A database, queue, admin interface or internal API has a public address or public load balancer |
| Supply chain | A provider, module, chart or image has no version constraint, or uses `latest` |
| Platform | A container is privileged, runs as root, allows privilege escalation, mounts sensitive host paths or has no resource limits |

#### 3.2 Checks a scanner cannot decide

| Check | What to look at | Fails when |
|-------|-----------------|------------|
| Trust relationships | Role trust policies, federation subjects, `AssumeRolePolicyDocument`, RoleBindings | A principal outside the intended account, repository, branch or namespace can assume or use the role |
| Escalation paths | Permissions to pass or assume roles, edit policies, create pods or bind roles | The identity can reach more privilege than its purpose needs through a chain of allowed actions |
| Separation of duties | Who deploys, reads data and administers keys and logs | One workload identity can both change a control and erase the record of it |
| Intended exposure | Every public endpoint against the stated design | An endpoint is public without a stated need, or authentication is absent despite the endpoint data and intended use requiring it. |
| Segmentation | Security group references, routes, NetworkPolicies | A workload that needs no path to a sensitive store has one; a sensitive namespace has no default-deny policy |
| State and outputs | Terraform backend, CloudFormation Outputs and parameters | State is local, unencrypted or broadly readable (`sensitive = true` does not keep values out of state or plan files); a secret is exported |
| Secret delivery | How the workload receives secrets | No secret store or equivalent encrypted source, or every workload can read every secret |
| Key control | KMS key policies | Principals that need no decryption can decrypt, or one key spans environments of different trust |
| Recovery and deletion | Retention, deletion protection, stack policies | Loss of a stateful resource by one apply or delete is possible and not recoverable |
| Audit trail | Log destinations and their access | The audited identity can disable or delete the logs |
| Module and chart trust | Module sources, nested stack URLs, registries | The source is unreviewed or writable by others, a remote module is pinned to no exact version or commit (`.terraform.lock.hcl` records providers only) (local sources such as `./modules/vpc` need no version argument), or an image that must be immutable has no digest |

### Phase 4: Findings

Use [templates/finding.md](../templates/finding.md). Put file and line plus the resource type and name in **Location**, the scanner rule ID in **Evidence** when there is one, and corrected IaC in **Remediation**. Severity follows what an attacker can reach in this environment: the same setting rates lower on an isolated development account with synthetic data.

Example with a fictitious target:

```markdown
### [HIGH] SSH open to the internet on the build host

- **ID**: F-01
- **CWE**: none (no specific entry applied)
- **CVE**: none (configuration)
- **OpenCRE**: omitted (no mapping looked up)
- **OWASP Ref**: Top 10 A05:2021
- **Location**: infra-example/network.tf:12, aws_security_group.build
- **Impact**: Anyone on the internet can attempt to log in to the build host, which holds deployment credentials.
- **Evidence**: `cidr_blocks = ["0.0.0.0/0"]` on port 22; trivy rule AWS-0107
- **Remediation**: `cidr_blocks = [var.vpn_cidr]`, or remove SSH and use a session manager
- **Checked against**: no override in infra-example/*.tfvars and no network ACL for this subnet (infra-example/network.tf:1-80)
- **Confidence**: HIGH
```

### Phase 5: Verification

1. Try to disprove each finding: look for overrides, conditions, organization policies, admission controllers or a compensating resource elsewhere in the code. Say when the control could exist only in the live account.
2. After a fix, re-run the same scanner command and the same manual check, and record the result.

## Output format

- Scope and context from Phase 1
- Scanners run, with version, and suppressions found
- Findings sorted by severity, with counts by severity
- Domain status: `Finding`, `No finding`, `N/A` or `Not tested` (with a reason)
- Remediation order
- **Not checked**: files, modules, environments and domains not reviewed, scanners not run or failed, and live cloud or cluster state

## Benchmark references

Cite benchmark name, version and control ID, or say the benchmark was not consulted. If a scanner prints a control or rule ID, quote that ID.

| Benchmark | Applies to |
|-----------|------------|
| CIS AWS Foundations | Terraform (AWS), CloudFormation |
| CIS Azure Foundations | Terraform (Azure) |
| CIS GCP Foundations | Terraform (GCP) |
| CIS Kubernetes | Kubernetes |
| NSA/CISA Kubernetes Hardening Guidance | Kubernetes clusters |
| AWS Well-Architected, Security pillar | CloudFormation, Terraform (AWS) |
| Pod Security Standards | Kubernetes pods |

## OWASP references

- OWASP Top 10 A05:2021 Security Misconfiguration
- OWASP ASVS v5.0, V13 Configuration
- [OWASP Infrastructure as Code Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Infrastructure_as_Code_Security_Cheat_Sheet.html)
