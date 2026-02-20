"""
ルート用ランチャー: pip インストール後は genai-auditor コマンドを使用してください。

開発時やこのリポジトリ内で python dashboard.py を実行した場合は、
パッケージの show_dashboard を呼び出します。
"""

from genai_auditor.dashboard import show_dashboard

if __name__ == "__main__":
    show_dashboard()
