#!/usr/bin/env python3
"""
Migração: Ajustar tipos de crachá pré-gerados e clientes.

- 'normal' → 'cliente'
- 'black'  → 'vip'

Uso:
    python migrar_ajustar_tipos_cracha.py
"""

import os
import sqlite3


DB_PATH = os.path.join("instance", "festhub.db")


def migrar() -> None:
    print("\n" + "=" * 60)
    print("  Migração: Ajustar tipos de crachá (normal/black → cliente/vip)")
    print("=" * 60 + "\n")

    if not os.path.exists(DB_PATH):
        print(f"❌ Banco não encontrado em: {DB_PATH}")
        return

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    try:
        # Atualizar tabela de pré-gerados
        print("➡ Atualizando tabela qr_codigos_pre_gerados...")
        cursor.execute(
            "UPDATE qr_codigos_pre_gerados SET tipo = 'cliente' WHERE tipo = 'normal'"
        )
        cursor.execute(
            "UPDATE qr_codigos_pre_gerados SET tipo = 'vip' WHERE tipo = 'black'"
        )

        # Atualizar campo de compatibilidade em clientes (se existir)
        print("➡ Atualizando tabela clientes (tipo_cracha)...")
        try:
            cursor.execute(
                "UPDATE clientes SET tipo_cracha = 'cliente' WHERE tipo_cracha = 'normal'"
            )
            cursor.execute(
                "UPDATE clientes SET tipo_cracha = 'vip' WHERE tipo_cracha = 'black'"
            )
        except sqlite3.OperationalError:
            # Campo pode não existir em bancos mais antigos; ignorar
            print("   (campo tipo_cracha não encontrado em clientes – ignorando)")

        conn.commit()
        print("\n✅ Migração concluída com sucesso!\n")

    except Exception as e:
        conn.rollback()
        print(f"\n❌ ERRO durante a migração: {e}\n")
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    migrar()

