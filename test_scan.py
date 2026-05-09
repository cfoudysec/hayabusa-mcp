"""Smoke test: import the server and call scan_evtx directly against a sample."""
import json
import sys
from pathlib import Path

from server import scan_evtx

SAMPLE = Path(__file__).resolve().parent / "samples" / "Sysmon_Exec_CompiledHTML.evtx"


def main() -> int:
    if not SAMPLE.exists():
        print(f"Sample EVTX not found at {SAMPLE}", file=sys.stderr)
        print(
            "Download one from https://github.com/sbousseaden/EVTX-ATTACK-SAMPLES",
            file=sys.stderr,
        )
        return 1

    min_severity = sys.argv[1] if len(sys.argv) > 1 else None

    result = scan_evtx(str(SAMPLE), min_severity=min_severity)

    print(f"scanned: {result['scanned']}")
    print(f"min_severity: {result['min_severity']}")
    print(f"count: {result['count']}")
    print("findings (first 3):")
    findings = result["findings"]
    if isinstance(findings, list):
        print(json.dumps(findings[:3], indent=2, default=str))
    else:
        print(json.dumps(findings, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
