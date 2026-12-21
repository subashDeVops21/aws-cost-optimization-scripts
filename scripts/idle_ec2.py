"""Find running EC2 instances whose average CPU stayed below --cpu % over the last --days days."""
from datetime import datetime, timedelta, timezone

from common import base_parser, client, output


def avg_cpu(cw, instance_id: str, days: int) -> tuple[float, float] | None:
    end = datetime.now(timezone.utc)
    stats = cw.get_metric_statistics(
        Namespace="AWS/EC2",
        MetricName="CPUUtilization",
        Dimensions=[{"Name": "InstanceId", "Value": instance_id}],
        StartTime=end - timedelta(days=days),
        EndTime=end,
        Period=86400,
        Statistics=["Average", "Maximum"],
    )["Datapoints"]
    if not stats:
        return None
    return sum(d["Average"] for d in stats) / len(stats), max(d["Maximum"] for d in stats)


def main():
    p = base_parser(__doc__)
    p.add_argument("--cpu", type=float, default=5.0)
    p.add_argument("--days", type=int, default=14)
    args = p.parse_args()

    ec2 = client("ec2", args.region)
    cw = client("cloudwatch", args.region)
    rows = []

    pages = ec2.get_paginator("describe_instances").paginate(
        Filters=[{"Name": "instance-state-name", "Values": ["running"]}])
    for page in pages:
        for res in page["Reservations"]:
            for i in res["Instances"]:
                result = avg_cpu(cw, i["InstanceId"], args.days)
                if result is None:
                    continue
                avg, peak = result
                if avg < args.cpu:
                    tags = {t["Key"]: t["Value"] for t in i.get("Tags", [])}
                    rows.append({
                        "instance_id": i["InstanceId"],
                        "name": tags.get("Name", "-"),
                        "type": i["InstanceType"],
                        "avg_cpu": round(avg, 1),
                        "max_cpu": round(peak, 1),
                        "env": tags.get("Environment", "-"),
                        "suggestion": "stop or downsize",
                    })

    output(rows, args.csv)


if __name__ == "__main__":
    main()
