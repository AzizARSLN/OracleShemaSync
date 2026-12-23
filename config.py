"""Yapılandırma yükleyici: .env dosyasından bağlantı ve dizin ayarlarını okur."""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _require(key: str) -> str:
    value = os.getenv(key)
    if not value:
        raise RuntimeError(f".env dosyasında zorunlu alan eksik: {key}")
    return value.strip()


@dataclass(frozen=True)
class DbConfig:
    """Tek bir Oracle bağlantısının ayarları."""

    label: str
    host: str
    port: int
    service: str
    user: str
    password: str
    owner: str

    @property
    def dsn(self) -> str:
        """Easy Connect string: host:port/service"""
        return f"{self.host}:{self.port}/{self.service}"

    def __repr__(self) -> str:
        return f"<DbConfig {self.label} {self.user}@{self.dsn} owner={self.owner}>"


@dataclass(frozen=True)
class AppConfig:
    source: DbConfig
    target: DbConfig
    output_dir: Path
    log_dir: Path
    log_level: str
    client_lib_dir: Optional[str]


def _db_from_env(prefix: str, label: str) -> DbConfig:
    return DbConfig(
        label=label,
        host=_require(f"{prefix}_HOST"),
        port=int(os.getenv(f"{prefix}_PORT", "1521")),
        service=_require(f"{prefix}_SERVICE"),
        user=_require(f"{prefix}_USER"),
        password=_require(f"{prefix}_PASSWORD"),
        owner=os.getenv(f"{prefix}_OWNER") or _require(f"{prefix}_USER"),
    )


def load_config() -> AppConfig:
    return AppConfig(
        source=_db_from_env("SRC", "KAYNAK"),
        target=_db_from_env("TGT", "HEDEF"),
        output_dir=BASE_DIR / os.getenv("OUTPUT_DIR", "output"),
        log_dir=BASE_DIR / os.getenv("LOG_DIR", "logs"),
        log_level=os.getenv("LOG_LEVEL", "INFO"),
        client_lib_dir=os.getenv("ORA_CLIENT_LIB_DIR") or None,
    )
