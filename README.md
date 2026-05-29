# Fruit Store — API Gateway + Lambda + DynamoDB

![Architecture](architecture.png)

> Build a serverless REST API from scratch: design resources, wire up Lambda, persist to DynamoDB, and serve a static web UI from S3.

## What you'll deploy

- **API Gateway** (REST API) — six endpoints managing fruit inventory and customer orders
- **AWS Lambda** — single function handling all API routes; optional DynamoDB Streams processor
- **DynamoDB** — on-demand table for inventory; optional Streams for stock-change events
- **S3** — static website hosting for the web UI
- **IAM** — least-privilege Lambda execution role
- **Cognito + Amplify** (full template only) — user pools with `Admins`/`Customers` groups; Amplify hosting shell

## What you'll learn

- REST API design: resource hierarchy, HTTP methods, path parameters
- Lambda proxy integration with API Gateway
- DynamoDB on-demand capacity and conditional writes
- S3 static website hosting
- How DynamoDB Streams trigger a second Lambda for event-driven processing
- Cognito user pool groups and API Gateway authorizers

## Quick start

1. **Prerequisites:** AWS account (us-east-1), IAM permissions for API Gateway, Lambda, DynamoDB, S3, IAM
2. **Basic deploy** — follow [guide-basic.md](guide-basic.md) for the six-endpoint API with no auth
3. **Full deploy** — follow [guide.md](guide.md) for Cognito auth, DynamoDB Streams, and Amplify hosting
4. **CFN shortcut** — upload `cfn/template-basic.yaml` or `cfn/template.yaml` to CloudFormation for automated provisioning

## What you'll destroy at cleanup

```bash
aws cloudformation delete-stack --stack-name <stack-name>
```

**Manual cleanup required:**
- Empty the S3 web bucket before deleting the stack (CloudFormation cannot delete non-empty buckets)
- Delete the Amplify app if created via console (not managed by CFN)
- Delete the Cognito User Pool if created manually

**Estimated cost while running:** ~$0.00–$0.05/day (Lambda + API Gateway free tier covers most classroom usage; DynamoDB on-demand charges only on reads/writes)

**After cleanup:** zero ongoing cost

## Files

| File | Purpose |
|---|---|
| `architecture.png` / `architecture.drawio` | Full architecture diagram (with Cognito, Streams, Amplify) |
| `cfn/template.yaml` | CloudFormation — full stack (Cognito, Amplify, DynamoDB Streams) |
| `cfn/template-basic.yaml` | CloudFormation — basic stack (API GW + Lambda + DynamoDB, no auth) |
| `guide.md` | Full console walkthrough |
| `guide-basic.md` | Simplified walkthrough — six endpoints, no Cognito |
| `app/api/fruit_store_api_handler.py` | Lambda function — handles all six API routes |
| `app/api/stream_processor.py` | Lambda function — processes DynamoDB Streams events |
| `app/web/index.html` | Static web UI |
| `app/web/fruit.zip` | Web UI deployment package for Amplify |

## License

MIT — see [LICENSE](LICENSE).
