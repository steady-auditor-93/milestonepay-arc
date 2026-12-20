# MilestonePay on Arc — M1 Demo

Self-written, zero-dependency Python demo of the Circle Arc integration that
MilestonePay's grant M1 delivers. It runs against **Arc Testnet** and proves
the payment core end to end: wallet generation, USDC balance reads, agent
policy enforcement, an EIP-3009 (x402-style) signed payment authorization,
and a locally signed EIP-1559 USDC transfer for milestone release.

## Run

```bash
python3 arc_m1_demo.py            # dry-run if the ephemeral wallet is unfunded
python3 arc_m1_demo.py --broadcast  # broadcasts only if balance covers it
```

Funded rerun (testnet-only key you control; never a real-funds key):

```bash
ARC_DEMO_PRIVKEY=<64-hex testnet-only key> python3 arc_m1_demo.py --broadcast
```

Get testnet USDC: https://faucet.circle.com → USDC → Arc Testnet → paste the
payer address printed by the script → "Send 20 USDC" (browser reCAPTCHA,
1 request per asset/network/address per 2h).

## What each step proves

| Step | Output | Why it matters for the grant |
|---|---|---|
| 1 | Ephemeral payer + agent wallets | Agent/human account separation; keys never leave memory |
| 2 | chainId 5042002, block, native + ERC-20 USDC balances | Live Arc Testnet integration, dual-decimal USDC handled correctly |
| 3 | Policy: 1 USDC allowed, 100 USDC blocked | Agent spending caps — core of the product |
| 4 | EIP-3009 `transferWithAuthorization` signature + deliverable hash | x402-style paid-API authorization, Arc USDC EIP-712 domain |
| 5 | Signed EIP-1559 USDC transfer + tx hash + explorer link | Milestone release transaction, ready to broadcast |
| 6 | Broadcast receipt **or** honest dry-run notice | No fabricated on-chain claims |
| 7 | HTTP status of AgentPort / x402 API / Checkout | Working product already shipped, M1 builds on it |

## Arc Testnet parameters (sources)

- Chain ID `5042002`, primary RPC `https://rpc.testnet.arc.io`, explorer
  `explorer.testnet.arc.io`, faucet `faucet.circle.com` —
  https://docs.arc.io/arc/references/rpc-endpoints
- USDC ERC-20 interface `0x3600000000000000000000000000000000000000`
  (6 decimals; native gas view 18 decimals, same balance) —
  https://docs.arc.io/arc/references/contract-addresses
- EIP-712 domain for Arc USDC EIP-3009: name `USDC`, version `2`,
  chainId `5042002` — https://docs.arc.io/integrate/relayers-and-paymasters/eip-3009-relayer

## Safety

Testnet only. Ephemeral keys are generated in memory, never printed, never
written to disk. `run-log.txt` in this folder is the captured evidence of an
actual run.
