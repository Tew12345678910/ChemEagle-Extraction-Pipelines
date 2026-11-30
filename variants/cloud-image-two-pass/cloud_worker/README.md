This is a historical source snapshot. Configure your own Worker bindings and environment before using the commands below.

# ChemEAGLE Cloud Worker

This is the deployable, cloud-model-only ChemEAGLE API. It contains no Torch,
RDKit, RxnIM, MolNexTR, OCR, or local model weights. A vision-capable,
OpenAI-compatible provider performs extraction and a second image-grounded
validation pass.

This is a new lightweight backend, not a claim that the original hybrid
ChemEAGLE benchmark transfers unchanged.

## API

`POST /v1/extract`

```json
{
  "provider": {
    "base_url": "https://your-provider.example/v1",
    "api_key": "BYOK key, used only for this request",
    "api_key_header": "authorization",
    "model": "vision-model-id"
  },
  "source": {
    "mime_type": "image/png",
    "base64": "..."
  },
  "options": {
    "validate": true
  }
}
```

Use `"api_key_header": "api-key"` for an endpoint that expects the Azure/HKUST
header instead of `Authorization: Bearer`.

`WORKER_ACCESS_TOKEN` is required: callers must send it as
`x-chemeagle-access-token`. Configure `ALLOWED_PROVIDER_HOSTS` as a comma-separated
allowlist to restrict which BYOK endpoints the Worker may call.

The Worker accepts image inputs only. Render PDF pages to PNG/JPEG in the web
application, then submit each page separately.

## Local checks and deployment

```bash
cd cloud_worker
uv sync
uv run ruff check src tests
uv run pytest
uv run pywrangler dev
```

Set the server-to-server secret before production deployment:

```bash
npx wrangler secret put WORKER_ACCESS_TOKEN
uv run pywrangler deploy
```

Never place a user's provider API key in a Worker secret. The caller supplies it
per request, and the Worker does not persist it.
