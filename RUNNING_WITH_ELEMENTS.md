# Historical Signet deployment — NOT current Alpha instructions

Do not use this historical guide for the live Alpha chain. Its release, genesis,
asset and parent settings are incompatible. See [ALPHA.md](ALPHA.md).

This guide runs the explorer against the newest published canonical Elements
Drivechain release:

- Elements release: `elements-ea98f481`
- Network: `elements`
- LayerTwoLabs sidechain slot: `24`
- Parent chain: LayerTwoLabs Bitcoin Signet
- Parent signet challenge:
  `00148835832e28c816b7acd8fdb19772ab2199603a56`
- Native and pegged asset:
  `3ec133267a9eef1e20cfc949ef05f0d9eac944050d2151275bc9fd57a123fc3e`

The explorer has three processes:

1. `elementsd` validates and serves the sidechain.
2. The drivechain-aware electrs build indexes Elements and provides the
   Esplora HTTP API.
3. This repository provides the browser interface.

## Important compatibility rule

Use fresh Elements and electrs data directories for this release. The
`elements-ea98f481` network has a different canonical genesis, network
directory, address namespace, and native asset from older `liquid-signet`
builds. Do not point it at an old Bitwindow or Esplora index.

The commands below bind every service to localhost. They are intended for a
single-machine read-only explorer. Block production, peg-ins, and peg-outs
additionally require the LayerTwoLabs enforcer and BMM workflow.

## 1. Prerequisites

Install:

- Bitcoin Core compatible with the LayerTwoLabs Signet
- Git, curl, jq, Python 3, Node.js, and npm
- Rust and Cargo
- clang, cmake, and RocksDB build dependencies required by electrs

The Bitcoin node must be fully synchronized to the LayerTwoLabs Signet and
serve RPC on `127.0.0.1:38332`. A minimal configuration is:

```ini
signet=1
server=1
txindex=1
rpcbind=127.0.0.1
rpcallowip=127.0.0.1
rpcport=38332
rpcuser=user
rpcpassword=change-this-password
signetchallenge=00148835832e28c816b7acd8fdb19772ab2199603a56
```

Confirm the parent node before starting Elements:

```sh
bitcoin-cli \
  -signet \
  -rpcport=38332 \
  -rpcuser=user \
  -rpcpassword=change-this-password \
  getblockchaininfo
```

The result should report `initialblockdownload: false`.

## 2. Install the newest Elements release

The current prebuilt release is for macOS arm64:

```sh
mkdir -p "$HOME/elements-drivechain"
cd "$HOME/elements-drivechain"

curl -fL \
  -o elements.tar.gz \
  https://github.com/ekulkisnek/liquid-drivechain-signet-adaptation/releases/download/elements-ea98f481/liquid-signet-elements-ea98f481-macos-arm64.tar.gz

tar -xzf elements.tar.gz
chmod +x elementsd elements-cli liquid-signet
```

For another platform, build the same immutable tag:

```sh
git clone https://github.com/ekulkisnek/liquid-drivechain-signet-adaptation.git
cd liquid-drivechain-signet-adaptation
git checkout elements-ea98f481
./autogen.sh
./configure --without-gui
make -j2
```

Keep the tag unchanged. Using a different Elements revision can change the
block format expected by the indexer. For this source build, set
`ELEMENTS_HOME` below to the absolute path of the repository's `src`
directory.

## 3. Start Elements

Choose a new data directory:

```sh
export ELEMENTS_HOME="$HOME/elements-drivechain"
export ELEMENTS_DATADIR="$HOME/.elements-drivechain-esplora"

"$ELEMENTS_HOME/elementsd" \
  -chain=elements \
  -datadir="$ELEMENTS_DATADIR" \
  -rpcbind=127.0.0.1 \
  -rpcallowip=127.0.0.1 \
  -rpcport=29443 \
  -port=29444 \
  -server=1 \
  -txindex=1 \
  -listenonion=0 \
  -validatepegin=1 \
  -mainchainrpchost=127.0.0.1 \
  -mainchainrpcport=38332 \
  -mainchainrpcuser=user \
  -mainchainrpcpassword=change-this-password
```

Leave that terminal open. In another terminal, verify the immutable network
identity:

```sh
export ELEMENTS_HOME="$HOME/elements-drivechain"
export ELEMENTS_DATADIR="$HOME/.elements-drivechain-esplora"

"$ELEMENTS_HOME/elements-cli" \
  -chain=elements \
  -datadir="$ELEMENTS_DATADIR" \
  -rpcport=29443 \
  getblockchaininfo
```

The chain must be `elements`. Never work around a genesis or native-asset
mismatch by reusing an older data directory.

## 4. Build the drivechain-aware electrs backend

The standard electrs release cannot decode the Elements Drivechain block-header
extension and peg lifecycle metadata. Use this branch:

```sh
git clone \
  --branch agent/drivechain-peg-lifecycle-indexing \
  https://github.com/ekulkisnek/electrs-blockstream.git \
  "$HOME/electrs-drivechain"

cd "$HOME/electrs-drivechain"
cargo build --release --features liquid --bin electrs
```

Create a fresh index and native-asset metadata:

```sh
export ELEMENTS_DATADIR="$HOME/.elements-drivechain-esplora"
export EXPLORA_RUNTIME="$HOME/.esplora-elements-drivechain"
export NATIVE_ASSET=3ec133267a9eef1e20cfc949ef05f0d9eac944050d2151275bc9fd57a123fc3e

mkdir -p \
  "$EXPLORA_RUNTIME/index" \
  "$EXPLORA_RUNTIME/daemon" \
  "$EXPLORA_RUNTIME/assets/3e"

ln -sfn \
  "$ELEMENTS_DATADIR/elements" \
  "$EXPLORA_RUNTIME/daemon/liquidregtest"

cat >"$EXPLORA_RUNTIME/assets/3e/$NATIVE_ASSET.json" <<EOF
{
  "contract": null,
  "entity": {"domain": "github.com/LayerTwo-Labs"},
  "precision": 8,
  "name": "Elements Drivechain Bitcoin",
  "ticker": "L-BTC"
}
EOF
```

Start electrs with bounded memory and one indexing worker:

```sh
"$HOME/electrs-drivechain/target/release/electrs" \
  --network liquidregtest \
  --parent-network signet \
  --daemon-dir "$EXPLORA_RUNTIME/daemon" \
  --daemon-rpc-addr 127.0.0.1:29443 \
  --db-dir "$EXPLORA_RUNTIME/index" \
  --asset-db-path "$EXPLORA_RUNTIME/assets" \
  --native-asset "$NATIVE_ASSET" \
  --pegged-asset "$NATIVE_ASSET" \
  --http-addr 127.0.0.1:3002 \
  --electrum-rpc-addr 127.0.0.1:51401 \
  --monitoring-addr 127.0.0.1:44224 \
  --daemon-parallelism 1 \
  --jsonrpc-import \
  --lightmode \
  --db-block-cache-mb 24 \
  --db-parallelism 1 \
  --db-write-buffer-size-mb 8 \
  --initial-sync-batch-size 50 \
  --cache-index-filter-blocks
```

Leave electrs running until it reports that indexing is complete.

## 5. Build and serve the Esplora interface

```sh
git clone \
  https://github.com/ekulkisnek/esplora-liquid-drivechain.git \
  "$HOME/esplora-liquid-drivechain"

cd "$HOME/esplora-liquid-drivechain"
npm ci

API_URL=/api \
IS_ELEMENTS=1 \
NATIVE_ASSET_ID=3ec133267a9eef1e20cfc949ef05f0d9eac944050d2151275bc9fd57a123fc3e \
NATIVE_ASSET_LABEL=L-BTC \
BLIND_PREFIX=6 \
SITE_TITLE="Elements Drivechain Explorer" \
SITE_DESC="LayerTwoLabs Elements Drivechain block explorer" \
npm run dist

python3 tools/serve.py \
  --root dist \
  --listen 127.0.0.1 \
  --port 8092 \
  --api http://127.0.0.1:3002
```

Open <http://127.0.0.1:8092/>.

## 6. Health checks

Compare the API with Elements:

```sh
export ELEMENTS_HOME="$HOME/elements-drivechain"
export ELEMENTS_DATADIR="$HOME/.elements-drivechain-esplora"

curl -fsS http://127.0.0.1:3002/blocks/tip/height
curl -fsS http://127.0.0.1:3002/blocks/tip/hash

"$ELEMENTS_HOME/elements-cli" \
  -chain=elements \
  -datadir="$ELEMENTS_DATADIR" \
  -rpcport=29443 \
  getblockcount

"$ELEMENTS_HOME/elements-cli" \
  -chain=elements \
  -datadir="$ELEMENTS_DATADIR" \
  -rpcport=29443 \
  getbestblockhash
```

The heights and hashes must match before treating the explorer as synchronized.
Also verify:

```sh
curl -fsS http://127.0.0.1:8092/ >/dev/null
curl -fsS http://127.0.0.1:8092/api/blocks/tip/height
```

## 7. Safe shutdown and restart

Stop the frontend and electrs with `Ctrl-C`, then stop Elements cleanly:

```sh
"$ELEMENTS_HOME/elements-cli" \
  -chain=elements \
  -datadir="$ELEMENTS_DATADIR" \
  -rpcport=29443 \
  stop
```

On restart, use the same new Elements data directory and electrs index. Delete
the electrs index and rebuild it from genesis after changing the Elements
release, genesis identity, native asset, or block serialization.

## Troubleshooting

- **Cookie file missing:** Elements has not started, or the
  `daemon/liquidregtest` link does not point to
  `$ELEMENTS_DATADIR/elements`.
- **Esplora shows an older asset:** rebuild both the electrs index and frontend
  with the `3ec133...fc3e` asset ID.
- **Block decoding fails:** verify Elements is exactly `elements-ea98f481` and
  electrs uses the drivechain lifecycle branch.
- **API and Elements tips differ:** let electrs finish indexing and inspect its
  terminal output before restarting anything.
- **Network mismatch:** use a fresh data directory. Do not copy old
  `liquid-signet` chainstate into the canonical `elements` directory.
