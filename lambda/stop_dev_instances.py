"""Lambda: stop EC2 instances and RDS databases tagged Schedule=office-hours.

Trigger with EventBridge, e.g. cron(30 15 ? * MON-FRI *) = 9:00 PM IST.
A second rule with {"action": "start"} in the event can start them in the morning.
"""
import os

import boto3

TAG_KEY = os.getenv("TAG_KEY", "Schedule")
TAG_VALUE = os.getenv("TAG_VALUE", "office-hours")

ec2 = boto3.client("ec2")
rds = boto3.client("rds")


def handler(event, context):
    action = (event or {}).get("action", "stop")
    done = {"ec2": [], "rds": []}

    state = "running" if action == "stop" else "stopped"
    reservations = ec2.describe_instances(Filters=[
        {"Name": f"tag:{TAG_KEY}", "Values": [TAG_VALUE]},
        {"Name": "instance-state-name", "Values": [state]},
    ])["Reservations"]
    ids = [i["InstanceId"] for r in reservations for i in r["Instances"]]
    if ids:
        (ec2.stop_instances if action == "stop" else ec2.start_instances)(InstanceIds=ids)
        done["ec2"] = ids

    for db in rds.describe_db_instances()["DBInstances"]:
        tags = {t["Key"]: t["Value"] for t in rds.list_tags_for_resource(
            ResourceName=db["DBInstanceArn"])["TagList"]}
        if tags.get(TAG_KEY) != TAG_VALUE:
            continue
        if action == "stop" and db["DBInstanceStatus"] == "available":
            rds.stop_db_instance(DBInstanceIdentifier=db["DBInstanceIdentifier"])
            done["rds"].append(db["DBInstanceIdentifier"])
        elif action == "start" and db["DBInstanceStatus"] == "stopped":
            rds.start_db_instance(DBInstanceIdentifier=db["DBInstanceIdentifier"])
            done["rds"].append(db["DBInstanceIdentifier"])

    print(f"{action}: {done}")
    return done
