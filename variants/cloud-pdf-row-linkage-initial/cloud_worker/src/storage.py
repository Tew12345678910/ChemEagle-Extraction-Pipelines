"""Private document metadata in D1; immutable source parts and reviews in R2."""

import hashlib
import json
import re
import uuid
from urllib.parse import urlparse

from pyodide.ffi import jsnull
from workers import Response

from body_limit import bounded_bytes

CHUNK_BYTES = 2 * 1024 * 1024
MAX_RESULT_BYTES = 3 * 1024 * 1024
UUID_RE = re.compile(r"^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$")
MIME_TYPES = {"application/pdf", "image/png", "image/jpeg", "image/webp", "image/gif", "text/uri-list"}


class StorageError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def part_size(total, index):
    count = (total + CHUNK_BYTES - 1) // CHUNK_BYTES
    if not 0 <= index < count:
        raise StorageError("Invalid source part")
    return min(CHUNK_BYTES, total - index * CHUNK_BYTES)


def clean_snapshot(value):
    # Never persist credential fields, even if a client accidentally includes them.
    blocked = {
        "api_key",
        "apikey",
        "authorization",
        "api-key",
        "access_token",
        "worker_access_token",
        "provider",
    }
    if isinstance(value, dict):
        return {key: clean_snapshot(item) for key, item in value.items() if key.lower() not in blocked}
    if isinstance(value, list):
        return [clean_snapshot(item) for item in value]
    return value


def as_dict(value):
    return value if isinstance(value, dict) else value.to_py()


class DocumentStore:
    def __init__(self, env, respond):
        # Use the primary for read-after-write and source completion checks.
        self.db = env.DB.withSession("first-primary")
        self.bucket = env.DOCUMENTS
        self.respond = respond

    def sql(self, statement, *args):
        # Older Worker binding wrappers pass None as JS undefined, which D1 rejects.
        # File sources have no source_url, so bind their absent value as SQL NULL.
        return self.db.prepare(statement).bind(*(jsnull if arg is None else arg for arg in args))

    async def document(self, owner, document_id):
        row = await self.sql("SELECT * FROM documents WHERE id=? AND owner=?", document_id, owner).first()
        if not row:
            raise StorageError("Document not found", 404)
        return as_dict(row)

    async def handle(self, request, path):
        owner = request.headers.get("x-chemeagle-workspace") or ""
        if not UUID_RE.fullmatch(owner):
            raise StorageError("Invalid workspace", 401)
        pieces = path.removeprefix("/v1/documents").strip("/").split("/")
        if pieces == [""]:
            if request.method == "GET":
                rows = await self.sql(
                    "SELECT id,name,mime_type,byte_size,revision,source_ready,source_url,"
                    "created_at,updated_at "
                    "FROM documents WHERE owner=? ORDER BY updated_at DESC LIMIT 100",
                    owner,
                ).all()
                return self.respond({"documents": as_dict(rows)["results"]})
            if request.method == "POST":
                body = json.loads(await bounded_bytes(request, 16384))
                name = body.get("name", "")
                mime = body.get("mime_type")
                size = body.get("byte_size")
                if not isinstance(name, str) or not 1 <= len(name.strip()) <= 240 or mime not in MIME_TYPES:
                    raise StorageError("Invalid document name or type")
                if type(size) is not int or not 0 <= size <= 20 * 1024 * 1024:
                    raise StorageError("Document exceeds the 20 MiB limit")
                source_url = body.get("source_url") if mime == "text/uri-list" else None
                if mime == "text/uri-list":
                    parsed = urlparse(source_url or "")
                    if (
                        size != 0
                        or parsed.scheme != "https"
                        or not parsed.hostname
                        or parsed.username
                        or parsed.password
                    ):
                        raise StorageError("Invalid source URL")
                elif size == 0:
                    raise StorageError("Source file is empty")
                document_id = str(uuid.uuid4())
                count = await self.sql("SELECT count(*) AS count FROM documents WHERE owner=?", owner).first()
                if as_dict(count)["count"] >= 100:
                    raise StorageError("Workspace document limit reached", 409)
                created = await self.sql(
                    "INSERT INTO documents(id,owner,name,mime_type,byte_size,source_url,source_ready) "
                    "SELECT ?,?,?,?,?,?,? WHERE (SELECT count(*) FROM documents WHERE owner=?)<100",
                    document_id,
                    owner,
                    name.strip(),
                    mime,
                    size,
                    source_url,
                    int(mime == "text/uri-list"),
                    owner,
                ).run()
                if as_dict(created)["meta"]["changes"] != 1:
                    raise StorageError("Workspace document limit reached", 409)
                return self.respond(await self.document(owner, document_id), 201)
        document_id = pieces[0]
        if not UUID_RE.fullmatch(document_id):
            raise StorageError("Document not found", 404)
        doc = await self.document(owner, document_id)
        prefix = f"documents/{owner}/{document_id}"
        if len(pieces) == 1 and request.method == "GET":
            return self.respond(doc)
        if len(pieces) == 3 and pieces[1] == "parts" and pieces[2].isdigit():
            index = int(pieces[2])
            expected = part_size(doc["byte_size"], index)
            if request.method == "PUT":
                if doc["source_ready"]:
                    raise StorageError("Source is already saved", 409)
                if int(request.headers.get("content-length") or 0) != expected:
                    raise StorageError("Incorrect source part length")
                buffer = await request.js_object.arrayBuffer()
                if buffer.byteLength != expected:
                    raise StorageError("Incorrect source part length")
                checksum = hashlib.sha256(buffer.to_bytes()).hexdigest()
                key = f"{prefix}/source/{index}-{checksum}"
                await self.sql(
                    "INSERT INTO document_parts(document_id,part_number,object_key,byte_size,sha256) "
                    "SELECT ?,?,?,?,? WHERE EXISTS(SELECT 1 FROM documents "
                    "WHERE id=? AND owner=? AND source_ready=0) "
                    "ON CONFLICT(document_id,part_number) DO NOTHING",
                    document_id,
                    index,
                    key,
                    expected,
                    checksum,
                    document_id,
                    owner,
                ).run()
                accepted = await self.sql(
                    "SELECT object_key,sha256 FROM document_parts WHERE document_id=? AND part_number=?",
                    document_id,
                    index,
                ).first()
                if not accepted or as_dict(accepted)["sha256"] != checksum:
                    raise StorageError("Source part already accepted with different content", 409)
                # Atomic insert admits one checksum per part. Exact retries write
                # the same immutable bytes; competing contents never reach R2.
                await self.bucket.put(key, buffer)
                return self.respond({"part": index, "sha256": checksum})
            if request.method == "GET":
                if not doc["source_ready"]:
                    raise StorageError("Source upload is incomplete", 409)
                part = await self.sql(
                    "SELECT object_key,sha256 FROM document_parts WHERE document_id=? AND part_number=?",
                    document_id,
                    index,
                ).first()
                obj = await self.bucket.get(as_dict(part)["object_key"])
                if not obj:
                    raise StorageError("Source object is unavailable", 503)
                return Response(
                    obj.body,
                    headers={
                        "content-type": "application/octet-stream",
                        "cache-control": "no-store",
                        "x-content-sha256": as_dict(part)["sha256"],
                    },
                )
        if pieces[1:] == ["complete"] and request.method == "POST":
            if not doc["source_ready"]:
                rows = await self.sql(
                    "SELECT * FROM document_parts WHERE document_id=? ORDER BY part_number", document_id
                ).all()
                parts = as_dict(rows)["results"]
                count = (doc["byte_size"] + CHUNK_BYTES - 1) // CHUNK_BYTES
                if len(parts) != count:
                    raise StorageError("Source upload is incomplete", 409)
                for index, part in enumerate(parts):
                    obj = await self.bucket.head(part["object_key"])
                    if (
                        part["part_number"] != index
                        or not obj
                        or obj.size != part_size(doc["byte_size"], index)
                    ):
                        raise StorageError("Source upload is incomplete", 409)
                await self.sql(
                    "UPDATE documents SET source_ready=1 WHERE id=? AND owner=?", document_id, owner
                ).run()
            return self.respond(await self.document(owner, document_id))
        if pieces[1:] == ["result"]:
            if request.method == "GET":
                if not doc["result_key"]:
                    raise StorageError("No saved review", 404)
                obj = await self.bucket.get(doc["result_key"])
                if not obj:
                    raise StorageError("Review object is unavailable", 503)
                return Response(
                    obj.body, headers={"content-type": "application/json", "cache-control": "no-store"}
                )
            if request.method == "PUT":
                if not doc["source_ready"]:
                    raise StorageError("Finish the source upload first", 409)
                text = (await bounded_bytes(request, MAX_RESULT_BYTES)).decode("utf-8")
                if len(text.encode("utf-8")) > MAX_RESULT_BYTES:
                    raise StorageError("Review exceeds the 3 MiB limit", 413)
                body = json.loads(text)
                revision = body.get("revision")
                snapshot = body.get("result")
                if (
                    type(revision) is not int
                    or not isinstance(snapshot, dict)
                    or not isinstance(snapshot.get("results"), list)
                ):
                    raise StorageError("Invalid review")
                if revision != doc["revision"]:
                    raise StorageError("This review changed in another tab. Reopen it before saving.", 409)
                serialized = json.dumps(clean_snapshot(snapshot))
                retained = len(serialized.encode("utf-8"))
                # Reserve quota atomically, including snapshots that lose a CAS.
                # Failed writes consume budget conservatively until deletion.
                quota = await self.sql(
                    "INSERT INTO document_review_usage(document_id,used_bytes) VALUES(?,?) "
                    "ON CONFLICT(document_id) DO UPDATE SET used_bytes=used_bytes+excluded.used_bytes "
                    "WHERE used_bytes+excluded.used_bytes<=33554432 RETURNING used_bytes",
                    document_id,
                    retained,
                ).first()
                if not quota:
                    raise StorageError(
                        "Saved review history reached 32 MiB. Export JSON to keep further edits.", 413
                    )
                key = f"{prefix}/reviews/{uuid.uuid4()}.json"
                await self.bucket.put(key, serialized)
                update = await self.sql(
                    "UPDATE documents SET result_key=?,revision=revision+1,"
                    "updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') "
                    "WHERE id=? AND owner=? AND revision=?",
                    key,
                    document_id,
                    owner,
                    revision,
                ).run()
                if as_dict(update)["meta"]["changes"] != 1:
                    raise StorageError("This review changed in another tab. Reopen it before saving.", 409)
                return self.respond(await self.document(owner, document_id))
        raise StorageError("Not found", 404)
