#!/usr/bin/env python3
"""Read-only AWS metadata for the Lightsail trial; no secrets or database access."""
import json
import os
import subprocess

REGION = "us-east-1"
ACCOUNT = "592016371171"
VPC = "vpc-a4de9ade"


def aws(service, operation, *args):
    result = subprocess.run(
        ["aws", service, operation, "--region", REGION, "--output", "json",
         "--no-cli-pager", *args], text=True, capture_output=True,
        env={**os.environ, "AWS_PAGER": "", "AWS_EC2_METADATA_DISABLED": "true"},
    )
    if result.returncode:
        raise SystemExit(f"Read-only AWS call failed: {service} {operation}; exit {result.returncode}. No raw output displayed.")
    return json.loads(result.stdout)


def main():
    account = aws("sts", "get-caller-identity", "--query", "Account")
    if account != ACCOUNT:
        raise SystemExit("AWS account does not match the intended trial account.")
    result = {"account": account, "region": REGION}
    result["peering"] = aws("lightsail", "is-vpc-peered")
    result["rds"] = aws("rds", "describe-db-instances", "--db-instance-identifier", "cybersim-prod-db", "--query",
        "DBInstances[0].{id:DBInstanceIdentifier,status:DBInstanceStatus,engine:Engine,version:EngineVersion,class:DBInstanceClass,public:PubliclyAccessible,vpc:DBSubnetGroup.VpcId,subnets:DBSubnetGroup.Subnets[].SubnetIdentifier,securityGroups:VpcSecurityGroups[].VpcSecurityGroupId,storageGB:AllocatedStorage,backupDays:BackupRetentionPeriod,deletionProtection:DeletionProtection}")
    if result["rds"]["vpc"] != VPC or result["rds"]["public"]:
        raise SystemExit("RDS baseline differs from the private/default-VPC assumption.")
    result["vpc"] = aws("ec2", "describe-vpcs", "--vpc-ids", VPC, "--query", "Vpcs[0].{id:VpcId,default:IsDefault,cidr:CidrBlock}")
    result["subnets"] = aws("ec2", "describe-subnets", "--filters", f"Name=vpc-id,Values={VPC}", "--query", "Subnets[].{id:SubnetId,az:AvailabilityZone,default:DefaultForAz}")
    result["routes"] = aws("ec2", "describe-route-tables", "--filters", f"Name=vpc-id,Values={VPC}", "--query", "RouteTables[].{id:RouteTableId,associations:Associations[].{main:Main,subnet:SubnetId},routes:Routes[].{cidr:DestinationCidrBlock,peer:VpcPeeringConnectionId,state:State}}")
    result["peeringConnections"] = aws("ec2", "describe-vpc-peering-connections", "--query", "VpcPeeringConnections[].{id:VpcPeeringConnectionId,requester:RequesterVpcInfo.VpcId,accepter:AccepterVpcInfo.VpcId,status:Status.Code}")
    result["bundles"] = aws("lightsail", "get-bundles", "--query", "bundles[?bundleId==`small_3_0`].{id:bundleId,price:price,ramGB:ramSizeInGb,cpus:cpuCount,diskGB:diskSizeInGb,active:isActive}")
    result["blueprint"] = aws("lightsail", "get-blueprints", "--query", "blueprints[?blueprintId==`ubuntu_24_04`].{id:blueprintId,active:isActive}")
    result["rdsTestOptions"] = aws("rds", "describe-orderable-db-instance-options", "--engine", "postgres", "--engine-version", result["rds"]["version"], "--db-instance-class", "db.t4g.micro", "--query", "OrderableDBInstanceOptions[].{engine:Engine,version:EngineVersion,class:DBInstanceClass,storage:StorageType,minGB:MinStorageSize}")
    result["eb"] = aws("elasticbeanstalk", "describe-environments", "--query", "Environments[?Status!=`Terminated`].{name:EnvironmentName,status:Status,health:Health,version:VersionLabel}")
    result["amplify"] = aws("amplify", "list-apps", "--query", "apps[?contains(name, `ybersim`) || contains(name, `yberSim`)].{id:appId,name:name}")
    products = aws("pricing", "get-products", "--service-code", "AmazonRDS", "--filters",
                   "Type=TERM_MATCH,Field=regionCode,Value=us-east-1",
                   "Type=TERM_MATCH,Field=instanceType,Value=db.t4g.micro",
                   "Type=TERM_MATCH,Field=databaseEngine,Value=PostgreSQL",
                   "Type=TERM_MATCH,Field=deploymentOption,Value=Single-AZ")
    rates = []
    for encoded in products.get("PriceList", []):
        product = json.loads(encoded)
        for term in product.get("terms", {}).get("OnDemand", {}).values():
            for dimension in term.get("priceDimensions", {}).values():
                rates.append({"description": dimension["description"], "unit": dimension["unit"], "USD": dimension["pricePerUnit"].get("USD")})
    result["testRdsComputeRates"] = rates
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
