# hayabusa-mcp

A [Model Context Protocol](https://modelcontextprotocol.io) server that wraps
[Hayabusa](https://github.com/Yamato-Security/hayabusa) — Yamato Security's fast
Sigma-based EVTX hunting engine — so Claude (Code or Desktop) can scan Windows
event logs and reason about findings as part of an investigation.

Built as part of the *Practical AI Cyber Defense Ops* training, Module 3
("MCP — Wrapping Security CLIs").

## What it exposes

Two tools, callable by any MCP client:

| Tool | Purpose |
|------|---------|
| `scan_evtx` | Run Hayabusa against an EVTX file or directory and return structured JSON findings, with optional severity / rule / result-count filters. |
| `get_hayabusa_rules` | List the ~5,000 bundled Hayabusa + Sigma rules, optionally filtered by keyword. Useful for confirming coverage *before* scanning. |

Severity values: `informational`, `low`, `medium`, `high`, `critical`.

## Why a wrapper?

Hayabusa is a CLI: it takes flags, writes a JSON timeline file, and exits.
That's perfect for humans, awkward for an LLM. This server is a thin adapter:

```
Claude  ⇄  MCP  ⇄  hayabusa-mcp  ──→  hayabusa CLI
                                  ←──  JSONL timeline
```

It validates inputs, shells out to Hayabusa with non-interactive flags
(`-w -q -N -K -C`), parses the JSONL output, applies filters, and returns a
shaped object the model can reason about — instead of forcing the model to
parse stdout.

## Install

```bash
git clone https://github.com/cfoudysec/hayabusa-mcp.git
cd hayabusa-mcp

# 1. Python deps
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 2. Hayabusa binary + bundled rules (downloads latest release)
./install-hayabusa.sh
```

The install script picks the right asset for your OS/arch
(macOS arm64/x64, Linux arm64/x64) from the latest Hayabusa GitHub release,
extracts it to `./hayabusa/`, and symlinks the versioned binary to
`hayabusa/hayabusa` so the server has a stable path.

## Smoke test

Drop an EVTX file at `samples/Sysmon_Exec_CompiledHTML.evtx` (grab one from
[sbousseaden/EVTX-ATTACK-SAMPLES](https://github.com/sbousseaden/EVTX-ATTACK-SAMPLES))
and run:

```bash
.venv/bin/python test_scan.py            # all severities
.venv/bin/python test_scan.py high       # high + critical only
```

You should see a count and the first few findings printed as JSON.

## Wire it into Claude Code

`.mcp.json` registers the server at the project level. From inside this
directory:

```bash
claude          # start Claude Code
> /mcp          # confirm "hayabusa" is listed
```

Then ask things like *"Scan the evtx files in ./samples with min severity high"*
or *"What Hayabusa rules cover credential access?"*

For Claude Desktop, add this server to
`~/Library/Application Support/Claude/claude_desktop_config.json` (macOS) using
**absolute** paths to `.venv/bin/python` and `server.py` — Desktop has no
notion of "current directory."

## Showcase: building reports on top of MCP findings

I used this server to generate a cyberpunk-styled PowerPoint deck summarising
three Hayabusa rules. See
[**hayabusa-rule-deck**](https://github.com/cfoudysec/hayabusa-rule-deck) for
the deck builder + the rendered `.pptx`.

## Layout

```
.
├── server.py                # FastMCP server, two tools
├── test_scan.py             # local smoke test
├── install-hayabusa.sh      # downloads + extracts the right release asset
├── requirements.txt         # mcp>=1.0.0
├── CLAUDE.md                # design notes (the agent's context for this repo)
├── .mcp.json                # project-level MCP registration
└── .claude/settings.json    # enables the hayabusa MCP for this project
```

## Credits

- [Hayabusa](https://github.com/Yamato-Security/hayabusa) — Yamato Security
- Upstream [Sigma](https://github.com/SigmaHQ/sigma) ruleset
- [EVTX-ATTACK-SAMPLES](https://github.com/sbousseaden/EVTX-ATTACK-SAMPLES) — Samir Bousseaden
- [`mcp` Python SDK](https://github.com/modelcontextprotocol/python-sdk) — Anthropic
