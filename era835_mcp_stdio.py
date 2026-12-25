#!/usr/bin/env python3
"""Runnable zero-dep stdio MCP Server prototype exposing X12 835 ERA denial parser (zero PHI leaves machine)."""
from __future__ import annotations

from collections import defaultdict
import json
import sys


def parse_x12_835(raw: str) -> dict:
    """Parse X12 835 remittance segments (BPR, CLP, CAS) into structured denial summary."""
    segments = [s.strip() for s in raw.replace("\r", "").replace("\n", "").split("~") if s.strip()]
    total_paid = 0.0
    total_billed = 0.0
    claims = []
    denials: dict[str, dict] = defaultdict(lambda: {"count": 0, "amount": 0.0})
    current_claim = None

    for seg in segments:
        parts = seg.split("*")
        tag = parts[0]
        if tag == "BPR" and len(parts) > 2:
            try:
                total_paid = float(parts[2] or 0)
            except ValueError:
                pass
        elif tag == "CLP" and len(parts) >= 5:
            billed = float(parts[3] or 0)
            paid = float(parts[4] or 0)
            total_billed += billed
            current_claim = {"claim_id": parts[1], "status_code": parts[2], "billed": billed, "paid": paid, "adjustments": []}
            claims.append(current_claim)
        elif tag == "CAS" and len(parts) >= 4:
            group = parts[1]
            reason = parts[2]
            amt = float(parts[3] or 0)
            code = f"{group}-{reason}"
            denials[code]["count"] += 1
            denials[code]["amount"] = round(denials[code]["amount"] + amt, 2)
            if current_claim is not None:
                current_claim["adjustments"].append({"code": code, "amount": amt})

    top_denials = sorted(
        [{"code": k, **v} for k, v in denials.items()],
        key=lambda x: x["amount"],
        reverse=True,
    )
    return {
        "claim_count": len(claims),
        "total_billed": round(total_billed, 2),
        "total_paid": round(total_paid, 2),
        "total_denied_or_adjusted": round(sum(d["amount"] for d in top_denials), 2),
        "top_denial_codes": top_denials,
        "claims": claims,
    }


TOOLS = [
    {
        "name": "parse_x12_835_denials",
        "description": "Parse local X12 835 ERA text into structured payment totals and ranked CARC/RARC denial codes.",
        "inputSchema": {
            "type": "object",
            "properties": {"edi_text": {"type": "string", "description": "Raw X12 835 EDI content"}},
            "required": ["edi_text"],
        },
    }
]


def handle_rpc(req: dict) -> dict | None:
    mid = req.get("id")
    method = req.get("method")
    params = req.get("params") or {}
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": mid, "result": {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}}, "serverInfo": {"name": "era835-local-mcp", "version": "0.1.0"}}}
    if method == "notifications/initialized":
        return None
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        name = params.get("name")
        if name == "parse_x12_835_denials":
            res = parse_x12_835(str((params.get("arguments") or {}).get("edi_text") or ""))
            return {"jsonrpc": "2.0", "id": mid, "result": {"content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False)}]}}
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Unknown tool: {name}"}}
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Unknown method: {method}"}}


def main() -> int:
    if "--selftest" in sys.argv:
        sample = "BPR*I*120.50*C~CLP*CLM001*1*250.00*120.50~CAS*CO*45*90.00~CAS*PR*1*39.50~"
        out = parse_x12_835(sample)
        assert out["claim_count"] == 1 and out["total_paid"] == 120.5 and out["top_denial_codes"][0]["code"] == "CO-45"
        print(json.dumps({"ok": True, "sample_output": out}, ensure_ascii=False))
        return 0
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        resp = handle_rpc(json.loads(line))
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
