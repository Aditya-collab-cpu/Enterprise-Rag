# 11. Deployment

**Project:** Enterprise RAG Assistant
**Status:** In review · **Last updated:** 2026-12-06

**In one line:** deployment says *where* the system physically runs and *how* it is wired, secured and paid for — servers, network rules, permissions, secrets, backups and the release process.

Develop locally for free, then deploy one EC2 instance running Docker Compose for demos, started only when needed so the $100 credit lasts. No load balancer, NAT gateway, RDS or managed search: those cost far more than this project's budget.

## Topology

One EC2 instance holds every container; managed AWS services are used only where they are free or nearly free (Cognito, Parameter Store, CloudWatch, S3, Budgets).

```mermaid
flowchart TB
    user["👤 Employee / Admin<br/>browser"]
    subgraph aws["AWS account · default VPC"]
        subgraph ec2["EC2 instance · security group: inbound 443 only"]
            proxy["Reverse proxy<br/>TLS termination"]
            api["API service<br/>FastAPI + reranker"]
            ing["Ingestion worker"]
            pg[("PostgreSQL + pgvector")]
        end
        cog["Amazon Cognito<br/>user pool + groups"]
        ssm["Parameter Store<br/>OpenAI key"]
        cw["CloudWatch Logs"]
        s3["S3<br/>nightly DB backups"]
        bud["AWS Budgets<br/>alerts 25/50/75%"]
    end
    oai["OpenAI API"]
    hb["GitLab handbook"]

    user -->|sign in| cog
    user -->|HTTPS 443 + JWT| proxy
    proxy --> api
    api --> pg
    ing --> pg
    api -->|public keys| cog
    api -->|read at startup| ssm
    ing -->|read at startup| ssm
    api --> cw
    pg -->|nightly dump| s3
    api -->|HTTPS| oai
    ing -->|HTTPS| oai
    ing -->|HTTPS| hb
```

## Environments

| Environment | Where | Data | Auth | Purpose |
| --- | --- | --- | --- | --- |
| Local | Laptop, Docker Compose | Handbook subset + fixtures | Mock sign-in | Development, unit and integration tests |
| Demo | One AWS EC2 instance | Same, plus demo users | Amazon Cognito | Live demo, latency tests, evals |

## Networking

- Default VPC, one public subnet; the instance has a public IP.
- Security group: inbound 443 only (HTTPS via a reverse proxy in the Compose stack); while no domain is set up, restrict inbound to your own IP.
- No inbound SSH: administer through AWS Systems Manager Session Manager.
- Outbound: HTTPS to the OpenAI API, Amazon Cognito (public signing keys) and the handbook source only.

## IAM (least privilege)

| Identity | Permissions |
| --- | --- |
| EC2 instance role | Read this app's Parameter Store entries; write its CloudWatch log group; write backups to one S3 bucket |
| Your AWS user | Administer the instance and the Cognito user pool; root account locked with MFA, not used day to day |

## Authentication (Amazon Cognito)

- One user pool and one app client for the web UI (authorization-code flow with PKCE; no client secret in the browser).
- Groups as roles: `employee`, `hr`, `finance`, `engineering`, `security`, `admin`; demo users created for each persona.
- Password policy on; MFA required for `admin`; short access-token lifetime.
- The API verifies signature, expiry, issuer and audience on every request; any failure denies (BR-8).
- The mock sign-in is disabled in this environment, and the API refuses to start if it is switched on (SEC-14).

## Secrets and backups

- The OpenAI key lives in Parameter Store (SecureString), loaded at startup and never written to images or logs.
- No token-signing key is needed: Cognito signs tokens, and the API only verifies them with Cognito's public keys. The user pool ID and app client ID are configuration, not secrets.
- Nightly database dump to S3 with a short lifecycle (e.g., 7 days); restore tested before release (RPO 24 h, RTO 2 h).

## Cost guardrails

- AWS Budgets alerts at 25%, 50% and 75% of the credit; check the credit's expiry date.
- Stop the instance when not demoing; a small disk and short log retention.
- OpenAI hard spending limit at the provider; per-request cost in traces.
- Check current AWS, Cognito and OpenAI pricing before choosing the instance size.

## Release process

1. Push to the repository; CI runs unit, integration and stubbed security tests.
2. Before a release: run the golden-set evaluation and live security suite; compare with the previous release.
3. If gates pass, pull the new images on the instance and restart; keep the previous images for a one-command rollback.
