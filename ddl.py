"""DDL üretim yardımcıları (kolon tipi metni, ALTER TABLE ADD)."""

from typing import Dict, Optional

# Uzunluk belirtilmesi gereken karakter tipleri
CHAR_TYPES = {"VARCHAR2", "VARCHAR", "NVARCHAR2", "CHAR", "NCHAR"}


def column_type_sql(col: Dict) -> str:
    """ALL_TAB_COLUMNS meta verisinden okunabilir Oracle tip metni üretir."""
    data_type = (col["data_type"] or "").upper()

    if data_type in CHAR_TYPES:
        length = col.get("char_length") or col.get("data_length")
        unit = "CHAR" if col.get("char_used") == "C" else "BYTE"
        return f"{data_type}({length} {unit})"

    if data_type == "NUMBER":
        precision = col.get("data_precision")
        scale = col.get("data_scale")
        if precision is None:
            return "NUMBER"
        if scale is None:
            return f"NUMBER({precision})"
        return f"NUMBER({precision},{scale})"

    if data_type == "FLOAT":
        precision = col.get("data_precision")
        return f"FLOAT({precision})" if precision else "FLOAT"

    if data_type == "RAW":
        return f"RAW({col.get('data_length')})"

    # DATE, TIMESTAMP(6), TIMESTAMP(6) WITH TIME ZONE, CLOB, BLOB vb. doğrudan kullanılır
    return data_type


def build_add_column_sql(table: str, col: Dict, owner: Optional[str] = None) -> str:
    """Hedefte eksik olan bir kolon için ALTER TABLE ADD ifadesi üretir."""
    target = f'"{owner}"."{table}"' if owner else f'"{table}"'
    parts = [f'"{col["name"]}"', column_type_sql(col)]

    default = (col.get("data_default") or "").strip()
    if default:
        parts.append(f"DEFAULT {default}")

    if col.get("nullable") == "N":
        parts.append("NOT NULL")

    return f"ALTER TABLE {target} ADD ({' '.join(parts)});"
