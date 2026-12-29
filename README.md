# Linux Server Health Monitor

**A Python-based Linux health check for CPU, memory, disk and HTTP services.**

![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Linux](https://img.shields.io/badge/Platform-Linux-FCC624?logo=linux&logoColor=black)
![No dependencies](https://img.shields.io/badge/Dependencies-Standard%20library-16a34a)

Ever wondered whether a server is healthy **before** deployment? This CLI reads Linux system metrics, checks configurable thresholds, and produces human-readable or JSON output. Its exit codes make it straightforward to integrate with CI/CD jobs, Bash automation and scheduled checks.

> **Learning portfolio project:** AI-assisted starter lab for review, practice and further development. Demonstrates monitoring fundamentals; it is not a claim of production operations or client delivery.

## What it checks

| Check | Data source | Alert condition |
|---|---|---|
| CPU utilization | Two samples of `/proc/stat` | Usage at or above threshold |
| Memory utilization | `MemTotal` and `MemAvailable` | Usage at or above threshold |
| Disk utilization | Filesystem capacity via Python | Usage at or above threshold |
| HTTP availability (optional) | HTTP GET, status code only | Non-2xx response or failed request |

All local checks are read-only and require no root privileges. HTTP monitoring makes only a request to the endpoint you specify; use it only for systems you are authorized to monitor.

## Flow

```mermaid
flowchart LR
    A[Linux proc files] --> D[Metric checks]
    B[Disk capacity] --> D
    C[Optional HTTP endpoint] --> D
    D --> E{Compare with thresholds}
    E --> F[Text or JSON report]
    F --> G[Automation exit code]
```

## Run locally

Requirements: Linux (including WSL) and Python 3.10+. No pip packages are needed.

```bash
python3 health_monitor.py
python3 health_monitor.py --cpu 75 --memory 85 --disk 90
python3 health_monitor.py --disk-path /var --sample-seconds 2 --json
```

To test the optional HTTP check safely, run a local demo server in one terminal:

```bash
python3 -m http.server 8080 --bind 127.0.0.1
```

In a second terminal:

```bash
python3 health_monitor.py --http-url http://127.0.0.1:8080
```

Stop the demo server with Ctrl+C when done.

### Sample output

The following values are **illustrative**, not real server or client metrics. Actual output depends on the machine and threshold configuration.

```text
LINUX HEALTH CHECK
CPU      OK          35.2%  Warning threshold: 80%
Memory   WARNING     86.5%  Warning threshold: 80%
Disk     OK          52.1%  Warning threshold: 80%
HTTP     OK            200  HTTP 200
Overall: WARNING
```

Use `--json` when another program needs to parse the result.

## Use with automation

| Exit code | Meaning |
|---|---|
| 0 | All checks passed |
| 1 | Resource threshold reached |
| 2 | Critical service check failed (or invalid CLI input) |
| 3 | Resource metric unavailable |

The example wrapper can be run through Bash on an authorized Linux server:

```bash
bash examples/check.sh --cpu 75 --memory 85 --disk 90
```

No auto-remediation or infrastructure changes are performed.

## Testing and CI

```bash
python3 -m unittest discover -s tests -v
```

Tests cover fixture-based CPU and memory parsing, mock disk and HTTP probes, threshold boundaries, validation and CLI exit status. The GitHub Actions workflow is configured for Python 3.10 and 3.12. The hosted workflow runs only after the repository is pushed to GitHub.

## Troubleshooting

- **UNKNOWN for CPU/memory:** use Linux or WSL and verify that `/proc/stat` and `/proc/meminfo` are readable.
- **CPU changes between runs:** CPU is sampled over a short period. Increase `--sample-seconds` to reduce momentary variation.
- **HTTP CRITICAL:** check the endpoint and port, confirm it is running, and adjust `--timeout` if you expect slow responses.
- **Disk WARNING:** the monitor only reports usage. Review large files and your retention policy before deleting anything.
- **Thresholds:** values from 0 to 100 are supported; use thresholds that match the specific system.

## Next steps for learning

- Compare CPU readings with Linux tools such as `top`.
- Explain why available memory is different from free memory.
- Extend the CLI with a configuration file or export to a metrics collector.
- Add your own use case, run the tests, and document changes with an actual output capture.
