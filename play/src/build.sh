#!/usr/bin/env bash
# Build from an unmodified checkout of gregdelozier/trinket.
set -euo pipefail
export LC_ALL=C
here=$(cd -- "$(dirname -- "$0")" && pwd)
reference=$(cat "$here/reference-commit.txt")
repo=${1:?Pass the path to the Trinket Git checkout}
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
git -C "$repo" archive "$reference" go | tar -x -C "$tmp"
sed 's/^func main()/func command_line_main()/' "$tmp/go/trinket.go" > "$tmp/go/cli.go"
rm "$tmp/go/trinket.go"
mv "$tmp/go/cli.go" "$tmp/go/trinket.go"
cp "$here/browser.go.in" "$tmp/go/browser.go"
cp "$here/workspace.go.in" "$tmp/go/workspace.go"
(cd "$tmp/go"; python3 "$here/isolate.py"; gofmt -w browser.go workspace.go;
 GOOS=js GOARCH=wasm go build -trimpath -ldflags='-s -w' -o "$here/../workspace.wasm" .)
cp "$(go env GOROOT)/lib/wasm/wasm_exec.js" "$here/../workspace-wasm_exec.js"
