# 🚀 How to Deploy Python RDS → Zoho Pipeline on AWS Lambda

This guide walks you through deploying your Python migration script on AWS Lambda with proper configuration and scheduling.

---

## 🧱 1. Create Lambda Function

1. Go to AWS Console → **Lambda**
2. Click **Create Function**
3. Choose:

   * Runtime: **Python 3.10 (or higher)**
   * Architecture: **x86_64**
4. Set:

   * Memory: **512 MB (minimum)**
   * Timeout: **5–10 minutes**

---

## 🔐 2. Configure Environment Variables

In Lambda → **Configuration → Environment Variables**, add:

```
RDS_HOST=your-rds-endpoint
RDS_USER=your-username
RDS_PASSWORD=your-password
RDS_DB=your-database

CLIENT_ID=your-zoho-client-id
CLIENT_SECRET=your-zoho-client-secret
REFRESH_TOKEN=your-refresh-token
```

Optional (if your Zoho Books org is **not** on the US data center — see Zoho Books URL: `books.zoho.eu`, `books.zoho.in`, etc.):

```
ZOHO_ACCOUNTS_HOST=accounts.zoho.eu
ZOHO_BOOKS_HOST=books.zoho.eu
```

### Zoho OAuth: where these values come from

| Value | Where you get it |
| ----- | ---------------- |
| **Client ID** | [Zoho API Console](https://api-console.zoho.com) (use `api-console.zoho.eu` / `.in` etc. if your org matches) → your client → **Client ID** |
| **Client Secret** | Same client in API Console → **Client Secret** (copy when shown; regenerate if lost) |
| **Refresh token** | Not listed permanently in the console. Complete OAuth once: open the **authorize** URL (with `access_type=offline` and the right **Books** scopes), approve, then exchange the returned **`code`** for tokens via `POST .../oauth/v2/token` with `grant_type=authorization_code`. The response includes **`refresh_token`** — save it. (Some setups use a **Self Client** / generate-code flow in the console instead.) |

The token endpoint expects **form-urlencoded** parameters, **not** a JSON body. Do not send browser `Cookie` headers for this server-side call.

### Example: refresh access token with `curl`

Replace placeholders with real values. Use the **same** `accounts.zoho.*` host as your org (e.g. `accounts.zoho.eu` for EU).

```bash
curl --location 'https://accounts.zoho.com/oauth/v2/token' \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'grant_type=refresh_token' \
  --data-urlencode 'refresh_token=YOUR_REFRESH_TOKEN' \
  --data-urlencode 'client_id=YOUR_CLIENT_ID' \
  --data-urlencode 'client_secret=YOUR_CLIENT_SECRET'
```

**Authorize URL shape** (to obtain `code` the first time; `redirect_uri` must match the API Console exactly):

```
https://accounts.zoho.com/oauth/v2/auth?scope=ZohoBooks.fullaccess.all&client_id=YOUR_CLIENT_ID&response_type=code&access_type=offline&redirect_uri=YOUR_REDIRECT_URI
```

---

## 📦 3. Package Dependencies

Lambda does not include external libraries like `pymysql` or `requests`.

### Option A: Create Deployment Package

```bash
mkdir lambda_package
cd lambda_package

pip install pymysql requests -t .

# Copy your lambda_function.py here
cp ../lambda_function.py .

zip -r function.zip .
```

Upload `function.zip` to Lambda.

---

## 🌐 4. Configure VPC Access (IMPORTANT)

If your RDS is private:

1. Go to Lambda → **Configuration → VPC**
2. Select:

   * Same **VPC as RDS**
   * Private subnets
3. Attach Security Group:

   * Allow outbound traffic
   * RDS SG should allow inbound from Lambda SG

---

## ⏰ 5. Set Up Scheduled Trigger

Use EventBridge (CloudWatch):

1. Go to **EventBridge → Rules**
2. Create Rule:

   * Type: **Schedule**
   * Expression:

     ```
     rate(5 minutes)
     ```
3. Add Target:

   * Select your Lambda function

---

## 🧪 6. Test the Function

Create a test event:

```json
{
  "last_sync": "2024-01-01 00:00:00"
}
```

Click **Test** and verify:

* Data is fetched from RDS
* Records are pushed to Zoho
* Response contains `processed` and `failed`

---

## 📊 7. Monitor Logs

Go to:

**CloudWatch → Logs → /aws/lambda/your-function-name**

Check for:

* Errors
* API failures
* Processing counts

---

## 🚀 10. Recommended Production Upgrade For Mass Transfers

For scaling:

```
Lambda (Scheduler)
   ↓
SQS Queue
   ↓
Lambda Workers (Parallel Processing)
   ↓
Zoho API
```

Benefits:

* Parallel execution
* Retry support
* Better failure handling

---

## ✅ Summary

| Step | Action               |
| ---- | -------------------- |
| 1    | Create Lambda        |
| 2    | Add env variables    |
| 3    | Package dependencies |
| 4    | Configure VPC        |
| 5    | Add scheduler        |
| 6    | Test                 |
| 7    | Monitor logs         |

---

**You're now ready to run your RDS → Zoho pipeline on AWS Lambda 🎯**
