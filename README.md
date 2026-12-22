# Baby Feeds (Android)

A small Android app that opens the **Baby Feeds** screens served by the Baby Feed Bot
Home Assistant add-on. All data lives in the add-on (`/share/baby_feed_bot/entries.json`),
shared with the WhatsApp bot.

## Connection modes
- **Through Home Assistant (Nabu Casa)**: Home Assistant address + a long-lived access token.
  The app opens an ingress session in the background, like the HA frontend does.
- **Direct**: `http://<server>:8088` + the add-on's `app_key` (Tailscale or home Wi-Fi).

## Builds
Every push to `main` builds a signed APK (GitHub Actions) and publishes it under **Releases**.
The signing key is stored in the `KEYSTORE_B64` / `KEYSTORE_PASSWORD` repository secrets;
keep a backup of `release.jks`, otherwise updates can't install over the old app.
