#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ $(uname -sm) != "Linux x86_64" ]]; then
  echo "이 설치 스크립트는 Linux x86_64(WSL 포함)용입니다." >&2
  exit 1
fi

mkdir -p .tools themes static/fonts
cache=${XDG_CACHE_HOME:-$HOME/.cache}/tech-blog-hugo
mkdir -p "$cache"
fetch() {
  local url=$1 file=$2 digest=$3
  if ! echo "$digest  $file" | sha256sum --check --status 2>/dev/null; then
    curl -fsSL --retry 2 --proto '=https' "$url" -o "$file.part"
    echo "$digest  $file.part" | sha256sum --check
    mv "$file.part" "$file"
  fi
}

hugo="$cache/hugo-0.172.3.tar.gz"
theme="$cache/blowfish-3.13.0.tar.gz"
font="$cache/pretendard-1.3.9.tgz"
# Blowfish v3.13.0
commit=40f1317fd5b21ea967f2e0889b35751a5559be0e
fetch https://github.com/gohugoio/hugo/releases/download/v0.172.3/hugo_extended_0.172.3_linux-amd64.tar.gz "$hugo" \
  b05a8b1bb32e36b4e87e83b9f3ea26ccb1376c52385b9e9b919ddcf4832ad57f
fetch "https://codeload.github.com/nunocoracao/blowfish/tar.gz/$commit" "$theme" \
  dbd21363d3e6eb61b73c81f53871da869181c1b6896100a773c74a8054140325
fetch https://registry.npmjs.org/pretendard/-/pretendard-1.3.9.tgz "$font" \
  0ffc240cee83be02520fb4ac1b2a0a51052b9d13506ade0ba90c591dbbb3bd53

tar -xzf "$hugo" -C .tools hugo
mkdir -p themes/blowfish
tar -xzf "$theme" --strip-components=1 -C themes/blowfish \
  "blowfish-$commit"/{assets,config,config.toml,data,i18n,layouts,static,theme.toml,LICENSE}
tar -xzf "$font" --strip-components=4 -C static/fonts package/dist/web/variable/{pretendardvariable-dynamic-subset.css,woff2-dynamic-subset}
tar -xzf "$font" -O package/dist/LICENSE.txt >static/fonts/LICENSE.txt
.tools/hugo version
