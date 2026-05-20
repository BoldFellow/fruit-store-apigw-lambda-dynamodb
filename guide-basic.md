# Fruit Store Inventory API
### API Gateway · Lambda · DynamoDB

This guide builds a serverless REST API for a fruit store. The API manages inventory (fruits and their stock levels) and processes customer orders. When a customer places an order, the stock automatically decrements. If there is not enough stock, the system returns an out-of-stock response — no data is modified.

---

## API Resources

| Resource | Analogy |
|---|---|
| `/fruits` | The inventory board (all fruits) |
| `/fruits/{name}` | A specific fruit shelf (one fruit by name) |
| `/orders` | The cash register (customer purchases) |

> **Why is `/orders` separate?** It represents a customer action (a purchase), not a description of a fruit. In REST design, different nouns get different resources.

---

## The Six API Methods

| Method | Resource | Action |
|---|---|---|
| `POST` | `/fruits` | Add a new fruit to inventory |
| `GET` | `/fruits` | List all fruits and their stock levels |
| `GET` | `/fruits/{name}` | Check one fruit by its name |
| `PUT` | `/fruits/{name}` | Restock or remove stale stock |
| `DELETE` | `/fruits/{name}` | Remove a fruit from inventory |
| `POST` | `/orders` | Customer places an order (decrements stock) |

---

## Prerequisites

- An AWS account
- Access to the AWS Management Console
- An IAM user/role with permissions for DynamoDB, Lambda, API Gateway, IAM, and CloudWatch Logs
- The AWS CLI installed and configured (optional for CLI deployment)

---

## Step 1: Create the DynamoDB Table

1. Go to **Amazon DynamoDB** in the AWS Console
2. Click **Tables → Create table**
3. Configure the table:
   - **Table name:** `FruitsTable`
   - **Partition key:** `name` (String)
   - **Sort key:** leave blank
4. Under **Table settings**, select **Customize settings**
5. Under **Capacity mode**, select **On-demand**
6. Click **Create table** and wait for status `Active`

> **Why `name` as the partition key here?** In this lab, each fruit name is unique, so operations are easier to test without copying long IDs.

---

## Step 2: Create the IAM Role for Lambda

1. Go to **IAM → Roles → Create role**
2. Select **AWS service** as the trusted entity type, choose **Lambda**
3. Click **Next**, then **Create policy** (opens a new tab)
4. In the policy editor, select **JSON** and paste:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "dynamodb:PutItem",
        "dynamodb:GetItem",
        "dynamodb:Scan",
        "dynamodb:UpdateItem",
        "dynamodb:DeleteItem"
      ],
      "Resource": "arn:aws:dynamodb:*:*:table/FruitsTable"
    },
    {
      "Effect": "Allow",
      "Action": [
        "logs:CreateLogGroup",
        "logs:CreateLogStream",
        "logs:PutLogEvents"
      ],
      "Resource": "arn:aws:logs:*:*:*"
    }
  ]
}
```

5. Name the policy **`LambdaFruitStorePolicy`** → **Create policy** → close the tab
6. Back in the role creation tab, refresh the policy list and attach `LambdaFruitStorePolicy`
7. Name the role **`LambdaFruitStoreRole`** → **Create role**

> **Note:** This role grants only the actions needed — Lambda can read/write `FruitsTable` and write logs. Nothing more.

---

## Step 3: Create the Lambda Function

1. Go to **AWS Lambda → Create function**
2. Select **Author from scratch** and configure:
   - **Function name:** `FruitStoreHandler`
   - **Runtime:** Python 3.9
   - **Architecture:** x86_64
3. Under **Permissions**, select **Use an existing role** → `LambdaFruitStoreRole`
4. Click **Create function**
5. In the **Code** tab, replace the default code with the contents of `fruit_store_api_handler.py`
6. Click **Deploy**
7. Go to **Configuration → Environment variables → Edit**
8. Add environment variable:
   - **Key:** `TABLE_NAME`
   - **Value:** `FruitsTable`
9. Click **Save**

> **Note:** One Lambda handles all six routes. It reads the resource path (which counter) and the HTTP method (which sign) from each request to determine what action to take.

---

## Step 4: Create the API Gateway REST API

1. Go to **API Gateway → Create API**
2. Under **REST API** (not the private option), click **Build**
3. Select **New API** and configure:
   - **API name:** `FruitStoreAPI`
   - **Description:** `Fruit Store Inventory and Orders API`
   - **API endpoint type:** Regional
4. Click **Create API**

---

## Step 5: Create Resources and Methods

API Gateway rejects any request that does not match a configured resource and method — this is by design.

### Resource 1: `/fruits`

1. In the Resources panel, select the root resource `/`
2. Click **Create resource** → set name to `fruits` → **Create resource**

**POST /fruits** (add a new fruit):
- Select `/fruits` → **Create method**
- Method type: `POST`, Integration: Lambda function, Lambda proxy integration: ✓, Function: `FruitStoreHandler`
- Click **Create method**

**GET /fruits** (list all fruits):
- Select `/fruits` → **Create method** → same settings with method type `GET`

---

### Resource 2: `/fruits/{name}`

1. Select the `/fruits` resource → **Create resource**
2. Set **Resource name** to `fruit` and **Resource path** to `{name}`
3. Ensure **Proxy resource** is **NOT** checked → **Create resource**

**GET /fruits/{name}** (check one fruit):
- Select `/fruits/{name}` → **Create method** → `GET` with Lambda proxy integration → **Create method**

**PUT /fruits/{name}** (restock or remove stale stock):
- Select `/fruits/{name}` → **Create method** → `PUT` with Lambda proxy integration → **Create method**

**DELETE /fruits/{name}** (remove a fruit):
- Select `/fruits/{name}` → **Create method** → `DELETE` with Lambda proxy integration → **Create method**

---

### Resource 3: `/orders`

1. In the Resources panel, select the **root resource `/`**
2. Click **Create resource** → set name to `orders` → **Create resource**

**POST /orders** (customer places an order):
- Select `/orders` → **Create method** → `POST` with Lambda proxy integration → **Create method**

> **Note:** `/orders` is created at the root level, not under `/fruits`. Orders are a separate concept (a customer action), not a type of fruit.

---

## Step 6: Deploy the API

1. Click **Deploy API**
2. Under **Stage**, select **New stage**
3. Set **Stage name** to `dev`
4. Click **Deploy**
5. Copy the **Invoke URL** from the top of the stage editor:

```
https://abc123def0.execute-api.us-east-1.amazonaws.com/dev
```

---

## Step 7: Test in API Gateway Console (pure APIGW flow)

This basic guide stays API Gateway + Lambda + DynamoDB only.

1. Open **API Gateway -> APIs -> FruitStoreAPI**
2. In **Resources**, select the method to test
3. Click the **Test** tab
4. Enter request body/path params and click **Test**

Use this sequence:

**1. Add Mangoes**
```json
{"name":"Mango","price":3.5,"quantity":100}
```
Save name `Mango` for follow-up requests.

**2. Add Apples**
```json
{"name":"Apple","price":1.2,"quantity":50}
```
Save name `Apple` for follow-up requests.

**3. List fruits**  
Test `GET /fruits` (no body).

**4. Get one fruit**  
Test `GET /fruits/{name}` with `name=Mango`.

**5. Restock**
```json
{"add_quantity":25}
```
Test `PUT /fruits/{name}` with `name=Mango`.

**6. Remove stale stock**
```json
{"remove_quantity":10}
```
Test `PUT /fruits/{name}` with `name=Mango`.

**7. Place order**
```json
{"fruit_name":"Mango","quantity":10}
```
Test `POST /orders`.

**8. Oversized order (expect 409)**
```json
{"fruit_name":"Mango","quantity":999}
```
Test `POST /orders`.

**9. Delete Apple**  
Test `DELETE /fruits/{name}` with `name=Apple`.

### Step 7 (Optional): curl examples for each API method
Replace `YOUR_API_URL` with your Invoke URL from Step 6.

**POST /fruits**
```bash
curl -X POST YOUR_API_URL/fruits \
  -H "Content-Type: application/json" \
  -d '{"name":"Mango","price":3.5,"quantity":100}'
```

**GET /fruits**
```bash
curl YOUR_API_URL/fruits
```

**GET /fruits/{name}**
```bash
curl YOUR_API_URL/fruits/Mango
```

**PUT /fruits/{name}** (restock)
```bash
curl -X PUT YOUR_API_URL/fruits/Mango \
  -H "Content-Type: application/json" \
  -d '{"add_quantity":25}'
```

**PUT /fruits/{name}** (remove stale stock)
```bash
curl -X PUT YOUR_API_URL/fruits/Mango \
  -H "Content-Type: application/json" \
  -d '{"remove_quantity":10}'
```

**DELETE /fruits/{name}**
```bash
curl -X DELETE YOUR_API_URL/fruits/Apple
```

**POST /orders**
```bash
curl -X POST YOUR_API_URL/orders \
  -H "Content-Type: application/json" \
  -d '{"fruit_name":"Mango","quantity":10}'
```

> When this works, continue to `Guide.md` for the upgrade path (Amplify-hosted UI + Streams/SNS alerts + Cognito).

---

## Step 8: Deploy via CloudFormation

Deploy the entire stack automatically using `APIGW Lambda DynamoDB.yaml`.

**Console:**
1. Go to **CloudFormation → Create stack → With new resources (standard)**
2. Select **Upload a template file** and upload `APIGW Lambda DynamoDB.yaml`
3. Set **Stack name** to `fruit-store-stack`
4. Review parameters: `StageName` (dev/staging/prod), `TableName` (FruitsTable)
5. Click Next twice, acknowledge IAM resource creation, click **Submit**
6. After `CREATE_COMPLETE`, find the API endpoint in the **Outputs** tab

**CLI:**
```bash
aws cloudformation create-stack \
    --stack-name fruit-store-stack \
    --template-body file://APIGW\ Lambda\ DynamoDB.yaml \
    --capabilities CAPABILITY_NAMED_IAM
```

---

## Summary

This lab builds a serverless fruit store inventory system using three AWS services:

| Service | Role |
|---|---|
| **API Gateway** | The mall directory and shop counters. Routes HTTP requests to the right handler based on resource and method. |
| **Lambda** | The shop worker. Reads the resource and method, performs the action, returns a response. |
| **DynamoDB** | The stockroom. Stores each fruit by `name` with price and quantity. Uses atomic operations to ensure stock counts are always accurate — even under concurrent orders. |

**Key concepts demonstrated:**
- REST resources as nouns (`/fruits`, `/orders`) and methods as verbs
- Why `/orders` is separate from `/fruits` (different domain concept)
- Why `name` is used as the partition key in this lab (simple testing flow)
- Atomic stock decrement with `ConditionExpression` (prevents overselling)
- Dual-purpose `PUT`: `add_quantity` (restock) or `remove_quantity` (stale stock)
- `409` responses include `remaining_stock` so callers can resubmit correctly
- Least-privilege IAM (the worker's badge only grants what is needed)
- Infrastructure-as-code with CloudFormation (the franchise manual)
- Upgrade path available in `Guide.md` for Amplify UI and Streams/SNS alerts
