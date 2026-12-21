// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @notice Minimal ERC20 interface (BEP-20 compatible).
interface IERC20 {
    function transfer(address to, uint256 amount) external returns (bool);
    function transferFrom(address from, address to, uint256 amount) external returns (bool);
    function balanceOf(address account) external view returns (uint256);
}

/// @title MilestoneEscrowBSC
/// @notice Pay-on-acceptance milestone escrow for AI-agent work, settled in an
///         18-decimal BEP-20 token (FET on BSC) on BNB Chain.
/// @dev Design:
///  - A payer locks tokens against a deliverable. The worker (agent) submits a
///    deliverable hash as proof. The payer approves to release; if the payer
///    stays silent past the review window anyone may auto-release (silence is
///    consent), so a vanished payer cannot trap the worker's pay.
///  - If no proof arrives by deadline + grace, the payer reclaims the funds.
///  - Pull payments: releases credit an internal balance; recipients withdraw.
///  - Every value movement extends a hash-chained receipt log: each receipt
///    commits to the previous receipt hash, giving agents a tamper-evident
///    payment history they can cite.
///  - Amounts are raw token units. BSC FET/USDT/USDC are 18-decimal; the
///    contract makes no decimal assumptions.
contract MilestoneEscrowBSC {
    enum State {
        Funded, // locked, awaiting proof
        Submitted, // proof submitted, in review window
        Released, // paid to worker (withdrawable)
        Refunded // returned to payer (withdrawable)
    }

    struct Escrow {
        address payer;
        address worker;
        uint256 amount;
        uint64 deadline; // proof must be submitted by this time
        uint64 reviewWindow; // seconds payer has to approve after proof
        uint64 gracePeriod; // seconds after deadline before payer may reclaim
        uint64 submittedAt;
        bytes32 deliverableHash;
        State state;
    }

    IERC20 public immutable token;
    uint256 public escrowCount;
    mapping(uint256 => Escrow) private _escrows;
    mapping(address => uint256) public withdrawable;

    /// @notice Head of the hash-chained receipt log.
    bytes32 public receiptHead;
    uint256 public receiptCount;

    bool private _locked;

    event EscrowCreated(uint256 indexed id, address indexed payer, address indexed worker, uint256 amount, uint64 deadline);
    event ProofSubmitted(uint256 indexed id, bytes32 deliverableHash);
    event Released(uint256 indexed id, uint256 amount, bool autoReleased);
    event Refunded(uint256 indexed id, uint256 amount);
    event Withdrawn(address indexed account, uint256 amount);
    event Receipt(uint256 indexed index, bytes32 receiptHash, bytes32 prevHash, address from, address to, uint256 amount, bytes32 memo);

    error Reentrancy();
    error NotPayer();
    error NotWorker();
    error BadState();
    error TooEarly();
    error ZeroAmount();
    error ZeroAddress();
    error TransferFailed();
    error NothingToWithdraw();

    modifier nonReentrant() {
        if (_locked) revert Reentrancy();
        _locked = true;
        _;
        _locked = false;
    }

    constructor(IERC20 token_) {
        if (address(token_) == address(0)) revert ZeroAddress();
        token = token_;
    }

    /// @notice Create and fund an escrow. Caller must approve `amount` first.
    function createEscrow(address worker, uint256 amount, uint64 deadline, uint64 reviewWindow, uint64 gracePeriod)
        external
        returns (uint256 id)
    {
        if (worker == address(0)) revert ZeroAddress();
        if (amount == 0) revert ZeroAmount();
        if (!token.transferFrom(msg.sender, address(this), amount)) revert TransferFailed();

        id = escrowCount++;
        _escrows[id] = Escrow({
            payer: msg.sender,
            worker: worker,
            amount: amount,
            deadline: deadline,
            reviewWindow: reviewWindow,
            gracePeriod: gracePeriod,
            submittedAt: 0,
            deliverableHash: bytes32(0),
            state: State.Funded
        });
        emit EscrowCreated(id, msg.sender, worker, amount, deadline);
        _recordReceipt(msg.sender, worker, amount, keccak256(abi.encode("fund", id)));
    }

    /// @notice Worker submits a deliverable hash as proof of delivery.
    function submitProof(uint256 id, bytes32 deliverableHash) external {
        Escrow storage e = _escrows[id];
        if (msg.sender != e.worker) revert NotWorker();
        if (e.state != State.Funded) revert BadState();
        e.state = State.Submitted;
        e.submittedAt = uint64(block.timestamp);
        e.deliverableHash = deliverableHash;
        emit ProofSubmitted(id, deliverableHash);
    }

    /// @notice Payer approves the submitted proof; funds become withdrawable.
    function approveRelease(uint256 id) external {
        Escrow storage e = _escrows[id];
        if (msg.sender != e.payer) revert NotPayer();
        if (e.state != State.Submitted) revert BadState();
        _release(id, e, false);
    }

    /// @notice Anyone may auto-release after the review window passes without
    ///         payer action (silence is consent).
    function autoRelease(uint256 id) external {
        Escrow storage e = _escrows[id];
        if (e.state != State.Submitted) revert BadState();
        if (block.timestamp < uint256(e.submittedAt) + e.reviewWindow) revert TooEarly();
        _release(id, e, true);
    }

    /// @notice Payer reclaims funds when no proof arrived by deadline + grace.
    function refundExpired(uint256 id) external {
        Escrow storage e = _escrows[id];
        if (msg.sender != e.payer) revert NotPayer();
        if (e.state != State.Funded) revert BadState();
        if (block.timestamp < uint256(e.deadline) + e.gracePeriod) revert TooEarly();
        e.state = State.Refunded;
        withdrawable[e.payer] += e.amount;
        emit Refunded(id, e.amount);
        _recordReceipt(e.worker, e.payer, e.amount, keccak256(abi.encode("refund", id)));
    }

    /// @notice Withdraw credited funds (pull payment).
    function withdraw() external nonReentrant {
        uint256 amount = withdrawable[msg.sender];
        if (amount == 0) revert NothingToWithdraw();
        withdrawable[msg.sender] = 0;
        if (!token.transfer(msg.sender, amount)) revert TransferFailed();
        emit Withdrawn(msg.sender, amount);
    }

    function getEscrow(uint256 id) external view returns (Escrow memory) {
        return _escrows[id];
    }

    function _release(uint256 id, Escrow storage e, bool autoReleased) private {
        e.state = State.Released;
        withdrawable[e.worker] += e.amount;
        emit Released(id, e.amount, autoReleased);
        _recordReceipt(e.payer, e.worker, e.amount, keccak256(abi.encode("release", id, e.deliverableHash)));
    }

    function _recordReceipt(address from, address to, uint256 amount, bytes32 memo) private {
        bytes32 prev = receiptHead;
        bytes32 h = keccak256(abi.encode(prev, from, to, amount, memo, block.timestamp));
        receiptHead = h;
        emit Receipt(receiptCount++, h, prev, from, to, amount, memo);
    }
}
