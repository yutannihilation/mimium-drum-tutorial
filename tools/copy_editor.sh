#!/bin/sh
# Copies the mimium editor and the examples into web/mimium/, where the site
# serves them. Run `bun install --frozen-lockfile --ignore-scripts` first.
set -eu
cd "$(dirname "$0")/.."

package=node_modules/mimium-web-component
out=web/mimium

mkdir -p "$out"
rsync -a --exclude='*.map' "$package/dist/" "$out/"

# The bundle contains these libraries, whose licences must be published with it.
mkdir -p "$out/licenses"
cp "$package/LICENSE" "$out/licenses/mimium-web-component.txt"
cp node_modules/monaco-editor/LICENSE "$out/licenses/monaco-editor.txt"
cp node_modules/monaco-editor/ThirdPartyNotices.txt "$out/licenses/monaco-editor-third-party.txt"
cp node_modules/dompurify/LICENSE "$out/licenses/dompurify.txt"
cp node_modules/marked/LICENSE.md "$out/licenses/marked.txt"

# The editor finds modules such as drumlib only next to its own assets.
cp examples/*.mmm "$out/assets/"
