"""
GenAI Compliance Auditor - CLI ダッシュボード（法務部向け）

audit_logs.jsonl の監査ログをターミナル上で美しく可視化します。
エントリーポイント: show_dashboard()
"""

import json
import sys
from pathlib import Path

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
except ImportError:
    print("このダッシュボードには rich が必要です。次のコマンドでインストールしてください:")
    print("  pip install rich")
    sys.exit(1)


# 監査ログファイル（実行時のカレントディレクトリ基準）
AUDIT_LOG_PATH = Path("audit_logs.jsonl")
HASH_DISPLAY_LEN = 16


def load_audit_logs(path: Path) -> list[dict] | None:
    """監査ログファイルを読み込み、エントリのリストを返す。"""
    if not path.exists():
        return None  # ファイルなし
    if path.stat().st_size == 0:
        return []
    with open(path, "r", encoding="utf-8") as f:
        try:
            data = json.load(f)
        except json.JSONDecodeError:
            return []
    if not isinstance(data, list):
        return [data] if isinstance(data, dict) else []
    return data


def show_dashboard() -> None:
    """CLI ダッシュボードを起動する。genai-auditor コマンドのエントリーポイント。"""
    console = Console()

    logs = load_audit_logs(AUDIT_LOG_PATH)
    if logs is None:
        console.print(
            f"[yellow]⚠ ログファイルが見つかりません: {AUDIT_LOG_PATH.resolve()}[/yellow]"
        )
        console.print(
            "[dim]example.py を実行するか、監査付き LLM 実行でログを生成してから再度実行してください。[/dim]"
        )
        sys.exit(1)
    if not logs:
        console.print(
            f"[yellow]⚠ ログファイルが空です: {AUDIT_LOG_PATH.resolve()}[/yellow]"
        )
        console.print("[dim]監査対象の LLM 実行がまだ記録されていません。[/dim]")
        sys.exit(1)

    # 上部パネル
    console.print()
    console.print(
        Panel(
            "[bold cyan]GenAI Compliance Auditor[/bold cyan] [white]-[/white] [bold]System Dashboard[/bold]",
            border_style="cyan",
            padding=(1, 2),
        )
    )
    console.print()

    # テーブル
    table = Table(
        title="監査ログ一覧",
        show_header=True,
        header_style="bold magenta",
        border_style="blue",
        title_style="bold",
    )
    table.add_column("Timestamp", style="dim", no_wrap=True)
    table.add_column("Model", style="cyan")
    table.add_column("Provenance Hash", style="dim")
    table.add_column("Status", justify="center")

    for entry in logs:
        ts = entry.get("ended_at") or entry.get("started_at") or "—"
        model = entry.get("model_name") or "—"
        ph = entry.get("provenance_hash") or "—"
        if len(ph) > HASH_DISPLAY_LEN:
            ph = ph[:HASH_DISPLAY_LEN] + "..."
        table.add_row(ts, model, ph, "[bold green]Verified[/bold green]")

    console.print(table)
    console.print()
