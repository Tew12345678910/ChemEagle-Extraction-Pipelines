"""Storage tests execute the real admission SQL against SQLite and fake only bindings."""

import asyncio
import importlib.util
import json
import sqlite3
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
OWNER = "11111111-1111-4111-8111-111111111111"
DOC = "22222222-2222-4222-8222-222222222222"


class Buffer:
    def __init__(self, data):
        self.data, self.byteLength = data, len(data)

    def to_bytes(self):
        return self.data


class Reader:
    def __init__(self, chunks):
        self.chunks = iter(chunks)
        self.cancelled = False
        self.released = False

    async def read(self):
        value = next(self.chunks, None)
        return SimpleNamespace(done=value is None, value=Buffer(value) if value is not None else None)

    async def cancel(self):
        self.cancelled = True

    def releaseLock(self):
        self.released = True


class Request:
    def __init__(self, method, data):
        self.method = method
        self.headers = {"x-chemeagle-workspace": OWNER, "content-length": str(len(data))}
        self.reader = Reader([data])

        async def array_buffer():
            return Buffer(data)

        self.js_object = SimpleNamespace(
            body=SimpleNamespace(getReader=lambda: self.reader), arrayBuffer=array_buffer
        )


class Statement:
    def __init__(self, db, text):
        self.db, self.text, self.args = db, text, ()

    def bind(self, *args):
        self.args = args
        return self

    async def first(self):
        row = self.db.execute(self.text, self.args).fetchone()
        return dict(row) if row else None

    async def run(self):
        before = self.db.total_changes
        self.db.execute(self.text, self.args)
        return {"meta": {"changes": self.db.total_changes - before}}

    async def all(self):
        return {"results": [dict(row) for row in self.db.execute(self.text, self.args)]}


class Bucket:
    def __init__(self):
        self.objects = {}

    async def put(self, key, value):
        self.objects[key] = value


@pytest.fixture
def storage(monkeypatch):
    monkeypatch.setitem(sys.modules, "pyodide.ffi", SimpleNamespace(jsnull=None))
    monkeypatch.setitem(sys.modules, "workers", SimpleNamespace(Response=object))
    spec = importlib.util.spec_from_file_location("security_storage", ROOT / "src/storage.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    for migration in sorted((ROOT / "migrations").glob("*.sql")):
        db.executescript(migration.read_text())
    db.execute(
        "INSERT INTO documents(id,owner,name,mime_type,byte_size) VALUES(?,?,?,?,?)",
        (DOC, OWNER, "image.png", "image/png", 3),
    )
    binding = SimpleNamespace(withSession=lambda _: SimpleNamespace(prepare=lambda text: Statement(db, text)))
    bucket = Bucket()
    store = module.DocumentStore(
        SimpleNamespace(DB=binding, DOCUMENTS=bucket), lambda data, status=200: (data, status)
    )
    return module, store, db, bucket


def test_part_retries_are_idempotent_and_replacement_cannot_orphan(storage):
    module, store, db, bucket = storage
    path = "/v1/documents/" + DOC + "/parts/0"

    async def run():
        await store.handle(Request("PUT", b"abc"), path)
        await store.handle(Request("PUT", b"abc"), path)
        with pytest.raises(module.StorageError) as error:
            await store.handle(Request("PUT", b"def"), path)
        assert error.value.status == 409

    asyncio.run(run())
    assert len(bucket.objects) == 1
    assert db.execute("SELECT count(*) FROM document_parts").fetchone()[0] == 1


def test_review_quota_is_reserved_before_r2_write_and_cascades(storage):
    module, store, db, bucket = storage
    db.execute("UPDATE documents SET source_ready=1 WHERE id=?", (DOC,))
    db.execute("INSERT INTO document_review_usage VALUES(?,?)", (DOC, 33554430))
    payload = json.dumps({"revision": 0, "result": {"results": []}}).encode()

    async def run():
        with pytest.raises(module.StorageError) as error:
            await store.handle(Request("PUT", payload), "/v1/documents/" + DOC + "/result")
        assert error.value.status == 413

    asyncio.run(run())
    assert not bucket.objects
    db.execute("DELETE FROM documents WHERE id=?", (DOC,))
    assert not db.execute("SELECT * FROM document_review_usage").fetchall()


def test_document_admission_uses_atomic_sql(storage):
    module, store, db, bucket = storage
    for index in range(98):
        db.execute(
            "INSERT INTO documents(id,owner,name,mime_type,byte_size) VALUES(?,?,?,?,?)",
            (str(index), OWNER, "image.png", "image/png", 3),
        )
    payload = json.dumps({"name": "new.png", "mime_type": "image/png", "byte_size": 3}).encode()
    # Every request sees a stale preflight count of99, modeling concurrent reads.
    original_sql = store.sql

    def sql(text, *args):
        if text.startswith("SELECT count(*) AS count"):

            async def stale():
                return {"count": 99}

            return SimpleNamespace(first=stale)
        return original_sql(text, *args)

    store.sql = sql

    async def run():
        assert (await store.handle(Request("POST", payload), "/v1/documents"))[1] == 201
        with pytest.raises(module.StorageError) as error:
            await store.handle(Request("POST", payload), "/v1/documents")
        assert error.value.status == 409

    asyncio.run(run())
    assert db.execute("SELECT count(*) FROM documents WHERE owner=?", (OWNER,)).fetchone()[0] == 100


def test_chunked_worker_body_cancels_before_conversion():
    from body_limit import BodyTooLarge, bounded_bytes

    request = Request("PUT", b"small")
    request.headers["content-length"] = "0"
    request.reader = Reader([b"12345", b"123456"])
    request.js_object.body.getReader = lambda: request.reader

    async def run():
        with pytest.raises(BodyTooLarge):
            await bounded_bytes(request, 10)

    asyncio.run(run())
    assert request.reader.cancelled and request.reader.released
