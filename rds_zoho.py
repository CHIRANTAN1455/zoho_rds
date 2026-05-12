import pymysql
import requests
import json
import os
from datetime import datetime

# =============================
# ENV VARIABLES (SET IN LAMBDA)
# =============================
RDS_HOST = os.environ['RDS_HOST']
RDS_USER = os.environ['RDS_USER']
RDS_PASSWORD = os.environ['RDS_PASSWORD']
RDS_DB = os.environ['RDS_DB']

CLIENT_ID = os.environ['CLIENT_ID']
CLIENT_SECRET = os.environ['CLIENT_SECRET']
REFRESH_TOKEN = os.environ['REFRESH_TOKEN']
ORG_ID = "60064875796"

# Zoho data center: use the same region as the Zoho Books org (US=.com, EU=.eu, IN=.in, AU=.com.au).
# If these are wrong, OAuth/API often returns HTML IAM error pages instead of JSON.
ZOHO_ACCOUNTS_HOST = os.environ.get("ZOHO_ACCOUNTS_HOST", "accounts.zoho.com")
ZOHO_BOOKS_HOST = os.environ.get("ZOHO_BOOKS_HOST", "books.zoho.com")


def _zoho_api_error(operation: str, response: requests.Response) -> str:
    text = (response.text or "")[:800]
    if "text/html" in (response.headers.get("Content-Type") or "").lower() or text.lstrip().startswith("<"):
        return (
            f"{operation} returned HTML (HTTP {response.status_code}) — often wrong Zoho data center. "
            f"Set ZOHO_ACCOUNTS_HOST and ZOHO_BOOKS_HOST to match your org (e.g. accounts.zoho.eu / books.zoho.eu). "
            f"Body preview: {text[:200]!r}"
        )
    return f"{operation} failed HTTP {response.status_code}: {text}"


# =============================
# TOKEN
# =============================
def get_access_token():
    url = f"https://{ZOHO_ACCOUNTS_HOST}/oauth/v2/token"
    response = requests.post(
        url,
        params={
            "refresh_token": REFRESH_TOKEN,
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "grant_type": "refresh_token"
        },
        timeout=60,
    )
    try:
        body = response.json()
    except ValueError:
        raise RuntimeError(_zoho_api_error("OAuth token refresh", response)) from None
    if response.status_code != 200 or "access_token" not in body:
        err = body.get("error") or body.get("message") or body
        raise RuntimeError(f"OAuth token refresh failed: {err}")
    return body["access_token"]

# =============================
# FETCH DATA
# =============================
def fetch_data(last_sync):
    conn = pymysql.connect(
        host=RDS_HOST,
        user=RDS_USER,
        password=RDS_PASSWORD,
        database=RDS_DB,
        cursorclass=pymysql.cursors.DictCursor
    )

    query = f"""
    SELECT *
    FROM transactions
    WHERE created_at > '{last_sync}'
    ORDER BY created_at ASC
    LIMIT 100
    """

    with conn.cursor() as cursor:
        cursor.execute(query)
        data = cursor.fetchall()

    conn.close()
    return data

# =============================
# TRANSFORM
# =============================
def transform(row):
    return {
        "customer_name": f"{row.get('Visitor_FirstName','')} {row.get('Visitor_LastName','')}".strip(),
        "reference_number": str(row.get("BOOKING_TXN_ID")),
        "amount": float(row.get("AMOUNT", 0)),
        "description": row.get("LOUNGE_NAME", "Service")
    }

# =============================
# ZOHO CALLS
# =============================
def create_customer(name, token):
    url = f"https://{ZOHO_BOOKS_HOST}/api/v3/contacts?organization_id={ORG_ID}"
    headers = {
        "Authorization": f"Zoho-oauthtoken {token}",
        "Content-Type": "application/json"
    }

    payload = {"contact_name": name}
    res = requests.post(url, headers=headers, json=payload, timeout=60)

    if res.status_code == 201:
        return res.json()["contact"]["contact_id"]
    raise RuntimeError(_zoho_api_error("create_customer", res))

def create_invoice(customer_id, data, token):
    url = f"https://{ZOHO_BOOKS_HOST}/api/v3/invoices?organization_id={ORG_ID}"
    headers = {
        "Authorization": f"Zoho-oauthtoken {token}",
        "Content-Type": "application/json"
    }

    payload = {
        "customer_id": customer_id,
        "reference_number": data["reference_number"],
        "line_items": [
            {
                "name": data["description"],
                "rate": data["amount"],
                "quantity": 1
            }
        ]
    }

    res = requests.post(url, headers=headers, json=payload, timeout=60)

    if res.status_code != 201:
        raise RuntimeError(_zoho_api_error("create_invoice", res))

# =============================
# HANDLER
# =============================
def lambda_handler(event, context):
    last_sync = event.get("last_sync", "2000-01-01 00:00:00")

    token = get_access_token()
    rows = fetch_data(last_sync)

    processed = 0
    failed = []

    for row in rows:
        try:
            data = transform(row)

            customer_id = create_customer(data["customer_name"], token)
            create_invoice(customer_id, data, token)

            processed += 1

        except Exception as e:
            failed.append({
                "row": row,
                "error": str(e)
            })

    return {
        "processed": processed,
        "failed": len(failed),
        "last_sync": str(rows[-1]["created_at"]) if rows else last_sync,
        "errors": failed[:5]  # sample
    }