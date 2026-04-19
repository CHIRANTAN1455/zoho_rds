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

# =============================
# TOKEN
# =============================
def get_access_token():
    response = requests.post(
        "https://accounts.zoho.com/oauth/v2/token",
        params={
            "refresh_token": REFRESH_TOKEN,
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "grant_type": "refresh_token"
        }
    )
    return response.json()["access_token"]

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
    url = f"https://books.zoho.com/api/v3/contacts?organization_id={ORG_ID}"
    headers = {
        "Authorization": f"Zoho-oauthtoken {token}",
        "Content-Type": "application/json"
    }

    payload = {"contact_name": name}
    res = requests.post(url, headers=headers, json=payload)

    if res.status_code == 201:
        return res.json()["contact"]["contact_id"]
    else:
        raise Exception(res.text)

def create_invoice(customer_id, data, token):
    url = f"https://books.zoho.com/api/v3/invoices?organization_id={ORG_ID}"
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

    res = requests.post(url, headers=headers, json=payload)

    if res.status_code != 201:
        raise Exception(res.text)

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