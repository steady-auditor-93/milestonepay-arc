#!/usr/bin/env python3
"""MilestonePay MCP server — pay-on-acceptance escrow tools for AI agents.

A minimal Model Context Protocol (MCP) server over stdio (newline-delimited
JSON-RPC 2.0, standard library only) that exposes MilestoneEscrowBSC
operations as agent tools:

  - create_escrow : payer locks FET against a deliverable for a worker agent
  - submit_proof  : worker submits a deliverable hash as proof of delivery
  - release       : payer approves, or anyone auto-releases after the
                    review window (silence is consent)
  - withdraw      : pull-payment withdrawal of released/refunded funds
  - status        : read escrow state + receipt-chain head

Chain access goes through the Foundry `cast` CLI (must be on PATH or set
CAST_BIN). Configuration via environment:

  RPC_URL          EVM JSON-RPC endpoint (e.g. BSC testnet)
  ESCROW_ADDRESS   deployed MilestoneEscrowBSC address
  TOKEN_ADDRESS    BEP-20 token address (FET on BSC mainnet/testnet mock)
  PAYER_KEY        private key of the payer account (create/approve/refund)
  WORKER_KEY       private key of the worker account (submit_proof/withdraw)

Keys are read from the environment only and are never logged. Run this
server with testnet keys for demos; on mainnet, keep keys in your agent
runtime's secret store.
"""

import json
import os
import subprocess
import sys

CAST = os.environ.get("CAST_BIN", "cast")
RPC = os.environ.get("RPC_URL", "")
ESCROW = os.environ.get("ESCROW_ADDRESS", "")
TOKEN = os.environ.get("TOKEN_ADDRESS", "")
PAYER_KEY = os.environ.get("PAYER_KEY", "")
WORKER_KEY = os.environ.get("WORKER_KEY", "")

PROTOCOL_VERSION = "2024-11-05"


def cast(*args, key=None, rpc=True):
    cmd = [CAST, *args]
    if rpc:
        cmd += ["--rpc-url", RPC]
    if key:
        cmd += ["--private-key", key]
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if out.returncode != 0:
        raise RuntimeError(f"cast failed: {out.stderr.strip()[:400]}")
    return out.stdout.strip()


def cast_send(sig, *args, key):
    raw = cast("send", ESCROW, sig, *[str(a) for a in args], "--json", key=key)
    receipt = json.loads(raw)
    return receipt["transactionHash"]


def tool_create_escrow(a):
    worker = a["worker"]
    amount = int(float(a["amount_fet"]) * 10**18)
    deadline = int(a["deadline_unix"])
    review = int(a.get("review_window_secs", 3600))
    grace = int(a.get("grace_secs", 3600))
    approve_tx = cast(
        "send", TOKEN, "approve(address,uint256)", ESCROW, str(amount),
        "--json", key=PAYER_KEY,
    )
    tx = cast_send(
        "createEscrow(address,uint256,uint64,uint64,uint64)",
        worker, amount, deadline, review, grace, key=PAYER_KEY,
    )
    count = cast("call", ESCROW, "escrowCount()(uint256)")
    return {
        "escrow_id": int(count.split()[0]) - 1,
        "create_tx": tx,
        "approve_tx": json.loads(approve_tx)["transactionHash"],
        "amount_fet": a["amount_fet"],
        "worker": worker,
    }


def tool_submit_proof(a):
    escrow_id = int(a["escrow_id"])
    if a.get("deliverable_hash"):
        proof = a["deliverable_hash"]
    else:
        proof = cast("keccak", a["deliverable_text"], rpc=False)
    tx = cast_send("submitProof(uint256,bytes32)", escrow_id, proof, key=WORKER_KEY)
    return {"escrow_id": escrow_id, "deliverable_hash": proof, "tx": tx}


def tool_release(a):
    escrow_id = int(a["escrow_id"])
    mode = a.get("mode", "approve")
    if mode == "auto":
        tx = cast_send("autoRelease(uint256)", escrow_id, key=WORKER_KEY or PAYER_KEY)
    else:
        tx = cast_send("approveRelease(uint256)", escrow_id, key=PAYER_KEY)
    return {"escrow_id": escrow_id, "mode": mode, "tx": tx}


def tool_withdraw(a):
    role = a.get("role", "worker")
    key = WORKER_KEY if role == "worker" else PAYER_KEY
    tx = cast_send("withdraw()", key=key)
    addr = cast("wallet", "address", "--private-key", key, rpc=False)
    bal = cast("call", TOKEN, "balanceOf(address)(uint256)", addr)
    return {"role": role, "address": addr, "tx": tx, "token_balance_raw": bal.split()[0]}


def tool_status(a):
    escrow_id = int(a["escrow_id"])
    raw = cast(
        "call", ESCROW,
        "getEscrow(uint256)(address,address,uint256,uint64,uint64,uint64,uint64,bytes32,uint8)",
        str(escrow_id),
    )
    fields = [ln.split()[0] for ln in raw.splitlines() if ln.strip()]
    states = ["Funded", "Submitted", "Released", "Refunded"]
    head = cast("call", ESCROW, "receiptHead()(bytes32)")
    count = cast("call", ESCROW, "receiptCount()(uint256)")
    return {
        "escrow_id": escrow_id,
        "payer": fields[0],
        "worker": fields[1],
        "amount_raw": fields[2],
        "deadline": int(fields[3]),
        "review_window_secs": int(fields[4]),
        "grace_secs": int(fields[5]),
        "submitted_at": int(fields[6]),
        "deliverable_hash": fields[7],
        "state": states[int(fields[8])],
        "receipt_head": head.split()[0],
        "receipt_count": int(count.split()[0]),
    }


TOOLS = [
    {
        "name": "create_escrow",
        "description": "Lock FET in a pay-on-acceptance escrow for a worker agent. Funds release when the payer approves the worker's proof, or automatically after the review window.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "worker": {"type": "string", "description": "Worker (agent) BSC address"},
                "amount_fet": {"type": "number", "description": "Amount in FET (18-decimal token)"},
                "deadline_unix": {"type": "integer", "description": "Unix time by which proof must be submitted"},
                "review_window_secs": {"type": "integer", "description": "Seconds the payer has to approve after proof (default 3600)"},
                "grace_secs": {"type": "integer", "description": "Seconds after deadline before payer may reclaim (default 3600)"},
            },
            "required": ["worker", "amount_fet", "deadline_unix"],
        },
        "fn": tool_create_escrow,
    },
    {
        "name": "submit_proof",
        "description": "Submit a deliverable hash (or raw deliverable text, hashed for you) as proof of delivery for an escrow.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "escrow_id": {"type": "integer"},
                "deliverable_hash": {"type": "string", "description": "0x-prefixed bytes32 hash of the deliverable"},
                "deliverable_text": {"type": "string", "description": "Deliverable text; hashed with keccak256 if no hash given"},
            },
            "required": ["escrow_id"],
        },
        "fn": tool_submit_proof,
    },
    {
        "name": "release",
        "description": "Release escrowed funds to the worker: mode=approve (payer approval) or mode=auto (after the review window, silence is consent).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "escrow_id": {"type": "integer"},
                "mode": {"type": "string", "enum": ["approve", "auto"]},
            },
            "required": ["escrow_id"],
        },
        "fn": tool_release,
    },
    {
        "name": "withdraw",
        "description": "Withdraw released or refunded funds (pull payment) for the worker or payer account.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "role": {"type": "string", "enum": ["worker", "payer"]},
            },
        },
        "fn": tool_withdraw,
    },
    {
        "name": "status",
        "description": "Read an escrow's state (Funded/Submitted/Released/Refunded), amounts, deadlines, deliverable hash, and the receipt-chain head.",
        "inputSchema": {
            "type": "object",
            "properties": {"escrow_id": {"type": "integer"}},
            "required": ["escrow_id"],
        },
        "fn": tool_status,
    },
]
TOOL_MAP = {t["name"]: t for t in TOOLS}


def send(obj):
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()


def handle(msg):
    method = msg.get("method", "")
    mid = msg.get("id")
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": mid,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "milestonepay-mcp", "version": "0.1.0"},
            },
        }
    if method == "notifications/initialized":
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": mid, "result": {}}
    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": mid,
            "result": {
                "tools": [
                    {k: t[k] for k in ("name", "description", "inputSchema")}
                    for t in TOOLS
                ]
            },
        }
    if method == "tools/call":
        params = msg.get("params", {})
        name = params.get("name", "")
        args = params.get("arguments", {}) or {}
        tool = TOOL_MAP.get(name)
        if tool is None:
            return {
                "jsonrpc": "2.0",
                "id": mid,
                "error": {"code": -32602, "message": f"unknown tool {name}"},
            }
        try:
            result = tool["fn"](args)
            return {
                "jsonrpc": "2.0",
                "id": mid,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(result, indent=2)}],
                    "isError": False,
                },
            }
        except Exception as e:  # surface as tool error, keep server alive
            return {
                "jsonrpc": "2.0",
                "id": mid,
                "result": {
                    "content": [{"type": "text", "text": f"error: {e}"}],
                    "isError": True,
                },
            }
    if mid is not None:
        return {
            "jsonrpc": "2.0",
            "id": mid,
            "error": {"code": -32601, "message": f"method not found: {method}"},
        }
    return None


def main():
    missing = [n for n, v in [("RPC_URL", RPC), ("ESCROW_ADDRESS", ESCROW), ("TOKEN_ADDRESS", TOKEN)] if not v]
    if missing:
        print(f"milestonepay-mcp: missing env {missing}", file=sys.stderr)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        resp = handle(msg)
        if resp is not None:
            send(resp)


if __name__ == "__main__":
    main()
