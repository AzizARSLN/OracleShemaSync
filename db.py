"""Oracle bağlantı yönetimi (python-oracledb)."""

from typing import Optional

import oracledb

from config import DbConfig

_client_initialized = False


def init_client(lib_dir: Optional[str]) -> None:
    """Oracle 11g ve öncesi için thick moda geçer (Instant Client dizini verilirse)."""
    global _client_initialized
    if _client_initialized or not lib_dir:
        return
    oracledb.init_oracle_client(lib_dir=lib_dir)
    _client_initialized = True


def connect(cfg: DbConfig, module: str = "ORACLE_SCHEMA_SYNC") -> "oracledb.Connection":
    """Verilen ayarlarla bağlanır ve oturumu application_name (module) ile etiketler."""
    conn = oracledb.connect(
        user=cfg.user,
        password=cfg.password,
        dsn=cfg.dsn,
        tcp_connect_timeout=15,  # ağ yoksa uzun süre askıda kalmayı engeller
    )
    try:
        with conn.cursor() as cur:
            cur.callproc("DBMS_APPLICATION_INFO.SET_MODULE", [module, cfg.label])
    except oracledb.DatabaseError:
        # Etiketleme best-effort; bağlantıyı bozmaz.
        pass
    return conn
