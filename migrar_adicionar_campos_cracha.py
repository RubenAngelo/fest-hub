#!/usr/bin/env python3
"""
Script de migração: adicionar campos de crachá na tabela clientes.

Adiciona:
- tipo_cracha: 'cliente', 'funcionario', 'vip' (default 'cliente')
- nome_no_cracha: nome opcional para exibir no crachá

O script é idempotente: pode rodar mais de uma vez.

Uso:
    python migrar_adicionar_campos_cracha.py
"""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime


def _repo_root() -> str:
    return os.path.dirname(os.path.abspath(__file__))


def _detectar_db_path() -> str:
    """
    Tenta detectar o SQLite em uso.

    Prioridade:
    - DATABASE_URL (se for sqlite:///...)
    - instance/festhub.db
    - 1 único .db dentro de instance/
    - primeiro .db dentro de instance/ (fallback)
    """
    database_url = os.environ.get("DATABASE_URL", "").strip()
    if database_url.startswith("sqlite:///"):
        raw = database_url.replace("sqlite:///", "", 1)
        if not os.path.isabs(raw):
            raw = os.path.join(_repo_root(), raw)
        return os.path.abspath(raw)

    instance_dir = os.path.join(_repo_root(), "instance")
    preferido = os.path.join(instance_dir, "festhub.db")
    if os.path.exists(preferido):
        return os.path.abspath(preferido)

    if not os.path.isdir(instance_dir):
        return os.path.abspath(preferido)

    dbs = [f for f in os.listdir(instance_dir) if f.endswith(".db")]
    if len(dbs) == 1:
        return os.path.abspath(os.path.join(instance_dir, dbs[0]))
    if len(dbs) > 1:
        return os.path.abspath(os.path.join(instance_dir, sorted(dbs)[0]))

    return os.path.abspath(preferido)


def _conectar(db_path: str) -> sqlite3.Connection:
    if not os.path.exists(db_path):
        raise FileNotFoundError(
            f"Banco de dados não encontrado em: {db_path}\n"
            f"Dica: confira a pasta instance/ ou defina DATABASE_URL."
        )

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def _coluna_existe(cursor: sqlite3.Cursor, tabela: str, coluna: str) -> bool:
    cursor.execute(f"PRAGMA table_info({tabela})")
    colunas = [row["name"] for row in cursor.fetchall()]
    return coluna in colunas


def _adicionar_coluna_se_necessario(
    cursor: sqlite3.Cursor,
    tabela: str,
    coluna: str,
    tipo_sql: str,
    *,
    default_sql: str | None = None,
) -> bool:
    if _coluna_existe(cursor, tabela, coluna):
        print(f"✅ Coluna '{tabela}.{coluna}' já existe. Pulando.")
        return False

    sql = f"ALTER TABLE {tabela} ADD COLUMN {coluna} {tipo_sql}"
    if default_sql is not None:
        sql += f" DEFAULT {default_sql}"

    print(f"➕ Adicionando coluna '{tabela}.{coluna}'...")
    cursor.execute(sql)
    print(f"✅ Coluna '{tabela}.{coluna}' adicionada.")
    return True


def main() -> None:
    print("\n" + "=" * 70)
    print(" Migração MyEventHub: campos de crachá (clientes)")
    print("=" * 70)

    db_path = _detectar_db_path()
    print(f"📌 Banco detectado: {db_path}")

    # Backup automático (só copia; não apaga nada)
    backup_path = f"{db_path}.backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    if os.path.exists(db_path):
        try:
            with open(db_path, "rb") as src, open(backup_path, "wb") as dst:
                dst.write(src.read())
            print(f"🧩 Backup criado: {backup_path}")
        except Exception as e:
            print(f"⚠️ Não consegui criar backup automaticamente ({e}). Continuando mesmo assim.")

    conn = _conectar(db_path)
    cursor = conn.cursor()

    try:
        # Tabela clientes precisa existir
        cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='clientes'"
        )
        if not cursor.fetchone():
            raise RuntimeError("Tabela 'clientes' não existe neste banco.")

        adicionou_tipo = _adicionar_coluna_se_necessario(
            cursor,
            "clientes",
            "tipo_cracha",
            "VARCHAR(20)",
            default_sql="'cliente'",
        )

        _adicionar_coluna_se_necessario(
            cursor,
            "clientes",
            "nome_no_cracha",
            "VARCHAR(100)",
        )

        # Garantir dados existentes
        if adicionou_tipo or _coluna_existe(cursor, "clientes", "tipo_cracha"):
            print("🔄 Garantindo default em registros existentes (tipo_cracha)...")
            cursor.execute(
                "UPDATE clientes SET tipo_cracha = 'cliente' "
                "WHERE tipo_cracha IS NULL OR TRIM(tipo_cracha) = ''"
            )
            print(f"✅ Registros atualizados: {cursor.rowcount}")

        conn.commit()
        print("\n" + "=" * 70)
        print("✅ MIGRAÇÃO CONCLUÍDA COM SUCESSO!")
        print("Agora reinicie o servidor e faça login novamente.")
        print("=" * 70 + "\n")
    except Exception as e:
        conn.rollback()
        print("\n" + "=" * 70)
        print("❌ ERRO NA MIGRAÇÃO")
        print("=" * 70)
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main()

