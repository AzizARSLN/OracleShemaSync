"""Oracle Şema Senkronizasyon Aracı - giriş noktası.

Kullanım:
    python main.py plan          # (varsayılan) Farkları çıkarır, SQL+MD raporu üretir. Değişiklik yapmaz.
    python main.py apply         # Farkları yeniden hesaplar ve onay sonrası hedefte uygular.
    python main.py apply --yes   # Onay sormadan uygular (dikkatli kullanın).
    python main.py plan --owner FONETHBS   # Şema adını geçici olarak değiştirir.
"""

import argparse
import sys
from typing import Optional

import oracledb

import compare
import db
import report as report_writer
from config import AppConfig, DbConfig, load_config
from logger import setup_logger


def _describe(cfg: DbConfig) -> str:
    return f"{cfg.user}@{cfg.dsn} (owner={cfg.owner})"


def _open_connections(config: AppConfig, logger):
    logger.info("KAYNAK bağlantısı açılıyor: %s", _describe(config.source))
    source_conn = db.connect(config.source, module="SCHEMA_SYNC_SRC")
    logger.info("HEDEF bağlantısı açılıyor: %s", _describe(config.target))
    target_conn = db.connect(config.target, module="SCHEMA_SYNC_TGT")
    return source_conn, target_conn


def _print_summary(plan, logger) -> None:
    logger.info("---------------- ÖZET ----------------")
    logger.info("Kaynak tablo sayısı        : %d", plan.source_table_count)
    logger.info("Hedef tablo sayısı         : %d", plan.target_table_count)
    logger.info("Ortak tablo sayısı         : %d", plan.common_table_count)
    logger.info("Oluşturulacak tablo        : %d", len(plan.missing_tables))
    logger.info("Eklenecek kolon            : %d", len(plan.missing_columns))
    logger.info("Tip farkı (yalnız rapor)   : %d", len(plan.type_diffs))
    logger.info("Sadece hedefte olan tablo  : %d", len(plan.extra_tables))
    logger.info("--------------------------------------")


def _statement_label(statement: str) -> str:
    head = " ".join(statement.strip().split())
    return head[:120] + ("..." if len(head) > 120 else "")


def _executable(statement: str) -> str:
    """python-oracledb noktalı virgül ile biten ifadeyi kabul etmez; sondaki ; kaldırılır."""
    return statement.strip().rstrip(";").rstrip()


def _confirm(plan) -> bool:
    print()
    print("UYGULANACAK İŞLEMLER:")
    print(f"  - Oluşturulacak tablo : {len(plan.missing_tables)}")
    print(f"  - Eklenecek kolon     : {len(plan.missing_columns)}")
    print()
    answer = input('Onaylamak için "UYGULA" yazın (iptal için ENTER): ').strip()
    return answer == "UYGULA"


def _apply_plan(target_conn, plan, logger) -> int:
    """Tablolar önce, kolonlar sonra olacak şekilde DDL'leri hedefte çalıştırır."""
    failed = 0
    success = 0

    for statement in plan.all_statements():
        label = _statement_label(statement)
        try:
            with target_conn.cursor() as cur:
                cur.execute(_executable(statement))
            success += 1
            logger.info("OK   %s", label)
        except oracledb.Error as exc:
            failed += 1
            error = exc.args[0].message if exc.args else str(exc)
            logger.error("HATA %s -> %s", label, error)

    logger.info("Uygulama tamamlandı. Başarılı: %d, Hatalı: %d", success, failed)
    return failed


def _run_plan_mode(config: AppConfig, owner: str, logger) -> int:
    source_conn, target_conn = _open_connections(config, logger)
    try:
        plan = compare.build_plan(source_conn, target_conn, owner, logger)
    finally:
        source_conn.close()
        target_conn.close()

    _print_summary(plan, logger)
    sql_path, md_path = report_writer.write_reports(
        plan,
        config.output_dir,
        _describe(config.source),
        _describe(config.target),
    )
    logger.info("SQL betiği     : %s", sql_path)
    logger.info("Markdown rapor : %s", md_path)

    if plan.is_empty:
        logger.info("Uygulanacak değişiklik yok. Şema senkron görünüyor.")
    else:
        logger.info("Uygulamak için: python main.py apply")
    return 0


def _run_apply_mode(config: AppConfig, owner: str, assume_yes: bool, logger) -> int:
    source_conn, target_conn = _open_connections(config, logger)
    try:
        plan = compare.build_plan(source_conn, target_conn, owner, logger)
        _print_summary(plan, logger)

        if plan.is_empty:
            logger.info("Uygulanacak değişiklik yok.")
            return 0

        if not assume_yes and not _confirm(plan):
            logger.warning("İşlem kullanıcı tarafından iptal edildi.")
            return 1

        logger.info("Hedefte DDL uygulanıyor...")
        failed = _apply_plan(target_conn, plan, logger)
        return 1 if failed else 0
    finally:
        source_conn.close()
        target_conn.close()


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Oracle kaynak/hedef şema karşılaştırma ve senkronizasyon aracı."
    )
    parser.add_argument(
        "command",
        nargs="?",
        default="plan",
        choices=["plan", "apply"],
        help="plan: sadece rapor üretir (varsayılan). apply: onay sonrası hedefte uygular.",
    )
    parser.add_argument(
        "--owner",
        help="Karşılaştırılacak şema adı (.env değerini geçici olarak geçersiz kılar).",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="apply modunda onay sormadan uygular.",
    )
    args = parser.parse_args(argv)

    config = load_config()
    logger = setup_logger(config.log_dir, config.log_level)

    try:
        db.init_client(config.client_lib_dir)
        owner = (args.owner or config.source.owner).upper()
        logger.info("Karşılaştırılacak şema: %s", owner)

        if args.command == "plan":
            return _run_plan_mode(config, owner, logger)
        return _run_apply_mode(config, owner, args.yes, logger)

    except oracledb.DatabaseError as exc:
        error = exc.args[0].message if exc.args else str(exc)
        logger.error("Oracle hatası: %s", error)
        return 2
    except RuntimeError as exc:
        logger.error("Yapılandırma hatası: %s", exc)
        return 2


if __name__ == "__main__":
    sys.exit(main())
