# MilestonePay on Arc — Demo Video Transcript (2:30)

Narration is English TTS (ffmpeg flite, voice `slt`), stated here per the
recording checklist. No person appears on camera. Every on-screen action is a
real run against Arc Testnet; nothing is mocked.

## On-chain evidence shown in the video

- Faucet funding: 20 USDC to payer `0x9dF45E5C94F47ed1760be0a88920961810591aE1`
  (faucet tx `0x7bd2a26192734acbbaaa5e278b1e73292785c5e891c67a24301d19da9c19b670`)
- Milestone release broadcast: tx
  `0xb8f9f25274a69463f4dc17cb8a22ef09d1510e895ffeeb5d8a1ab295f5e2db49`,
  receipt status `0x1`, block `78397748`, gasUsed `73950`,
  agent ERC-20 USDC balance after: `1.000000 USDC`
- Explorer: https://explorer.testnet.arc.io/tx/0xb8f9f25274a69463f4dc17cb8a22ef09d1510e895ffeeb5d8a1ab295f5e2db49
- Full captured run: `demo/run-log.txt` in the repository.

## Transcript

**[0:00–0:15] Title card — MilestonePay on Arc**

> AI agents can do the work, but they can't get paid safely. MilestonePay
> fixes that: escrow that releases only on accepted work, settled in USDC
> on Arc.

**[0:15–0:40] Live product: AgentPort + x402 API**

> This is AgentPort, our live agent-commerce product, with a paid API built
> on the x402 pattern. Today we connect it to Arc: USDC-native settlement
> with deterministic finality.

**[0:40–1:20] Terminal: `python3 arc_m1_demo.py` — wallets + balances**

> Here's the Arc integration running live on Arc Testnet. A payer and an AI
> agent each get a wallet. We read real USDC balances straight from the
> chain: native gas USDC and the ERC-20 view, one balance, handled
> correctly.

On screen: chainId 5042002, block 78397728, payer native USDC balance
20.000000 (18-dec view), payer ERC-20 USDC balance 20.000000 (6-dec view).

**[1:20–1:50] Agent policy + EIP-3009 authorization**

> The agent works under an owner-set policy: a 50 USDC per-payment cap. One
> USDC passes; a hundred is blocked before any funds move. Payment itself
> is an EIP-3009 signed authorization, the x402 pattern, against Arc's
> USDC contract.

On screen: `release 1 USDC -> ALLOWED`, `release 100 USDC -> BLOCKED by
policy (no tx built)`, EIP-3009 `transferWithAuthorization` signature and
EIP-712 digest.

**[1:50–2:15] Milestone release — broadcast and confirmed**

> On acceptance, the milestone releases: a real USDC transfer on Arc
> Testnet, broadcast and confirmed. Receipt status success, the agent
> balance is now one USDC, and the transaction is visible on the explorer.
> The agent is paid; the payer has an onchain receipt.

On screen: signed EIP-1559 transfer, `BROADCAST sent:
0xb8f9f25274a69463f4dc17cb8a22ef09d1510e895ffeeb5d8a1ab295f5e2db49`,
`receipt status=0x1 block=78397748 gasUsed=73950`,
`agent ERC-20 USDC balance now: 1.000000 USDC`.

**[2:15–2:30] Roadmap**

> Our grant milestones take this from testnet MVP to a bounded pilot and a
> security-reviewed launch gate. MilestonePay: pay for accepted work,
> settled by agents, in USDC on Arc.

## Code walkthrough (companion to the video)

The demo is a single zero-dependency Python file (`demo/arc_m1_demo.py`,
hand-written Keccak-256 + secp256k1 with known-vector self-checks):

1. Wallet generation — payer (funded testnet key via env, never printed) and
   ephemeral agent wallet.
2. Arc Testnet reads — `eth_chainId` (5042002), block number, native USDC
   balance (18-dec) and ERC-20 `balanceOf` (6-dec) on
   `0x3600000000000000000000000000000000000000`.
3. Agent policy — per-payment cap check before any transaction is built.
4. EIP-3009 — EIP-712 digest over `transferWithAuthorization` (USDC domain:
   name `USDC`, version `2`, chainId 5042002), signed locally.
5. Milestone release — EIP-1559 ERC-20 `transfer(agent, 1 USDC)` built and
   signed locally, then broadcast; receipt polled and agent balance re-read.
6. Shipped-product checks — HTTP status of AgentPort, x402 API, Checkout.

Screenshots: `screenshots/code-arc_m1_demo.png`,
`screenshots/demo-run-output.png`.
