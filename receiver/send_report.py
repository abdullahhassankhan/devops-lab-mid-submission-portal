
import json
import os
import sys
import subprocess
import urllib.request
import xml.etree.ElementTree as ET

from datetime import datetime, timezone
from pathlib import Path


REPORT_PATH = Path("reports/junit.xml")
OUTPUT_PATH = Path("reports/ci-test-report.json")


def generate_report():
    """Generate a JSON report from pytest JUnit XML results."""

    if not REPORT_PATH.exists():
        raise FileNotFoundError("JUnit XML report not found.")

    root = ET.parse(REPORT_PATH).getroot()
    tests = []

    for case in root.findall(".//testcase"):
        failure = case.find("failure")
        error = case.find("error")
        skipped = case.find("skipped")

        issue = failure if failure is not None else error

        if issue is not None:
            result = "failed"
            failure_message = (
                issue.get("message") or issue.text or "Test failed"
            ).strip()
        elif skipped is not None:
            result = "skipped"
            failure_message = None
        else:
            result = "passed"
            failure_message = None

        tests.append({
            "name": case.get("name", "unknown"),
            "result": result,
            "failure_message": failure_message
        })

    if not tests:
        raise ValueError("No test results found in XML.")

    failed = sum(test["result"] == "failed" for test in tests)
    skipped = sum(test["result"] == "skipped" for test in tests)
    passed = sum(test["result"] == "passed" for test in tests)

    summary = {
        "total": len(tests),
        "passed": passed,
        "failed": failed,
        "skipped": skipped,
        "status": (
            "failed" if failed
            else "incomplete" if skipped
            else "passed"
        )
    }

    commit = os.environ.get("GIT_COMMIT")

    if not commit:
        commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            text=True
        ).strip()

    report = {
        "repository": os.environ.get(
            "GIT_URL",
            os.environ.get("JOB_NAME", "local-test")
        ),
        "branch": os.environ.get(
            "REPORT_BRANCH",
            os.environ.get(
                "GIT_BRANCH",
                os.environ.get("BRANCH_NAME", "unknown")
            )
        ),
        "commit_sha": commit,
        "run_id": (
            f'{os.environ.get("JOB_NAME", "local-test")}'
            f'#{os.environ.get("BUILD_NUMBER", "local")}'
        ),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "tests": tests,
        "summary": summary
    }

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    OUTPUT_PATH.write_text(
        json.dumps(report, indent=4),
        encoding="utf-8"
    )

    print("\nTest Summary:")
    print(json.dumps(summary, indent=4))
    print("\nJSON report generated successfully!")


def send_report():
    """Send the generated JSON report to the local Flask receiver."""

    receiver_url = os.environ.get("REPORT_RECEIVER_URL")
    receiver_token = os.environ.get("REPORT_RECEIVER_TOKEN")

    if not receiver_url:
        raise ValueError("REPORT_RECEIVER_URL environment variable is missing.")

    if not receiver_token:
        raise ValueError("REPORT_RECEIVER_TOKEN environment variable is missing.")

    if not OUTPUT_PATH.exists():
        raise FileNotFoundError("JSON report not found. Generate it first.")

    report = json.loads(
        OUTPUT_PATH.read_text(encoding="utf-8")
    )

    payload = json.dumps(report).encode("utf-8")

    request = urllib.request.Request(
        receiver_url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {receiver_token}"
        },
        method="POST"
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        if response.status != 200:
            raise RuntimeError(
                f"Receiver returned HTTP {response.status}"
            )

    print("\nTest report delivered successfully!")
    print(f'Overall status: {report["summary"]["status"]}')


if __name__ == "__main__":
    try:
        mode = sys.argv[1] if len(sys.argv) > 1 else "all"

        if mode in ("--generate-only", "all"):
            generate_report()

        if mode in ("--send-only", "all"):
            send_report()

        if mode not in ("--generate-only", "--send-only", "all"):
            raise ValueError("Unknown mode. Use --generate-only, --send-only, or all.")

    except Exception as exc:
        print(
            f"Report operation failed: {type(exc).__name__}: {exc}",
            file=sys.stderr
        )
        sys.exit(1)
