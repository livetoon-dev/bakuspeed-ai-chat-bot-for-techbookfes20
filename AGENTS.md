# AGENTS.md

## 開発コマンド

- バックエンド依存のインストール: `uv sync`
- バックエンド開発サーバー: `uv run uvicorn app.main:app --reload`
- マイグレーション適用: `uv run alembic upgrade head`
- Python フォーマット: `uv run ruff format main.py app alembic`
- フロントエンド依存/ビルド: `cd frontend && npm install && npm run build`
- フロントエンド開発サーバー: `cd frontend && npm run dev`
- ローカル DB 起動: `docker compose up -d mysql`、停止は `docker compose down`

## ローカル実行順

- このアプリは SQLite ではなく MySQL 前提。migration や backend 起動前に `compose.yml` の MySQL を起動すること。
- FastAPI の `/` は `frontend/dist` を返す。`frontend/dist` がない状態だと `GET /` は `503` になる。

## アプリ構成

- 実際の backend entrypoint は `app/main.py`。
- FastAPI は Vite build を `/` と `/assets` から配信し、API ルートも同じアプリに載っている。
- チャット開始は `POST /chat-session`。UI は返ってきた session id を `localStorage` に保存し、`WS /ws/{chat_session_id}` に再接続する。
- `frontend/src/App.tsx` では IME 変換中の Enter で送信しないようにしてある。入力欄まわりを触るときに壊さないこと。

## LLM / DB の注意点

- LLM 呼び出しは `app/services/llm.py` に集約されていて、Cerebras でも `openai.AsyncOpenAI` を使う。provider 固有の設定は env で切り替える前提。
- 現在のデフォルトは Cerebras 向け (`OPENAI_BASE_URL=https://api.cerebras.ai/v1`, `OPENAI_MODEL=gpt-oss-120b`)。
- TiDB Cloud は TLS 必須。`app/core/db.py` は `DATABASE_URL` に `tidbcloud.com` が含まれると `connect_args={"ssl": {"ca": ...}}` を自動付与する。runtime と Alembic の両方でこの挙動を壊さないこと。

## 検証

- まだ実質的なテストスイートはない。最低限の確認は以下。
  1. `uv run alembic upgrade head`
  2. `cd frontend && npm run build`
  3. `curl http://127.0.0.1:8000/health`
  4. `curl -X POST http://127.0.0.1:8000/chat-session`

## インフラ / デプロイ

- 秘密情報を含むデプロイ入力は `infra/terraform.tfvars` に置く。gitignore 済みで、Terraform はこの値から Secrets Manager を作る。
- Terraform は `infra/` で実行する。チェックイン済み構成で `terraform init` と `terraform validate` は通る。
- デプロイは 2 段階。ACM の DNS 検証を Cloudflare に手動追加する必要があるので、先に ECR / secret / 証明書を作り、Cloudflare に validation CNAME を追加してから full apply を流す。
- `infra/ecs.tf` の ECS task definition は `ARM64` 固定。ARM64 イメージを build/push しないと ECS が pull に失敗する。
- 現在の infra は NAT 用 Elastic IP 上限の都合で、ECS タスクを public subnet + `assign_public_ip = true` で動かしている。NAT/EIP の余裕がない限り、private subnet 前提に戻さないこと。
