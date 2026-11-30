import hmac
import json
from urllib.parse import urlparse

from workers import Response, WorkerEntrypoint, fetch

from pipeline import (
    ProviderError,
    RequestError,
    chat_completions_url,
    extract_message_content,
    extraction_payload,
    parse_model_json,
    provider_headers,
    safe_provider_error,
    validate_request,
    validation_payload,
)


def json_response(data, status=200):
    return Response.json(
        data,
        status=status,
        headers={
            "cache-control": "no-store",
            "x-content-type-options": "nosniff",
        },
    )


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        path = urlparse(request.url).path

        if request.method == "GET" and path == "/health":
            return json_response({"status": "ready", "backend": "cloud-model-only", "version": "0.1.0"})
        if request.method != "POST" or path != "/v1/extract":
            return json_response({"error": "not found"}, status=404)
        if not self._authorized(request):
            return json_response({"error": "unauthorized"}, status=401)

        try:
            body = await request.json()
            maximum = int(getattr(self.env, "MAX_IMAGE_BYTES", 5 * 1024 * 1024))
            job = validate_request(body, maximum)
            self._check_allowed_host(job["provider"]["base_url"])

            candidate = await self._complete(
                job["provider"], extraction_payload(job["provider"]["model"], job["source"])
            )
            validated = False
            if job["options"]["validate"]:
                candidate = await self._complete(
                    job["provider"],
                    validation_payload(job["provider"]["model"], job["source"], candidate),
                )
                validated = True

            return json_response(
                {
                    "status": "completed",
                    "results": [candidate],
                    "meta": {
                        "backend": "cloud-model-only",
                        "model": job["provider"]["model"],
                        "validated": validated,
                    },
                }
            )
        except RequestError as exc:
            return json_response({"error": str(exc)}, status=400)
        except ProviderError as exc:
            return json_response({"error": str(exc)}, status=exc.status_code)
        except Exception:
            return json_response({"error": "internal server error"}, status=500)

    def _authorized(self, request):
        expected = getattr(self.env, "WORKER_ACCESS_TOKEN", None)
        if not expected:
            return False
        supplied = request.headers.get("x-chemeagle-access-token") or ""
        return hmac.compare_digest(str(expected), supplied)

    def _check_allowed_host(self, base_url):
        configured = getattr(self.env, "ALLOWED_PROVIDER_HOSTS", "")
        allowed = {host.strip().lower() for host in str(configured).split(",") if host.strip()}
        if allowed and urlparse(base_url).hostname.lower() not in allowed:
            raise RequestError("provider host is not allowed")

    async def _complete(self, provider, payload):
        url = chat_completions_url(provider["base_url"])
        response = await fetch(
            url,
            method="POST",
            headers=provider_headers(provider),
            body=json.dumps(payload),
        )
        if response.status == 400 and "response_format" in payload:
            fallback = dict(payload)
            fallback.pop("response_format", None)
            response = await fetch(
                url,
                method="POST",
                headers=provider_headers(provider),
                body=json.dumps(fallback),
            )
        if not 200 <= response.status < 300:
            status = 401 if response.status in (401, 403) else 502
            detail = safe_provider_error(await response.text())
            raise ProviderError(status, f"provider request failed: {detail}")
        try:
            response_json = await response.json()
        except ValueError as exc:
            raise ProviderError(502, "provider returned a non-JSON response") from exc
        return parse_model_json(extract_message_content(response_json))
