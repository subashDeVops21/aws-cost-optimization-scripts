"""List EBS volumes that are not attached to any instance. With --apply, snapshot and delete them."""
from datetime import datetime, timezone

from common import EBS_PRICE_PER_GB, base_parser, client, confirm, output


def main():
    args = base_parser(__doc__).parse_args()
    ec2 = client("ec2", args.region)

    rows = []
    paginator = ec2.get_paginator("describe_volumes")
    for page in paginator.paginate(Filters=[{"Name": "status", "Values": ["available"]}]):
        for v in page["Volumes"]:
            age = (datetime.now(timezone.utc) - v["CreateTime"]).days
            cost = v["Size"] * EBS_PRICE_PER_GB.get(v["VolumeType"], 0.1)
            name = next((t["Value"] for t in v.get("Tags", []) if t["Key"] == "Name"), "-")
            rows.append({
                "volume_id": v["VolumeId"],
                "name": name,
                "type": v["VolumeType"],
                "size_gb": v["Size"],
                "age_days": age,
                "usd_per_month": round(cost, 2),
            })

    rows.sort(key=lambda r: r["usd_per_month"], reverse=True)
    output(rows, args.csv)
    total = sum(r["usd_per_month"] for r in rows)
    print(f"\nPotential saving: ${total:,.2f} per month")

    if args.apply and rows and confirm(f"Snapshot and delete {len(rows)} volumes?"):
        for r in rows:
            snap = ec2.create_snapshot(
                VolumeId=r["volume_id"],
                Description=f"Backup before deleting unused volume {r['volume_id']}",
                TagSpecifications=[{"ResourceType": "snapshot",
                                    "Tags": [{"Key": "DeletedVolume", "Value": r["volume_id"]}]}],
            )
            ec2.get_waiter("snapshot_completed").wait(SnapshotIds=[snap["SnapshotId"]])
            ec2.delete_volume(VolumeId=r["volume_id"])
            print(f"deleted {r['volume_id']} (backup {snap['SnapshotId']})")


if __name__ == "__main__":
    main()
