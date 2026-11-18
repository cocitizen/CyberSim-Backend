# Lightsail administration through Session Manager

The owner selected Session Manager for the isolated trial. Implementation and
read-only planning are prepared; no new IAM role, activation or managed node
has been created by the agent. The owner personally executes Terraform applies.
The earlier IP-based repair plans are superseded and must not be applied.

## Architecture and credentials

Native CLI shells use AWS authentication and the agent's outbound connection.
The release client uses SSH/SCP inside SSM, retaining the existing SSH key and
strict host-key verification. Public administrator IPs are no longer inputs.

A dedicated hybrid role trusts SSM in the expected account/region. It uses
`AmazonSSMManagedInstanceCore` with explicit denial of Parameter Store reads.
It has no application-secret permissions or command-dispatch grants. This is
a hybrid managed-node identity, not an EC2 instance profile or IAM user key.

During initial enrollment only, the Lightsail `lightsail-connect` source alias
allows AWS browser SSH. There are no direct public SSH CIDRs. After SSM and
tunneled file transfer work, remove this rule through Terraform. Routine
inbound access then consists of HTTP/HTTPS only. UFW denies private/peered SSH;
local SSM tunnels use loopback.

Enrollment uses a one-node, one-hour activation created outside Terraform.
Values stay in a mode-0600 operator file and hidden host prompts. Never put
them in Terraform state/user data, images, commands, history, logs or chat.
Registration briefly supplies them as installer process arguments; the wrapper
suppresses raw installer output. Retire the activation after verification.
The enrolled agent retains a privileged root-owned identity after activation
expiry; keep that credential store isolated from the application.

The host downloads fresh regional `ssm-setup-cli`, checks its detached signature
against the retained AWS public signing key, and requests the stable agent.
The installer verifies its own agent downloads. Verification is never skipped;
key rotation fails closed and requires a reviewed public-key update.
Signer fingerprint: `1C5B395CBE5E74E2F1CA21592784DBF388D19D46`.
Private discovery metadata records the installed agent version.

[AWS Lightsail enrollment](https://repost.aws/knowledge-center/add-lightsail-to-systems-manager),
[secure hybrid installation](https://docs.aws.amazon.com/systems-manager/latest/userguide/hybrid-multicloud-ssm-agent-install-linux.html),
[SSH/SCP over SSM](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-getting-started-enable-ssh-connections.html).

## 1. Owner reviews and applies the enrollment plan

`terraform/ssm-enrollment-2026-11-13` proposes **6 adds, 1 change, 3 destroys**:
three new IAM resources; replacement of the trial host with generation `02`,
its public-firewall resource and static-IP attachment; and a test-DB ingress
update for the new private IP. This replaces one server. RDS/data, Amplify,
the static IP, operator key and DB security group remain unchanged.

Plan SHA-256:
`4b416c306bd6652ec4f469a8ee230958a7dff6ba3a78913ea48519e19f118bcd`.
The private variables select generation `02` and `ssm_console_enrollment=true`;
previous inputs are retained. `ssh_source_cidrs` is removed. No existing
operator identity/policy, production resource or shared peering is changed.
Source preserves the existing trial WOFF2 rewrite exclusion so Amplify is no-op.

```bash
cd /Users/cdoten/dev/CyberSim-Backend
umask 077
export CYBERSIM_PRIVATE_ROOT="$HOME/.local/share/cybersim/lightsail/test"
terraform -chdir=infra/aws-lightsail/test show "$CYBERSIM_PRIVATE_ROOT/terraform/ssm-enrollment-2026-11-13"
terraform -chdir=infra/aws-lightsail/test apply "$CYBERSIM_PRIVATE_ROOT/terraform/ssm-enrollment-2026-11-13"
terraform -chdir=infra/aws-lightsail/test output -json deployment > "$CYBERSIM_PRIVATE_ROOT/access/deployment.json"
```

If state or source changes, regenerate with the private variable file and
inspect again. The local backend stays outside the checkout.

## 2. Owner enrolls through the AWS console

Open generation `02` in the authenticated Lightsail console and its browser
SSH terminal. Confirm the instance and bootstrap:

```bash
sudo cloud-init status --wait
sudo cat /opt/cybersim/lightsail-instance
sudo cat /opt/cybersim/bootstrap-packages.txt
```

Inspect/redact diagnostics; do not paste full logs into chat.
The Mac's Session Manager plugin is already installed. When the console is
ready, create the activation locally:

```bash
python3 scripts/lightsail/session.py enrollment --config "$CYBERSIM_PRIVATE_ROOT/access/deployment.json" --enrollment-file "$CYBERSIM_PRIVATE_ROOT/secrets/ssm-enrollment.json" --execute
```

The helper checks account, Lightsail/RDS identity, role and the console-only
firewall before creating a credential. It prints its private location only.
Open that file locally yourself. In the AWS browser terminal run:

```bash
sudo /opt/cybersim/bin/enroll-ssm.py
```

Enter ID/code at the hidden prompts. Never paste them into commands or chat.
The host refuses existing registration; inspect an existing identity before
retrying rather than erasing it. Failed installer output is withheld to avoid
credential exposure. Diagnose token expiry/service state without dumping logs.

## 3. Verify the node and release tunnel

On the Mac:

```bash
python3 scripts/lightsail/session.py discover --config "$CYBERSIM_PRIVATE_ROOT/access/deployment.json" --enrollment-file "$CYBERSIM_PRIVATE_ROOT/secrets/ssm-enrollment.json" --output "$CYBERSIM_PRIVATE_ROOT/access/management.json" --execute
python3 scripts/lightsail/session.py status --config "$CYBERSIM_PRIVATE_ROOT/access/management.json" --execute
python3 scripts/lightsail/session.py trust --config "$CYBERSIM_PRIVATE_ROOT/access/management.json" --known-hosts "$CYBERSIM_PRIVATE_ROOT/access/known_hosts" --execute
```

Discovery requires exactly one node from this activation, with matching trial
tags, IAM role and current private IP, Linux platform and Online status.
The management file binds that node to current Lightsail/RDS metadata.
Host-key collection uses authenticated SSM Run Command, checks host trial/name
markers, and reads only its public Ed25519 key. Conflicting trusted keys fail
closed. No SSH trust-on-first-use exception is needed.

Stage the retained verified image to check SSH/SCP through SSM:

```bash
python3 scripts/lightsail/release.py stage --config "$CYBERSIM_PRIVATE_ROOT/access/management.json" --known-hosts "$CYBERSIM_PRIVATE_ROOT/access/known_hosts" --artifact "$CYBERSIM_PRIVATE_ROOT/releases/backend/5e5eed7eafc8cbceead5391a6e2df7c4fc01df7c" --execute
```

Staging verifies the image without starting it or running migrations. The
approved SSH key must be available in the existing SSH agent. Release commands
check the account, current host/RDS and managed-node identity before connecting
to `mi-...` through `AWS-StartSSHSession`. They do not connect to the public IP.

Retire the used activation after discovery/trust/tunnel verification:

```bash
python3 scripts/lightsail/session.py retire-enrollment --config "$CYBERSIM_PRIVATE_ROOT/access/management.json" --enrollment-file "$CYBERSIM_PRIVATE_ROOT/secrets/ssm-enrollment.json" --execute
```

The helper verifies the node's activation identity before deleting that
activation and its local credential file. The registered node remains active.
Keep management metadata and the known-hosts file.

## 4. Owner closes browser enrollment access

Edit private `terraform/trial.tfvars`: set `ssm_console_enrollment = false`.
Then prepare a fresh plan against the now-enrolled infrastructure:

```bash
terraform -chdir=infra/aws-lightsail/test plan -var-file="$CYBERSIM_PRIVATE_ROOT/terraform/trial.tfvars" -out="$CYBERSIM_PRIVATE_ROOT/terraform/ssm-close-console"
terraform -chdir=infra/aws-lightsail/test show "$CYBERSIM_PRIVATE_ROOT/terraform/ssm-close-console"
terraform -chdir=infra/aws-lightsail/test apply "$CYBERSIM_PRIVATE_ROOT/terraform/ssm-close-console"
```

Expect only firewall-resource replacement and the output flag change; host,
IPs and DB must remain unchanged. Reject unexpected host/data/production changes.
The pre-enrollment closed-mode comparison plan is reference evidence only;
do not apply it before enrollment. Verify port 22 is absent, then repeat native
SSM and tunneled-release checks. Keep the variable false in ordinary plans.

Native interactive access:

```bash
python3 scripts/lightsail/session.py connect --config "$CYBERSIM_PRIVATE_ROOT/access/management.json" --execute
```

Continue the [application/database workflow](aws-lightsail-deployment.md#first-provisioning-history-and-subsequent-database-setup).
Release commands now use `access/management.json`. Only trial credentials,
migrations and synthetic data are authorized.

## Recovery, permissions, cost and evidence

Replacement requires a fresh activation/node/key and refreshed metadata.
Do not clone the agent credential store or silently reuse a retired node ID.
If SSM fails, review temporary AWS-console access and its closure explicitly;
do not reopen general SSH or disable host-key checks. Eventual approved cleanup
must deregister only retired trial nodes before deleting their dedicated role.
Keep shared peering and production resources outside cleanup.

Operators need scoped session/command/discovery and activation/PassRole rights
for the trial node/role. This work does not attach policies to existing operator
identities or change AWS login/MFA controls. Review least-privilege operator
assignments before production. CloudTrail records session API activity;
SSH/SCP content is not logged by Session Manager. Native-shell content logging
follows account preferences, which this work does not change. Never place
secrets in Run Command arguments.
Read-only inspection found no account shell KMS key, CloudWatch log group or S3
log destination configured. No account-wide preferences were changed.

Base trial estimate remains approximately $26.38/month excluding usage and
existing production costs. Hybrid SSM is $0.05/session and $0.002/Run Command;
each SSH/SCP connection uses a session, so a release uses several. No bastion,
private endpoint or new storage service is provisioned.
[AWS pricing](https://aws.amazon.com/systems-manager/pricing/).

Performed: Terraform format/validate and exact plan inspection; closed-mode
comparison with identical host inputs; real shell round-trip of seven runtime
files; installer signature verification; 22 offline guard tests; IAM simulation
allowing management channels and denying node parameter/secret reads and command
dispatch. User data is 11,455 bytes, below the 16-KiB validation ceiling.
Live enrollment, Online status, SSM shell, host-key collection, SSH/SCP,
console-access closure and application acceptance remain unperformed.
