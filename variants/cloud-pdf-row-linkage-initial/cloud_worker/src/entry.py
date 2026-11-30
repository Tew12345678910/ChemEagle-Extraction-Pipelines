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
    extract_message_content,
    extraction_payload,
    ground_result_evidence,
    parse_model_json,
    provider_headers,
    safe_provider_error,
    validate_request,
    validation_payload,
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
            candidate = ground_result_evidence(candidate, job["source"])

            return json_response(
                {
                    "status": "completed",
                    "results": [candidate],
                    "meta": {
                        "backend": "cloud-model-only",
                        "model": job["provider"]["model"],
                        "validated": validated,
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

    async def _complete(self, provider, payload):
        from js import AbortSignal

        url = chat_completions_url(provider["base_url"])
        signal = AbortSignal.timeout(180000)
        response = await fetch(
            url,
            method="POST",
            headers=provider_headers(provider),
            body=json.dumps(payload),
            redirect="manual",
            signal=signal,
        )
        if response.status == 400 and "response_format" in payload:
            if response.body:
                await response.body.cancel()
            fallback = dict(payload)
            fallback.pop("response_format", None)
            response = await fetch(
                url,
                method="POST",
                headers=provider_headers(provider),
                body=json.dumps(fallback),
                redirect="manual",
                signal=signal,
            )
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
        return parse_model_json(extract_message_content(response_json))
