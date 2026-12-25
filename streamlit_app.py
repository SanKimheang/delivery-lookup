"""Delivery lookup. Each user signs in with Google and reads the sheet with their own access."""
import re
from urllib.parse import quote

SHEET_ID = "1JJxxZ06tx7MaiIGUTdv3hbM0vqiXiJR7rVPkrQEuqUs"
SHEET_GID = 1484871234  # tab to read, from the sheet link; TAB_NAME in secrets overrides it
FIELDS = "LocationType CustomerName Address PaymentStatus CustomerPhone PageNumber Timestamp".split()


class SheetError(Exception):
    pass


class LoginExpired(Exception):
    pass


def project(values):
    def normalize(text):
        return re.sub(r"[\s_-]", "", str(text)).casefold()

    header = [normalize(h) for h in values[0]] if values else []
    invalid = [field for field in FIELDS if header.count(normalize(field)) != 1]
    if invalid:
        raise SheetError("Missing or duplicate headers in row 1: " + ", ".join(invalid))
    indexes = [header.index(normalize(field)) for field in FIELDS]
    rows = []
    for source in values[1:]:
        row = {field: str(source[i]) if i < len(source) else ""
               for field, i in zip(FIELDS, indexes)}
        if any(value.strip() for value in row.values()):
            rows.append(row)
    return rows


def load_sheet(token, tab):
    import requests

    base = f"https://sheets.googleapis.com/v4/spreadsheets/{SHEET_ID}"
    with requests.Session() as session:
        session.headers["Authorization"] = f"Bearer {token}"

        def get(path, **params):
            response = session.get(base + path, params=params, timeout=25)
            if response.status_code == 401:
                raise LoginExpired
            if response.status_code == 403:
                detail = response.text
                if "SERVICE_DISABLED" in detail:
                    raise SheetError("Enable Google Sheets API in the Google Cloud project of your OAuth client.")
                if "SCOPE_INSUFFICIENT" in detail:
                    raise SheetError("Permission to read Google Sheets was not granted. Sign out, sign in again "
                                     "and tick the Google Sheets checkbox.")
                raise SheetError("This Google account cannot view the sheet. Sign in with an account that can.")
            if response.status_code == 404:
                raise SheetError("The Google Sheet was not found. Check SHEET_ID.")
            if response.status_code == 429:
                raise SheetError("Google's request limit was reached. Wait a minute and refresh.")
            if not response.ok:
                raise SheetError(f"Google Sheets returned HTTP {response.status_code}. Check the tab name and retry.")
            return response.json()

        if not tab:
            sheets = [s["properties"] for s in
                      get("", fields="sheets(properties(sheetId,title,index))")["sheets"]]
            # The API omits zero values, so a missing sheetId or index means 0.
            linked = [s for s in sheets if s.get("sheetId", 0) == SHEET_GID]
            tab = (linked or sorted(sheets, key=lambda s: s.get("index", 0)))[0]["title"]
        name = "'" + tab.replace("'", "''") + "'"
        values = get("/values/" + quote(name, safe=""), valueRenderOption="FORMATTED_VALUE")
        return tab, project(values.get("values", []))


def matches(rows, term, status):
    term = term.strip().casefold()
    return [row for row in rows if (not status or row["PaymentStatus"] == status)
            and any(term in value.casefold() for value in row.values())]


def main():
    import streamlit as st

    st.set_page_config(page_title="Delivery lookup", page_icon="📦", layout="wide")
    if "auth" not in st.secrets:
        st.title("Delivery lookup")
        st.error("Google login is not set up. Add the [auth] section from the README to Streamlit Secrets.")
        return
    if not st.user.is_logged_in:
        st.session_state.pop("deliveries", None)
        st.title("Delivery lookup")
        st.write("Sign in with a Google account that can view the delivery sheet.")
        st.button("Sign in with Google", type="primary", on_click=st.login)
        return

    title, refresh, leave = st.columns([5, 1, 1])
    title.title("Delivery lookup")
    title.caption(f"Signed in as {st.user.get('email', '')}")
    if refresh.button("Refresh", type="primary", width="stretch"):
        st.session_state.pop("deliveries", None)
    leave.button("Sign out", width="stretch", on_click=st.logout)
    if "deliveries" not in st.session_state:
        token = st.user.tokens.get("access")
        if not token:
            st.error('No Google access token. Add expose_tokens = ["access"] under [auth] in Secrets, '
                     "then sign out and sign in again.")
            return
        try:
            with st.spinner("Reading Google Sheets…"):
                st.session_state.deliveries = load_sheet(token, st.secrets.get("TAB_NAME", ""))
        except LoginExpired:
            st.warning("Your Google sign-in has expired (it lasts about one hour).")
            st.button("Sign in again", type="primary", on_click=st.login)
            return
        except SheetError as error:
            st.error(str(error))
            return
        except Exception:
            st.error("Could not connect to Google Sheets. Check your connection, then refresh.")
            return
    tab, rows = st.session_state.deliveries
    search, payment = st.columns([3, 1])
    term = search.text_input("Search all seven fields", placeholder="Customer, phone, address or page number")
    statuses = sorted({r["PaymentStatus"] for r in rows if r["PaymentStatus"]})
    status = payment.selectbox("Payment status", [""] + statuses, format_func=lambda s: s or "All statuses")
    found = matches(rows, term, status)
    st.caption(f"{tab}  ·  {len(found):,} of {len(rows):,} deliveries")
    if not found:
        st.info("No matching deliveries.")
        return
    pages = (len(found) + 49) // 50
    page = st.selectbox("Page", range(1, pages + 1)) if pages > 1 else 1
    st.dataframe(found[(page - 1) * 50:page * 50], hide_index=True, width="stretch")


if __name__ == "__main__":
    main()
