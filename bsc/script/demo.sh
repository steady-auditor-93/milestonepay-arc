#!/usr/bin/env bash
# MilestonePay BSC demo: deploy MockFET + MilestoneEscrowBSC and run the full
# pay-on-acceptance flow (fund -> proof -> approve -> withdraw), plus the
# auto-release and refund paths.
#
# Usage:
#   RPC_URL=<rpc> PAYER_KEY=<hex> WORKER_KEY=<hex> bash script/demo.sh
#
# Local rehearsal (Anvil):
#   anvil --port 18545 &
#   RPC_URL=http://127.0.0.1:18545 \
#   PAYER_KEY=0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80 \
#   WORKER_KEY=0x59c6995e998f97a5a0044966f0945389dc9e86dae88c7a8412f4603b6b78690d \
#   bash script/demo.sh
#
# BSC testnet (chainId 97): fund PAYER_KEY address with tBNB from
# https://testnet.bnbchain.org/faucet-smart first, then:
#   RPC_URL=https://data-seed-prebsc-1-s1.binance.org:8545/ \
#   PAYER_KEY=<deployer key> WORKER_KEY=<worker key> bash script/demo.sh
set -euo pipefail
export PATH="$HOME/.foundry/bin:$PATH"
RPC="${RPC_URL:?set RPC_URL}"
PK="${PAYER_KEY:?set PAYER_KEY}"
WK="${WORKER_KEY:?set WORKER_KEY}"
cd "$(dirname "$0")/.."

PAYER=$(cast wallet address --private-key "$PK")
WORKER=$(cast wallet address --private-key "$WK")
echo "payer=$PAYER worker=$WORKER rpc=$RPC chain=$(cast chain-id --rpc-url "$RPC")"

echo "== deploy MockFET"
MOCK=$(forge create src/MockFET.sol:MockFET --rpc-url "$RPC" --private-key "$PK" --broadcast --json | python3 -c "import json,sys; print(json.load(sys.stdin)['deployedTo'])")
echo "MockFET=$MOCK"

echo "== deploy MilestoneEscrowBSC"
ESCROW=$(forge create src/MilestoneEscrowBSC.sol:MilestoneEscrowBSC --rpc-url "$RPC" --private-key "$PK" --broadcast --json --constructor-args "$MOCK" | python3 -c "import json,sys; print(json.load(sys.stdin)['deployedTo'])")
echo "MilestoneEscrowBSC=$ESCROW"

AMOUNT=1500000000000000000000  # 1500 mFET (18 decimals)
echo "== mint 10000 mFET to payer"
cast send "$MOCK" "mint(address,uint256)" "$PAYER" 10000000000000000000000 --rpc-url "$RPC" --private-key "$PK" --json | python3 -c "import json,sys; print('mint tx', json.load(sys.stdin)['transactionHash'])"
cast send "$MOCK" "approve(address,uint256)" "$ESCROW" 10000000000000000000000 --rpc-url "$RPC" --private-key "$PK" --json > /dev/null

NOW=$(cast block latest --rpc-url "$RPC" --json | python3 -c "import json,sys; print(int(json.load(sys.stdin)['timestamp'],16))")
DEADLINE=$((NOW + 86400))

echo "== escrow 0: create (1500 mFET) -> proof -> approve -> withdraw"
cast send "$ESCROW" "createEscrow(address,uint256,uint64,uint64,uint64)" "$WORKER" $AMOUNT $DEADLINE 3600 3600 --rpc-url "$RPC" --private-key "$PK" --json | python3 -c "import json,sys; print('create tx', json.load(sys.stdin)['transactionHash'])"
PROOF=$(cast keccak "deliverable:agent-report-v1")
cast send "$ESCROW" "submitProof(uint256,bytes32)" 0 "$PROOF" --rpc-url "$RPC" --private-key "$WK" --json | python3 -c "import json,sys; print('proof tx', json.load(sys.stdin)['transactionHash'])"
cast send "$ESCROW" "approveRelease(uint256)" 0 --rpc-url "$RPC" --private-key "$PK" --json | python3 -c "import json,sys; print('approve tx', json.load(sys.stdin)['transactionHash'])"
cast send "$ESCROW" "withdraw()" --rpc-url "$RPC" --private-key "$WK" --json | python3 -c "import json,sys; print('withdraw tx', json.load(sys.stdin)['transactionHash'])"
echo "worker mFET balance: $(cast call "$MOCK" 'balanceOf(address)(uint256)' "$WORKER" --rpc-url "$RPC")"

echo "== escrow 1: create -> proof -> auto-release after review window"
cast send "$ESCROW" "createEscrow(address,uint256,uint64,uint64,uint64)" "$WORKER" $AMOUNT $DEADLINE 5 3600 --rpc-url "$RPC" --private-key "$PK" --json | python3 -c "import json,sys; print('create tx', json.load(sys.stdin)['transactionHash'])"
cast send "$ESCROW" "submitProof(uint256,bytes32)" 1 "$PROOF" --rpc-url "$RPC" --private-key "$WK" --json > /dev/null
sleep 7
cast send "$ESCROW" "autoRelease(uint256)" 1 --rpc-url "$RPC" --private-key "$WK" --json | python3 -c "import json,sys; print('autoRelease tx', json.load(sys.stdin)['transactionHash'])"
cast send "$ESCROW" "withdraw()" --rpc-url "$RPC" --private-key "$WK" --json > /dev/null
echo "worker mFET balance: $(cast call "$MOCK" 'balanceOf(address)(uint256)' "$WORKER" --rpc-url "$RPC")"

echo "== escrow 2: create -> no proof -> refund after deadline+grace"
cast send "$ESCROW" "createEscrow(address,uint256,uint64,uint64,uint64)" "$WORKER" $AMOUNT $((NOW + 5)) 3600 5 --rpc-url "$RPC" --private-key "$PK" --json | python3 -c "import json,sys; print('create tx', json.load(sys.stdin)['transactionHash'])"
sleep 12
cast send "$ESCROW" "refundExpired(uint256)" 2 --rpc-url "$RPC" --private-key "$PK" --json | python3 -c "import json,sys; print('refund tx', json.load(sys.stdin)['transactionHash'])"
cast send "$ESCROW" "withdraw()" --rpc-url "$RPC" --private-key "$PK" --json > /dev/null
echo "payer mFET balance: $(cast call "$MOCK" 'balanceOf(address)(uint256)' "$PAYER" --rpc-url "$RPC")"

echo "== receipt chain"
echo "receiptCount: $(cast call "$ESCROW" 'receiptCount()(uint256)' --rpc-url "$RPC")"
echo "receiptHead:  $(cast call "$ESCROW" 'receiptHead()(bytes32)' --rpc-url "$RPC")"
echo "DEMO_OK mock=$MOCK escrow=$ESCROW"
