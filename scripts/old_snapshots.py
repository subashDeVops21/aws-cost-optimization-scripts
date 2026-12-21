"""Find EBS snapshots and RDS manual snapshots older than --days."""
from datetime import datetime, timedelta, timezone

from common import base_parser, client, confirm, output


def main():
    p = base_parser(__doc__)
    p.add_argument("--days", type=int, default=90)
    args = p.parse_args()
    cutoff = datetime.now(timezone.utc) - timedelta(days=args.days)

    ec2 = client("ec2", args.region)
    rds = client("rds", args.region)
    rows = []

    for page in ec2.get_paginator("describe_snapshots").paginate(OwnerIds=["self"]):
        for s in page["Snapshots"]:
            if s["StartTime"] < cutoff:
                rows.append({"type": "ebs", "id": s["SnapshotId"], "size_gb": s["VolumeSize"],
                             "created": s["StartTime"].date().isoformat(),
                             "note": s.get("Description", "")[:50]})

    for page in rds.get_paginator("describe_db_snapshots").paginate(SnapshotType="manual"):
        for s in page["DBSnapshots"]:
            if s.get("SnapshotCreateTime") and s["SnapshotCreateTime"] < cutoff:
                rows.append({"type": "rds", "id": s["DBSnapshotIdentifier"],
                             "size_gb": s["AllocatedStorage"],
                             "created": s["SnapshotCreateTime"].date().isoformat(),
                             "note": s["DBInstanceIdentifier"]})

    output(rows, args.csv)

    if args.apply and rows and confirm(f"Delete {len(rows)} snapshots older than {args.days} days?"):
        for r in rows:
            if r["type"] == "ebs":
                ec2.delete_snapshot(SnapshotId=r["id"])
            else:
                rds.delete_db_snapshot(DBSnapshotIdentifier=r["id"])
            print(f"deleted {r['type']} snapshot {r['id']}")


if __name__ == "__main__":
    main()
