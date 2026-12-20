#!/usr/bin/env python3
"""
MilestonePay on Arc — M1 demo (self-written, zero third-party deps).

What it demonstrates (Arc Testnet, chainId 5042002):
  1. Generate two ephemeral testnet wallets in memory (payer + AI agent).
     Private keys are NEVER printed or written to disk.
  2. Query Arc Testnet JSON-RPC: chainId, block number, native USDC balance,
     and ERC-20 USDC balanceOf at 0x3600000000000000000000000000000000000000.
  3. Agent-policy check: per-payment cap blocks an over-cap payment.
  4. Build + locally sign (a) an EIP-3009 transferWithAuthorization typed-data
     authorization (x402-style paid-API authorization) and (b) an EIP-1559
     ERC-20 USDC transfer transaction for milestone release.
  5. If the payer wallet holds testnet USDC, broadcast and wait for receipt.
     Otherwise run in honest DRY-RUN mode: everything is signed and hashed
     locally, nothing is claimed to be on-chain. Fund via https://faucet.circle.com
     (Arc Testnet, 20 USDC, reCAPTCHA in browser) and re-run with --broadcast.

Sources for chain parameters:
  - RPC endpoints / chain IDs / faucet: https://docs.arc.io/arc/references/rpc-endpoints
  - USDC ERC-20 address 0x3600...0000 (6 decimals): https://docs.arc.io/arc/references/contract-addresses
  - EIP-712 domain for Arc USDC (name=USDC, version=2, chainId=5042002):
    https://docs.arc.io/integrate/relayers-and-paymasters/eip-3009-relayer
"""
import hashlib, hmac, json, os, secrets, sys, time, urllib.request

RPC = os.environ.get("ARC_RPC", "https://rpc.testnet.arc.io")
CHAIN_ID = 5042002
USDC = "0x3600000000000000000000000000000000000000"
EXPLORER = "https://explorer.testnet.arc.io"
BROADCAST = "--broadcast" in sys.argv

# ---------- Keccak-256 (pure python, Keccak-f1600) ----------
_RC = [0x0000000000000001,0x0000000000008082,0x800000000000808a,0x8000000080008000,0x000000000000808b,0x0000000080000001,0x8000000080008081,0x8000000000008009,0x000000000000008a,0x0000000000000088,0x0000000080008009,0x000000008000000a,0x000000008000808b,0x800000000000008b,0x8000000000008089,0x8000000000008003,0x8000000000008002,0x8000000000000080,0x000000000000800a,0x800000008000000a,0x8000000080008081,0x8000000000008080,0x0000000080000001,0x8000000080008008]
_RHO = [0,1,62,28,27,36,44,6,55,20,3,10,43,25,39,41,45,15,21,8,18,2,61,56,14]
_MASK = (1<<64)-1
def _rol(x,n): return ((x<<n)|(x>>(64-n)))&_MASK if n else x
def _keccak_f(s):
    for rc in _RC:
        c=[s[x]^s[x+5]^s[x+10]^s[x+15]^s[x+20] for x in range(5)]
        d=[c[(x-1)%5]^_rol(c[(x+1)%5],1) for x in range(5)]
        for x in range(5):
            for y in range(5): s[x+5*y]^=d[x]
        b=[0]*25
        for x in range(5):
            for y in range(5): b[y+5*((2*x+3*y)%5)]=_rol(s[x+5*y],_RHO[x+5*y])
        for x in range(5):
            for y in range(5): s[x+5*y]=b[x+5*y]^((~b[(x+1)%5+5*y])&b[(x+2)%5+5*y])&_MASK
        s[0]^=rc
def keccak256(data: bytes) -> bytes:
    rate=136; s=[0]*25
    padded=bytearray(data); padded.append(0x01)
    while len(padded)%rate!=rate-1: padded.append(0x00)
    padded.append(0x80)
    for off in range(0,len(padded),rate):
        blk=padded[off:off+rate]
        for i in range(rate//8): s[i]^=int.from_bytes(blk[i*8:i*8+8],'little')
        _keccak_f(s)
    out=b''.join(s[i].to_bytes(8,'little') for i in range(4))
    return out[:32]

# ---------- secp256k1 ----------
P=0xfffffffffffffffffffffffffffffffffffffffffffffffffffffffefffffc2f
N=0xfffffffffffffffffffffffffffffffebaaedce6af48a03bbfd25e8cd0364141
G=(0x79be667ef9dcbbac55a06295ce870b07029bfcdb2dce28d959f2815b16f81798,
   0x483ada7726a3c4655da4fbfc0e1108a8fd17b448a68554199c47d08ffb10d4b8)
def _add(a,b):
    if a is None: return b
    if b is None: return a
    x1,y1=a; x2,y2=b
    if x1==x2 and (y1+y2)%P==0: return None
    if a==b: m=(3*x1*x1)*pow(2*y1,P-2,P)%P
    else: m=(y2-y1)*pow((x2-x1)%P,P-2,P)%P
    x3=(m*m-x1-x2)%P; return (x3,(m*(x1-x3)-y1)%P)
def _mul(k,pt=G):
    r=None
    while k:
        if k&1: r=_add(r,pt)
        pt=_add(pt,pt); k>>=1
    return r
def priv_to_addr(priv:int)->str:
    x,y=_mul(priv)
    pub=x.to_bytes(32,'big')+y.to_bytes(32,'big')
    h=keccak256(pub)[12:]
    # EIP-55 checksum
    hx=h.hex(); kh=keccak256(hx.encode()).hex()
    return "0x"+"".join(c.upper() if int(kh[i],16)>=8 else c for i,c in enumerate(hx))
def sign_hash(priv:int, h:bytes):
    z=int.from_bytes(h,'big')
    # RFC6979 deterministic k (HMAC-SHA256)
    bx=priv.to_bytes(32,'big')+(z%N).to_bytes(32,'big')
    v=b'\x01'*32; k=b'\x00'*32
    k=hmac.new(k, v+b'\x00'+bx, hashlib.sha256).digest()
    v=hmac.new(k, v, hashlib.sha256).digest()
    k=hmac.new(k, v+b'\x01'+bx, hashlib.sha256).digest()
    v=hmac.new(k, v, hashlib.sha256).digest()
    while True:
        v=hmac.new(k, v, hashlib.sha256).digest()
        cand=int.from_bytes(v,'big')
        if 1<=cand<N: break
        k=hmac.new(k, v+b'\x00', hashlib.sha256).digest()
        v=hmac.new(k, v, hashlib.sha256).digest()
    R=_mul(cand); r=R[0]%N
    s=(pow(cand,N-2,N)*(z+r*priv))%N
    recid=R[1]&1
    if s>N//2: s=N-s; recid^=1
    return r,s,recid

# ---------- RLP ----------
def rlp(x):
    if isinstance(x,int):
        if x==0: return rlp(b'')
        return rlp(x.to_bytes((x.bit_length()+7)//8,'big'))
    if isinstance(x,bytes):
        if len(x)==1 and x[0]<0x80: return x
        if len(x)<=55: return bytes([0x80+len(x)])+x
        lb=len(x).to_bytes((len(x).bit_length()+7)//8,'big')
        return bytes([0xb7+len(lb)])+lb+x
    payload=b''.join(rlp(i) for i in x)
    if len(payload)<=55: return bytes([0xc0+len(payload)])+payload
    lb=len(payload).to_bytes((len(payload).bit_length()+7)//8,'big')
    return bytes([0xf7+len(lb)])+lb+payload

# ---------- JSON-RPC ----------
RPC_FALLBACKS=[RPC,"https://rpc.blockdaemon.testnet.arc.io","https://rpc.drpc.testnet.arc.io","https://rpc.quicknode.testnet.arc.io"]
_active_rpc=[None]
def rpc(method, params):
    body=json.dumps({"jsonrpc":"2.0","id":1,"method":method,"params":params}).encode()
    last=None
    urls=[_active_rpc[0]] if _active_rpc[0] else RPC_FALLBACKS
    for url in urls:
        try:
            req=urllib.request.Request(url, data=body, headers={"Content-Type":"application/json","User-Agent":"Mozilla/5.0 MilestonePay-M1-demo","Accept":"application/json"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                out=json.loads(resp.read())
            if "error" in out: raise RuntimeError(f"{method} -> {out['error']}")
            _active_rpc[0]=url
            return out["result"]
        except Exception as e:
            last=e; _active_rpc[0]=None; continue
    raise RuntimeError(f"all RPC endpoints failed for {method}: {last}")

def erc20_balance(addr):
    data="0x70a08231"+"0"*24+addr[2:].lower()
    return int(rpc("eth_call",[{"to":USDC,"data":data},"latest"]),16)

def main():
    print("="*72)
    print("MilestonePay on Arc — M1 demo (Arc Testnet)")
    print(f"RPC: {RPC}  chainId(expected): {CHAIN_ID}  USDC(ERC-20): {USDC}")
    print("="*72)

    # 1. Ephemeral wallets (keys stay in memory only)
    _env = os.environ.get("ARC_DEMO_PRIVKEY")
    payer_priv = int(_env, 16) if _env else secrets.randbits(256) % (N-1) + 1
    agent_priv = secrets.randbits(256) % (N-1) + 1
    payer = priv_to_addr(payer_priv); agent = priv_to_addr(agent_priv)
    print(f"[1] Ephemeral wallets generated in memory (private keys never printed/stored)")
    print(f"    payer : {payer}")
    print(f"    agent : {agent}")

    # 2. Chain checks
    cid = int(rpc("eth_chainId",[]),16)
    blk = int(rpc("eth_blockNumber",[]),16)
    assert cid==CHAIN_ID, f"chainId mismatch {cid}"
    nat = int(rpc("eth_getBalance",[payer,"latest"]),16)
    erc = erc20_balance(payer)
    nonce = int(rpc("eth_getTransactionCount",[payer,"latest"]),16)
    gas_price = int(rpc("eth_gasPrice",[]),16)
    print(f"[2] Arc Testnet reachable: chainId={cid} block={blk}")
    print(f"    payer native USDC balance: {nat/1e18:.6f} USDC (18-dec view)")
    print(f"    payer ERC-20 USDC balance: {erc/1e6:.6f} USDC (6-dec view)")
    print(f"    payer nonce={nonce}  gasPrice={gas_price/1e9:.3f} gwei (denominated in USDC)")

    # 3. Agent policy check
    cap = 50_000_000  # 50 USDC per-payment cap (6-dec)
    amount = 1_000_000  # 1 USDC milestone release
    over = 100_000_000
    print(f"[3] Agent policy: per-payment cap = 50 USDC")
    print(f"    release 1 USDC   -> {'ALLOWED' if amount<=cap else 'BLOCKED'}")
    print(f"    release 100 USDC -> {'ALLOWED' if over<=cap else 'BLOCKED by policy (no tx built)'}")

    # 4. x402-style EIP-3009 authorization (offchain signed authorization)
    now=int(time.time()); valid_before=now+3600; nonce32=secrets.token_bytes(32)
    domain_typehash=keccak256(b"EIP712Domain(string name,string version,uint256 chainId,address verifyingContract)")
    domain_sep=keccak256(domain_typehash+keccak256(b"USDC")+keccak256(b"2")+CHAIN_ID.to_bytes(32,'big')+bytes.fromhex(USDC[2:]).rjust(32,b'\0'))
    twa_typehash=keccak256(b"TransferWithAuthorization(address from,address to,uint256 value,uint256 validAfter,uint256 validBefore,bytes32 nonce)")
    struct_hash=keccak256(twa_typehash+bytes.fromhex(payer[2:]).rjust(32,b'\0')+bytes.fromhex(agent[2:]).rjust(32,b'\0')+amount.to_bytes(32,'big')+(0).to_bytes(32,'big')+valid_before.to_bytes(32,'big')+nonce32)
    digest=keccak256(b"\x19\x01"+domain_sep+struct_hash)
    r,s,v=sign_hash(payer_priv, digest)
    print(f"[4] EIP-3009 transferWithAuthorization signed (x402-style paid-API authorization)")
    print(f"    from={payer} to(agent)={agent} value=1 USDC validBefore={valid_before}")
    print(f"    EIP-712 digest: 0x{digest.hex()}")
    print(f"    signature v={v+27} r=0x{r:064x} s=0x{s:064x}")
    print(f"    milestone deliverable hash (example): 0x{keccak256(b'MilestonePay demo deliverable v1').hex()}")

    # 5. EIP-1559 USDC transfer tx (milestone release)
    calldata=bytes.fromhex("a9059cbb")+bytes.fromhex(agent[2:]).rjust(32,b'\0')+amount.to_bytes(32,'big')
    max_fee=max(gas_price*2, 20_000_000_000); max_prio=min(gas_price, 2_000_000_000)
    tx=[CHAIN_ID, nonce, max_prio, max_fee, 100000, bytes.fromhex(USDC[2:]), 0, calldata, []]
    sighash=keccak256(b"\x02"+rlp(tx))
    r2,s2,y2=sign_hash(payer_priv, sighash)
    signed=b"\x02"+rlp(tx+[y2,r2,s2])
    txhash="0x"+keccak256(signed).hex()
    print(f"[5] EIP-1559 USDC transfer built & signed locally")
    print(f"    to={USDC} transfer(agent, 1 USDC) gasLimit=100000 maxFeePerGas={max_fee/1e9:.3f} gwei")
    print(f"    signed tx hash: {txhash}")
    print(f"    explorer (after broadcast): {EXPLORER}/tx/{txhash}")

    # 6. Broadcast or honest dry-run
    if BROADCAST and erc>=amount and nat>0:
        sent=rpc("eth_sendRawTransaction",["0x"+signed.hex()])
        print(f"[6] BROADCAST sent: {sent}")
        for _ in range(30):
            try:
                rc=rpc("eth_getTransactionReceipt",[sent])
            except Exception:
                rc=None
            if rc:
                print(f"    receipt status={rc.get('status')} block={int(rc['blockNumber'],16)} gasUsed={int(rc['gasUsed'],16)}")
                print(f"    agent ERC-20 USDC balance now: {erc20_balance(agent)/1e6:.6f} USDC")
                break
            time.sleep(2)
        print(f"    explorer: {EXPLORER}/tx/{sent}")
    else:
        why = "payer balance is 0 (faucet not yet claimed)" if erc<amount else "--broadcast flag not set"
        print(f"[6] DRY-RUN (not broadcast): {why}.")
        print(f"    To go on-chain: open https://faucet.circle.com -> USDC -> Arc Testnet ->")
        print(f"    send 20 USDC to payer {payer} (browser reCAPTCHA), then re-run:")
        print(f"    python3 arc_m1_demo.py --broadcast   (note: new ephemeral wallet each run;")
        print(f"    for a funded rerun set ARC_DEMO_PRIVKEY env to your own testnet-only key)")
        print(f"    Nothing above is claimed as on-chain until a receipt is printed.")

    # 7. Live product endpoints (existing shipped products)
    print(f"[7] Existing shipped products this M1 builds on:")
    for name,url in [("AgentPort","https://steady-auditor-93.github.io/agentport/"),
                     ("x402 API","https://steady-x402-api.1031837372.workers.dev"),
                     ("Checkout","https://steady-checkout.1031837372.workers.dev")]:
        try:
            req=urllib.request.Request(url, headers={"User-Agent":"MilestonePay-M1-demo"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                print(f"    {name}: HTTP {resp.status} {url}")
        except Exception as e:
            print(f"    {name}: check failed ({type(e).__name__}: {e}) {url}")
    print("DONE.")

if __name__=="__main__":
    main()
