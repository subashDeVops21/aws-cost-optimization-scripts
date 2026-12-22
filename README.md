# AWS Cost Optimization Scripts

![Python](https://img.shields.io/badge/Python-3.10%2B-blue) ![boto3](https://img.shields.io/badge/boto3-1.35%2B-orange)

At work I do regular cost and right-sizing reviews on AWS. Most of the waste was always the same: unattached EBS volumes, old snapshots, idle EC2, free Elastic IPs and oversized RDS. I wrote these small boto3 scripts to find them quickly and give the team a report. By default they only report. Nothing is changed unless I pass `--apply`.

## Flow

```mermaid
flowchart LR
    A["Script"] --> B["EC2 / RDS describe APIs"]
    A --> C["CloudWatch metrics"]
    B --> D["Rows"]
    C --> D
    D --> E["Table in terminal"]
    D --> F["CSV with --csv"]
    D -.->|"--apply + confirm"| G["Delete or release"]
```

## What's inside

| Script | What it reports | `--apply` does |
|---|---|---|
| `scripts/unused_ebs_volumes.py` | EBS volumes in `available` state, age, size and rough USD per month, sorted by cost, plus total saving | Takes a snapshot, waits for it, then deletes the volume |
| `scripts/old_snapshots.py` | Own EBS snapshots and RDS manual snapshots older than `--days` (default 90) | Deletes those snapshots |
| `scripts/unattached_eips.py` | Elastic IPs with no association | Releases them |
| `scripts/idle_ec2.py` | Running EC2 with average CPU below `--cpu` (default 5) over `--days` (default 14) | Nothing, report only |
| `scripts/rds_rightsizing.py` | RDS CPU avg/max, max connections, Multi-AZ, and notes: peak CPU under 40%, engine on Extended Support, storage not encrypted, backups off | Nothing, report only |
| `lambda/stop_dev_instances.py` | Lambda that stops (or starts) EC2 and RDS tagged `Schedule=office-hours` | n/a |

`scripts/common.py` has the shared parts: `--region`, `--csv`, `--apply` flags, table/CSV output, the yes/no prompt and rough ap-south-1 prices.

## How to run

Prerequisites: Python 3.10+, an AWS profile with the read-only policy in `iam-readonly-policy.json`.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export AWS_PROFILE=readonly AWS_REGION=ap-south-1
cd scripts

python unused_ebs_volumes.py                     # report only
python old_snapshots.py --days 180 --csv snaps.csv
python idle_ec2.py --cpu 5 --days 14 --csv idle.csv
python rds_rightsizing.py --days 30
python unattached_eips.py --region us-east-1

python unused_ebs_volumes.py --apply             # asks y/N before deleting
```

IAM:
- Reports: `ec2:DescribeVolumes`, `ec2:DescribeSnapshots`, `ec2:DescribeInstances`, `ec2:DescribeAddresses`, `rds:DescribeDBInstances`, `rds:DescribeDBSnapshots`, `cloudwatch:GetMetricStatistics` (all in `iam-readonly-policy.json`).
- `--apply` needs more, on a separate role: `ec2:CreateSnapshot`, `ec2:CreateTags`, `ec2:DeleteVolume`, `ec2:DeleteSnapshot`, `ec2:ReleaseAddress`, `rds:DeleteDBSnapshot`.
- Lambda role: `ec2:DescribeInstances`, `ec2:StopInstances`, `ec2:StartInstances`, `rds:DescribeDBInstances`, `rds:ListTagsForResource`, `rds:StopDBInstance`, `rds:StartDBInstance`.

Lambda schedule: EventBridge rule `cron(30 15 ? * MON-FRI *)` (9:00 PM IST) with no input stops the tagged resources. A second morning rule with input `{"action": "start"}` starts them. `TAG_KEY` and `TAG_VALUE` env vars change the tag.

## Problems I faced / Notes

- Report first, act later. I share the CSV with the owners and only run `--apply` after they agree. Deleting the wrong volume is much worse than paying for it one more month.
- `unused_ebs_volumes.py --apply` always takes a snapshot first (tagged `DeletedVolume`) and waits for it to complete before the delete.
- The y/N prompt only works in a terminal. Earlier, if stdin was not a TTY (cron, CI), `--apply` went ahead without asking. I changed it to skip the action in that case, so a scheduled run can never delete anything.
- The volume, snapshot, EC2 and RDS lookups use boto3 paginators, so accounts with hundreds of volumes or snapshots are fully covered, not only the first page.
- Prices in `common.py` are rough ap-south-1 numbers for the report. They are not billing data, so I cross-check big items in Cost Explorer.

## Next steps

- Read prices from the AWS Pricing API instead of the hard-coded table.
- Run across all regions in one go.
- Use a paginator in the Lambda too, and handle RDS starting itself again after 7 days in stopped state.
