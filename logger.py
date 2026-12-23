"""Tarih-saat damgalı ve seviye (INFO/WARN/ERROR) belirten log yapılandırması."""

import logging
import sys
from datetime import datetime
from pathlib import Path


def setup_logger(log_dir: Path, level: str = "INFO", name: str = "schema-sync") -> logging.Logger:
    """Konsola ve dosyaya yazan bir logger döndürür."""
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / f"sync_{datetime.now():%Y%m%d_%H%M%S}.log"

    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    logger.handlers.clear()
    logger.propagate = False

    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)-5s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(formatter)
    logger.addHandler(console)

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    logger.info("Log dosyası: %s", log_file)
    return logger
