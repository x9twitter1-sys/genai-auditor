"""ComplianceAuditCallbackHandler の単体テスト（モックで LangChain に依存しない検証）。"""

import json
import tempfile
from pathlib import Path
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from genai_auditor.callback import (
    ComplianceAuditCallbackHandler,
    _compute_provenance_hash,
    _extract_model_name,
)


def test_compute_provenance_hash_is_deterministic() -> None:
    payload = {"prompts": ["hello"], "outputs": ["hi"], "model_name": "gpt-4"}
    h1 = _compute_provenance_hash(payload)
    h2 = _compute_provenance_hash(payload)
    assert h1 == h2
    assert len(h1) == 64
    assert all(c in "0123456789abcdef" for c in h1)


def test_compute_provenance_hash_changes_on_tamper() -> None:
    payload = {"prompts": ["hello"], "outputs": ["hi"]}
    h1 = _compute_provenance_hash(payload)
    payload["outputs"] = ["tampered"]
    h2 = _compute_provenance_hash(payload)
    assert h1 != h2


def test_extract_model_name_from_kwargs() -> None:
    serialized = {"kwargs": {"model_name": "gpt-4o-mini"}}
    assert _extract_model_name(serialized) == "gpt-4o-mini"
    serialized["kwargs"]["model_name"] = None
    serialized["kwargs"]["model"] = "gpt-4"
    assert _extract_model_name(serialized) == "gpt-4"


def test_extract_model_name_fallback() -> None:
    assert _extract_model_name({}) == "unknown"
    assert _extract_model_name({"name": "ChatOpenAI"}) == "ChatOpenAI"


def test_handler_append_log_entry() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "audit.json"
        handler = ComplianceAuditCallbackHandler(audit_log_path=path)

        entry = {
            "run_id": "test-1",
            "model_name": "test-model",
            "prompts": ["p1"],
            "outputs": ["o1"],
            "started_at": "2026-01-01T00:00:00+00:00",
            "ended_at": "2026-01-01T00:00:01+00:00",
        }
        entry["provenance_hash"] = _compute_provenance_hash(entry)

        handler._append_log_entry(entry)
        assert path.exists()
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        assert len(data) == 1
        assert data[0]["model_name"] == "test-model"
        assert data[0]["provenance_hash"] == entry["provenance_hash"]

        handler._append_log_entry(entry)
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        assert len(data) == 2
