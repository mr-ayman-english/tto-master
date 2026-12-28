#!/bin/sh
# Publish the working tree through a fresh clone.
#
#   sh tools/publish.sh "commit message"
#
# Twice in one evening this sandbox corrupted the .git pack files of the working clone: git
# then refused both commit and push with "not a GIT packfile" or "loose object is corrupt",
# while the files themselves were fine. Cloning again and copying the tree over is faster than
# repairing, and it proves the remote is healthy.
set -e
msg="${1:-update}"
src="$(pwd)"
tmp="$(mktemp -d)"
git -c credential.helper='!f() { echo "username=mr-ayman-english"; echo "password=$(cat /workspace/creds/gh_token)"; }; f' \
    clone -q https://github.com/mr-ayman-english/tto-master "$tmp/tto"
# the app itself lives at the repo root as well as in tools/, build/ and workbook/; a publish
# that skipped the root once left a new book out of books.js while everything else shipped
cp -r "$src/tools/." "$tmp/tto/tools/"
[ -d "$src/build" ] && cp -r "$src/build/." "$tmp/tto/build/"
[ -d "$src/workbook" ] && cp -r "$src/workbook/." "$tmp/tto/workbook/"
for f in index.html books.js app.js app.css sw.js privacy.html manifest.webmanifest icon-192.png icon-512.png README.md; do
  [ -f "$src/$f" ] && cp "$src/$f" "$tmp/tto/$f"
done
[ -d "$src/books" ] && cp -r "$src/books/." "$tmp/tto/books/"
[ -d "$src/audio" ] && cp -r "$src/audio/." "$tmp/tto/audio/"
cd "$tmp/tto"
git add -A
git -c user.name="Instinct" -c user.email="agent@instinct.com" commit -q -m "$msg"
git -c credential.helper='!f() { echo "username=mr-ayman-english"; echo "password=$(cat /workspace/creds/gh_token)"; }; f' push -q origin main
git log --oneline -1
