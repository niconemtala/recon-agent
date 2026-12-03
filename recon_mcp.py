"""This agent's side of the conversation with the archivist: an MCP server.

The archivist files bills and receipts. It asks this agent two things:

  find_payment     has this bill been paid? Bank lines at that amount near a date,
                   with what this agent decided about each one.
  list_decisions   what the human has told this agent (the decision register),
                   so an answer given here also teaches the archivist.

Standard library only: JSON-RPC 2.0 over stdio, one message per line.

    python3 recon_mcp.py            (the archivist starts this; see README)
"""
from __future__ import annotations

import csv
import json
import re
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import learning_log

HERE = Path(__file__).resolve().parent
PROTOCOL = "2025-06-18"

TOOLS = [
    {
        "name": "find_payment",
        "description": (
            "Bank lines that could be the payment for a bill: the amount (sign ignored) in the currency, "
            "within `days` of `around` (default 45, since bills are paid after they are dated). A reference "
            "puts lines that mention it first. Each line comes with this agent's decision about it, and "
            "feed_ends says how far the bank feed in that currency goes."),
        "inputSchema": {
            "type": "object",
            "properties": {
                "amount": {"type": "number"}, "currency": {"type": "string"},
                "around": {"type": "string", "description": "YYYY-MM-DD, e.g. the bill's date"},
                "days": {"type": "integer"}, "reference": {"type": "string"},
            },
            "required": ["amount", "currency", "around"],
            "additionalProperties": False,
        },
    },
    {
        "name": "list_decisions",
        "description": "What the human has decided so far: each entry's question, answer, category and the "
                       "vendor it names (alias), if any.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
]


def _rows(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def bank_lines() -> list[dict]:
    """Every bank line from every run, joined to this agent's decision on it."""
    out = []
    for feed in sorted(HERE.glob("bank_feed_run*.csv")):
        n = re.search(r"run(\d+)", feed.name).group(1)
        decided = {}
        if (HERE / f"output_run{n}.csv").exists():
            decided = {r["line_id"]: r for r in _rows(HERE / f"output_run{n}.csv")}
        for r in _rows(feed):
            d = decided.get(r["line_id"], {})
            out.append({"line_id": r["line_id"], "date": r["date"], "account": r["account"],
                        "currency": r["currency"], "amount": r["amount"], "description": r["description"],
                        "memo": r["memo"], "action": d.get("action", ""), "category": d.get("category", ""),
                        "reason": d.get("reason", "")})
    return out


def find_payment(amount, currency, around, days=45, reference=None) -> dict:
    want = Decimal(str(abs(amount))).quantize(Decimal("0.01"))
    start = date.fromisoformat(around) - timedelta(days=7)  # card receipts can be dated after the charge
    end = date.fromisoformat(around) + timedelta(days=days)
    hits = [b for b in bank_lines()
            if abs(Decimal(b["amount"])) == want and b["currency"] == currency.upper()
            and start <= date.fromisoformat(b["date"]) <= end]
    ref = (reference or "").replace(" ", "").lower()
    for b in hits:
        b["mentions_reference"] = bool(ref) and ref in (b["memo"] + b["description"]).replace(" ", "").lower()
    hits.sort(key=lambda b: (not b["mentions_reference"], b["date"]))
    feed_ends = max((b["date"] for b in bank_lines() if b["currency"] == currency.upper()), default="")
    return {"payments": hits, "count": len(hits), "feed_ends": feed_ends}


def list_decisions() -> dict:
    log = learning_log.load()
    keep = ("id", "about", "human_said", "category", "alias", "cadence", "learned_on")
    return {"decisions": [{k: e.get(k, "") for k in keep} for e in log.get("decision_register", [])]}


def handle(msg: dict) -> dict | None:
    mid, method = msg.get("id"), msg.get("method")
    if mid is None:
        return None
    try:
        if method == "initialize":
            result = {"protocolVersion": PROTOCOL, "capabilities": {"tools": {}},
                      "serverInfo": {"name": "recon-agent", "version": "1.0.0"}}
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": TOOLS}
        elif method == "tools/call":
            p = msg.get("params", {})
            args = p.get("arguments") or {}
            try:
                out = {"find_payment": lambda: find_payment(**args), "list_decisions": list_decisions}[p["name"]]()
                result = {"content": [{"type": "text", "text": json.dumps(out, indent=1)}],
                          "structuredContent": out, "isError": False}
            except (KeyError, TypeError, ValueError) as e:
                result = {"content": [{"type": "text", "text": f"error: {e}"}], "isError": True}
        else:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"no method {method}"}}
    except Exception as e:  # one bad request never stops the server
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32603, "message": str(e)}}
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def serve(stdin=sys.stdin, stdout=sys.stdout) -> None:
    for line in stdin:
        if not line.strip():
            continue
        try:
            reply = handle(json.loads(line))
        except json.JSONDecodeError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        if reply is not None:
            stdout.write(json.dumps(reply) + "\n")
            stdout.flush()


if __name__ == "__main__":
    serve()
