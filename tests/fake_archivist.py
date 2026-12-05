"""A stand-in for the archivist's MCP server: one filed invoice, for the tests."""
import json
import sys

DOC = {"doc_id": "D0001", "doc_type": "invoice", "party": "Namefold", "document_date": "2026-10-14",
       "currency": "GBP", "total_amount": 126.0, "reference": "NF-0412", "summary": "Quarterly domains plan.",
       "location": "Finance/Bills/2026/Software & apps/x.pdf", "status": "filed"}

for line in sys.stdin:
    msg = json.loads(line)
    if "id" not in msg:
        continue
    if msg["method"] == "tools/call":
        a = msg["params"]["arguments"]
        hits = [DOC] if abs(a["amount"] - 126.0) < 0.005 and a["currency"] == "GBP" else []
        result = {"content": [], "structuredContent": {"matches": hits, "count": len(hits)}}
    else:
        result = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
                  "serverInfo": {"name": "fake-archivist", "version": "0"}}
    print(json.dumps({"jsonrpc": "2.0", "id": msg["id"], "result": result}), flush=True)
