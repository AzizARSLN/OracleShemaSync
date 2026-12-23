"""KAYNAK ve HEDEF şemalarını karşılaştırıp uygulanacak değişiklik planını üretir."""

import logging
from dataclasses import dataclass, field
from typing import List

import ddl as ddl_builder
import metadata


@dataclass
class TableAction:
    """Hedefte olmayan, oluşturulacak bir tablo ve DDL ifadeleri."""

    table: str
    statements: List[str] = field(default_factory=list)


@dataclass
class ColumnAction:
    """Hedefte eksik olan kolonu ekleyen ALTER TABLE ifadesi."""

    table: str
    column: str
    sql: str
    note: str = ""


@dataclass
class TypeDiff:
    """Aynı kolonun kaynak/hedef tipleri arasındaki fark (yalnızca raporlanır)."""

    table: str
    column: str
    source_type: str
    target_type: str


@dataclass
class Plan:
    source_table_count: int = 0
    target_table_count: int = 0
    common_table_count: int = 0
    missing_tables: List[TableAction] = field(default_factory=list)
    extra_tables: List[str] = field(default_factory=list)
    missing_columns: List[ColumnAction] = field(default_factory=list)
    type_diffs: List[TypeDiff] = field(default_factory=list)

    @property
    def is_empty(self) -> bool:
        return not self.missing_tables and not self.missing_columns

    def create_statements(self) -> List[str]:
        statements: List[str] = []
        for action in self.missing_tables:
            statements.extend(action.statements)
        return statements

    def alter_statements(self) -> List[str]:
        return [action.sql for action in self.missing_columns]

    def all_statements(self) -> List[str]:
        return self.create_statements() + self.alter_statements()


def build_plan(source_conn, target_conn, owner: str, logger: logging.Logger) -> Plan:
    logger.info("KAYNAK şemasından tablo listesi alınıyor (owner=%s)...", owner)
    source_tables = set(metadata.fetch_tables(source_conn, owner))
    logger.info("  -> %d tablo bulundu.", len(source_tables))

    logger.info("HEDEF şemasından tablo listesi alınıyor (owner=%s)...", owner)
    target_tables = set(metadata.fetch_tables(target_conn, owner))
    logger.info("  -> %d tablo bulundu.", len(target_tables))

    plan = Plan(
        source_table_count=len(source_tables),
        target_table_count=len(target_tables),
    )

    common_tables = sorted(source_tables & target_tables)
    missing_tables = sorted(source_tables - target_tables)
    plan.common_table_count = len(common_tables)
    plan.extra_tables = sorted(target_tables - source_tables)

    # 1) Hedefte olmayan tablolar
    if missing_tables:
        logger.info("Hedefte olmayan %d tablo tespit edildi.", len(missing_tables))
        metadata.prepare_metadata_session(source_conn)
        for table in missing_tables:
            logger.info("  + Yeni tablo: %s (DDL üretiliyor)", table)
            statements = metadata.fetch_create_table_statements(source_conn, owner, table)
            plan.missing_tables.append(TableAction(table=table, statements=statements))
    else:
        logger.info("Hedefte olmayan tablo yok.")

    # 2) Ortak tablolarda eksik kolonlar ve tip farkları
    logger.info("Ortak tabloların kolonları karşılaştırılıyor...")
    source_columns = metadata.fetch_all_columns(source_conn, owner)
    target_columns = metadata.fetch_all_columns(target_conn, owner)

    for table in common_tables:
        source_map = {col["name"]: col for col in source_columns.get(table, [])}
        target_map = {col["name"]: col for col in target_columns.get(table, [])}

        for name, col in source_map.items():
            if name not in target_map:
                note = ""
                if col.get("nullable") == "N" and not (col.get("data_default") or "").strip():
                    note = "NOT NULL + DEFAULT yok; tabloda veri varsa uygulama hata verebilir"
                plan.missing_columns.append(
                    ColumnAction(
                        table=table,
                        column=name,
                        sql=ddl_builder.build_add_column_sql(table, col, owner),
                        note=note,
                    )
                )
            else:
                source_type = ddl_builder.column_type_sql(col)
                target_type = ddl_builder.column_type_sql(target_map[name])
                if source_type != target_type:
                    plan.type_diffs.append(
                        TypeDiff(table, name, source_type, target_type)
                    )

    logger.info(
        "Plan hazır -> yeni tablo: %d, eklenecek kolon: %d, tip farkı (rapor): %d",
        len(plan.missing_tables),
        len(plan.missing_columns),
        len(plan.type_diffs),
    )
    return plan
