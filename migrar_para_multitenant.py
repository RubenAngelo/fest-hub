"""
Script de migração para habilitar multi-tenant (MyEventHub) em banco existente.

O que este script faz (idempotente):
- Cria a tabela 'eventos' se ainda não existir
- Garante a existência de um evento padrão (mapeando os dados atuais)
- Adiciona a coluna evento_id nas tabelas de negócio, se ainda não existir
- Preenche evento_id de todos os registros existentes com o ID do evento padrão

Uso:
    python migrar_para_multitenant.py

Importante:
- Execute em ambiente de teste antes de rodar em produção.
- O script NÃO apaga dados nem remove colunas/tabelas.
"""

import os
import sqlite3
from datetime import datetime


DB_PATH = os.path.join('instance', 'festa_fazenda.db')


def conectar():
    if not os.path.exists(DB_PATH):
        print(f"ERRO: Banco de dados {DB_PATH} não encontrado!")
        raise SystemExit(1)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def tabela_existe(cursor, nome_tabela: str) -> bool:
    cursor.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (nome_tabela,),
    )
    return cursor.fetchone() is not None


def coluna_existe(cursor, nome_tabela: str, nome_coluna: str) -> bool:
    cursor.execute(f"PRAGMA table_info({nome_tabela})")
    colunas = [row["name"] for row in cursor.fetchall()]
    return nome_coluna in colunas


def garantir_tabela_eventos(cursor) -> None:
    if tabela_existe(cursor, "eventos"):
        print("OK: Tabela 'eventos' já existe.")
        return

    print("Criando tabela 'eventos'...")
    cursor.execute(
        """
        CREATE TABLE eventos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome VARCHAR(150) NOT NULL,
            descricao TEXT,
            slug VARCHAR(100) NOT NULL UNIQUE,
            dominio VARCHAR(255) UNIQUE,
            cor_primaria VARCHAR(7),
            cor_secundaria VARCHAR(7),
            logo_path VARCHAR(255),
            data_inicio DATE,
            data_fim DATE,
            ativo BOOLEAN DEFAULT 1,
            is_default BOOLEAN DEFAULT 0,
            criado_em DATETIME DEFAULT CURRENT_TIMESTAMP,
            atualizado_em DATETIME
        )
        """
    )
    print("OK: Tabela 'eventos' criada.")


def garantir_evento_padrao(cursor) -> int:
    # Tenta achar um evento já marcado como padrão
    cursor.execute(
        "SELECT id FROM eventos WHERE is_default = 1 ORDER BY id LIMIT 1"
    )
    row = cursor.fetchone()
    if row:
        print(f"OK: Evento padrão já existe (id={row['id']}).")
        return row["id"]

    print("Criando evento padrão (migração dos dados atuais)...")
    agora = datetime.utcnow().isoformat(sep=" ", timespec="seconds")
    cursor.execute(
        """
        INSERT INTO eventos (
            nome,
            descricao,
            slug,
            dominio,
            cor_primaria,
            cor_secundaria,
            logo_path,
            data_inicio,
            data_fim,
            ativo,
            is_default,
            criado_em,
            atualizado_em
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "Evento Original",
            "Evento padrão migrado do sistema original.",
            "festa-da-fazenda",
            None,
            "#10B981",  # cor padrão original (primária)
            "#FFFFFF",  # cor secundária padrão
            None,
            None,
            None,
            1,
            1,
            agora,
            agora,
        ),
    )
    evento_id = cursor.lastrowid
    print(f"OK: Evento padrão criado com id={evento_id}.")
    return evento_id


def adicionar_coluna_evento(cursor, tabela: str, pode_ser_nula: bool, evento_id_padrao: int) -> None:
    """
    Adiciona coluna evento_id se não existir e preenche registros existentes
    com o ID do evento padrão.
    """
    if coluna_existe(cursor, tabela, "evento_id"):
        print(f"OK: Coluna evento_id já existe em '{tabela}'. Atualizando valores NULL (se houver)...")
    else:
        print(f"Adicionando coluna evento_id em '{tabela}'...")
        # Em SQLite, o ALTER TABLE ADD COLUMN adiciona coluna no final, sem constraints complexas.
        cursor.execute(
            f"ALTER TABLE {tabela} ADD COLUMN evento_id INTEGER"
        )
        print(f"OK: Coluna evento_id adicionada em '{tabela}'.")

    # Preencher todos os registros que ainda estão com evento_id NULL
    print(f"Atualizando registros de '{tabela}' com evento_id={evento_id_padrao}...")
    cursor.execute(
        f"UPDATE {tabela} SET evento_id = ? WHERE evento_id IS NULL",
        (evento_id_padrao,),
    )

    if not pode_ser_nula:
        # Opcional: poderíamos validar se sobrou algum NULL
        cursor.execute(
            f"SELECT COUNT(*) as qtd FROM {tabela} WHERE evento_id IS NULL"
        )
        qtd_null = cursor.fetchone()["qtd"]
        if qtd_null > 0:
            print(
                f"AVISO: Encontrados {qtd_null} registros em '{tabela}' com evento_id NULL mesmo após atualização."
            )


def migrar():
    print("\n" + "=" * 60)
    print(" Migração para Multi-tenant (MyEventHub)")
    print("=" * 60 + "\n")

    conn = conectar()
    cursor = conn.cursor()

    try:
        # 1) Garantir tabela de eventos
        garantir_tabela_eventos(cursor)

        # 2) Garantir evento padrão
        evento_id_padrao = garantir_evento_padrao(cursor)

        # 3) Adicionar coluna evento_id nas tabelas de negócio
        tabelas = [
            # (nome_da_tabela, pode_ser_nula)
            ("usuarios", True),            # super_admin futuramente terá evento_id NULL
            ("clientes", False),
            ("barracas", False),
            ("produtos", False),
            ("transacoes_venda", False),
            ("vendas", False),
            ("creditos", False),
            ("qr_codigos_pre_gerados", False),
            ("notificacoes_estoque", False),
            ("configuracao_festa", False),
            ("despesas", False),
            ("entradas_extras", False),
        ]

        for nome_tabela, pode_ser_nula in tabelas:
            if not tabela_existe(cursor, nome_tabela):
                print(f"AVISO: Tabela '{nome_tabela}' não existe neste banco. Pulando.")
                continue
            adicionar_coluna_evento(cursor, nome_tabela, pode_ser_nula, evento_id_padrao)

        conn.commit()
        print("\nSUCESSO: Migração para multi-tenant concluída com sucesso!")
        print("Agora o banco está preparado para a plataforma MyEventHub com múltiplos eventos.")

    except Exception as e:
        conn.rollback()
        print(f"\nERRO: Falha na migração: {e}")
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    migrar()

