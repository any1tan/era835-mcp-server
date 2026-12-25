#!/usr/bin/env python3
"""Stateless zero-PHI HTTP JSON-RPC MCP server for X12 835 ERA denial parsing & CARC/RARC lookup."""
from __future__ import annotations

from collections import defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import sys

CARC_CATALOG = {
    "CO-45": "Charge exceeds fee schedule/maximum allowable or contracted/legislated fee arrangement.",
    "CO-16": "Claim/service lacks information or has submission/billing error(s).",
    "CO-18": "Exact duplicate claim/service.",
    "CO-22": "This care may be covered by another payer per coordination of benefits.",
    "CO-29": "The time limit for filing has expired.",
    "CO-50": "These are non-covered services because this is not deemed a medical necessity by the payer.",
    "CO-97": "The benefit for this service is included in the payment/allowance for another service/procedure.",
    "CO-109": "Claim/service not covered by this payer/contractor. You must send the claim/service to the correct payer.",
    "CO-197": "Precertification/authorization/notification/pre-treatment absent.",
    "PR-1": "Deductible Amount.",
    "PR-2": "Coinsurance Amount.",
    "PR-3": "Co-payment Amount.",
    "PR-204": "This service/equipment/drug is not covered under the patient's current benefit plan.",
    "OA-23": "The impact of prior payer(s) adjudication including payments and/or adjustments.",
}


def parse_x12_835(raw: str) -> dict:
    """Parse X12 835 remittance segments (BPR, CLP, CAS) into structured totals and denial rankings. Stateless & zero storage."""
    if len(raw) > 512_000:
        raise ValueError("Payload exceeds 512 KB demo limit; use local stdio MCP or browser tool for large ERA batches.")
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
            try:
                billed = float(parts[3] or 0)
                paid = float(parts[4] or 0)
            except ValueError:
                billed, paid = 0.0, 0.0
            total_billed += billed
            # Mask claim_id tail by default to reinforce zero-PHI hygiene
            cid = parts[1]
            masked_cid = (cid[:3] + "***" + cid[-2:]) if len(cid) > 5 else cid
            current_claim = {"claim_id_masked": masked_cid, "status_code": parts[2], "billed": billed, "paid": paid, "adjustments": []}
            claims.append(current_claim)
        elif tag == "CAS" and len(parts) >= 4:
            group = parts[1]
            # CAS can repeat (reason, amt, qty) triplets
            idx = 2
            while idx + 1 < len(parts):
                reason = parts[idx]
                try:
                    amt = float(parts[idx + 1] or 0)
                except ValueError:
                    amt = 0.0
                if reason:
                    code = f"{group}-{reason}"
                    denials[code]["count"] += 1
                    denials[code]["amount"] = round(denials[code]["amount"] + amt, 2)
                    if current_claim is not None:
                        current_claim["adjustments"].append({"code": code, "amount": amt})
                idx += 3

    top_denials = sorted(
        [{"code": k, "description": CARC_CATALOG.get(k, "Standard X12 CARC adjustment code"), **v} for k, v in denials.items()],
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
        "privacy_note": "Stateless parse only: zero payload retention, claim IDs auto-masked.",
    }


def explain_carc_code(code: str) -> dict:
    norm = code.strip().upper().replace(" ", "-")
    if norm in CARC_CATALOG:
        return {"code": norm, "found": True, "description": CARC_CATALOG[norm]}
    return {"code": norm, "found": False, "known_examples": sorted(CARC_CATALOG.keys())}


TOOLS = [
    {
        "name": "parse_x12_835_denials",
        "description": "Parse synthetic/de-identified X12 835 ERA text into structured payment totals, masked claims, and ranked CARC denial codes.",
        "inputSchema": {
            "type": "object",
            "properties": {"edi_text": {"type": "string", "description": "Raw or synthetic X12 835 EDI content (~ delimited)"}},
            "required": ["edi_text"],
        },
    },
    {
        "name": "explain_carc_rarc_code",
        "description": "Explain a common X12 835 CARC adjustment code (e.g. CO-45, CO-16, PR-1, CO-197).",
        "inputSchema": {
            "type": "object",
            "properties": {"code": {"type": "string", "description": "Adjustment code like CO-45 or PR-1"}},
            "required": ["code"],
        },
    },
]


def handle_rpc(req: dict) -> dict | None:
    mid = req.get("id")
    method = req.get("method")
    params = req.get("params") or {}
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": mid,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "era835-public-mcp", "version": "0.2.0"},
            },
        }
    if method == "notifications/initialized":
        return None
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        try:
            if name == "parse_x12_835_denials":
                res = parse_x12_835(str(args.get("edi_text") or ""))
                return {"jsonrpc": "2.0", "id": mid, "result": {"content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False)}]}}
            if name == "explain_carc_rarc_code":
                res = explain_carc_code(str(args.get("code") or ""))
                return {"jsonrpc": "2.0", "id": mid, "result": {"content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False)}]}}
        except ValueError as exc:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": str(exc)}}
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Unknown tool: {name}"}}
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Unknown method: {method}"}}


INFO_PAYLOAD = {
    "service": "era835-public-mcp",
    "version": "0.2.0",
    "protocol": "MCP JSON-RPC 2.0 over HTTP POST",
    "privacy": "Stateless zero-storage demo endpoint. Send synthetic or de-identified X12 835 only; for real clinic PHI use local stdio MCP or 100% browser processing.",
    "tools": [t["name"] for t in TOOLS],
    "example_curl": {
        "tools_list": {"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        "tools_call": {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {
                "name": "parse_x12_835_denials",
                "arguments": {"edi_text": "BPR*I*120.50*C~CLP*CLM001*1*250.00*120.50~CAS*CO*45*90.00~CAS*PR*1*39.50~"},
            },
        },
    },
}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Never log request bodies or potentially sensitive query strings
        sys.stderr.write(f"[era835-mcp] {self.command} {self.path.split('?')[0]}\n")

    def _send_json(self, code: int, obj: dict):
        body = json.dumps(obj, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/health", "/mcp/health"):
            return self._send_json(200, {"ok": True, "service": "era835-public-mcp", "version": "0.2.0"})
        return self._send_json(200, INFO_PAYLOAD)

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            return self._send_json(400, {"error": "invalid_content_length"})
        if length <= 0 or length > 600_000:
            return self._send_json(413, {"error": "payload_too_large_or_empty"})
        raw = self.rfile.read(length)
        try:
            req = json.loads(raw.decode("utf-8"))
        except Exception:
            return self._send_json(400, {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}})
        resp = handle_rpc(req)
        if resp is None:
            self.send_response(204)
            self.end_headers()
            return
        return self._send_json(200, resp)


def main() -> int:
    if "--selftest" in sys.argv:
        sample = "BPR*I*120.50*C~CLP*CLM001*1*250.00*120.50~CAS*CO*45*90.00~CAS*PR*1*39.50~"
        r1 = handle_rpc({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        r2 = handle_rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "parse_x12_835_denials", "arguments": {"edi_text": sample}}})
        parsed = json.loads(r2["result"]["content"][0]["text"])
        assert len(r1["result"]["tools"]) == 2 and parsed["total_paid"] == 120.5 and parsed["top_denial_codes"][0]["code"] == "CO-45"
        print(json.dumps({"ok": True, "tools": [t["name"] for t in r1["result"]["tools"]], "sample": parsed}, ensure_ascii=False))
        return 0
    port = int(os.environ.get("PORT", "8089"))
    srv = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    sys.stderr.write(f"[era835-mcp] listening on :{port}\n")
    srv.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
