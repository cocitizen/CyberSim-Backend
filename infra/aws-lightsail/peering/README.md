# Regional Lightsail peering — separately approved shared prerequisite

Read-only inventory on 2026-11-04 found `isPeered=false` and no VPC peering
connections in `us-east-1`. Expected account is `592016371171`; the verified
default VPC is `vpc-a4de9ade`. Recheck immediately before any change.
Post-provisioning inspection on 2026-11-13 found peering enabled. The owner
performed initial provisioning; the agent did not enable peering. Retain this
existing relationship and inspect dependencies before any future change.

The locked AWS provider (5.100.0) has no Lightsail peering resource. This folder
is not a Terraform root. Keep the regional peering relationship outside the
disposable trial state; do not emulate it with apply/destroy provisioners.

Only after approval A explicitly includes this network change, an authenticated
operator may enable it with:

```bash
aws sts get-caller-identity --query Account --output text
aws lightsail is-vpc-peered --region us-east-1
aws lightsail peer-vpc --region us-east-1
aws lightsail is-vpc-peered --region us-east-1
```

Confirm the account before the write, check the operation result, and inspect
the resulting peering connection and default-VPC routes. Record the relationship
as shared infrastructure; inspect private connectivity after the trial host is
provisioned. No further enablement is needed while peering remains active.

Never run `unpeer-vpc` as trial cleanup. Its future removal requires an explicit
dependency inventory and separate owner approval.

[AWS CLI reference](https://docs.aws.amazon.com/cli/latest/reference/lightsail/peer-vpc.html)
