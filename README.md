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
in `bsc/logs/mcp-test2.log`). **BSC testnet (chain 97) deployment is live**
(2026-12-21), full demo run in `bsc/logs/bsc-testnet-demo.log`:

- MockFET: `0xC2aE99616d187631D203A80BF0549c7744797F49`
- MilestoneEscrowBSC: `0x86FD503e54875a92684Ec0656180E72e01d3C4a2`
- Mint 10,000 mFET to payer:
  https://testnet.bscscan.com/tx/0xfb60ef2fdbd269764bb5b82ccd3319937b98698484de0b3ae9fcc7bc8234e70c
- Escrow 0 (create → proof → approve → withdraw): create
  https://testnet.bscscan.com/tx/0x94b42b488582f8f60874305b8b92044a47cbeb1f72d1f50ab875b3db44e01579,
  proof https://testnet.bscscan.com/tx/0x21024006b52efd321c884d398ca9ba023d69ed2c9787a53f5f1466c1e1d519fc,
  approve https://testnet.bscscan.com/tx/0x15c35aa5cb8a49b778d12baf60801cdfdac158d168ef05242cafb54dc8474dd8,
  withdraw https://testnet.bscscan.com/tx/0xd1ae436362984244768bf3095a9c94d708107415d8a98b419241bcc2ea564313
- Escrow 1 (auto-release after review window): create
  https://testnet.bscscan.com/tx/0xd0464174ce3c16a8f4d5cfabf86d1a23933d8777b7fd00c84c293c96792ffda9,
  autoRelease https://testnet.bscscan.com/tx/0x28e2b3a7de217b4f5d2bf885a181b59fe82724797308c9fb846cd4d0d83c7d60
- Escrow 2 (refund after deadline+grace): create
  https://testnet.bscscan.com/tx/0x08b5d479bea9e692234cd90f21e9eaeb9c280e27305843d4e6583c7c5633686c,
  refund https://testnet.bscscan.com/tx/0xc44408ecf4fec3677cad43ee678d7300a13e3dcf618b9aa3edeee014c1e5650d
- Receipt chain: 6 receipts, head
  `0x5a9bc78364be27bf7ab537a79afac48587363bc51ac6b1559515de1227c70c0e`;
  worker ended with 3,000 mFET (two releases), payer refunded 1,500 mFET.

## Honest status
Solo founder; no users, no revenue, no partnerships yet for MilestonePay
itself. The Arc payment core is demonstrable today (above); the full escrow
contract deployment on Arc Testnet is grant Milestone 1.

Contact: steady-auditor-93 · 1031837372@qq.com
Payout (USDC): `0x3AA4Fe1DA5Df8EECeb15a345f34C84C4b75B4F62`
