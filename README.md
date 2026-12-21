# MilestonePay on Arc

Milestone-based escrow payments with AI-agent settlement in USDC on Arc:
a payer locks USDC against a defined deliverable, an AI agent (or human
counterparty) delivers, and funds release on verified acceptance — with
programmable spending limits for agent-initiated payments.

Circle Developer Grants application materials ($15,000 USDC, 3 milestones).

## Live products this builds on
- AgentPort: https://steady-auditor-93.github.io/agentport/
- x402 paid API: https://steady-x402-api.1031837372.workers.dev
- Checkout: https://steady-checkout.1031837372.workers.dev

## Arc integration demo (runnable today)
`demo/arc_m1_demo.py` — zero-dependency Python demo against Arc Testnet
(chainId 5042002): USDC balance reads (native + ERC-20), agent policy
enforcement (1 USDC allowed / 100 USDC blocked at a 50 USDC cap), EIP-3009
`transferWithAuthorization` signing, and a milestone-release USDC transfer
**broadcast and confirmed on Arc Testnet**:

- Release tx: https://explorer.testnet.arc.io/tx/0xb8f9f25274a69463f4dc17cb8a22ef09d1510e895ffeeb5d8a1ab295f5e2db49
  (receipt status 0x1, block 78397748, agent balance after: 1 USDC)
- Faucet funding tx: `0x7bd2a26192734acbbaaa5e278b1e73292785c5e891c67a24301d19da9c19b670`
- Full captured run: `demo/run-log.txt`

## Application assets
- `transcript.md` — demo video transcript + code walkthrough
- `deck.pdf` — investor deck (9 pages)
- `screenshots/` — demo code and run-output screenshots
- Demo video (2:30, EN narration + subtitles): see Releases / `video.mp4`

## BNB Chain / FET edition (Agent Launch)
`bsc/` — `MilestoneEscrowBSC.sol`: pay-on-acceptance milestone escrow settled
in an 18-decimal BEP-20 (FET on BSC). Payer locks FET against a deliverable
hash; worker submits proof; release on payer approval or auto-release after
the review window (silence is consent); refund after deadline + grace if no
proof. Pull payments + hash-chained receipts. `MockFET.sol` is the testnet
demo token. `bsc/script/demo.sh` deploys both and runs fund → proof →
approve → withdraw plus auto-release and refund paths.

`mcp/` — MCP server exposing the escrow as agent tools (`create_escrow`,
`submit_proof`, `release`, `withdraw`, `status`) over stdio JSON-RPC, plus a
Fetch.ai uAgent integration example. See `mcp/README.md`.

Status: contracts compile (solc 0.8.24); full flow rehearsed end-to-end on a
local EVM with the exact demo script (`bsc/logs/anvil-demo.log`, MCP session
in `bsc/logs/mcp-test2.log`). BSC testnet deployment uses the same script;
tx hashes will be added here once broadcast.

## Honest status
Solo founder; no users, no revenue, no partnerships yet for MilestonePay
itself. The Arc payment core is demonstrable today (above); the full escrow
contract deployment on Arc Testnet is grant Milestone 1.

Contact: steady-auditor-93 · 1031837372@qq.com
Payout (USDC): `0x3AA4Fe1DA5Df8EECeb15a345f34C84C4b75B4F62`
