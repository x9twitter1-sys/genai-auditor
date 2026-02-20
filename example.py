"""
genai-auditor の動作確認用サンプル（ローカル LLM: Ollama）

langchain_community.llms の Ollama でローカルモデル（llama3）に質問し、
ComplianceAuditCallbackHandler により回答とハッシュ付き監査ログを生成します。

前提: Ollama をインストールし、ollama pull llama3 でモデルを取得しておくこと。
必要なパッケージ: pip install langchain-community
実行例: python example.py
"""

from langchain_community.llms import Ollama

from genai_auditor import ComplianceAuditCallbackHandler


def main() -> None:
    # 1. 監査ログを audit_logs.jsonl に保存するコールバック
    audit = ComplianceAuditCallbackHandler(audit_log_path="audit_logs.jsonl")

    # 2. ローカル Ollama（llama3）にコールバックを渡す
    llm = Ollama(
        model="llama3",
        temperature=0,
        callbacks=[audit],
    )

    # 3. 質問を投げてローカル AI の回答を取得 → 監査ログが自動で追記される
    question = "AIコンプライアンス市場の未来について1行で教えて"
    response = llm.invoke(question)

    print("入力プロンプト:", question)
    print("Ollama 応答:", response)
    print("監査ログ保存先:", audit.audit_log_path.resolve())
    print("→ audit_logs.jsonl に run_id / model_name / prompts / outputs / provenance_hash が記録されています。")


if __name__ == "__main__":
    main()
