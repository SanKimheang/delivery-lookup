"""Deploy as a private Streamlit Community Cloud app."""
import json
import re
from urllib.parse import quote

SHEET_ID = "1JJxxZ06tx7MaiIGUTdv3hbM0vqiXiJR7rVPkrQEuqUs"
FIELDS = "LocationType CustomerName Address PaymentStatus CustomerPhone PageNumber Timestamp".split()
SCOPE = "https://www.googleapis.com/auth/spreadsheets.readonly"


class SheetError(Exception):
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


def load_sheet(raw_key, tab):
    from google.oauth2.service_account import Credentials
    from google.auth.transport.requests import AuthorizedSession

    if isinstance(raw_key, str):
        try:
            # strict=False tolerates real newlines pasted inside private_key
            info = json.loads(raw_key.strip(), strict=False)
        except ValueError:
            raise SheetError("GOOGLE_SERVICE_ACCOUNT is not valid JSON. Paste the entire key file, "
                             "from { to }, between the triple single quotes.")
    else:  # secrets written as a TOML table [GOOGLE_SERVICE_ACCOUNT]
        info = dict(raw_key)
    if not isinstance(info, dict) or info.get("type") != "service_account":
        raise SheetError("Use a Google service account JSON key in Streamlit Secrets "
                         '(it must contain "type": "service_account").')
    missing = [k for k in ("client_email", "private_key", "token_uri") if not info.get(k)]
    if missing:
        raise SheetError("Service account JSON is incomplete, missing: " + ", ".join(missing))
    info["private_key"] = info["private_key"].replace("\\n", "\n")
    try:
        credentials = Credentials.from_service_account_info(info, scopes=[SCOPE])
    except ValueError:
        raise SheetError("The private_key in the service account JSON is damaged. "
                         "Download a fresh JSON key and paste it unchanged.")
    base = f"https://sheets.googleapis.com/v4/spreadsheets/{SHEET_ID}"
    with AuthorizedSession(credentials) as session:
        def get(path, **params):
            response = session.get(base + path, params=params, timeout=25)
            if response.status_code in (403, 404):
                raise SheetError("Enable Google Sheets API and share the sheet with the service account as Viewer.")
            if response.status_code == 429:
                raise SheetError("Google's request limit was reached. Wait a minute and refresh.")
            if not response.ok:
                raise SheetError(f"Google Sheets returned HTTP {response.status_code}. Check the tab name and retry.")
            return response.json()

        if not tab:
            sheets = get("", fields="sheets(properties(title,index))")["sheets"]
            tab = min(sheets, key=lambda s: s["properties"].get("index", 0))["properties"]["title"]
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
    title, action = st.columns([5, 1])
    title.title("Delivery lookup")
    if action.button("Refresh", type="primary", use_container_width=True):
        st.session_state.pop("deliveries", None)
    if "deliveries" not in st.session_state:
        try:
            with st.spinner("Reading Google Sheets…"):
                st.session_state.deliveries = load_sheet(
                    st.secrets["GOOGLE_SERVICE_ACCOUNT"], st.secrets.get("TAB_NAME", ""))
        except SheetError as error:
            st.error(str(error))
            return
        except (FileNotFoundError, KeyError, ValueError, TypeError):
            st.error("Check GOOGLE_SERVICE_ACCOUNT in Streamlit Secrets. Use the complete service account JSON.")
            return
        except Exception:
            st.error("Could not connect to Google Sheets. Check your key and connection, then refresh.")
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
    st.dataframe(found[(page - 1) * 50:page * 50], hide_index=True, use_container_width=True)


if __name__ == "__main__":
    main()
