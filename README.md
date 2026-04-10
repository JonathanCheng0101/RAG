# Hybrid RAG QA Service on AWS

**Team Members:** Jonathan Cheng

---

## Project Goals

This project builds a production-grade **Retrieval-Augmented Generation (RAG)** question-answering service deployed on AWS. Given a natural-language question, the system retrieves relevant document chunks from a hybrid knowledge base (cloud + simulated on-premises storage) and generates a grounded answer using OpenAI.

Key accomplishments:
- End-to-end async RAG pipeline: embed → retrieve → fetch → synthesize
- Hybrid document routing: cloud documents fetched instantly, on-prem documents fetched via a separate microservice with realistic network latency (0.3–1.2 s)
- Fully containerized on ECS Fargate with ALB, ElastiCache (Redis), and RDS (PostgreSQL)
- Infrastructure-as-Code via CloudFormation (reproducible one-command deploy/teardown)
- Concurrent load tested at 20+ parallel requests

---

## Architecture

![AWS Architecture](aws_archi.png)

---

## Components

### Software
| Component | Technology | Purpose |
|-----------|-----------|---------|
| `rag-api` | FastAPI (Python) | HTTP API — sync `/ask` and async `/queries` endpoints |
| `rag-worker` | Python | Polls Redis queue, runs RAG pipeline, writes results to PostgreSQL |
| `rag-onprem` | FastAPI (Python) | Simulates on-premises document storage with artificial latency |
| Retriever | FAISS + TF-IDF | Hybrid semantic + lexical search over document chunks |
| OpenAI | `text-embedding-3-large` + GPT | Embeds queries and synthesizes answers |
| Redis | ElastiCache Serverless | Job queue + response cache (TTL: 300 s) |
| PostgreSQL | RDS `db.t4g.micro` | Persistent query history and analytics |

### Hardware / AWS Infrastructure
| Resource | Type | Purpose |
|----------|------|---------|
| ECS Fargate | Serverless containers | Runs api, worker, onprem tasks |
| ALB | Application Load Balancer | Routes internet traffic to rag-api |
| ElastiCache (Redis) | Serverless | Queue and cache |
| RDS PostgreSQL | `db.t4g.micro` | Persistent storage |
| ECR | Container registry | Stores Docker images |
| VPC + Subnets + Security Groups | Networking | Isolates components |

---

## Component Interactions

1. **Client → ALB → rag-api**: HTTP request arrives at the load balancer and is forwarded to an ECS Fargate task running the FastAPI service.

2. **rag-api (sync path)**: `POST /ask` runs the full RAG pipeline inline and returns immediately.

3. **rag-api (async path)**: `POST /queries` pushes a job to the Redis queue and returns a `request_id`. The client polls `GET /queries/{request_id}` until status is `completed`.

4. **rag-worker**: Continuously pops jobs from Redis, runs the RAG pipeline, and writes results back to Redis and PostgreSQL.

5. **RAG pipeline** (shared by api and worker):
   - Embed the query using OpenAI `text-embedding-3-large`
   - FAISS cosine similarity search + TF-IDF lexical re-ranking
   - Route each retrieved chunk to its storage backend:
     - `location: cloud` → content already in memory (zero extra latency)
     - `location: onprem` → HTTP call to `rag-onprem` service (simulates 0.3–1.2 s VPN latency)
   - Synthesize a grounded answer via OpenAI GPT with retrieved context

6. **rag-onprem**: A lightweight FastAPI service that serves local markdown documents with injected latency to simulate a real enterprise on-premises document store behind a VPN or internal gateway.

---

## Testing and Debugging

### Local smoke test
```bash
cp .env.example .env   # fill in OPENAI_API_KEY
pip install -e .
python run_server.py
python scripts/smoke_test.py
```

### Concurrent load test
```bash
# 100 requests at concurrency 20, bypassing cache
python scripts/load_test.py --concurrency 20 --total 100 --no-cache

# With cache enabled (default)
python scripts/load_test.py --concurrency 20 --total 100
```

The load test reports:
- Completed / failed / cache-hit counts
- Client-side p95 / avg / max latency
- Per-stage pipeline breakdown (vector retrieval, document fetch, LLM synthesis)

### Debugging approach
- **Container logs**: CloudWatch log groups `/ecs/rag-api`, `/ecs/rag-worker`, `/ecs/rag-onprem`
- **Health check**: `GET /health` → `{"status": "ok"}` (used by ALB target group)
- **Queue depth**: `GET /metrics/summary` shows Redis queue length and request counts
- **Analytics**: `GET /metrics/analytics` shows per-query timing breakdowns stored in PostgreSQL
- **Local Docker Compose**: `docker compose up` spins up the full stack locally for integration testing before pushing to AWS

---

## Capabilities and Limits

### What it handles well
- Concurrent async queries via Redis queue + multiple worker tasks
- Cache hits (identical queries within TTL) return in < 50 ms
- Graceful on-prem fallback: if the onprem service times out, the snippet from vector search is used

### Bottlenecks
| Bottleneck | Details |
|------------|---------|
| OpenAI embedding | ~300–600 ms per cache-miss query; not parallelized across chunks |
| On-prem fetch latency | Adds 0.3–1.2 s when retrieved chunks come from the onprem service |
| Single worker per task | Worker processes jobs serially; scale by increasing ECS desired count |
| RDS `db.t4g.micro` | Suitable for low-moderate throughput; becomes a bottleneck under heavy write load |
| Cache TTL | 5-minute TTL means repeated queries re-hit OpenAI after expiry |

---

## How to Run Locally

```bash
# 1. Clone the repo
git clone <repo-url> && cd rag

# 2. Set up environment
cp .env.example .env
# Fill in OPENAI_API_KEY in .env

# 3. Start all services
docker compose up --build

# 4. Test
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"query": "What is the disaster recovery RTO for Project Atlas?"}'
```

---

## How to Deploy on AWS (CloudFormation)

### Prerequisites
- AWS CLI configured (`aws configure`)
- Docker installed
- An OpenAI API key

### Step 1 — Build and push Docker images to ECR

```bash
AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
AWS_REGION=us-east-1

# Authenticate Docker to ECR
aws ecr get-login-password --region $AWS_REGION \
  | docker login --username AWS --password-stdin \
    $AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com

# Build (ARM64 for Fargate Graviton)
docker buildx build --platform linux/arm64 -t rag-api .
docker buildx build --platform linux/arm64 -t rag-worker .
docker buildx build --platform linux/arm64 -t rag-onprem .

# Tag and push
for SERVICE in rag-api rag-worker rag-onprem; do
  docker tag $SERVICE:latest \
    $AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/$SERVICE:latest
  docker push \
    $AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/$SERVICE:latest
done
```

### Step 2 — Configure deployment parameters

```bash
cp infra/deploy.env.example infra/deploy.env
# Edit infra/deploy.env with your VPC ID, subnet IDs, security group IDs,
# DB password, and AWS account ID.
# (deploy.env is gitignored — never commit it)
```

### Step 3 — Deploy the CloudFormation stack

```bash
bash infra/deploy.sh create
```

This creates all AWS resources: VPC networking, RDS, ElastiCache, ECR repos, ECS cluster, task definitions, ALB, and IAM roles.

### Step 4 — Tear down (to save costs)

```bash
bash infra/deploy.sh delete
```

All resources are deleted. Recreate anytime by running `deploy.sh create` again.

### Update an existing stack

```bash
bash infra/deploy.sh update
```

---

## API Reference

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/ask` | Synchronous RAG — returns answer immediately |
| `POST` | `/queries` | Async RAG — returns `request_id`, process in background |
| `GET` | `/queries/{request_id}` | Poll async job status and result |
| `GET` | `/metrics/summary` | Queue depth and request counts |
| `GET` | `/metrics/analytics` | Per-query timing breakdown from PostgreSQL |
| `GET` | `/documents` | List loaded knowledge-base documents |
| `GET` | `/health` | Health check (used by ALB) |

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | *(required)* | OpenAI API key |
| `OPENAI_MODEL` | `gpt-4o-mini` | Chat completion model |
| `OPENAI_EMBEDDING_MODEL` | `text-embedding-3-large` | Embedding model |
| `OPENAI_MAX_CONTEXT_CHUNKS` | `4` | Max chunks passed to LLM |
| `RETRIEVAL_TOP_K` | `3` | Number of chunks to retrieve |
| `MIN_RETRIEVAL_SCORE` | `0.05` | Minimum similarity score threshold |
| `REDIS_URL` | `redis://redis:6379/0` | Redis connection string |
| `DATABASE_URL` | `postgresql://...` | PostgreSQL connection string |
| `DOCUMENT_DIR` | `data/documents` | Path to markdown knowledge base |
| `ONPREM_SERVICE_URL` | `http://onprem:8001` | On-prem document service URL |
| `CACHE_TTL_SECONDS` | `300` | Redis cache TTL |
