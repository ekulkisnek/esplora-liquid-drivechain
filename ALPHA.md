# Alpha explorer deployment

Target: existing ECX Alpha slot24, not Signet. Preserve the running node and its data.

- Genesis: `672af009bd90bfc6527a5a9dda4c83aba0048c15cff3697d07e89a7f96fa5bcd`
- Native asset: `62dce3bd80dc4b0503e7ccbb3fcfa4d7adfd64b4e0cc78fa5e1754b88f1d2da4`
- Namespace `elements-v11`, address HRP `elements`, block weight ceiling 6,000,000.
- P2P magic `df91d03e`; default P2P/RPC7066/7065 (deployment may override).

Build with package.json-supported Node/npm: `npm ci` then `npm run dist -- alpha`.
Gateway tests: `python3 -B -m unittest discover -s tools -p test_serve.py`.

Use matching Alpha-aware electrs from `https://github.com/ekulkisnek/electrs-blockstream`,
commit `233e00275571e60c258cdcc5f86152653f328c5c`
on branch `codex/alpha-explorer-20260911`.
Build using its pinned Rust toolchain with `cargo build --locked --release --features liquid --bin electrs`.
Select `--network alpha --parent-network bitcoin --jsonrpc-import`, private node RPC
and loopback-only HTTP/Electrum/monitoring listeners. Parent option selects encoding,
not permission to replace Alpha parent state with public Bitcoin or Signet.
Use a fresh indexer database, retaining the previous database for rollback. Supply
the node cookie privately under the configured daemon directory's elements-v11/.cookie.

Serve: `python3 -B tools/serve.py --root dist --listen 127.0.0.1 --port 3005 --api http://127.0.0.1:3004`.
Put HTTPS in front. Install only dist and gateway script, never secrets/source/node_modules.
The supplied systemd unit uses a restricted dynamic user and automatic restart.
Only POST /api/tx forwards signed hex; electrs submits it to node sendrawtransaction.
Accepted transactions enter the mempool and are eligible for node BMM assembly
subject to fees/consensus/block limits. API acceptance does not prove inclusion.
Rejected bids must preserve pending transactions for subsequent candidates.

Split deployment: existing Cloudflare → Mac SSH local forward → Oracle gateway →
SSH reverse forward → Mac electrs → private node RPC. Both forwards stay loopback-bound
with strict host-key checking and restart supervision. No unprotected home-IP fallback.
This requires the Mac and external disk to remain online. macOS background launchers
need removable-volume access; interactive startup alone does not prove persistence.

Oracle TCP39444 forwards to the node over WireGuard. Destination-scoped source NAT
toward the node is needed when the Mac accepts only Oracle's tunnel source. Verify
a real public version/verack handshake and permanent firewall rules. This relay is
a bootstrap peer, not an independent node or DNS seed. Source NAT groups inbound
peer addresses; retain validation and do not broadly whitelist the relay.

Release checks: live tip/activation, address and asset correctness, HTTPS/API,
transaction submission and BMM selection, peer handshake and restart recovery.
Keep exact release hashes and prior launchers/database for rollback. Legacy npm
dependencies have known audit findings; a passing build is not a security audit.
Do not expose the development Node server.
