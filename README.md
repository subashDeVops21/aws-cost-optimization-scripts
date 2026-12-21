# AWS Cost Optimization Scripts

Python (boto3) scripts that find common sources of wasted AWS spend. All scripts are **read-only by default** and only change something when `--apply` is passed.

| Script | Finds |
|---|---|
| `scripts/unused_ebs_volumes.py` | EBS volumes in `available` state (not attached) and their monthly cost |
| `scripts/old_snapshots.py` | EBS / RDS manual snapshots older than N days |
| `scripts/idle_ec2.py` | EC2 instances with average CPU below a threshold for 14 days (CloudWatch) |
| `scripts/unattached_eips.py` | Elastic IPs not associated with anything |
| `scripts/rds_rightsizing.py` | RDS instances with low CPU / connections, and engines on paid Extended Support |
| `lambda/stop_dev_instances.py` | Lambda that stops EC2 / RDS tagged `Schedule=office-hours` every night |

## Usage

```bash
pip install -r requirements.txt
export AWS_PROFILE=readonly AWS_REGION=ap-south-1

python scripts/unused_ebs_volumes.py              # report only
python scripts/unused_ebs_volumes.py --apply      # snapshot then delete
python scripts/idle_ec2.py --cpu 5 --days 14 --csv idle.csv
python scripts/rds_rightsizing.py
```

## Scheduling dev resources

Deploy `lambda/stop_dev_instances.py` with an EventBridge rule `cron(30 15 ? * MON-FRI *)` (9 PM IST). Dev servers that are only needed in office hours then cost roughly half.

## IAM

The report scripts need only `ec2:Describe*`, `rds:Describe*`, `cloudwatch:GetMetricStatistics` and `pricing:GetProducts`. See `iam-readonly-policy.json`.
