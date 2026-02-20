"""
GenAI Compliance Auditor — LangChain 統合型コンプライアンス監査パッケージ

EU AI Act 等の 2026 年 AI 法規制に対応するため、
LLM の入力・出力・モデル名を取得し、改ざん防止ハッシュ付きで監査ログを保存します。
"""

from genai_auditor.callback import ComplianceAuditCallbackHandler
from genai_auditor.dashboard import show_dashboard

__all__ = ["ComplianceAuditCallbackHandler", "show_dashboard"]
__version__ = "0.1.0"
