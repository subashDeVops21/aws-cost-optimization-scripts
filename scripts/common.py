"""Small helpers shared by the scripts."""
import argparse
import csv
import sys

import boto3

# rough ap-south-1 on-demand prices (USD per GB-month), good enough for a report
EBS_PRICE_PER_GB = {"gp2": 0.114, "gp3": 0.0912, "io1": 0.142, "st1": 0.051, "sc1": 0.0174, "standard": 0.08}
EIP_IDLE_PER_MONTH = 3.65


def base_parser(description: str) -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=description)
    p.add_argument("--region", default=None, help="AWS region (default: from profile)")
    p.add_argument("--csv", help="write the report to this CSV file")
    p.add_argument("--apply", action="store_true", help="actually make changes (default: report only)")
    return p


def client(service: str, region: str | None):
    return boto3.client(service, region_name=region)


def output(rows: list[dict], csv_path: str | None) -> None:
    if not rows:
        print("Nothing found.")
        return
    headers = list(rows[0].keys())
    if csv_path:
        with open(csv_path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=headers)
            w.writeheader()
            w.writerows(rows)
        print(f"Report written to {csv_path} ({len(rows)} rows)")
        return
    widths = {h: max(len(h), *(len(str(r[h])) for r in rows)) for h in headers}
    print("  ".join(h.ljust(widths[h]) for h in headers))
    for r in rows:
        print("  ".join(str(r[h]).ljust(widths[h]) for h in headers))


def confirm(message: str) -> bool:
    if not sys.stdin.isatty():
        print(f"{message} -> skipped, no terminal to confirm")
        return False
    return input(f"{message} [y/N] ").strip().lower() == "y"
