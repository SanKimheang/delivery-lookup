# Delivery lookup on Streamlit Community Cloud

1. Create a **private** repository at https://github.com/new. Upload only streamlit_app.py and requirements.txt to its root. Never upload credentials.json, service account keys or customer records.
2. In Google Cloud enable Google Sheets API and create a dedicated service account without project roles. Share the spreadsheet with its client_email as Viewer. Under Service Accounts → your account → Keys → Add key create a JSON key. Keep the download outside the repository. The old credentials.json is for OAuth and cannot be used here.
3. At https://share.streamlit.io connect GitHub, choose Create app, select the private repository, main branch and streamlit_app.py. Use Python 3.12. Deploy initially without secrets. Verify the app is private under sharing settings before connecting real data. Only invite people authorized to view all deliveries.
4. In the app's Settings → Secrets, paste the following TOML. Replace the placeholder between the triple single quotes with the entire JSON file including braces. Keep the quotes. Save and reboot the app if needed.

```toml
GOOGLE_SERVICE_ACCOUNT = '''
PASTE_JSON_HERE
'''
# TAB_NAME = "Orders"
```

Leave TAB_NAME commented for the first tab. Row 1 must contain LocationType, CustomerName, Address, PaymentStatus, CustomerPhone, PageNumber and Timestamp. Refresh reads fresh rows. Search and payment filters work on the current session's copy. Check a phone number against the source and confirm in a signed-out private browser window that the app requires login.

The app relies on Streamlit's private sharing setting for access control. Never make it public with credentials configured. The separate apps-script/Code.gs is the preserved Apps Script version.
