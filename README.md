
## Android build and the signing key

`tools/build_android.sh` builds both outputs from the same source and the same key:

- `$OUT/TTO-Master-<version>.apk` - for sideloading and for a GitHub Release.
- `$OUT/TTO-Master-<version>.aab` - for the Play Console. Never committed, never published.

The Android project is `android/`; the site is staged into its assets at build time, so the app and
the website are the same files. The WebView serves them over a real https origin
(`appassets.androidplatform.net`) so fetch, localStorage and the service worker behave as they do on
the web, and byte-range requests are answered honestly so the book opens.

**Where the signing key lives.** Never in this repo.

- keystore: vault login `TTO Master Android signing keystore (base64 of tto-release.jks)`
  (the stored value is the base64 of `tto-release.jks`; decode it to a file to use it)
- passphrase: vault login `TTO Master Android signing key password`
- this machine: `/workspace/creds/tto-release.jks` and `/workspace/creds/keystore.pass`, mode 600

The key was made on 27 Dec 2026 after the previous agent's key was lost with its workspace.
Certificate SHA-256: `2E:25:B9:D8:B4:03:81:E9:A3:8D:5A:1A:1F:A2:05:90:B4:A4:7C:A2:F3:74:0A:8F:6D:D9:F8:A5:A7:6F:1A:64`.
Play App Signing holds the app signing key from the first upload; this keystore is the upload key.
Version code and name are set in `android/app/src/main/AndroidManifest.xml`.
