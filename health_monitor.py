#!/usr/bin/env python3
"""Read-only Linux server checks with exit codes suitable for automation."""

import argparse
import json
import shutil
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


@dataclass
class Check:
    name: str
    status: str
    value: float | int | None
    unit: str
    detail: str


def read_cpu(path="/proc/stat"):
    """Return (total CPU ticks, idle ticks) from Linux's aggregate CPU line."""
    fields = Path(path).read_text().splitlines()[0].split()
    if fields[0] != "cpu" or len(fields) < 5:
        raise ValueError("Could not find aggregate CPU counters")
    # Guest counters are included in user/nice already, so only the first 8.
    counters = [int(x) for x in fields[1:9]]
    idle = counters[3] + (counters[4] if len(counters) > 4 else 0)
    return sum(counters), idle


def cpu_usage(before, after):
    """Calculate the percentage of non-idle ticks between two samples."""
    total_delta = after[0] - before[0]
    idle_delta = after[1] - before[1]
    if total_delta <= 0 or not 0 <= idle_delta <= total_delta:
        raise ValueError("CPU counter sample is invalid")
    return 100 * (total_delta - idle_delta) / total_delta


def memory_usage(path="/proc/meminfo"):
    """Use MemAvailable rather than MemFree to account for reclaimable cache."""
    counters = {}
    for line in Path(path).read_text().splitlines():
        key, _, value = line.partition(":")
        if key in ("MemTotal", "MemAvailable"):
            counters[key] = int(value.split()[0])
    total = counters.get("MemTotal", 0)
    available = counters.get("MemAvailable", -1)
    if total <= 0 or not 0 <= available <= total:
        raise ValueError("MemTotal or MemAvailable is missing or invalid")
    return 100 * (total - available) / total


def disk_usage(path="/"):
    """Return disk-space usage for the filesystem containing path."""
    total, used, _ = shutil.disk_usage(path)
    if total <= 0:
        raise ValueError("Disk capacity is unavailable")
    return 100 * used / total


def check_threshold(name, metric, threshold):
    try:
        value = metric()
        if not 0 <= value <= 100:
            raise ValueError("Metric is outside the expected range")
    except (OSError, ValueError, IndexError) as error:
        return Check(name, "UNKNOWN", None, "%", str(error))
    status = "WARNING" if value >= threshold else "OK"
    return Check(name, status, round(value, 1), "%", f"Warning threshold: {threshold:g}%")


def http_check(url, timeout):
    """Check one user-specified HTTP endpoint (no authentication or response body)."""
    try:
        with urlopen(Request(url, method="GET"), timeout=timeout) as response:
            code = response.status
        status = "OK" if 200 <= code < 300 else "CRITICAL"
        return Check("HTTP", status, code, "status", f"HTTP {code}")
    except HTTPError as error:
        return Check("HTTP", "CRITICAL", error.code, "status", f"HTTP {error.code}")
    except (URLError, TimeoutError, OSError, ValueError):
        return Check("HTTP", "CRITICAL", None, "status", "Connection failed or timed out")


def overall_status(checks):
    statuses = {check.status for check in checks}
    for status in ("CRITICAL", "UNKNOWN", "WARNING"):
        if status in statuses:
            return status
    return "OK"


def threshold(value):
    number = float(value)
    if not 0 <= number <= 100:
        raise argparse.ArgumentTypeError("must be between 0 and 100")
    return number


def positive_seconds(value):
    number = float(value)
    if not 0 < number <= 60:
        raise argparse.ArgumentTypeError("must be greater than 0 and at most 60")
    return number


def http_url(value):
    parsed = urlsplit(value)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise argparse.ArgumentTypeError("provide an http:// or https:// URL")
    if parsed.username is not None or parsed.password is not None:
        raise argparse.ArgumentTypeError("URLs must not contain credentials")
    return value


def build_parser():
    parser = argparse.ArgumentParser(description="Read-only Linux server health monitor")
    parser.add_argument("--cpu", type=threshold, default=80, metavar="PERCENT")
    parser.add_argument("--memory", type=threshold, default=80, metavar="PERCENT")
    parser.add_argument("--disk", type=threshold, default=80, metavar="PERCENT")
    parser.add_argument("--disk-path", default="/", help="filesystem path (default: /)")
    parser.add_argument("--sample-seconds", type=positive_seconds, default=1)
    parser.add_argument("--http-url", type=http_url, help="optional HTTP endpoint")
    parser.add_argument("--timeout", type=positive_seconds, default=5)
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    return parser


def run_checks(args):
    def sample_cpu():
        before = read_cpu()
        time.sleep(args.sample_seconds)
        return cpu_usage(before, read_cpu())

    checks = [
        check_threshold("CPU", sample_cpu, args.cpu),
        check_threshold("Memory", memory_usage, args.memory),
        check_threshold("Disk", lambda: disk_usage(args.disk_path), args.disk),
    ]
    if args.http_url:
        checks.append(http_check(args.http_url, args.timeout))
    return checks


def main(argv=None):
    args = build_parser().parse_args(argv)
    checks = run_checks(args)
    status = overall_status(checks)
    if args.json:
        print(json.dumps({"status": status, "checks": [asdict(c) for c in checks]}, indent=2))
    else:
        print("LINUX HEALTH CHECK")
        for check in checks:
            value = "n/a" if check.value is None else f"{check.value:g}{'%' if check.unit == '%' else ''}"
            print(f"{check.name:8} {check.status:8} {value:>8}  {check.detail}")
        print(f"Overall: {status}")
    return {"OK": 0, "WARNING": 1, "CRITICAL": 2, "UNKNOWN": 3}[status]


if __name__ == "__main__":
    sys.exit(main())
