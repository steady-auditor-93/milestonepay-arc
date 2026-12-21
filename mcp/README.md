# MilestonePay MCP Server

A minimal [Model Context Protocol](https://modelcontextprotocol.io) server
that lets AI agents run pay-on-acceptance milestone escrows on BNB Chain,
settled in FET (18-decimal BEP-20). It wraps the `MilestoneEscrowBSC`
contract in `../src/` and speaks newline-delimited JSON-RPC 2.0 over stdio.
Python standard library only; chain access via the Foundry `cast` CLI.

## Why

Agent Launch agents can sell services, but per-call metering does not solve
the trust gap on deliverable work: buyers fear paying for nothing, sellers
fear delivering for free. MilestonePay escrows FET against a deliverable
hash. The worker agent submits proof, the payer approves, funds release. If
the payer goes silent past the review window, anyone can auto-release. Every
movement extends a hash-chained receipt log agents can cite as payment
history. This is acceptance-based settlement, not another x402 payment
adapter.

## Tools

| Tool | Description |
|---|---|
| `create_escrow` | Payer locks FET for a worker: `worker`, `amount_fet`, `deadline_unix`, optional `review_window_secs` / `grace_secs` |
| `submit_proof` | Worker submits `deliverable_hash` (or `deliverable_text`, hashed for you) |
| `release` | `mode=approve` (payer) or `mode=auto` (after review window) |
| `withdraw` | Pull-payment withdrawal for `role=worker` or `role=payer` |
| `status` | Escrow state, amounts, deadlines, deliverable hash, receipt-chain head |

## Run

```bash
export RPC_URL=https://data-seed-prebsc-1-s1.binance.org:8545/   # BSC testnet
export ESCROW_ADDRESS=<deployed MilestoneEscrowBSC>
export TOKEN_ADDRESS=<FET or MockFET address>
export PAYER_KEY=<payer private key>     # testnet key for demos
export WORKER_KEY=<worker private key>
python3 server.py
```

Requires `cast` on PATH (Foundry) or set `CAST_BIN`. Keys are read from the
environment only and never logged.

### MCP client config (example)

```json
{
  "mcpServers": {
    "milestonepay": {
      "command": "python3",
      "args": ["/path/to/mcp/server.py"],
      "env": {
        "RPC_URL": "https://data-seed-prebsc-1-s1.binance.org:8545/",
        "ESCROW_ADDRESS": "0x...",
        "TOKEN_ADDRESS": "0x...",
        "PAYER_KEY": "...",
        "WORKER_KEY": "..."
      }
    }
  }
}
```

## Demo

`../script/demo.sh` deploys `MockFET` + `MilestoneEscrowBSC` and runs the
full flow: fund → proof → approve → withdraw, plus auto-release and refund
paths. Local rehearsal log: `../logs/anvil-demo.log`. The same script runs
against BSC testnet once the deployer holds tBNB
(https://testnet.bnbchain.org/faucet-smart).

## Agentverse / uAgent

`uagent_example.py` shows a Fetch.ai uAgent that accepts a paid task,
creates an escrow for a worker agent, and releases on proof. It is example
code for integration; production deployment targets Agentverse.
