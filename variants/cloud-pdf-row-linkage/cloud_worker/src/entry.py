import hmac
import json
import traceback
from urllib.parse import urlparse

from workers import Response, WorkerEntrypoint, fetch

from body_limit import BodyTooLarge, bounded_bytes
from pipeline import (
    ProviderError,
    RequestError,
    chat_completions_url,
    extract_and_review,
    extract_message_content,
    parse_json_object,
    provider_headers,
    safe_provider_error,
    unsupported_output_format,
    validate_request,
)
from storage import DocumentStore, StorageError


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
        if path == "/v1/documents" or path.startswith("/v1/documents/"):
            if not self._authorized(request):
                return json_response({"error": "unauthorized"}, status=401)
            try:
                return await DocumentStore(self.env, json_response).handle(request, path)
            except BodyTooLarge:
                return json_response({"error": "Body exceeds size limit"}, status=413)
            except StorageError as exc:
                return json_response({"error": str(exc)}, status=exc.status)
            except (ValueError, TypeError, AttributeError):
                return json_response({"error": "Invalid storage request"}, status=400)
            except Exception:
                return json_response({"error": "Document storage is unavailable"}, status=503)
        if request.method != "POST" or path != "/v1/extract":
            return json_response({"error": "not found"}, status=404)
        if not self._authorized(request):
            return json_response({"error": "unauthorized"}, status=401)

        try:
            body = json.loads(await bounded_bytes(request, 15 * 1024 * 1024))
            maximum = int(getattr(self.env, "MAX_IMAGE_BYTES", 5 * 1024 * 1024))
            job = validate_request(body, maximum)
            self._check_allowed_host(job["provider"]["base_url"])

            candidate, review_meta = await extract_and_review(
                job["provider"]["model"],
                job["source"],
                lambda payload: self._complete(job["provider"], payload),
                validate=job["options"]["validate"],
                resolve=lambda payload: self._complete(job["provider"], payload, timeout_ms=60000),
            )

            return json_response(
                {
                    "status": "completed",
                    "results": [candidate],
                    "meta": {
                        "backend": "cloud-model-only",
                        "model": job["provider"]["model"],
                        **review_meta,
                        "document_context": "document_context" in job["source"],
                        "detail_images": len(job["source"].get("crops", [])),
                        "reference_images": len(job["source"].get("reference_images", [])),
                    },
                }
            )
        except BodyTooLarge:
            return json_response({"error": "Body exceeds size limit"}, status=413)
        except RequestError as exc:
            return json_response({"error": str(exc)}, status=400)
        except ProviderError as exc:
            return json_response({"error": str(exc)}, status=exc.status_code)
        except Exception as exc:
            # Provider errors may contain credentials, so redact them before logging.
            frames = traceback.extract_tb(exc.__traceback__)
            key = job["provider"]["api_key"] if "job" in locals() else None
            print(
                json.dumps(
                    {
                        "error_type": type(exc).__name__,
                        "detail": safe_provider_error(str(exc), key),
                        "locations": [f"{frame.filename}:{frame.lineno}:{frame.name}" for frame in frames],
                    }
                )
            )
            return json_response({"error": "internal server error"}, status=500)

    def _authorized(self, request):
        expected = getattr(self.env, "WORKER_ACCESS_TOKEN", None)
        if not expected:
            return False
        supplied = request.headers.get("x-chemeagle-access-token") or ""
        return hmac.compare_digest(str(expected), supplied)

    def _check_allowed_host(self, base_url):
        configured = getattr(
            self.env, "ALLOWED_PROVIDER_HOSTS", "hkust.azure-api.net,api.openai.com,openrouter.ai"
        )
        allowed = {host.strip().lower() for host in str(configured).split(",") if host.strip()}
        if not allowed or urlparse(base_url).hostname.lower() not in allowed:
            raise RequestError("provider host is not allowed")

    async def _complete(self, provider, payload, timeout_ms=180000):
        from js import AbortSignal

        url = chat_completions_url(provider["base_url"])
        signal = AbortSignal.timeout(timeout_ms)
        # Negotiate only format support. Do not retry unrelated billing/auth/schema errors.
        payload = dict(payload)
        for _ in range(3):
            try:
                response = await fetch(
                    url,
                    method="POST",
                    headers=provider_headers(provider),
                    body=json.dumps(payload),
                    redirect="manual",
                    signal=signal,
                )
            except Exception as exc:
                raise ProviderError(502, "provider connection failed or exceeded its deadline") from exc
            if response.status != 400 or "response_format" not in payload:
                break
            error_body = (await bounded_bytes(response, 64 * 1024)).decode("utf-8", errors="replace")
            if not unsupported_output_format(error_body):
                detail = safe_provider_error(error_body, provider["api_key"])
                raise ProviderError(502, f"provider request failed: {detail}")
            if payload["response_format"].get("type") == "json_schema":
                schema = payload["response_format"].get("json_schema", {}).get("schema")
                if schema and payload.get("messages"):
                    # Providers without schema decoding still need the complete output contract.
                    payload["messages"] = [dict(message) for message in payload["messages"]]
                    payload["messages"][0]["content"] += "\nOUTPUT JSON SCHEMA:\n" + json.dumps(schema)
                payload["response_format"] = {"type": "json_object"}
            else:
                payload.pop("response_format")
        if not 200 <= response.status < 300:
            if 300 <= response.status < 400:
                raise ProviderError(502, "provider redirects are not allowed")
            status = 401 if response.status in (401, 403) else 502
            detail = safe_provider_error(
                (await bounded_bytes(response, 64 * 1024)).decode("utf-8", errors="replace"),
                provider["api_key"],
            )
            raise ProviderError(status, f"provider request failed: {detail}")
        try:
            response_json = json.loads(await bounded_bytes(response, 3 * 1024 * 1024))
        except ValueError as exc:
            raise ProviderError(502, "provider returned a non-JSON response") from exc
        except Exception as exc:
            raise ProviderError(
                502, "provider response could not be read within its limit or deadline"
            ) from exc
        return parse_json_object(extract_message_content(response_json))
