# ERA 835 MCP Server (`era835-mcp-server`)

A lightweight, **zero-dependency, zero-PHI-storage** [Model Context Protocol (MCP)](https://modelcontextprotocol.io/) server for parsing **X12 835 Electronic Remittance Advice (ERA)** claim payments and **CARC/RARC denial codes**.

Built for medical billing analysts, clinic RCM automation workflows, and AI coding agents that need deterministic X12 835 math (total billed, total paid, ranked `CO`/`PR`/`OA` adjustments) without sending patient files to third-party storage.

---

## Open-Core (MIT Free) vs. RemitDesk 835 Studio Pro (`$19` One-Time Instant ZIP)

| Edition & Capability | Open-Core MIT (This Repo — `$0`) | [RemitDesk 835 Studio Pro (`$19` One-Time ZIP)](https://ko-fi.com/s/fec410639a) |
| --- | --- | --- |
| Zero-PHI `X12 835` `BPR`/`CLP`/`CAS` remittance denial parser & `CARC`/`RARC` explainer (`Python 3.10+` `stdio` + stateless HTTP MCP) | Included (`MIT`) | Included (`MIT`) |
| Offline HTML5 Remittance Studio (`connect-src 'none'`, 4/5/6-week EFT remittance calendar, penny-exact `BPR02 == sum(CLP04) - sum(PLB)` reconciler, `BPR03='D'` debit reversal check & CMS appeal packet exporter) + Chrome/Firefox MV3 + POSIX CLI | — | **Included in Instant `.ZIP`** |
| Checkout & Terms | Free (`git clone`) | **[1-Click `$19` Instant Download](https://ko-fi.com/s/fec410639a)** (Card, Apple Pay & PayPal · No Subscription) |

> **Direct `$19` Instant Checkout:** **[Download RemitDesk 835 Studio Pro (`$19` One-Time `.ZIP`)](https://ko-fi.com/s/fec410639a)** — Offline HTML5 Remittance Studio + Chrome/Firefox MV3 + CLI · Free browser viewer: **[era835viewer.com](https://era835viewer.com/)** · All bundles: **[ko-fi.com/1tanany/shop](https://ko-fi.com/1tanany/shop)**

---

## Live Stateless Demo Endpoint (HTTP JSON-RPC 2.0)

> **Privacy boundary**: The hosted endpoint is strictly stateless (zero database, zero payload logging, read-only container, claim IDs auto-masked). Send **synthetic or de-identified** X12 835 test payloads to the public demo; for real clinic PHI, run the **100% local `stdio` server** included in this repository so zero bytes ever leave your machine.

- **Endpoint**: `https://api.any1tan.com/mcp/era835`
- **Health**: `https://api.any1tan.com/mcp/era835/health`

### Quick `curl` Test

```bash
# 1. List available MCP tools
curl -sS -X POST https://api.any1tan.com/mcp/era835 \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'

# 2. Parse a synthetic X12 835 remittance snippet
curl -sS -X POST https://api.any1tan.com/mcp/era835 \
  -H "Content-Type: application/json" \
  -d '{
    "jsonrpc": "2.0",
    "id": 2,
    "method": "tools/call",
    "params": {
      "name": "parse_x12_835_denials",
      "arguments": {
        "edi_text": "BPR*I*120.50*C~CLP*CLM001*1*250.00*120.50~CAS*CO*45*90.00~CAS*PR*1*39.50~"
      }
    }
  }'
```

---

## Local `stdio` Mode (100% Offline for Real Clinic Workflows)

Requires **Python 3.10+ only** (zero `pip` packages):

```bash
# Run built-in self-test
python3 era835_mcp_stdio.py --selftest
```

### Add to Claude Desktop / Cursor / Windsurf / T3 Code (`mcp.json`)

```json
{
  "mcpServers": {
    "era835-local": {
      "command": "python3",
      "args": ["/path/to/era835-mcp-server/era835_mcp_stdio.py"]
    }
  }
}
```

---

## Exposed Tools

| Tool | Description |
| --- | --- |
| `parse_x12_835_denials` | Parses `BPR`, `CLP`, and repeating `CAS` triplets from raw X12 835 (`~`-delimited) text into structured payment totals, masked claim IDs, and ranked CARC denial codes. |
| `explain_carc_rarc_code` | Looks up common X12 835 CARC adjustment codes (`CO-45`, `CO-16`, `CO-18`, `CO-22`, `CO-29`, `CO-50`, `CO-97`, `CO-109`, `CO-197`, `PR-1`, `PR-2`, `PR-3`, `PR-204`, `OA-23`). |

---

## Self-Host HTTP Server (Docker)

```bash
docker build -t era835-mcp-server .
docker run -d --name era835-mcp --read-only -p 8089:8089 era835-mcp-server
```

---

## Free Open-Source MCP vs Native Mac App (`ERA835Desk`)

| Workflow | `era835-mcp-server` (`MIT`) | Browser Workbench ([era835viewer.com](https://era835viewer.com/)) | **ERA835Desk for Mac** ([Mac App Store](https://apps.apple.com/us/app/era835desk-x12-835-inspector/id6841830911?mt=12)) |
| --- | --- | --- | --- |
| Parse `BPR`/`CLP`/`CAS` & CARC/RARC denials | Free (`stdio` + Streamable HTTP) | Free, 100% local browser memory + 1-click Payer Appeal Letter | Included (100% offline native macOS) |
| Default-ON PHI masking & balance check | Claim IDs masked | Interactive visual claim & SVC breakdown | Multi-file batch folder reconciliation |
| Export clinic CSV / Excel / PDF packets | JSON tool response | Single-file CSV/Excel export | **Unlimited batch CSV/Excel/print reports (`$29.99` once, 0 subscription)** |
| Download / Access | `python3 era835_mcp_stdio.py` | [era835viewer.com](https://era835viewer.com/) | [US Mac App Store](https://apps.apple.com/us/app/era835desk-x12-835-inspector/id6841830911?mt=12) · [Direct Notarized DMG](https://era835viewer.com/mac) |

## Related X12 277CA Claim Acknowledgment Tools & Technical Reference

- **[X12 277CA Claim Acknowledgment Viewer & Rejection Decoder](https://era835viewer.com/x12-277ca-claim-acknowledgment-viewer)** — Decode HIPAA `005010X214` `STC` A3/A7/A8 rejections locally in browser RAM with zero PHI upload.
- **[X12 277CA STC A3/A7/A8 Rejection Codes & Integer-Cent Batch Math (Gist)](https://gist.github.com/any1tan/a9c3aaa1b0acddcfb302768ceab99172)** — Worked `HL`/`TRN`/`STC`/`QTY`/`AMT` reconciliation reference.
- **[CMS-1500 Modifier & Place-of-Service Checker (Box 24D/24B)](https://era835viewer.com/cms-1500-modifier-pos-checker)** — Validate Box 24D CPT/HCPCS modifier sequencing (`25`, `59`, `XE/XS/XP/XU`, `50`, `TC/26`, `95`, `GT`, `GY`, `GZ`, `KX`) and Medicare/Commercial Telehealth `POS 10` vs `POS 02` rules locally in browser RAM with zero PHI upload.
- **[CMS-1500 Box 24D Modifier Sequencing & Telehealth POS 10 vs 02 Guide (Gist)](https://gist.github.com/any1tan/adc900af5d24af5acb4eef839ab3ddbc)** — Payment-first `SV101-3`..`SV101-6` matrix, Medicare `POS 10` vs `POS 02` reimbursement rules, `CO-4`/`CO-97`/`CO-58`/`CO-16` prevention, and Python scrubber logic.

- **[X12 271 Eligibility & Jan Deductible Patient Cost Estimator](https://era835viewer.com/x12-271-eligibility-benefit-viewer-and-patient-cost-estimator)** — Decode HIPAA `005010X279A1` `271` `EB` segments (`1/6/C/A/B/G`, `IND`/`FAM`, `EB06` `23` vs `29`) and `AAA` rejection codes (`42/72/73/75`), and compute cent-exact BigInt January deductible-reset upfront patient collect & expected `835 CLP04` remittance locally with zero PHI upload.
- **[HIPAA X12 271 EB Segment Decoding & January Deductible Waterfall Math (Gist)](https://gist.github.com/any1tan/12e8e5d872c54ba05c8ca0c287c82703)** — Worked `005010X279A1` `EB`/`AAA` precedence rules, BigInt waterfall & OOP-max stop-loss cap math, and zero-dependency Python 3 verifier.

- **[X12 837P Claim Scrubber & CMS NPI Luhn-80840 Validator](https://era835viewer.com/x12-837p-claim-scrubber-and-npi-validator)** — Pre-screen HIPAA `005010X222A1` `837P` professional claims locally in browser RAM (`80840`-prefix Mod-10 NPI Luhn across Loops `2010AA`/`2010AB`/`2310A`/`2310B`, cent-exact `CLM02 == sum(SV102)` & `SE01` auto-repair, `2300 HI` ICD-10 decimal-dot scrub, `2400 SV107` pointer bounds `1..12`, and `POS 02/10` vs Telehealth `95/GT` checks).
- **[ASC X12N 005010X222A1 837P Claim Scrubber & ISO/IEC 7812 Luhn-80840 NPI Spec (Gist)](https://gist.github.com/any1tan/c5e299b59dc6021f2d7890a689415044)** — Worked `80840` constant (`24`) proof, clearinghouse edit matrix, and zero-dependency Python 3 verifier.
- **[835 PLB Adjustment Calculator](https://era835viewer.com/835-plb-adjustment-calculator)** & **[ERA 835 PLB Recoupment Sign Math, `BPR03='D'` Debits & 6-Row EFT Calendar Spec (Gist)](https://gist.github.com/any1tan/a5a1ee30d957f2e04b12659279a3ebcb)** — Signed `BPR02 == sum(CLP04) - sum(PLB)` penny-balance accounting (`WO` recoupment vs negative `L6` interest), `BPR03='D'` reversals, and dynamic 4/5/6-row monthly EFT grids (explicit January 2027 5th-Friday & Row-6 verification).

## License

[MIT](LICENSE)
