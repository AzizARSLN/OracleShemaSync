"""Oracle veri sözlüğünden tablo/kolon meta verisi ve DDL çekme işlemleri."""

from typing import Dict, List

import oracledb

# DBMS_METADATA çıktısını sadeleştiren dönüşüm parametreleri
# (tablespace/storage bilgileri hedefte bulunmayabileceği için çıkarılır)
_METADATA_TRANSFORM_BLOCK = """
BEGIN
  DBMS_METADATA.SET_TRANSFORM_PARAM(DBMS_METADATA.SESSION_TRANSFORM, 'STORAGE', FALSE);
  DBMS_METADATA.SET_TRANSFORM_PARAM(DBMS_METADATA.SESSION_TRANSFORM, 'TABLESPACE', FALSE);
  DBMS_METADATA.SET_TRANSFORM_PARAM(DBMS_METADATA.SESSION_TRANSFORM, 'SEGMENT_ATTRIBUTES', FALSE);
  DBMS_METADATA.SET_TRANSFORM_PARAM(DBMS_METADATA.SESSION_TRANSFORM, 'CONSTRAINTS', TRUE);
  DBMS_METADATA.SET_TRANSFORM_PARAM(DBMS_METADATA.SESSION_TRANSFORM, 'CONSTRAINTS_AS_ALTER', FALSE);
  DBMS_METADATA.SET_TRANSFORM_PARAM(DBMS_METADATA.SESSION_TRANSFORM, 'SQLTERMINATOR', TRUE);
END;
"""


def prepare_metadata_session(conn: "oracledb.Connection") -> None:
    """DBMS_METADATA.SET_TRANSFORM_PARAM ayarlarını oturuma uygular."""
    with conn.cursor() as cur:
        cur.execute(_METADATA_TRANSFORM_BLOCK)


def fetch_tables(conn: "oracledb.Connection", owner: str) -> List[str]:
    """Şemadaki kullanıcı tablolarını döndürür.

    Oracle'ın kendi yönettiği ve elle oluşturulmaması gereken nesneler hariç tutulur:
    - Geri dönüşüm kutusu (BIN$)
    - Materialized view log tabloları (MLOG$)
    - Materialized view refresh tabloları (RUPD$)
    - IOT overflow / mapping tabloları
    - Materialized view konteyner tabloları
    """
    sql = """
        SELECT t.table_name
        FROM all_tables t
        WHERE t.owner = :owner
          AND t.table_name NOT LIKE 'BIN$%'
          AND t.table_name NOT LIKE 'MLOG$%'
          AND t.table_name NOT LIKE 'RUPD$%'
          AND NVL(t.iot_type, 'X') NOT IN ('IOT_OVERFLOW', 'IOT_MAPPING')
          AND NOT EXISTS (
              SELECT 1 FROM all_mviews m
              WHERE m.owner = t.owner
                AND m.mview_name = t.table_name
          )
        ORDER BY t.table_name
    """
    with conn.cursor() as cur:
        cur.execute(sql, owner=owner.upper())
        return [row[0] for row in cur]


def fetch_all_columns(conn: "oracledb.Connection", owner: str) -> Dict[str, List[Dict]]:
    """Şemadaki tüm tabloların kolonlarını tek sorguda çekip tabloya göre gruplar."""
    sql = """
        SELECT table_name, column_name, data_type, data_length, char_length,
               data_precision, data_scale, nullable, data_default, char_used
        FROM all_tab_columns
        WHERE owner = :owner
        ORDER BY table_name, column_id
    """
    result: Dict[str, List[Dict]] = {}
    with conn.cursor() as cur:
        cur.execute(sql, owner=owner.upper())
        for row in cur:
            default = row[8]
            if hasattr(default, "read"):
                default = default.read()
            col = {
                "name": row[1],
                "data_type": row[2],
                "data_length": row[3],
                "char_length": row[4],
                "data_precision": row[5],
                "data_scale": row[6],
                "nullable": row[7],
                "data_default": default,
                "char_used": row[9],
            }
            result.setdefault(row[0], []).append(col)
    return result


def _fetch_ddl(conn: "oracledb.Connection", object_type: str, name: str, owner: str) -> str:
    sql = "SELECT DBMS_METADATA.GET_DDL(:obj_type, :name, :owner) FROM dual"
    with conn.cursor() as cur:
        cur.execute(sql, obj_type=object_type, name=name, owner=owner.upper())
        value = cur.fetchone()[0]
        if hasattr(value, "read"):
            value = value.read()
        return _terminate(value)


def _fetch_indexes(conn: "oracledb.Connection", owner: str, table: str) -> List[str]:
    """Tabloya ait, PK/UK constraint'lerinden bağımsız index'leri döndürür."""
    sql = """
        SELECT i.index_name
        FROM all_indexes i
        WHERE i.table_owner = :owner
          AND i.table_name = :tname
          AND NOT EXISTS (
              SELECT 1
              FROM all_constraints c
              WHERE c.owner = i.owner
                AND c.index_name = i.index_name
                AND c.constraint_type IN ('P', 'U')
          )
        ORDER BY i.index_name
    """
    with conn.cursor() as cur:
        cur.execute(sql, owner=owner.upper(), tname=table.upper())
        return [row[0] for row in cur]


def _terminate(ddl: str) -> str:
    ddl = (ddl or "").strip()
    if ddl and not ddl.endswith(";"):
        ddl += ";"
    return ddl


def fetch_create_table_statements(conn: "oracledb.Connection", owner: str, table: str) -> List[str]:
    """Bir tablo için CREATE TABLE + bağımsız index DDL'lerini sıralı liste olarak döndürür."""
    statements: List[str] = []

    table_ddl = _fetch_ddl(conn, "TABLE", table, owner)
    if table_ddl:
        statements.append(table_ddl)

    for index_name in _fetch_indexes(conn, owner, table):
        index_ddl = _fetch_ddl(conn, "INDEX", index_name, owner)
        if index_ddl:
            statements.append(index_ddl)

    return statements
