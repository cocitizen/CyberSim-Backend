# Lightsail administration through Session Manager

This is the fresh-host enrollment and access procedure for the isolated CyberSim
trial. Start with [the deployment runbook](aws-lightsail-deployment.md#fresh-install-sequence)
for state, planning and provisioning; return there for database/application setup.
All Terraform applies, host commands and transfers are owner-operated. Commands
below are instructions, not authorization to change an existing environment.

## How access works

Lightsail does not supply an EC2 instance profile. We register it as an SSM
**hybrid managed node**, using a dedicated role and a one-node, one-hour activation
created outside Terraform. The agent connects outbound; normal Lightsail inbound
ports are only 80/443. No bastion, VPN exit-IP rule or static IAM user key is needed.

Native SSM shells use AWS CLI authentication plus the Session Manager plugin.
Releases use SSH/SCP **inside SSM**: the existing operator SSH key and strict
host-key verification still apply, but there is no public port 22. Keep that key
available through the operator's existing SSH agent. Native shells do not need it.

The dedicated node role uses `AmazonSSMManagedInstanceCore` with an explicit
Parameter Store read denial; it has no application-secret or command-dispatch
permissions. Root retains the managed-node credential store. Do not mount it into
the application, copy it to replacement hosts, or snapshot it for cloning.

Temporary enrollment uses Lightsail's `lightsail-connect` source alias for AWS
browser SSH only. The host firewall also rejects private/peered SSH. Close the
console rule through Terraform after proving native access and tunneled staging.

## 1. Prepare the Mac and the new host

In a Mac Terminal, from Backend, use the private directory initialized by the
main runbook:

```bash
export CYBERSIM_PRIVATE_ROOT="$HOME/.local/share/cybersim/lightsail/test"
umask 077
aws --version
session-manager-plugin --version
aws sts get-caller-identity --region us-east-1 --query Account --output text
```

Expect account `592016371171`. Use the existing AWS CLI profile/login; do not
create an IAM user's access keys for this workflow. Install the official Session
Manager plugin if absent. Check SSH key availability locally with `ssh-add -l`;
load the already-approved private key through the existing key/agent setup.

For the first apply of a fresh host, the private variables must explicitly set
`ssm_console_enrollment = true` (the safe source default is false). Otherwise
there is no browser-SSH entry point for initial registration. Review/apply a new
plan and export fresh metadata as described in the main runbook. Do not use the
old host's node ID or a saved plan from the completed trial.

Open the **new instance's** browser SSH terminal in the authenticated Lightsail
console. On the host, run each command separately:

```bash
sudo cloud-init status --wait
sudo cat /opt/cybersim/lightsail-instance
sudo cat /opt/cybersim/bootstrap-packages.txt
```

Expect successful bootstrap and the generation just provisioned. Bootstrap does
not start the application or register SSM automatically. If cloud-init fails,
stop before enrollment and use the troubleshooting table below.

## 2. Create and consume a short-lived activation

Only once bootstrap is ready, run on the **Mac**:

```bash
python3 -B scripts/lightsail/session.py enrollment --config "$CYBERSIM_PRIVATE_ROOT/access/deployment.json" --enrollment-file "$CYBERSIM_PRIVATE_ROOT/secrets/ssm-enrollment.json" --execute
```

The helper verifies account, current Lightsail/private RDS metadata, dedicated
role and console-only firewall before creating the activation. It saves ID/code
in a private 0600 file, not stdout. Open that file privately yourself. Do not
print it in shared output or place its values in commands, history or chat.
The helper refuses to overwrite an existing enrollment file; review any previous
attempt before retiring an unused/expired activation and creating a fresh one.

In the **host's browser terminal**:

```bash
sudo /opt/cybersim/bin/enroll-ssm.py
```

Enter activation ID and code at the two hidden prompts. Expect
`SSM registration completed: mi-...`. Registration briefly uses installer process
arguments under root; raw installer output is suppressed because it can echo
those arguments. Do not share registration logs.

The helper downloads the regional AWS installer, verifies its detached signature
with the retained vendor public key, and reuses an installed SSM agent. It does
**not** force `-version stable`: Ubuntu's existing Snap agent can be newer than
that channel. Never add downgrade or signature-bypass flags. Signer fingerprint:
`1C5B395CBE5E74E2F1CA21592784DBF388D19D46`; a signing-key change requires review.

## 3. Verify identity, collect the host key, and test both paths

On the **Mac**:

```bash
python3 -B scripts/lightsail/session.py discover --config "$CYBERSIM_PRIVATE_ROOT/access/deployment.json" --enrollment-file "$CYBERSIM_PRIVATE_ROOT/secrets/ssm-enrollment.json" --output "$CYBERSIM_PRIVATE_ROOT/access/management.json" --execute
python3 -B scripts/lightsail/session.py status --config "$CYBERSIM_PRIVATE_ROOT/access/management.json" --execute
python3 -B scripts/lightsail/session.py trust --config "$CYBERSIM_PRIVATE_ROOT/access/management.json" --known-hosts "$CYBERSIM_PRIVATE_ROOT/access/known_hosts" --execute
python3 -B scripts/lightsail/session.py connect --config "$CYBERSIM_PRIVATE_ROOT/access/management.json" --execute
```

Discovery requires exactly one Online Linux node with the expected activation,
role, tags and current private IP. It writes a **new** `management.json`; existing
files are not overwritten. Host-key collection uses authenticated SSM Run Command,
checks host/environment markers and collects only its public Ed25519 key. A
conflicting trusted key fails closed; do not disable host-key checks.

The final command opens a native shell. Confirm the host marker yourself and
`exit` back to the Mac. Then stage a reviewed Backend artifact to prove SSH/SCP
also works through SSM (set `BACKEND_COMMIT` in the main runbook):

```bash
python3 -B scripts/lightsail/release.py stage --config "$CYBERSIM_PRIVATE_ROOT/access/management.json" --known-hosts "$CYBERSIM_PRIVATE_ROOT/access/known_hosts" --artifact "$CYBERSIM_PRIVATE_ROOT/releases/backend/$BACKEND_COMMIT" --execute
```

Expect `Staged verified release ...`. Staging loads/verifies an image but starts
no service and runs no migration. Docker may identify the same archive by its
config digest or its OCI manifest digest. The current host script binds both to
the checksum-verified archive and pins the matching host digest; do not substitute
an arbitrary image ID or fall back to an unverified tag.

## 4. Retire the activation and close browser SSH

On the **Mac**, after discovery, host trust and tunneled staging succeed:

```bash
python3 -B scripts/lightsail/session.py retire-enrollment --config "$CYBERSIM_PRIVATE_ROOT/access/management.json" --enrollment-file "$CYBERSIM_PRIVATE_ROOT/secrets/ssm-enrollment.json" --execute
```

This deletes the activation and its local credential file after checking node
identity; the registered node remains usable. Retain management metadata and
known-hosts. Activation expiry alone does not revoke an enrolled node.

Edit private `terraform/trial.tfvars` to persist
`ssm_console_enrollment = false`. Prepare and inspect a **fresh** plan:

```bash
terraform -chdir=infra/aws-lightsail/test plan -var-file="$CYBERSIM_PRIVATE_ROOT/terraform/trial.tfvars" -out="$CYBERSIM_PRIVATE_ROOT/terraform/close-console.plan"
terraform -chdir=infra/aws-lightsail/test show "$CYBERSIM_PRIVATE_ROOT/terraform/close-console.plan"
```

Expect only replacement of the Lightsail public-ports resource to remove the
console-only SSH rule, plus the output flag change. Host, IP, DB/data, IAM and
Amplify must remain unchanged. If the plan differs, stop and review it. Only the
owner applies the reviewed saved plan:

```bash
terraform -chdir=infra/aws-lightsail/test apply "$CYBERSIM_PRIVATE_ROOT/terraform/close-console.plan"
terraform -chdir=infra/aws-lightsail/test output -json deployment > "$CYBERSIM_PRIVATE_ROOT/access/deployment.json"
```

Do not replace `management.json` with raw Terraform output: it also contains the
verified managed-node ID. Its copied enrollment flag may remain true; live
firewall inspection is authoritative and release actions recheck cloud/node
identity. For a replacement, create a new management file rather than reusing it.

Inspect the firewall and repeat native access. The following credential delivery
steps verify SSH/SCP again with port 22 closed; there is no need to re-upload the
large image archive just to repeat the tunnel check:

```bash
export CYBERSIM_PRIVATE_ROOT="$HOME/.local/share/cybersim/lightsail/test"
export LIGHTSAIL_INSTANCE="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["instance"])' "$CYBERSIM_PRIVATE_ROOT/access/deployment.json")"
aws lightsail get-instance-port-states --instance-name "$LIGHTSAIL_INSTANCE" --region us-east-1 --query 'portStates[].{from:fromPort,to:toPort,protocol:protocol,cidrs:cidrs,aliases:cidrListAliases}' --output json
python3 -B scripts/lightsail/session.py connect --config "$CYBERSIM_PRIVATE_ROOT/access/management.json" --execute
```

Expect ports 80/443 only; no 22. Continue with
[database credentials and migrations](aws-lightsail-deployment.md#4-prepare-and-deliver-test-credentials).

## Troubleshooting without weakening access

| Symptom | Check / repair |
| --- | --- |
| `cloud-init` reports `scripts_user` failure | Inspect `sudo cloud-init status --long` and bounded `/var/log/cloud-init-output.log` locally. Redact before sharing. Check the actual failing command; do not assume all errors have the same cause. |
| Older bootstrap: `Missing privilege separation directory: /run/sshd` | Run **two separate commands**: `sudo install -m 0755 -d /run/sshd`, then `sudo bash /root/cybersim-bootstrap.sh`. Expect `Bootstrap complete`. Current source creates the directory before `sshd -t` and uses `reload-or-restart ssh`. A manual rerun does not erase cloud-init's historical error. Bootstrap restarts Docker; do not casually rerun it on a serving host. |
| Enrollment failed | Check activation expiry/registration limit, exact new host and outbound connectivity. If already registered, inspect identity; do not erase the credential store or register again blindly. Raw registration logs can contain activation values. |
| Installer says `downgrade flag is not set` | An older helper forced a stable version below the installed Snap version. Current source omits `-version`. Repair the reviewed helper on an existing host; do not downgrade or bypass signature verification. |
| `sts ... InvalidClientTokenId` / expired login | Fix the Mac's AWS profile/login **before** server/network/IAM changes; see below. |
| Native SSM works, release SSH/SCP fails | Check local SSH key/agent availability, Session Manager plugin, Online node identity and the SSM-collected known-hosts entry. Native shells and tunneled SSH use different authentication layers. |
| Node IP/tag/key mismatch | Refresh reviewed cloud metadata and rediscover the replacement node. Never bypass the identity guard, reuse a retired node ID or accept an arbitrary SSH key. |
| Staging says `No such image: sha256:...` after load | Older release scripts assumed config IDs. Current source supports the verified config/manifest relationship. Install the reviewed repair on that host through SSM or provision from current source; a source edit alone does not update the host. |

The owner's existing default profile uses console-based `aws login`. In the
**same Mac Terminal** as the failed command, clear temporary credential overrides
without printing their values, then refresh that login:

```bash
unset AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN AWS_SECURITY_TOKEN AWS_DEFAULT_PROFILE
export AWS_PROFILE=default
aws login --profile default
aws sts get-caller-identity --profile default --query Account --output text
```

Expect `592016371171` before retrying. For a different established profile,
use its appropriate login rather than changing the project to a new auth system.
Never share authorization codes or credential environment values.

## Permissions, cost, replacement and evidence

Operators need scoped session/command/discovery plus activation/PassRole rights
for the trial node/role; this code does not change existing operator policies or
MFA controls. CloudTrail records session API activity. SSH/SCP content is not
logged by SSM; native-shell logging follows account preferences. The last
read-only inspection found no account shell KMS key, CloudWatch group or S3 log
destination configured; no account-wide preference was changed.

Pricing verified on 2026-11-19: hybrid SSM costs $0.05 per session and $0.002 per
Run Command invocation, in addition to the runbook's base estimate. Each SSH/SCP
connection uses a session. For example, 20 sessions plus 10 invocations cost
$1.02; an idle registered node has no advanced-tier hourly fee under this model.

Older guidance mentions roughly $5/month per advanced hybrid node. AWS removed
the advanced-instances tier on June 30, 2026 and introduced the current usage
charges on September 30, 2026. Read-only inspection of this account/region returns
`standard`. No tier setting was changed. To repeat that check:

```bash
aws ssm get-service-setting --setting-id arn:aws:ssm:us-east-1:592016371171:servicesetting/ssm/managed-instance/activation-tier --region us-east-1 --query ServiceSetting.SettingValue --output text --no-cli-pager
```

See [AWS's tier change notice](https://docs.aws.amazon.com/systems-manager/latest/userguide/systems-manager-hybrid-multicloud.html)
and [current hybrid pricing](https://aws.amazon.com/systems-manager/pricing/).
Recheck prices and actual session counts before production adoption.

Replacement needs fresh activation/node/key and metadata; preserve old metadata
privately, use a new output path for discovery, and retire only the old node
under a reviewed cleanup. If SSM is unavailable, review temporary console-only
recovery and closure; never reopen general SSH by habit. See the main runbook's
[replacement procedure](aws-lightsail-deployment.md#host-replacement).

Verified in this trial: bootstrap repair, signed installer, Online enrollment,
authenticated host-key collection, native shells, tunneled staging, activation
retirement and fresh SSH-over-SSM access after public SSH closure. Current source
includes both bootstrap/enrollment fixes. **A fresh cold-start from this final
source and complete host replacement have not been rehearsed.** Local tests are
synthetic and do not establish either result.

References: [AWS Lightsail enrollment](https://repost.aws/knowledge-center/add-lightsail-to-systems-manager),
[hybrid installation](https://docs.aws.amazon.com/systems-manager/latest/userguide/hybrid-multicloud-ssm-agent-install-linux.html),
[installer version behavior](https://github.com/aws/amazon-ssm-agent/blob/mainline/agent/setupcli/setupcli.go),
[SSH/SCP over SSM](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-getting-started-enable-ssh-connections.html),
[AWS CLI login](https://docs.aws.amazon.com/cli/latest/reference/login/),
[profile precedence](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-envvars.html),
[SSM pricing](https://aws.amazon.com/systems-manager/pricing/).
