#!/usr/bin/env python3
"""
Diagnóstico do schema do banco de dados (SQLite) vs models.

Uso:
    python diagnostico_banco_schema.py
"""

from __future__ import annotations

import os
import sqlite3


def _repo_root() -> str:
    return os.path.dirname(os.path.abspath(__file__))


def _detectar_db_path() -> str:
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

    if os.path.isdir(instance_dir):
        dbs = [f for f in os.listdir(instance_dir) if f.endswith(".db")]
        if len(dbs) == 1:
            return os.path.abspath(os.path.join(instance_dir, dbs[0]))
        if len(dbs) > 1:
            return os.path.abspath(os.path.join(instance_dir, sorted(dbs)[0]))

    return os.path.abspath(preferido)


def _get_colunas(conn: sqlite3.Connection, tabela: str) -> list[str]:
    cur = conn.cursor()
    cur.execute(f"PRAGMA table_info({tabela})")
    return [row[1] for row in cur.fetchall()]


def main() -> None:
    db_path = _detectar_db_path()
    print("\n" + "=" * 70)
    print(" DIAGNÓSTICO DO SCHEMA (SQLite)")
    print("=" * 70)
    print(f"📌 Banco detectado: {db_path}")

    if not os.path.exists(db_path):
        raise FileNotFoundError(f"Banco não encontrado: {db_path}")

    conn = sqlite3.connect(db_path)
    try:
        cur = conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
        tabelas = [r[0] for r in cur.fetchall()]

        print(f"\n📋 Tabelas encontradas: {len(tabelas)}")
        for t in tabelas:
            print(f"- {t}")

        if "clientes" in tabelas:
            print("\n" + "-" * 70)
            print("Schema da tabela 'clientes':")
            print("-" * 70)
            cur.execute("PRAGMA table_info(clientes)")
            for col in cur.fetchall():
                # col: cid, name, type, notnull, dflt_value, pk
                print(
                    f"{col[1]:20} {col[2]:14} "
                    f"{'NOT NULL' if col[3] else 'NULL':8} "
                    f"Default: {col[4]}"
                )

            necessarios = [
                "id",
                "nome",
                "saldo",
                "qr_code_id",
                "data_criacao",
                "ativo",
                "tipo_cracha",
                "nome_no_cracha",
                "evento_id",
            ]
            atuais = _get_colunas(conn, "clientes")
            faltando = sorted(set(necessarios) - set(atuais))

            print("\nVerificação rápida (clientes):")
            for campo in necessarios:
                print(f"- {'✅' if campo in atuais else '❌'} {campo}")

            if faltando:
                print(f"\n⚠️ Campos faltando em clientes: {', '.join(faltando)}")
                print("➡️ Rode: python migrar_adicionar_campos_cracha.py")
            else:
                print("\n✅ 'clientes' está OK para o sistema de crachás.")

        # Comparação best-effort com models.py (sem aplicar migração automática)
        print("\n" + "-" * 70)
        print("Comparação com models.py (best-effort):")
        print("-" * 70)
        try:
            from models import db  # type: ignore

            metadata_tables = list(db.metadata.tables.keys())
            if not metadata_tables:
                print("⚠️ Não encontrei tabelas no metadata dos models (db.metadata.tables vazio).")
                return

            for table_name in sorted(metadata_tables):
                if table_name not in tabelas:
                    print(f"❌ Tabela ausente no banco: {table_name}")
                    continue

                expected_cols = set(db.metadata.tables[table_name].columns.keys())
                actual_cols = set(_get_colunas(conn, table_name))
                missing = sorted(expected_cols - actual_cols)
                if missing:
                    print(f"⚠️ {table_name}: faltando colunas: {', '.join(missing)}")

            print("\n✅ Diagnóstico finalizado.")
        except Exception as e:
            print(f"⚠️ Não consegui comparar com models.py: {e}")

    finally:
        conn.close()


if __name__ == "__main__":
    main()

