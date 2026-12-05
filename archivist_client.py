"""Ask the archivist for the paperwork behind a parked bank line, over MCP.

The archivist (a separate agent) files every bill, receipt and statement that
arrives by email, and serves its index as an MCP server. When this agent parks
a line, it asks find_document for anything filed at that amount within a month
of the bank date, and puts what comes back under the question in the report.

It never changes an action. A document is evidence for the human, not an
answer: a new classification is still theirs to make (spec rule 6).

Off unless ARCHIVIST_MCP is set to the command that starts the server, e.g.
  export ARCHIVIST_MCP="python3 ../archivist/archivist.py serve-mcp"
so the eval and CI run exactly as before.
"""
from __future__ import annotations

import json
import os
import shlex
import subprocess
from decimal import Decimal
from typing import Dict, List

WINDOW_DAYS = 30


class Archivist:
    def __init__(self, command: str):
        self.proc = subprocess.Popen(shlex.split(command), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, text=True)
        self.next_id = 0
        self._call("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                  "clientInfo": {"name": "recon-agent", "version": "1"}})
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
        self.proc.stdin.flush()

    def _call(self, method: str, params: dict) -> dict:
        self.next_id += 1
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.next_id, "method": method,
                                          "params": params}) + "\n")
        self.proc.stdin.flush()
        reply = json.loads(self.proc.stdout.readline())
        if "error" in reply:
            raise RuntimeError(reply["error"].get("message"))
        return reply["result"]

    def find(self, amount: Decimal, currency: str, around: str) -> List[dict]:
        res = self._call("tools/call", {"name": "find_document", "arguments": {
            "amount": float(abs(amount)), "currency": currency, "around": around, "days": WINDOW_DAYS}})
        return res.get("structuredContent", {}).get("matches", [])

    def close(self) -> None:
        self.proc.stdin.close()
        self.proc.wait(timeout=5)


def describe(doc: dict) -> str:
    kind = doc["doc_type"].replace("_", " ")
    return (f"{kind} {doc['reference'] or ''} from {doc['party']}, dated {doc['document_date']} [read]: "
            f"{doc['summary'].rstrip('.')}. Filed at `{doc['location']}`").replace("  ", " ")


def paperwork(ctx, line_ids) -> tuple[Dict[str, List[str]], str]:
    """For each parked line, what the archivist has filed. Returns (lines per line_id, a note for the report)."""
    command = os.environ.get("ARCHIVIST_MCP")
    if not command:
        return {}, "archivist: not connected (set ARCHIVIST_MCP to ask it for paperwork)"
    try:
        arch = Archivist(command)
    except (OSError, RuntimeError, ValueError) as e:
        return {}, f"archivist: could not start ({e}); questions are shown without paperwork"
    out, found = {}, 0
    try:
        for b in ctx.bank:
            if b.line_id not in line_ids:
                continue
            docs = arch.find(b.amount, b.currency, str(b.date))
            if docs:
                found += 1
                out[b.line_id] = [f"paperwork: {describe(d)} *(archivist)*" for d in docs]
            else:
                out[b.line_id] = [f"paperwork: nothing filed at {abs(b.amount)} {b.currency} within "
                                  f"{WINDOW_DAYS} days *(archivist)*"]
    finally:
        arch.close()
    return out, f"archivist: asked about {len(line_ids)} line(s), paperwork found for {found}"
