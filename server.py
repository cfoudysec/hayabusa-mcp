import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("hayabusa")

ROOT = Path(__file__).resolve().parent
HAYABUSA_DIR = ROOT / "hayabusa"
HAYABUSA_BIN = HAYABUSA_DIR / ("hayabusa.exe" if sys.platform == "win32" else "hayabusa")

VALID_SEVERITIES = ("informational", "low", "medium", "high", "critical")
VALID_OUTPUT_FORMATS = ("summary", "full")

SUMMARY_FIELDS = ("Timestamp", "Level", "RuleTitle", "Computer", "Channel", "EventID")

RULE_HEADER_PATTERNS = {
    field: re.compile(rf"^{field}:\s*(.+?)\s*$", re.MULTILINE)
    for field in ("title", "id", "level", "status", "author")
}


@mcp.tool()
def scan_evtx(
    path: str,
    min_severity: str | None = None,
    rule_filter: str | None = None,
    output_format: str = "summary",
    max_results: int | None = None,
) -> dict:
    """Run Hayabusa against an EVTX file or directory and return structured results.

    Args:
        path: Path to an EVTX file or a directory containing EVTX files.
        min_severity: Optional minimum severity to include. One of:
            informational, low, medium, high, critical.
        rule_filter: Case-insensitive substring matched against each finding's
            RuleTitle (e.g. "lateral", "mimikatz"). Applied after Hayabusa runs.
        output_format: "summary" (default) returns a compact projection of each
            finding; "full" returns the complete Hayabusa record.
        max_results: Optional cap on the number of findings returned.
    """
    target = Path(path).expanduser()
    if not target.exists():
        raise FileNotFoundError(f"EVTX path not found: {path}")

    if not HAYABUSA_BIN.exists():
        raise FileNotFoundError(
            f"Hayabusa binary not found at {HAYABUSA_BIN}. "
            "Run ./install-hayabusa.sh first."
        )

    if min_severity is not None and min_severity not in VALID_SEVERITIES:
        raise ValueError(
            f"Invalid min_severity {min_severity!r}. "
            f"Must be one of: {', '.join(VALID_SEVERITIES)}"
        )

    if output_format not in VALID_OUTPUT_FORMATS:
        raise ValueError(
            f"Invalid output_format {output_format!r}. "
            f"Must be one of: {', '.join(VALID_OUTPUT_FORMATS)}"
        )

    if max_results is not None and max_results < 1:
        raise ValueError(f"max_results must be >= 1, got {max_results}")

    input_flag = "-d" if target.is_dir() else "-f"

    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tmp:
        output_path = Path(tmp.name)

    try:
        cmd = [
            str(HAYABUSA_BIN),
            "json-timeline",
            input_flag, str(target),
            "-o", str(output_path),
            "-r", str(HAYABUSA_DIR / "rules"),
            "-c", str(HAYABUSA_DIR / "rules" / "config"),
            "-L",  # JSONL output (one finding per line)
            "-w",  # no interactive wizard
            "-q",  # no banner
            "-N",  # no terminal summary
            "-K",  # no color
            "-C",  # clobber the (empty) output file we just created
        ]
        if min_severity:
            cmd.extend(["-m", min_severity])

        try:
            result = subprocess.run(cmd, capture_output=True, text=True, check=False)
        except OSError as e:
            raise RuntimeError(f"Failed to invoke Hayabusa at {HAYABUSA_BIN}: {e}") from e

        if result.returncode != 0:
            stderr = (result.stderr or result.stdout or "").strip()
            raise RuntimeError(
                f"Hayabusa exited with code {result.returncode}: {stderr or '(no output)'}"
            )

        findings: list = []
        with output_path.open() as f:
            for lineno, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    findings.append(json.loads(line))
                except json.JSONDecodeError as e:
                    raise RuntimeError(
                        f"Hayabusa output line {lineno} was not valid JSON: {e}"
                    ) from e

        if rule_filter:
            needle = rule_filter.lower()
            findings = [
                f for f in findings if needle in f.get("RuleTitle", "").lower()
            ]

        if max_results is not None:
            findings = findings[:max_results]

        if output_format == "summary":
            findings = [
                {k: f.get(k) for k in SUMMARY_FIELDS} for f in findings
            ]

        return {
            "scanned": str(target),
            "min_severity": min_severity,
            "rule_filter": rule_filter,
            "output_format": output_format,
            "max_results": max_results,
            "count": len(findings),
            "findings": findings,
        }
    finally:
        output_path.unlink(missing_ok=True)


@mcp.tool()
def get_hayabusa_rules(
    keyword: str | None = None,
    max_results: int = 100,
) -> dict:
    """List available Hayabusa rules, optionally filtered by keyword.

    Useful for discovering what rules exist before scanning, e.g. to confirm
    that mimikatz or lateral-movement coverage is present.

    Args:
        keyword: Case-insensitive substring searched against the full rule
            text (title, description, tags, detection logic). If omitted,
            returns the first max_results rules.
        max_results: Cap on the number of rules returned (default 100). The
            full ruleset is ~5000 rules, so unfiltered listings are capped.
    """
    rules_root = HAYABUSA_DIR / "rules"
    if not rules_root.is_dir():
        raise FileNotFoundError(f"Rules directory not found at {rules_root}")

    if max_results < 1:
        raise ValueError(f"max_results must be >= 1, got {max_results}")

    needle = keyword.lower() if keyword else None
    matches: list[dict] = []

    for path in sorted(rules_root.rglob("*.yml")):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if needle and needle not in text.lower():
            continue
        rule = {"path": str(path.relative_to(rules_root))}
        for field, pattern in RULE_HEADER_PATTERNS.items():
            m = pattern.search(text)
            if m:
                rule[field] = m.group(1).strip().strip("'").strip('"')
        matches.append(rule)

    total_matched = len(matches)
    returned = matches[:max_results]

    return {
        "keyword": keyword,
        "total_matched": total_matched,
        "count": len(returned),
        "truncated": total_matched > len(returned),
        "rules": returned,
    }


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
