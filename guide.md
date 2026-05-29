# Fruit Store Inventory API
### API Gateway · Lambda · DynamoDB

This guide builds a serverless REST API for a fruit store. The API manages inventory (fruits and their stock levels) and processes customer orders. When a customer places an order, the stock automatically decrements. If there is not enough stock, the system returns an out-of-stock response — no data is modified.

---

## Templates in this repo (optional automate)

Most of this guide assumes you click through the Console. Two CloudFormation files match the codebase:

| File | What it provisions |
|---|---|
| **`APIGW Lambda DynamoDB.yaml`** | DynamoDB table, Fruit Store Lambda, API Gateway REST API (no Streams, Cognito, or Amplify). |
| **`FuitStore - Cognito Amplify  APIGW Lambda DynamoDB - with Streams.yaml`** | Above plus DynamoDB Streams, SNS alerts Lambda, Cognito (`Admins` / `Customers`), Amplify Hosting **app shell** (ZIP or Git deployment still yours), REGIONAL REST API with **public `GET /fruits`** and Cognito on the other routes. |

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
- An IAM user/role with permissions for DynamoDB, Lambda, API Gateway, IAM, Cognito, Amplify (if using the Hosting console path), SNS, CloudWatch Logs, and CloudFormation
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

> **Why `name` as the partition key here?** In this lab, each fruit name is unique, so testing is easier without copying long IDs.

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

### Lambda invocation permission

The first times you attach **Lambda proxy** integrations, the console prompts to grant **API Gateway** permission to invoke **`FruitStoreHandler`**. Choose **Allow** / **OK**—without it, invokes fail (typically **`502`**/`500` integration errors).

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

**Deployments are snapshots.** After you later change authorization, integrations, or CORS, the console **Resource** tree shows the latest settings, but **callers hit whatever the stage last deployed.** Use **Deploy API** again onto `dev` (or run a CloudFormation stack update that replaces **`AWS::ApiGateway::Deployment`**) whenever method settings change yet public tests still behave like the old API.

---

## Step 7: Add Streams + SNS alerts first (manual Console path)

Build the event-driven alerts layer manually before adding the website.

1. **Enable stream on DynamoDB table**
   - Open **DynamoDB -> Tables -> FruitsTable -> Exports and streams**
   - Under stream details, click **Turn on**
   - Select **New and old images**

2. **Create SNS topic**
   - Open **SNS -> Topics -> Create topic**
   - Type: **Standard**
   - Name: `FruitStoreAlertsTopic`
   - Create and copy the Topic ARN

3. **Create SNS email subscription**
   - In the topic, click **Create subscription**
   - Protocol: `Email`
   - Endpoint: your email
   - Confirm from inbox

4. **Create IAM policy for stream processor**
   - Open **IAM -> Policies -> Create policy -> JSON**
   - Allow:
     - `sns:Publish` on alerts topic ARN
     - `dynamodb:DescribeStream`, `dynamodb:GetRecords`, `dynamodb:GetShardIterator`, `dynamodb:ListStreams` on table stream ARN
     - CloudWatch Logs write permissions

5. **Create stream processor IAM role**
   - Open **IAM -> Roles -> Create role -> Lambda**
   - Attach the policy from step 4
   - Name role: `StreamProcessorRole`

6. **Create stream processor Lambda**
   - Open **Lambda -> Create function**
   - Name: `FruitStoreStreamProcessor`
   - Runtime: Python 3.9+
   - Execution role: `StreamProcessorRole`
   - Paste code from `stream_processor.py`
   - Deploy
   - Add environment variables:
     - `ALERTS_TOPIC_ARN=<your topic arn>`
     - `LOW_STOCK_THRESHOLD=10`

7. **Attach DynamoDB stream trigger**
   - Open `FruitStoreStreamProcessor`
   - **Configuration -> Triggers -> Add trigger**
   - Source: DynamoDB
   - Table stream: `FruitsTable`
   - Starting position: `LATEST`
   - Enable trigger

8. **Validate stream alerts**
   - Reduce inventory below threshold -> **LOW STOCK** email
   - Reduce inventory to 0 -> **OUT OF STOCK** email
   - Increase inventory -> no low-stock alert

---

## Step 8: Enable CORS + host the SPA on Amplify Hosting (manual Console path)

Now add the browser client after Streams is working. This lab assumes **Amplify Hosting** serves `app/web/index.html` (HTTPS), not raw S3 static website buckets.

**Suggested Console order for Steps 8 → 9 (avoids rework):**

1. **Step 8.1–8.2** — Turn on CORS (**Deploy API** after CORS), then create the Amplify app and **`main`** branch so you have a real **`https://main.<app-id>.amplifyapp.com`** URL.
2. **Step 9** — Create the Cognito pool, Hosted UI domain, and app client; paste **that Amplify HTTPS URL** (both with and without trailing **`/`**) into callback and sign-out allow-lists; add the API Gateway **Cognito authorizer** and attach it to the protected methods (**9.5–9.6**); **Deploy API** again.
3. **Step 8.3–8.4** — Fill **`FRUIT_STORE_ENV`** with the new pool id, client id, and Hosted UI hostname; build the ZIP; upload to Amplify **`main`**; open the live URL and set **API Base URL**.

You can still follow the numbered sections as written; you may need a **second** Amplify deploy after Cognito values exist.

### 8.1 Enable API CORS for browser requests
For each resource (`/fruits`, `/fruits/{name}`, `/orders`):
1. Select resource in API Gateway
2. Click **Actions -> Enable CORS**
3. Keep default headers and methods (include `GET,POST,PUT,DELETE,OPTIONS`)
4. Click **Enable CORS and replace existing CORS headers**
5. Deploy API to stage `dev`

### 8.1.1 If "Enable CORS" fails, configure OPTIONS manually (Lambda proxy safe)
For each resource (`/fruits`, `/fruits/{name}`, `/orders`):
1. Create `OPTIONS` method with **Mock** integration
2. In **Method response** (200), add headers:
   - `Access-Control-Allow-Origin`
   - `Access-Control-Allow-Headers`
   - `Access-Control-Allow-Methods`
3. In **Integration response** (200), map:
   - `Access-Control-Allow-Origin` -> `'*'`
   - `Access-Control-Allow-Headers` -> `'Content-Type,X-Amz-Date,Authorization,X-Api-Key,X-Amz-Security-Token'`
   - `Access-Control-Allow-Methods`:
     - `/fruits`: `'GET,POST,OPTIONS'`
     - `/fruits/{name}`: `'GET,PUT,DELETE,OPTIONS'`
     - `/orders`: `'POST,OPTIONS'`
4. Deploy API to `dev`

> Common mistake: `Allow-Headers` and `Allow-Methods` values get swapped.

### 8.2 Create or open an Amplify app and branch
If you followed **Step 9** Cognito URLs first: use your real **`https://main.<app-id>.amplifyapp.com`** as callback/sign-out in the Cognito app client later.

Otherwise (console-only SPA first):
1. Open **AWS Amplify** in the console → **Create new app** → **Deploy without Git** (or **Host web app** → **Get started** without connecting Git—wording varies slightly by console revision).
2. **App name:** any label (e.g. `FruitStore-UI`) → **Next**.
3. **Branch name:** **`main`** (matches this lab and the CloudFormation template) → **Next**.
4. **Build settings:** for a single static `index.html`, choose or confirm a **static hosting** / default build that serves the file at the site root (no framework build required). If the wizard offers **Start build** with an empty app, you can proceed—you will replace content with your ZIP in the next step.
5. **Save and deploy** (or **Create app**). Wait until the app shows a **Hosting** URL for branch **`main`** (format **`https://main.<app-id>.amplifyapp.com`**). Copy it; you need it for Cognito allow-lists in Step 9.

### 8.2.1 Upload the SPA (ZIP at repository root)

If the app was created empty or you need to replace `index.html`:

1. **Amplify** → your app → branch **`main`** → **Deploy updates** (or **Hosting** → **Deploy files** / **Drag and drop**—exact label varies).
2. Upload a **`.zip`** whose **root** contains **`index.html`** (not `web/index.html` nested inside a folder unless that folder is the doc root you configured).
3. Wait for the deployment job to finish (**Provision** / **Deploy** / **Verify** green).
4. Open the **Hosting default domain** link and confirm the page loads (errors are OK before **`FRUIT_STORE_ENV`** is filled).

### 8.3 Edit `FRUIT_STORE_ENV` and zip `index.html` at ZIP root
1. Set **`FRUIT_STORE_ENV`** in **`app/web/index.html`** (**`awsRegion`**, **`cognitoUserPoolId`**, **`cognitoWebClientId`**, **`cognitoHostedUiDomain`** — see Step 9.8 for the output mapping)
2. Create a ZIP whose root contains **`index.html`** (your earlier issue was nesting the file one folder deep)

### 8.4 Deploy and test
1. In Amplify, deploy the ZIP to **`main`**; wait until the Hosted URL is reachable
2. Open the Hosted URL (`https://main.<random>.amplifyapp.com`)
3. Set **API Base URL** to your API Gateway Invoke URL (Step 6)
4. Run add/list/get/update/order/delete from the UI

> Tip: Start with **Add fruit** and use the fruit `name` in update/order calls.

---

## Step 9: Add Cognito + Amplify auth (manual Console path)

This step secures the API and frontend with login + role-based access:
- `Admins` can create/update/delete fruits
- `Customers` can read fruits and place orders

**Substeps:** the sections below (**9.1–9.6**) capture the Cognito Hosted UI pieces and the API Gateway Cognito authorizer in the Console. If the wizard insists on a domain before Hosted UI edits, complete **9.4** immediately after **9.1**, then continue with **9.2**.

### 9.1 Create Cognito User Pool
1. Open **Amazon Cognito** → **User pools** → **Create user pool**
2. **Sign-in options:** e.g. **Email** (simplest for class labs)
3. **Password policy / MFA / self-registration:** choose what your class needs (defaults are fine for a demo)
4. **Required attributes:** `email` is enough for this lab
5. Review and **Create user pool**

### 9.2 Create app client and managed login settings
1. Open your pool → **App integration** (or **Applications** → **App clients**, depending on console version) → **Create app client**
2. **Name:** e.g. `FruitStore`
3. **Authentication flows** — enable (at minimum what the SPA needs):
   - `ALLOW_USER_SRP_AUTH`
   - `ALLOW_REFRESH_TOKEN_AUTH`
   - `ALLOW_USER_AUTH`
4. **Client secret:** **do not** generate a secret (this is a browser / public SPA; secrets belong on trusted backends only)
5. **Hosted UI (Managed login):** open **Edit** / **Configure** for the app client and set **OAuth 2.0** / **Login pages** as follows (labels vary):
   - Allowed callback URLs:
     - `https://your-amplify-domain.amplifyapp.com`
     - `https://your-amplify-domain.amplifyapp.com/`
   - Default redirect URL:
     - `https://your-amplify-domain.amplifyapp.com/`
   - Allowed sign-out URLs:
     - `https://your-amplify-domain.amplifyapp.com`
     - `https://your-amplify-domain.amplifyapp.com/`
   - **Important:** Hosted UI `/logout?logout_uri=…` compares **byte-for-byte**. If the app sends `…amplifyapp.com/` (trailing slash), that exact string must appear in **Allowed sign-out URLs**. A missing `/` often surfaces as a vague “redirect_uri” error on `/error`.

   - Replace `your-amplify-domain` with **`main.<app-id>`** if that is your Amplify URL (example: `main.d31abcd.amplifyapp.com`).

   - **Identity providers:** enable **Cognito user pool** (Hosted UI must know the pool can issue tokens)
   - **OAuth 2.0 grant types:** `Authorization code grant`
   - **OpenID Connect scopes:** `openid`, `email`, `profile`
6. **Save changes** on the app client / Hosted UI configuration

### 9.3 Create groups and users
1. In the pool → **Groups** → **Create group**:
   - Group name **`Admins`** (must match `cognitoAdminGroupName` in `app/web/index.html`, default **`Admins`**)
   - Group name **`Customers`**
2. **Users** → **Create user** (or invite):
   - Create at least one admin and assign group **`Admins`**
   - Create at least one shopper and assign group **`Customers`**
3. If you use **Invite** or **Force password change**, complete first sign-in through **Hosted UI** so the user has a password before testing the SPA

### 9.4 Create Cognito hosted UI domain
1. User pool → **App integration** → **Domain** (under **Hosted UI**)
2. **Create Cognito domain** → choose a **prefix** that is globally unique in the region (example: `fruit-store-auth`)
3. Note the full URL (you will strip `https://` for `FRUIT_STORE_ENV.cognitoHostedUiDomain`):
   - `https://<prefix>.auth.<region>.amazoncognito.com`

### 9.5 Configure API Gateway Cognito authorizer
1. **API Gateway** → your **REST API** → **Authorizers** → **Create New Authorizer**
2. **Name:** e.g. `CognitoPoolAuthorizer`
3. **Type:** `Cognito`
4. **Cognito User Pool:** select your pool
5. **Token Source:** `Authorization` (must match SPA header **`Authorization: Bearer …`**)
6. **Save**

### 9.6 Attach authorizer to API methods
For a console-built API where **every route** requires a JWT, attach your Cognito authorizer to:

- `POST /fruits`
- `GET /fruits/{name}`
- `PUT /fruits/{name}`
- `DELETE /fruits/{name}`
- `POST /orders`

Optionally attach it to **`GET /fruits`** as well if you want the catalog locked behind login.

**Console clicks (repeat per method that should require a JWT):**

1. **Resources** → select the resource (e.g. `/fruits` for `POST`, `/fruits/{name}` for `GET`/`PUT`/`DELETE`, `/orders` for `POST`)
2. Select the **HTTP method** (e.g. `POST`)
3. **Method request** → **Edit**
4. **Authorization:** `Cognito` (or `COGNITO_USER_POOLS`)
5. **Cognito User Pool authorizer:** pick the authorizer from **9.5**
6. **Save**
7. Leave **`OPTIONS`** as **`NONE`** on every resource (CORS preflight)

When finished, **Actions** → **Deploy API** → stage **`dev`** → **Deploy** (see Step 6 — stage snapshots).

To match the **full-stack template** (public storefront), set **`GET /fruits`** → **Method request** → **Authorization:** `NONE` (no authorizer) so the catalog works before sign-in; keep Cognito on all other routes above.

Full-stack **`FuitStore - Cognito Amplify  APIGW Lambda DynamoDB - with Streams.yaml`** matches the SPA behavior documented here:

| Concern | How the stack handles it |
|---|---|
| **`GET /fruits` without JWT** | Method authorization is **`NONE`** so the catalog loads before login. |
| **`ApiDeployment`** | The template **`Description`** bumps so stack updates publish a **new** deployment (`AWS::ApiGateway::Deployment` must **replace**, or `/dev` can keep enforcing old Cognito on `GET`). |
| **EDGE vs REGIONAL** | Explicit **`REGIONAL`** on **`AWS::ApiGateway::RestApi`**. If you omit this in CFN or Console, **`EDGE`** (CloudFront) can still respond with **`UnauthorizedException`** on anonymous `GET /fruits` even when Resource → Method Request shows **`NONE`** and OpenAPI export shows no security—**Test invoke** may return `200` while **`curl`/browser fail** (`x-cache: Error from cloudfront`, **`Via: cloudfront`**). Fix: **`REGIONAL`** (Console or **`aws apigateway update-rest-api --patch-operations`**) plus **deploy** the stage. |
| **Base stack** **`APIGW Lambda DynamoDB.yaml`** | Uses **`REGIONAL`** as well—keep **`REGIONAL`** for any reproduction of public read paths. |

If **`GET /fruits`** returns **`401`** after you already set **`NONE`**, first redeploy (Step 6), then verify endpoint type (**REGIONAL**).

### 9.7 Enforce roles in Lambda (RBAC)
In `fruit_store_api_handler.py`, enforce:
- Admin-only:
  - `POST /fruits`
  - `PUT /fruits/{name}`
  - `DELETE /fruits/{name}`
- Customer + Admin:
  - `GET /fruits`
  - `GET /fruits/{name}`
  - `POST /orders`

Implementation reads `event.requestContext.authorizer.claims["cognito:groups"]` and returns `403` if unauthorized.

### 9.8 Configure frontend auth in `app/web/index.html`

**Cognito + region** — edit **`window.FRUIT_STORE_ENV`** near the top of the page (Amplify CDN URL, optional overrides—see comments in-file):

| `FRUIT_STORE_ENV` key | Maps from stack Output / note |
|---|---|
| **`awsRegion`** | Region hosting the stack (e.g. `us-east-1`) |
| **`cognitoUserPoolId`** | **`CognitoUserPoolId`** |
| **`cognitoWebClientId`** | **`CognitoUserPoolClientId`** |
| **`cognitoHostedUiDomain`** | Hostname **only**, no `https://` (strip it from **`CognitoHostedUiDomain`**) |

Optional: **`cognitoRedirectSignIn` / `cognitoRedirectSignOut`** — leave **`null`** to derive redirects from the SPA origin (Amplify Hosted + trailing **`/`**). **`oauthUseAmplifyMainPrefix: true`** (default) prefixes **`main.`** on **`*.amplifyapp.com`** when the browser URL omits the branch label.

**API Base URL** is **not** in `FRUIT_STORE_ENV`: after **`CREATE_COMPLETE`**, paste **`ApiEndpointUrl`** into the **API Base URL** field in the UI; it persists via **localStorage** (`fruit_api_base_url` unless you renamed the keys).

**Amplify redirects vs Cognito allow-lists.** Cognito compares callback / **`logout_uri`** strings literally. Allow **both** HTTPS forms (**with and without** trailing **`/`**). Full-stack **`FuitStore - Cognito Amplify … - with Streams`** registers both automatically; manually, use **`CognitoHostedUiSpaUrlPair`**.

Developer helper: **`fruitStoreCognitoSpaUrls()`** in DevTools prints the SPA HTTPS URL pair inferred from **`FRUIT_STORE_ENV`**.

**Behavior:** Login / Hosted UI logout; JWT sent as **`Authorization: Bearer`** + hosted UI **id token** on protected routes. **Anonymous `GET /fruits`** skips the JWT. If **`401`** persists with **`Authorization: NONE`** in API Gateway, the page suggests **EDGE/REGIONAL** and redeploy. **`fruit_store_api_handler.py`** decides Admin vs Customer for mutating routes (`cognito:groups`).

### 9.9 Validate role behavior
Login as `Customer`:
- ✅ `GET /fruits`
- ✅ `GET /fruits/{name}`
- ✅ `POST /orders`
- ❌ `POST /fruits`
- ❌ `PUT/DELETE /fruits/{name}`

Login as `Admin`:
- ✅ All methods above

---

## Step 10: Optional template shortcut

**Base API only:** **`APIGW Lambda DynamoDB.yaml`** — DynamoDB, Lambda-backed REST API (**REGIONAL**), no Streams or auth layer.

**Full lab stack:** **`FuitStore - Cognito Amplify  APIGW Lambda DynamoDB - with Streams.yaml`** — adds DynamoDB Streams, SNS + stream Lambda, Cognito (**`AdminInitialEmail`** optional), Amplify **`main`** Hosting app (**no SPA bytes** in the bucket until you ZIP/Git deploy), REGIONAL REST API, **`GET /fruits`** with **`NONE`** auth, **`POST`/item routes** with Cognito. **Parameters** include **`StageName`**, **`TableName`**, **`AlertEmail`**, **`AmplifyAppName`**, **`CognitoDomainPrefix`**.

Notable CloudFormation outputs:

| Output | Typical use |
|---|---|
| **`ApiEndpointUrl`** | Paste into SPA **API Base URL** (localStorage), not `FRUIT_STORE_ENV` |
| **`CognitoUserPoolId`** | `FRUIT_STORE_ENV.cognitoUserPoolId` |
| **`CognitoUserPoolClientId`** | `FRUIT_STORE_ENV.cognitoWebClientId` |
| **`CognitoHostedUiDomain`** | `FRUIT_STORE_ENV.cognitoHostedUiDomain` (hostname only — strip `https://`) |
| **`CognitoHostedUiSpaUrlPair`** | Both callback/sign-out HTTPS forms for manual Cognito app client edits |
| **`AmplifyHostedSpaHttpsUrl`** | HTTPS with trailing **`/`** (compare to **`AmplifyDefaultDomain`** when wiring UI) |
| **`AlertsTopicArn`**, **`DynamoDBTableName`**, **`LambdaFunctionArn`** | Ops wiring / IAM / debugging |

**Still manual after `CREATE_COMPLETE`:**

1. **`app/web/index.html`** — Align **`FRUIT_STORE_ENV`** with outputs; zip **`index.html` at ZIP root**, deploy to Amplify **`main`**, open the Hosted HTTPS URL (`https://main.<AppId>.amplifyapp.com`).
2. **API changes** — If you edit **`AWS::ApiGateway::Method`** resources and `aws cloudformation deploy` leaves **`ApiDeployment`** unchanged, bump **`ApiDeployment`** **`Description`** in the YAML so AWS replaces **`AWS::ApiGateway::Deployment`** and publishes a new snapshot to **`ApiStage`**.
3. **`AdminInitialEmail`** — Optional one-time **Admins** bootstrap: Cognito emails an invitation with an **AWS-generated** temporary password; first Hosted UI sign-in replaces it.

---

## Summary

This lab implements a fruit inventory API (**API Gateway** → **Lambda** → **DynamoDB**) plus optional **Streams** → **Lambda** → **SNS** alerts and a Hosted UI SPA protected by **Cognito** (`Admins` vs `Customers`).

| Piece | Responsibility |
|---|---|
| **API Gateway** | Routes and methods; REGIONAL **`execute-api`**, optional Cognito on protected routes |
| **Lambda (`fruit_store_api_handler.py`)** | Parses `resource` + `httpMethod`, applies RBAC with `cognito:groups`, talks to DynamoDB |
| **DynamoDB** | Single-table inventory keyed by `name`; stream drives stock alerts |

The console steps above mirror what the **`FuitStore - Cognito Amplify … - with Streams`** template codifies—including **REGIONAL**, **anonymous catalog `GET`**, **`ApiDeployment`** replacement semantics, dual SPA URLs for Hosted UI—and match **`app/web/index.html`** + **`app/api/fruit_store_api_handler.py`** in this repo.
