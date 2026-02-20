"""
LangChain 用コンプライアンス監査コールバックハンドラ

LLM の実行にフックし、入力プロンプト・出力テキスト・モデル名を取得し、
タイムスタンプと SHA-256 プロビナンスハッシュ付きで監査ログを生成・保存します。
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import UUID

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import BaseMessage
from langchain_core.outputs import LLMResult


def _serialize_for_hash(obj: Any) -> str:
    """ハッシュ計算用に安定した JSON 文字列に変換する。"""
    return json.dumps(obj, sort_keys=True, ensure_ascii=False)


def _compute_provenance_hash(payload: dict[str, Any]) -> str:
    """ペイロード全体の SHA-256 ハッシュ（Provenance Hash）を計算する。"""
    digest = hashlib.sha256(_serialize_for_hash(payload).encode("utf-8")).hexdigest()
    return digest


def _extract_model_name(serialized: dict[str, Any]) -> str:
    """LangChain の serialized 辞書からモデル名を可能な限り取得する。"""
    # id 配列の最後の要素がモデルクラス名であることが多い
    ids = serialized.get("id", [])
    if ids:
        model_id = ids[-1] if isinstance(ids[-1], str) else getattr(ids[-1], "__name__", str(ids[-1]))
    else:
        model_id = serialized.get("name", "unknown")

    kwargs = serialized.get("kwargs", {})
    # OpenAI / 多くのプロバイダは model_name や model を持つ
    return (
        kwargs.get("model_name")
        or kwargs.get("model")
        or kwargs.get("model_id")
        or model_id
    )


def _messages_to_prompt(messages: list[list[BaseMessage] | BaseMessage]) -> list[str]:
    """メッセージリストを文字列プロンプトのリストに変換する。"""
    prompts: list[str] = []
    for batch in messages:
        if isinstance(batch, list):
            parts = []
            for msg in batch:
                if hasattr(msg, "content"):
                    parts.append(getattr(msg, "content", "") or "")
                else:
                    parts.append(str(msg))
            prompts.append("\n".join(parts))
        else:
            prompts.append(getattr(batch, "content", "") or str(batch))
    return prompts


class ComplianceAuditCallbackHandler(BaseCallbackHandler):
    """
    LangChain 実行にフックし、LLM の入出力とモデル名を監査ログとして記録するコールバック。

    監査ログはタイムスタンプ付きで JSON 化され、改ざん検知用の SHA-256 プロビナンスハッシュが付与されます。
    ローカルファイル（デフォルト: audit_logs.json）に追記保存され、クラウド保存のシミュレーションとして利用できます。
    """

    def __init__(
        self,
        audit_log_path: str | Path = "audit_logs.json",
        *,
        append: bool = True,
    ) -> None:
        """
        Args:
            audit_log_path: 監査ログを追記するファイルパス。
            append: True のとき既存ファイルに追記、False のとき上書き（通常は True）。
        """
        super().__init__()
        self._audit_log_path = Path(audit_log_path)
        self._append = append
        self._pending: dict[str, dict[str, Any]] = {}

    @property
    def audit_log_path(self) -> Path:
        """監査ログファイルのパス。"""
        return self._audit_log_path

    def on_llm_start(
        self,
        serialized: dict[str, Any],
        prompts: list[str],
        *,
        run_id: UUID,
        **kwargs: Any,
    ) -> None:
        """LLM 開始時に入力プロンプトとモデル名を一時保存する。"""
        model_name = _extract_model_name(serialized)
        self._pending[str(run_id)] = {
            "prompts": prompts,
            "model_name": model_name,
            "started_at": datetime.now(timezone.utc).isoformat(),
        }

    def on_chat_model_start(
        self,
        serialized: dict[str, Any],
        messages: list[list[BaseMessage]],
        *,
        run_id: UUID,
        **kwargs: Any,
    ) -> None:
        """チャットモデル開始時はメッセージをプロンプトに変換して記録する。"""
        prompts = _messages_to_prompt(messages)
        model_name = _extract_model_name(serialized)
        self._pending[str(run_id)] = {
            "prompts": prompts,
            "model_name": model_name,
            "started_at": datetime.now(timezone.utc).isoformat(),
        }

    def on_llm_end(
        self,
        response: LLMResult,
        *,
        run_id: UUID,
        **kwargs: Any,
    ) -> None:
        """LLM 終了時に出力を取得し、監査ログを生成してファイルに追記する。"""
        run_key = str(run_id)
        pending = self._pending.pop(run_key, None)
        if pending is None:
            return

        # 出力テキストを generations から取り出す
        output_texts: list[str] = []
        for gen_list in response.generations:
            for gen in gen_list:
                output_texts.append(gen.text if hasattr(gen, "text") else str(gen))

        ended_at = datetime.now(timezone.utc).isoformat()
        payload = {
            "run_id": run_key,
            "model_name": pending["model_name"],
            "prompts": pending["prompts"],
            "outputs": output_texts,
            "started_at": pending["started_at"],
            "ended_at": ended_at,
        }
        payload["provenance_hash"] = _compute_provenance_hash(
            {k: v for k, v in payload.items() if k != "provenance_hash"}
        )

        self._append_log_entry(payload)

    def _append_log_entry(self, entry: dict[str, Any]) -> None:
        """1 件の監査ログエントリをファイルに追記する。"""
        path = self._audit_log_path
        path.parent.mkdir(parents=True, exist_ok=True)

        if self._append and path.exists() and path.stat().st_size > 0:
            with open(path, "r", encoding="utf-8") as f:
                try:
                    existing = json.load(f)
                except json.JSONDecodeError:
                    existing = []
            if not isinstance(existing, list):
                existing = [existing]
        else:
            existing = []

        existing.append(entry)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(existing, f, ensure_ascii=False, indent=2)
