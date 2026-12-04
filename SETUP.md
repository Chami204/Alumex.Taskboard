# One Home Screen icon for the Task Board

This overlay is for the existing Streamlit repository. It uses one Docker service and one persistent disk. Render supplies the public HTTPS address; Caddy serves the installable page at / and proxies Streamlit at /board/. Devices register through the logged-in technician's Streamlit session. The persistent disk stores phone subscriptions and generates a stable VAPID signing key automatically.

## Put the files in GitHub

1. Extract the ZIP. Open the existing repository containing app.py and create a deployment branch. Upload Dockerfile, .dockerignore, render.yaml and the entire board_host folder beside app.py. If any of those configuration files already exist, merge them before deploying. The folder board_host/public must include icon.png.
2. Keep your current Python app, dependencies, Google Sheets and Apps Script files in that repository. If you previously installed the separate alerts site, remove its optional send_lock_alert call to avoid double delivery. The new integration is added to the container copy of app.py during the build. It expects the existing username, role, technician = require_login() line and one publish_assignment(...) call after the assignment saves.
3. Keep credentials out of GitHub. In Render, choose New → Blueprint, select the repo and deployment branch, and review render.yaml. This requests a paid web service and persistent disk. Review the displayed price before confirming. For PUSH_CONTACT enter mailto: followed by your monitored email address.
4. In the Render web service's Environment settings add a secret file named secrets.toml. Paste the full contents of your working Streamlit Secrets there, including the Sheets service account and drive_upload settings. Save and deploy. The container reads /etc/secrets/secrets.toml at startup. The first deployment can show a configuration error until the secret file is added.
5. Open the service's HTTPS URL at its root, e.g. https://YOUR-SERVICE.onrender.com/ . Use that root address for installation. Keep the old site until testing is complete, but assign test tasks from the NEW site since the old site cannot send these pushes. Keep the disk attached across deployments. Run one service instance for this SQLite-backed version.

## Test the same board on one iPhone

1. In Safari on iOS 16.4 or newer, open the new root URL, choose Share → Add to Home Screen and enable Open as Web App if offered. Launch this new Task Board icon.
2. Log in as a technician. Tap Enable alerts for the displayed username in the top bar, then Allow. Wait for Device registered. Registration is automatic. A shared phone should enable alerts for the new technician when reassigned. To disable alerts for the phone, use iPhone notification settings. Disabling a staff account in the sheet stops future pushes to that login.
3. Lock the phone. From a manager account on the new site, assign a fresh task to that technician. Verify a generic New task assigned notification arrives. Tap it and check that the same board opens. Check iOS Settings → Notifications and Focus if the alert is muted.
4. Confirm a Drive attachment upload, technician comment and Google Sheets entry as well. Then distribute the root URL to other technicians.

Push-service acceptance does not prove the phone displayed an alert. The app reports missing registration or push failures to the assigner. The provider controls notification sound. Reinstalling the Home Screen app or replacing the disk may require registering again.

## Android app (Google Play)

See android/README.md. GitHub builds the signed .apk and .aab. Never commit the signing key.

## iPhone app (App Store)

See ios-app/README.md. GitHub builds the app on a Mac and uploads it to TestFlight. Alerts inside the iPhone app use Apple Push, so Render needs the APNS_* settings described there.
