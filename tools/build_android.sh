#!/usr/bin/env bash
# Build the signed APK and the signed AAB from the same source and the same key.
#
#   tools/build_android.sh
#
# Outputs (outside the repo, never committed):
#   $OUT/TTO-Master-<version>.apk
#   $OUT/TTO-Master-<version>.aab
#
# The signing key lives in the vault, not here:
#   keystore  : login "TTO Master Android signing keystore (base64 of tto-release.jks)"
#   passphrase: login "TTO Master Android signing key password"
# A working copy for this machine is kept at $CREDS/tto-release.jks with the passphrase in
# $CREDS/keystore.pass, both mode 600. Neither the key nor the passphrase may enter the repo.
set -euo pipefail

SDK=${ANDROID_HOME:-/workspace/android-sdk}
BT=$SDK/build-tools/34.0.0
PLATFORM=$SDK/platforms/android-34/android.jar
BUNDLETOOL=$SDK/bundletool.jar
CREDS=${CREDS:-/workspace/creds}
OUT=${OUT:-/workspace/out}
ROOT=$(cd "$(dirname "$0")/.." && pwd)
APP=$ROOT/android/app
JDK=${JDK:-/workspace/jdk}
export JAVA_HOME=$JDK
export PATH=$JDK/bin:$PATH

KS=$CREDS/tto-release.jks
PASS=$CREDS/keystore.pass
[ -f "$KS" ] || { echo "missing keystore $KS (restore it from the vault)"; exit 1; }
[ -f "$PASS" ] || { echo "missing passphrase $PASS (restore it from the vault)"; exit 1; }

VC=$(grep -o 'android:versionCode="[0-9]*"' "$APP/src/main/AndroidManifest.xml" | grep -o '[0-9]*')
VN=$(grep -o 'android:versionName="[^"]*"' "$APP/src/main/AndroidManifest.xml" | sed 's/.*="//;s/"//')
echo "building $VN (versionCode $VC)"

# 1. stage the site into the app's assets
WWW=$APP/src/main/assets/www
rm -rf "$WWW"; mkdir -p "$WWW"
# The books are bundled: the app serves its pages from local assets, so "books/g07s1.pdf" is
# a path inside the package, and the reader has nowhere else to look for it yet. Moving the
# books out of the package means pointing the reader at the site's own address and testing it
# on a device, which is not something that can be checked from here.
for p in index.html app.js app.css books.js sw.js manifest.webmanifest icon-192.png icon-512.png \
         workbook books audio pdfjs .nojekyll; do
  if [ -e "$ROOT/$p" ]; then cp -a "$ROOT/$p" "$WWW/"; fi
done
du -sh "$WWW"

WORK=$(mktemp -d)
mkdir -p "$WORK/gen" "$WORK/classes" "$WORK/dex" "$OUT"

# 2. resources
"$BT/aapt2" compile --dir "$APP/src/main/res" -o "$WORK/res.zip"
"$BT/aapt2" link -o "$WORK/base.apk" -I "$PLATFORM" --manifest "$APP/src/main/AndroidManifest.xml" \
  -R "$WORK/res.zip" -A "$APP/src/main/assets" --java "$WORK/gen" --auto-add-overlay

# 3. code
javac -source 8 -target 8 -nowarn -classpath "$PLATFORM" -d "$WORK/classes" \
  $(find "$APP/src/main/java" "$WORK/gen" -name '*.java')
"$BT/d8" --lib "$PLATFORM" --output "$WORK/dex" $(find "$WORK/classes" -name '*.class')

# 4. APK
cp "$WORK/base.apk" "$WORK/app.apk"
(cd "$WORK/dex" && zip -q -X "$WORK/app.apk" classes.dex)
"$BT/zipalign" -p -f 4 "$WORK/app.apk" "$WORK/app-aligned.apk"
APK="$OUT/TTO-Master-$VN.apk"
"$BT/apksigner" sign --ks "$KS" --ks-pass "file:$PASS" \
  --ks-key-alias tto --min-sdk-version 24 --out "$APK" "$WORK/app-aligned.apk"
"$BT/apksigner" verify --print-certs "$APK" | head -3

# 5. AAB: aapt2 proto output is the bundle module format Gradle produces
"$BT/aapt2" link --proto-format -o "$WORK/base-proto.apk" -I "$PLATFORM" \
  --manifest "$APP/src/main/AndroidManifest.xml" -R "$WORK/res.zip" -A "$APP/src/main/assets" --auto-add-overlay
mkdir -p "$WORK/module/manifest" "$WORK/module/dex"
(cd "$WORK/module" && unzip -q -o "$WORK/base-proto.apk")
[ -f "$WORK/module/AndroidManifest.xml" ] && mv "$WORK/module/AndroidManifest.xml" "$WORK/module/manifest/"
cp "$WORK/dex/classes.dex" "$WORK/module/dex/"
cat > "$WORK/BundleConfig.json" <<'JSON'
{"compression":{"uncompressedGlob":["**/*.mp3","**/*.pdf","**/*.jpg","**/*.png"]}}
JSON
(cd "$WORK/module" && zip -q -X -r "$WORK/module.zip" .)
AAB="$OUT/TTO-Master-$VN.aab"
rm -f "$AAB"
java -jar "$BUNDLETOOL" build-bundle --modules="$WORK/module.zip" --output="$AAB" \
  --config="$WORK/BundleConfig.json"
jarsigner -keystore "$KS" -storepass:file "$PASS" -sigalg SHA256withRSA -digestalg SHA-256 "$AAB" tto >/dev/null
jarsigner -verify "$AAB" | head -2

ls -l "$APK" "$AAB"
rm -rf "$WORK"
