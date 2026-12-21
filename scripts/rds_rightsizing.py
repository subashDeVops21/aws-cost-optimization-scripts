"""Report RDS instances that look over-provisioned, and engines that are on paid Extended Support."""
from datetime import datetime, timedelta, timezone

from common import base_parser, client, output

# engine major versions past end of standard support (extend as AWS updates its calendar)
EXTENDED_SUPPORT = {"mysql": ["5.7", "8.0"], "postgres": ["11", "12"]}


def metric(cw, db_id: str, name: str, stat: str, days: int) -> float:
    end = datetime.now(timezone.utc)
    points = cw.get_metric_statistics(
        Namespace="AWS/RDS", MetricName=name,
        Dimensions=[{"Name": "DBInstanceIdentifier", "Value": db_id}],
        StartTime=end - timedelta(days=days), EndTime=end,
        Period=3600, Statistics=[stat],
    )["Datapoints"]
    if not points:
        return 0.0
    values = [p[stat] for p in points]
    return max(values) if stat == "Maximum" else sum(values) / len(values)


def main():
    p = base_parser(__doc__)
    p.add_argument("--days", type=int, default=30)
    args = p.parse_args()

    rds = client("rds", args.region)
    cw = client("cloudwatch", args.region)
    rows = []

    for page in rds.get_paginator("describe_db_instances").paginate():
        for db in page["DBInstances"]:
            db_id = db["DBInstanceIdentifier"]
            engine = db["Engine"]
            major = ".".join(db["EngineVersion"].split(".")[:2]) if engine == "mysql" \
                else db["EngineVersion"].split(".")[0]

            cpu_avg = metric(cw, db_id, "CPUUtilization", "Average", args.days)
            cpu_max = metric(cw, db_id, "CPUUtilization", "Maximum", args.days)
            conns = metric(cw, db_id, "DatabaseConnections", "Maximum", args.days)

            notes = []
            if cpu_max < 40:
                notes.append("peak CPU < 40%: try one size smaller")
            if major in EXTENDED_SUPPORT.get(engine, []):
                notes.append(f"{engine} {major} on Extended Support: plan upgrade")
            if not db.get("StorageEncrypted"):
                notes.append("storage not encrypted")
            if db.get("BackupRetentionPeriod", 0) == 0:
                notes.append("automated backups OFF")

            rows.append({
                "db": db_id,
                "class": db["DBInstanceClass"],
                "engine": f"{engine} {db['EngineVersion']}",
                "multi_az": db["MultiAZ"],
                "cpu_avg": round(cpu_avg, 1),
                "cpu_max": round(cpu_max, 1),
                "max_conns": int(conns),
                "notes": "; ".join(notes) or "ok",
            })

    output(rows, args.csv)


if __name__ == "__main__":
    main()
