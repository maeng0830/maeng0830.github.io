#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
exec .tools/hugo server --bind 127.0.0.1 --port 1313 --baseURL http://localhost:1313/ \
  --renderToMemory --config hugo.toml,demo.toml --disableFastRender --noHTTPCache --panicOnWarning
