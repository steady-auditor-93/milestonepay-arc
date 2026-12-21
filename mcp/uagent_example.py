"""MilestonePay uAgent example (Fetch.ai / Agentverse).

Shows the integration shape: a buyer uAgent receives a task request,
creates a MilestonePay escrow on BSC for a worker agent, and releases
payment when the worker submits a deliverable hash. Chain calls reuse the
same tool functions as the MCP server (server.py) so one codebase serves
both MCP clients and uAgents.

Requires: pip install uagents  (example only; not run in this repo's demo)
Config:   same env vars as server.py (RPC_URL, ESCROW_ADDRESS,
          TOKEN_ADDRESS, PAYER_KEY, WORKER_KEY) + UAGENT_SEED.
"""

import os
import time

from uagents import Agent, Context, Model

import server as mp  # MCP tool functions, reused directly


class TaskRequest(Model):
    worker_address: str
    amount_fet: float
    task: str


class ProofNotice(Model):
    escrow_id: int
    deliverable_hash: str


agent = Agent(name="milestonepay-buyer", seed=os.environ.get("UAGENT_SEED", "milestonepay-demo-seed"))


@agent.on_message(model=TaskRequest)
async def hire(ctx: Context, sender: str, msg: TaskRequest):
    result = mp.tool_create_escrow(
        {
            "worker": msg.worker_address,
            "amount_fet": msg.amount_fet,
            "deadline_unix": int(time.time()) + 86400,
            "review_window_secs": 3600,
            "grace_secs": 3600,
        }
    )
    ctx.logger.info(f"escrow created: {result}")
    await ctx.send(sender, ProofNotice(escrow_id=result["escrow_id"], deliverable_hash=""))


@agent.on_message(model=ProofNotice)
async def on_proof(ctx: Context, sender: str, msg: ProofNotice):
    status = mp.tool_status({"escrow_id": msg.escrow_id})
    if status["state"] == "Submitted":
        released = mp.tool_release({"escrow_id": msg.escrow_id, "mode": "approve"})
        ctx.logger.info(f"released: {released}")


if __name__ == "__main__":
    agent.run()
