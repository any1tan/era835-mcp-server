#!/usr/bin/env node
/**
 * Zero-dependency Node 18+ stdio MCP server for X12 835 ERA remittance parsing & CARC/RARC lookup.
 * Supports both newline-delimited JSON-RPC 2.0 and Content-Length framing for npx -y github:any1tan/era835-mcp-server.
 */
import { once } from "node:events";

const SUPPORTED_VERSIONS = ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"];
const MAX_BODY_BYTES = 1024 * 1024;

const CARC_CATALOG = {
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
};

function parseX12835(raw) {
  const text = String(raw || "");
  if (text.length > 512000) {
    throw new Error("Payload exceeds 512 KB limit; use ERA835Desk native macOS app for multi-megabyte batch remittances.");
  }
  const segments = text.replace(/\r|\n/g, "").split("~").map((s) => s.trim()).filter(Boolean);
  let totalPaid = 0;
  let totalBilled = 0;
  const claims = [];
  const denials = new Map();
  let currentClaim = null;

  for (const seg of segments) {
    const parts = seg.split("*");
    const tag = parts[0];
    if (tag === "BPR" && parts.length > 2) {
      const val = Number(parts[2] || 0);
      if (Number.isFinite(val)) totalPaid = val;
    } else if (tag === "CLP" && parts.length >= 5) {
      const billed = Number.isFinite(Number(parts[3])) ? Number(parts[3]) : 0;
      const paid = Number.isFinite(Number(parts[4])) ? Number(parts[4]) : 0;
      totalBilled += billed;
      const cid = parts[1] || "";
      const maskedCid = cid.length > 5 ? `${cid.slice(0, 3)}***${cid.slice(-2)}` : cid;
      currentClaim = {
        claim_id_masked: maskedCid,
        status_code: parts[2] || "",
        billed,
        paid,
        adjustments: [],
      };
      claims.push(currentClaim);
    } else if (tag === "CAS" && parts.length >= 4) {
      const group = parts[1] || "";
      for (let idx = 2; idx + 1 < parts.length; idx += 3) {
        const reason = parts[idx];
        const amt = Number.isFinite(Number(parts[idx + 1])) ? Number(parts[idx + 1]) : 0;
        if (reason) {
          const code = `${group}-${reason}`;
          const prev = denials.get(code) || { count: 0, amount: 0 };
          prev.count += 1;
          prev.amount = Math.round((prev.amount + amt) * 100) / 100;
          denials.set(code, prev);
          if (currentClaim) currentClaim.adjustments.push({ code, amount: amt });
        }
      }
    }
  }

  const topDenials = Array.from(denials.entries())
    .map(([code, stats]) => ({
      code,
      description: CARC_CATALOG[code] || "Standard X12 CARC adjustment code",
      count: stats.count,
      amount: stats.amount,
    }))
    .sort((a, b) => b.amount - a.amount);

  const totalDenied = Math.round(topDenials.reduce((acc, d) => acc + d.amount, 0) * 100) / 100;
  return {
    claim_count: claims.length,
    total_billed: Math.round(totalBilled * 100) / 100,
    total_paid: Math.round(totalPaid * 100) / 100,
    total_denied_or_adjusted: totalDenied,
    top_denial_codes: topDenials,
    claims,
    privacy_note: "100% local stdio parse: zero network calls, claim IDs auto-masked.",
  };
}

function explainCarcCode(code) {
  const norm = String(code || "").trim().toUpperCase().replace(/\s+/g, "-");
  if (Object.hasOwn(CARC_CATALOG, norm)) {
    return { code: norm, found: true, description: CARC_CATALOG[norm] };
  }
  return { code: norm, found: false, known_examples: Object.keys(CARC_CATALOG).sort() };
}

const TOOLS = [
  {
    name: "parse_x12_835_denials",
    description: "Parse local X12 835 ERA text into structured payment totals, masked claims, and ranked CARC denial codes.",
    inputSchema: {
      type: "object",
      properties: {
        edi_text: { type: "string", description: "Raw or synthetic X12 835 EDI content (~ delimited)" },
      },
      required: ["edi_text"],
      additionalProperties: false,
    },
  },
  {
    name: "explain_carc_rarc_code",
    description: "Explain common X12 835 CARC adjustment codes (e.g. CO-45, CO-16, PR-1, CO-197).",
    inputSchema: {
      type: "object",
      properties: {
        code: { type: "string", description: "Adjustment code like CO-45 or PR-1" },
      },
      required: ["code"],
      additionalProperties: false,
    },
  },
];

function handleRpc(msg) {
  if (!msg || typeof msg !== "object" || Array.isArray(msg) || msg.jsonrpc !== "2.0" || typeof msg.method !== "string") {
    return { jsonrpc: "2.0", id: null, error: { code: -32600, message: "Invalid JSON-RPC 2.0 Request" } };
  }
  const { id, method, params = {} } = msg;
  if (id === undefined) return null;

  if (method === "initialize") {
    const reqVer = typeof params?.protocolVersion === "string" ? params.protocolVersion : "2024-11-05";
    const protocolVersion = SUPPORTED_VERSIONS.includes(reqVer) ? reqVer : SUPPORTED_VERSIONS[0];
    return {
      jsonrpc: "2.0",
      id,
      result: {
        protocolVersion,
        capabilities: { tools: {} },
        serverInfo: { name: "era835-mcp-server", version: "1.0.0" },
      },
    };
  }
  if (method === "ping") return { jsonrpc: "2.0", id, result: {} };
  if (method === "tools/list") return { jsonrpc: "2.0", id, result: { tools: TOOLS } };
  if (method === "tools/call") {
    const name = params?.name;
    const args = params?.arguments || {};
    try {
      if (name === "parse_x12_835_denials") {
        const res = parseX12835(args.edi_text);
        return { jsonrpc: "2.0", id, result: { content: [{ type: "text", text: JSON.stringify(res) }], structuredContent: res } };
      }
      if (name === "explain_carc_rarc_code") {
        const res = explainCarcCode(args.code);
        return { jsonrpc: "2.0", id, result: { content: [{ type: "text", text: JSON.stringify(res) }], structuredContent: res } };
      }
    } catch (err) {
      return { jsonrpc: "2.0", id, error: { code: -32602, message: err.message || "Invalid input" } };
    }
    return { jsonrpc: "2.0", id, error: { code: -32601, message: `Unknown tool: ${String(name)}` } };
  }
  return { jsonrpc: "2.0", id, error: { code: -32601, message: `Unknown method: ${method}` } };
}

async function writeReply(message, framed) {
  const json = JSON.stringify(message);
  const wire = framed ? `Content-Length: ${Buffer.byteLength(json)}\r\n\r\n${json}` : `${json}\n`;
  if (!process.stdout.write(wire)) await once(process.stdout, "drain");
}

async function main() {
  if (process.argv.includes("--selftest")) {
    const sample = "BPR*I*120.50*C~CLP*CLM001*1*250.00*120.50~CAS*CO*45*90.00~CAS*PR*1*39.50~";
    const out = parseX12835(sample);
    if (out.claim_count !== 1 || out.total_paid !== 120.5 || out.top_denial_codes[0]?.code !== "CO-45") {
      throw new Error("Self-test assertion failed");
    }
    process.stdout.write(JSON.stringify({ ok: true, sample_output: out }) + "\n");
    return;
  }

  let buffer = Buffer.alloc(0);
  for await (const chunk of process.stdin) {
    buffer = Buffer.concat([buffer, chunk]);
    while (buffer.length > 0) {
      const nl = buffer.indexOf(10);
      if (nl < 0) {
        if (buffer.length > MAX_BODY_BYTES) return;
        break;
      }
      const isFramed = buffer.subarray(0, 15).toString("ascii").toLowerCase().startsWith("content-length:");
      let length = 0;
      let offset = 0;
      let used = 0;
      if (isFramed) {
        const headerEnd = buffer.indexOf("\r\n\r\n");
        if (headerEnd === -1) {
          if (buffer.length > 1024) return;
          break;
        }
        const m = /^Content-Length:[ \t]*(\d+)/i.exec(buffer.subarray(0, headerEnd).toString("ascii"));
        if (!m || Number(m[1]) > MAX_BODY_BYTES) return;
        length = Number(m[1]);
        offset = headerEnd + 4;
        used = offset + length;
        if (buffer.length < used) break;
      } else {
        if (nl > MAX_BODY_BYTES) return;
        length = nl;
        used = nl + 1;
      }
      const rawStr = buffer.subarray(offset, offset + length).toString("utf8").trim();
      buffer = buffer.subarray(used);
      if (!isFramed && !rawStr) continue;
      let reply;
      try {
        reply = handleRpc(JSON.parse(rawStr));
      } catch {
        reply = { jsonrpc: "2.0", id: null, error: { code: -32700, message: "Parse error" } };
      }
      if (reply) await writeReply(reply, isFramed);
    }
  }
}

main().catch((err) => {
  process.stderr.write(`era835-mcp: ${err?.message || String(err)}\n`);
  process.exitCode = 2;
});
