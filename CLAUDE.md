# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

MCP server that wraps [Hayabusa](https://github.com/Yamato-Security/hayabusa) to provide EVTX (Windows Event Log) analysis as a tool callable by MCP clients.

## Goals

- Expose a `scan_evtx` MCP tool that runs Hayabusa against EVTX files.
- Return Hayabusa results as structured JSON (not raw stdout).
- Support filtering results by severity level.
- Handle errors gracefully — surface Hayabusa failures, missing files, and bad arguments as MCP tool errors rather than crashing the server.

## Stack

- Python, using the [`mcp`](https://github.com/modelcontextprotocol/python-sdk) library to implement the server.
- Hayabusa CLI, expected to be installed locally and invoked as a subprocess.

## Architecture notes

- The server is a thin adapter: validate inputs → shell out to Hayabusa → parse its JSON output → filter/shape → return to the MCP client.
- Treat the Hayabusa binary path and any rule directory as configuration (env var or arg), not a hardcoded path, so the server is portable across machines.
- Severity filtering is pushed into Hayabusa via its `-m / --min-level` flag (values: `informational|low|medium|high|critical`) — confirmed to match the semantics we want, and avoids loading rules we'd discard. Validate the severity string against the allowlist before passing it to the subprocess.
- Hayabusa is invoked with `-w -q -N -K -C` to keep it non-interactive, quiet, and safe to wrap in a server. Output is written to a temp file (Hayabusa requires `-o`, doesn't stream JSON to stdout) and read back.
- Pass `-r` and `-c` explicitly to point at `./hayabusa/rules{,/config}`; otherwise Hayabusa looks for `./rules` relative to cwd, which breaks when the server is launched from elsewhere.
- The install script (`install-hayabusa.sh`) symlinks the versioned binary (e.g. `hayabusa-3.9.0-mac-aarch64`) to `./hayabusa/hayabusa` so the server can rely on a stable path.
