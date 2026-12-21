"""List Elastic IPs that are allocated but not associated. With --apply, release them."""
from common import EIP_IDLE_PER_MONTH, base_parser, client, confirm, output


def main():
    args = base_parser(__doc__).parse_args()
    ec2 = client("ec2", args.region)

    rows = [
        {"allocation_id": a["AllocationId"], "public_ip": a["PublicIp"],
         "usd_per_month": EIP_IDLE_PER_MONTH}
        for a in ec2.describe_addresses()["Addresses"]
        if "AssociationId" not in a
    ]
    output(rows, args.csv)

    if args.apply and rows and confirm(f"Release {len(rows)} Elastic IPs?"):
        for r in rows:
            ec2.release_address(AllocationId=r["allocation_id"])
            print(f"released {r['public_ip']}")


if __name__ == "__main__":
    main()
