# Technician Task Board – Android app

This folder is the Android app for the Task Board. It is a Trusted Web Activity, the same kind of app PWABuilder makes. It opens your live board full-screen with no browser bar, and lock-screen alerts keep working. The app shows whatever is deployed on Render, so board changes don't need a new app release.

GitHub builds the app for you. You don't need Android Studio.

## One-time setup (about 10 minutes)

You need the **signing key pack** (`TaskBoard-signing-key-PRIVATE.zip`). It came separately from this ZIP.

1. **Upload these files to your GitHub repository**, next to `app.py`:
   `android/`, `.github/workflows/android-app.yml`, and the updated `board_host/public/` files (new icons, `manifest.json`, `sw.js`, `offline.html`, `.well-known/assetlinks.json`, and `index.html`). Also upload the updated `.dockerignore`.
   **Never upload the signing key pack** (`upload-key.jks`, `password.txt` or `upload-key.base64.txt`).

2. **Tell GitHub your board's address.** In the repository, go to Settings → Secrets and variables → Actions → **Variables** tab → New repository variable:
   - `APP_HOST` = your Render address without `https://`, for example `technician-task-board.onrender.com`
   - Optional: `APP_ID` = your permanent package ID. The default is `com.techniciantaskboard.app`. If you change it, also change `package_name` in `board_host/public/.well-known/assetlinks.json` to match. **Pick this before your first Play upload. You can't change it afterwards.**

3. **Give GitHub the signing key.** On the same page, open the **Secrets** tab → New repository secret:
   - `ANDROID_KEYSTORE_BASE64` = the full contents of `upload-key.base64.txt`
   - `ANDROID_KEYSTORE_PASSWORD` = the contents of `password.txt`

4. **Redeploy the website on Render**, so the new icons, offline page and `assetlinks.json` go live. Check that these addresses open:
   - `https://YOUR-HOST/.well-known/assetlinks.json` shows JSON
   - `https://YOUR-HOST/icon-512.png` shows the icon

## Build the app

GitHub → **Actions** tab → **Build Android app** → **Run workflow**. Keep version code `1` and version name `1.0.0` for the first build.

It takes about 5 minutes. Open the finished run and download the artifact **TaskBoard-android-1.0.0**. It contains:

- `TaskBoard-1.0.0.apk`: install this directly on an Android phone to test it. Allow "install unknown apps" when the phone asks.
- `TaskBoard-1.0.0.aab`: upload this to Google Play Console.

For every later Play upload, run the workflow again with a **higher version code** (2, 3, …) and a new version name (1.0.1, …).

## Test on a phone (the APK)

1. Install the APK and open **Task Board**. There should be **no address bar** at the top. If there is one, `assetlinks.json` isn't live yet or doesn't match. Redeploy, then clear Chrome's data or reinstall the app.
2. Sign in as a technician and tap **Enable alerts**, then Allow.
3. Lock the phone. From a manager account, assign that technician a task. An alert should arrive, and tapping it should open the board in the app.
4. Download an attachment and post a comment or photo.
5. Turn on airplane mode and reopen the app. You should see the "You're offline" page.

## After uploading to Google Play

Google re-signs your app with its own key. In Play Console → your app → **Test and release → Setup → App signing** (the menu name may differ slightly), copy the **App signing key certificate SHA-256 fingerprint**. Add it as a second entry in `board_host/public/.well-known/assetlinks.json`:

```json
"sha256_cert_fingerprints": [
  "95:2E:75:1B:7E:71:19:F0:5C:EA:7C:F0:99:8C:68:16:DB:DA:2D:8B:0C:5E:08:F8:88:38:84:35:A3:B7:C8:5C",
  "PASTE:THE:PLAY:FINGERPRINT:HERE"
]
```

Then redeploy. Without this step, the copy installed from Google Play shows an address bar.

## Keep the signing key safe

Store `upload-key.jks` and its password somewhere private and backed up, such as a password manager. Use Play App Signing (the default for new apps). If you ever lose this upload key, Google can reset it for you.

## Requirements built in

- Targets Android 16 (API 36), as Google Play requires. Runs on Android 7.0 and newer.
- Notification delegation is on, so task alerts appear as coming from the Task Board app.
- If Chrome isn't installed, the app opens the board in another browser tab view.
