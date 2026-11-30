import json
from types import SimpleNamespace

import pytest

from llm_client import final_json_call, streaming_create
from performance_profile import pdf_profile, pdf_stage


def test_profile_counts_streamed_usage_once_and_tracks_missing_usage(tmp_path, monkeypatch):
    usage = SimpleNamespace(prompt_tokens=37, completion_tokens=5,
                            prompt_tokens_details=SimpleNamespace(cached_tokens=12),
                            completion_tokens_details=SimpleNamespace(reasoning_tokens=2))

    def create(**kwargs):
        if not kwargs.get("stream"):
            return SimpleNamespace(usage=None)
        assert kwargs["stream_options"]["include_usage"] is True
        delta = SimpleNamespace(content='{"ok":true}', tool_calls=None)
        return iter([SimpleNamespace(choices=[SimpleNamespace(delta=delta, finish_reason="stop")]),
                     SimpleNamespace(choices=[], usage=usage)])

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=streaming_create(create))))
    monkeypatch.setenv("STREAM_REQUESTS", "0")
    output = tmp_path / "profile.json"
    with pdf_profile(output):
        with pdf_stage("text_context"):
            result, _ = final_json_call(client, "test", [], {}, stream=True)
            assert result.choices[0].message.content == '{"ok":true}'
            assert result.usage is usage
        client.chat.completions.create(model="test")

    report = json.loads(output.read_text())
    assert report["status"] == "returned"
    assert report["wall_seconds"] >= report["stage_seconds"]["text_context"] >= 0
    streamed, ordinary = report["calls"]
    assert streamed["stage"] == "text_context"
    assert [streamed[name] for name in ("prompt_tokens", "completion_tokens", "cached_prompt_tokens",
                                       "reasoning_tokens")] == [37, 5, 12, 2]
    assert ordinary["stage"] == "other"
    assert ordinary["prompt_tokens"] is None


def test_profile_records_failed_call_without_suppressing_error(tmp_path, monkeypatch):
    def fail(**kwargs):
        raise RuntimeError("private request detail")

    monkeypatch.setenv("STREAM_REQUESTS", "0")
    output = tmp_path / "profile.json"
    with pytest.raises(RuntimeError, match="private request detail"), pdf_profile(output):
        streaming_create(fail)(model="test")

    raw = output.read_text()
    report = json.loads(raw)
    assert report["status"] == report["calls"][0]["status"] == "failed"
    assert "private request detail" not in raw
