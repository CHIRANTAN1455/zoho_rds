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

## ❌ 8. Failure Handling (Recommended)

Enhance reliability:

* Store failed records in **S3**
* Add retry mechanism
* Log structured JSON errors

---

## ⚠️ 9. Key Limitations

* Max execution time: **15 minutes**
* No background workers
* No persistent memory
* API rate limits must be handled

---

## 🚀 10. Recommended Production Upgrade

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

## 💡 Next Steps

You can extend this setup with:

* Deduplication using `BOOKING_TXN_ID`
* Customer caching
* Payment reconciliation
* S3-based retry pipeline

---

**You're now ready to run your RDS → Zoho pipeline on AWS Lambda 🎯**
