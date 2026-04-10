# BakuSpeed AI Chat Bot

技術書典20向けの AI チャットボット構成のサンプルプロジェクトです。

FastAPI + SQLModel + WebSocket で構成した AI チャットボットです。フロントエンドは Vite + React + TypeScript を使い、ビルド済みファイルを FastAPI の `/` から配信します。

## Stack

- Backend: `FastAPI`, `SQLModel`, `SQLAlchemy AsyncSession`, `Alembic`
- Frontend: `Vite`, `React`, `TypeScript`, `react-markdown`
- LLM client: `openai`
- Database: `TiDB` (MySQL compatible)
- Infra: `Terraform`, `AWS ECS + Fargate + ALB + ACM + Secrets Manager`

## Features

- `POST /chat-session` でログイン不要の会話セッションを発行
- `WS /ws/{chat_session_id}` で同一セッションを維持
- assistant 応答を WebSocket でストリーミング配信
- assistant メッセージを Markdown で表示
- TiDB にセッションとメッセージ履歴を保存
- Managed Qdrant に RAG 文書を保存
- `ruri-v3-310m` による埋め込みをアプリ内で常駐ロード
- 最新の `user` メッセージをもとに関連チャンクを検索して応答時のヒントに利用
- Datadog LLM Observability による LLM / Embedding / Retrieval の監視
- OpenAI 互換 API を `.env` から切り替え可能
- Cerebras は `OPENAI_BASE_URL=https://api.cerebras.ai/v1` で接続可能

## Local Setup

### 1. Backend

```bash
cp .env.example .env
docker compose up -d mysql
uv sync
uv run alembic upgrade head
uv run ddtrace-run uvicorn app.main:app --reload
```

ローカル開発は `compose.yml` の MySQL を使います。RAG を使うには、`.env` に Managed Qdrant の `QDRANT_URL` を設定してください。

Cerebras を使う場合の `.env` 例:

```env
OPENAI_API_KEY=your-cerebras-api-key
OPENAI_BASE_URL=https://api.cerebras.ai/v1
OPENAI_MODEL=gpt-oss-120b
OPENAI_TEMPERATURE=1
OPENAI_TOP_P=1
OPENAI_MAX_TOKENS=32768
OPENAI_REASONING_EFFORT=medium
DD_LLMOBS_ENABLED=1
DD_LLMOBS_ML_APP=bakuspeed-ai-chat-bot
DD_LLMOBS_AGENTLESS_ENABLED=1
DD_API_KEY=your-datadog-api-key
DD_SITE=ap1.datadoghq.com
```

MySQL を停止するときは以下です。

```bash
docker compose down
```

### 2. Frontend

```bash
cd frontend
npm install
npm run build
```

開発中は `npm run dev` でも確認できます。本番配信は `npm run build` 後に FastAPI が `frontend/dist` を返します。

## API

### `POST /chat-session`

新しい会話セッションを作成します。

Response:

```json
{
  "chat_session_id": "4d269c19cb9b41d3b7e8dc2bff7f48ce"
}
```

### `WS /ws/{chat_session_id}`

クライアント送信:

```json
{
  "type": "user_message",
  "content": "こんにちは"
}
```

サーバー送信:

- `history`
- `assistant_chunk`
- `assistant_done`
- `error`

### `POST /rag-documents`

RAG 用の文章を登録します。入力文章は空行と句読点を優先して分割し、`ruri-v3-310m` で埋め込み化したうえで Qdrant に保存します。

Request:

```json
{
  "content": "RAG に入れたい文章",
  "source": "docs/chapter-1.md"
}
```

Response:

```json
{
  "document_id": "8d77a05a95da4d5ebf3f31e9d2e5c612",
  "chunk_count": 3
}
```

## Database Migrations

```bash
docker compose up -d mysql
uv run alembic upgrade head
uv run alembic downgrade -1
```

## Docker

```bash
docker build -t bakuspeed-ai-chat-bot .
docker run --rm -p 8000:8000 --env-file .env bakuspeed-ai-chat-bot
```

## Datadog LLM Observability

`ddtrace-run` により OpenAI 互換 API 呼び出しを自動計装し、RAG の Embedding / Retrieval は `ddtrace.llmobs` の手動 span で記録します。

有効化に必要な主な環境変数:

```env
DD_LLMOBS_ENABLED=1
DD_LLMOBS_ML_APP=bakuspeed-ai-chat-bot
DD_LLMOBS_AGENTLESS_ENABLED=1
DD_API_KEY=your-datadog-api-key
DD_SITE=ap1.datadoghq.com
```

Datadog の LLM Trace では以下を確認できます。

- OpenAI 互換 LLM 呼び出しのプロンプトとレスポンス
- Qdrant Retrieval のクエリとヒットしたチャンク
- ruri TorchScript Embedding の入力と実行回数
- チャット単位の workflow span

## Terraform

`infra/` は `ap-northeast-1` に次の構成を作成します。

- VPC
- Public Subnet x2
- Private Subnet x2
- HTTPS ALB
- ACM certificate
- ECS Cluster / Service / Task Definition
- ECR repository
- CloudWatch Logs
- Secrets Manager

### Variables

```bash
cd infra
cp terraform.tfvars.example terraform.tfvars
terraform init
terraform plan
```

### Cloudflare DNS Validation

この Terraform は Cloudflare provider を使わず、ACM の DNS 検証レコードを output します。`terraform apply` 前後で以下を Cloudflare に手動追加してください。

1. `acm_validation_records` の CNAME を Cloudflare に登録
2. `techbook-fes-26-chatbot.livetoon.net` を `alb_dns_name` へ CNAME で向ける
3. Cloudflare の Proxy は最初は `DNS only` のままにする

現在の Terraform は、AWS アカウントの Elastic IP 上限を回避するため ECS タスクを public subnet に配置しています。アプリへの ingress は引き続き ALB security group からのみに制限しています。

### Deploy Flow

1. `docker build` でイメージを作成
2. ECR に push
3. `infra/terraform.tfvars` に `database_url` と `openai_api_key` を設定
4. `infra/terraform.tfvars` に `qdrant_url` と必要なら `qdrant_api_key` を設定
5. Datadog を使う場合は `datadog_api_key` と `datadog_llmobs_enabled=true` を設定
6. `terraform apply`
7. 出力された `acm_validation_records` を Cloudflare に追加
8. 証明書の検証完了後に `terraform apply` を再実行
9. Cloudflare の本番 CNAME を `alb_dns_name` へ向ける
