# Delivery lookup on Streamlit Community Cloud

Users sign in with Google. The app reads the sheet with the signed-in user's own access, so **Viewer** access to the sheet is enough and no service account is needed. Accounts that cannot view the sheet see no data.

## Setup

1. In Google Cloud select your project and enable the **Google Sheets API**.
2. Open **Google Auth Platform** (OAuth consent screen). Choose **External**, fill in the app name and emails, and add the Google account of every person who will use the app under **Audience → Test users**.
3. Under **Clients → Create client** choose **Web application**. Under **Authorized redirect URIs** add your app address followed by `/oauth2callback`, for example `https://YOUR-APP.streamlit.app/oauth2callback`. Copy the client ID and client secret.
4. In Streamlit open the app's **Settings → Secrets**, replace everything with the following, fill in the values and save. Then reboot the app.

```toml
# TAB_NAME = "Orders"

[auth]
redirect_uri = "https://YOUR-APP.streamlit.app/oauth2callback"
cookie_secret = "A_LONG_RANDOM_STRING"
client_id = "YOUR_CLIENT_ID"
client_secret = "YOUR_CLIENT_SECRET"
server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"
expose_tokens = ["access"]
client_kwargs = { scope = "openid email profile https://www.googleapis.com/auth/spreadsheets.readonly", prompt = "select_account" }
```

Generate the cookie secret with `python3 -c "import secrets; print(secrets.token_hex(32))"`. The redirect URI must be identical in Google Cloud and in Secrets.

## Notes

- When signing in, tick the box that allows the app to see your Google Sheets.
- Google access lasts about one hour. After that the app asks you to sign in again when it refreshes.
- The app reads the tab with ID `SHEET_GID` in streamlit_app.py, or the first tab if that one is gone. Set TAB_NAME to use another; keep it above `[auth]`.
- Row 1 must contain LocationType, CustomerName, Address, PaymentStatus, CustomerPhone, PageNumber and Timestamp.
- Never commit secrets, key files or customer records.

The separate apps-script/Code.gs is the preserved Apps Script version.
