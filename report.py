"""Plan çıktısını .sql (uygulanabilir) ve .md (rapor) dosyalarına yazar."""

from datetime import datetime
from pathlib import Path
from typing import Tuple

from compare import Plan


def _sql_script(plan: Plan, run_time: str) -> str:
    lines = [
        "-- ============================================================",
        "-- Oracle Şema Senkronizasyon - Uygulanabilir DDL Betiği",
        f"-- Oluşturma zamanı : {run_time}",
        f"-- Yeni tablo       : {len(plan.missing_tables)}",
        f"-- Eklenecek kolon  : {len(plan.missing_columns)}",
        "-- ============================================================",
        "",
    ]

    if plan.missing_tables:
        lines.append("-- ---------- YENİ TABLOLAR ----------")
        for action in plan.missing_tables:
            lines.append(f"-- Tablo: {action.table}")
            lines.extend(action.statements)
            lines.append("")

    if plan.missing_columns:
        lines.append("-- ---------- EKLENECEK KOLONLAR ----------")
        for action in plan.missing_columns:
            if action.note:
                lines.append(f"-- UYARI: {action.note}")
            lines.append(action.sql)
        lines.append("")

    if not plan.missing_tables and not plan.missing_columns:
        lines.append("-- Değişiklik gerekmiyor. Şemalar tablo ve kolon bazında uyumlu.")

    return "\n".join(lines)


def _markdown_report(plan: Plan, run_time: str, source_desc: str, target_desc: str) -> str:
    lines = [
        "# Oracle Şema Senkronizasyon Raporu",
        "",
        f"- **Çalıştırma zamanı:** {run_time}",
        f"- **Kaynak:** {source_desc}",
        f"- **Hedef:** {target_desc}",
        "",
        "## Özet",
        "",
        "| Metrik | Değer |",
        "| --- | --- |",
        f"| Kaynak tablo sayısı | {plan.source_table_count} |",
        f"| Hedef tablo sayısı | {plan.target_table_count} |",
        f"| Ortak tablo sayısı | {plan.common_table_count} |",
        f"| Hedefte eksik (oluşturulacak) tablo | {len(plan.missing_tables)} |",
        f"| Eklenecek kolon | {len(plan.missing_columns)} |",
        f"| Tip farkı (yalnızca rapor) | {len(plan.type_diffs)} |",
        f"| Sadece hedefte olan tablo (bilgi) | {len(plan.extra_tables)} |",
        "",
    ]

    lines.append("## 1. Hedefte Olmayan Tablolar")
    lines.append("")
    if plan.missing_tables:
        for action in plan.missing_tables:
            lines.append(f"### {action.table}")
            lines.append("")
            lines.append("```sql")
            lines.extend(action.statements)
            lines.append("```")
            lines.append("")
    else:
        lines.extend(["Hedefte eksik tablo yok.", ""])

    lines.append("## 2. Eklenecek Kolonlar")
    lines.append("")
    if plan.missing_columns:
        lines.append("| Tablo | Kolon | SQL | Not |")
        lines.append("| --- | --- | --- | --- |")
        for action in plan.missing_columns:
            sql = action.sql.replace("|", "\\|")
            lines.append(f"| {action.table} | {action.column} | `{sql}` | {action.note} |")
        lines.append("")
    else:
        lines.extend(["Eklenecek kolon yok.", ""])

    lines.append("## 3. Tip Farkları (Rapor)")
    lines.append("")
    if plan.type_diffs:
        lines.append("| Tablo | Kolon | Kaynak Tip | Hedef Tip |")
        lines.append("| --- | --- | --- | --- |")
        for diff in plan.type_diffs:
            lines.append(
                f"| {diff.table} | {diff.column} | {diff.source_type} | {diff.target_type} |"
            )
        lines.append("")
    else:
        lines.extend(["Tip farkı bulunamadı.", ""])

    lines.append("## 4. Sadece Hedefte Olan Tablolar (Bilgi)")
    lines.append("")
    if plan.extra_tables:
        for table in plan.extra_tables:
            lines.append(f"- {table}")
        lines.append("")
    else:
        lines.extend(["Yok.", ""])

    return "\n".join(lines)


def write_reports(
    plan: Plan,
    output_dir: Path,
    source_desc: str,
    target_desc: str,
) -> Tuple[Path, Path]:
    """Planı .sql ve .md olarak kaydeder; (sql_path, md_path) döndürür."""
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    sql_path = output_dir / f"plan_{stamp}.sql"
    md_path = output_dir / f"plan_{stamp}.md"

    sql_path.write_text(_sql_script(plan, run_time), encoding="utf-8")
    md_path.write_text(
        _markdown_report(plan, run_time, source_desc, target_desc), encoding="utf-8"
    )
    return sql_path, md_path
