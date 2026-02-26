#!/usr/bin/env python3
"""
Script para testar SQLAlchemy corretamente (SQLAlchemy 2.0+)
"""
import os
from sqlalchemy import create_engine, text

print("=" * 60)
print("TESTE SQLALCHEMY (Versão Correta)")
print("=" * 60)

db_path = os.path.abspath("instance/festa_fazenda.db")
db_url = f"sqlite:///{db_path}"

print(f"\n1. Configuração:")
print(f"   URL: {db_url}")
print(f"   Caminho: {db_path}")
print(f"   Existe: {os.path.exists(db_path)}")

# Criar engine com opções corretas
print(f"\n2. Criando engine...")
engine = create_engine(
    db_url,
    connect_args={
        'check_same_thread': False,
        'timeout': 20
    },
    pool_pre_ping=True
)

print(f"   ✅ Engine criado")

# Testar conexão
print(f"\n3. Testando conexão...")
try:
    with engine.connect() as conn:
        # Usar text() para SQLAlchemy 2.0+
        result = conn.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))
        tables = result.fetchall()
        print(f"   ✅ Conexão OK! Tabelas encontradas: {len(tables)}")
        for table in tables:
            print(f"      - {table[0]}")
except Exception as e:
    print(f"   ❌ Erro na conexão: {e}")
    import traceback
    traceback.print_exc()
    exit(1)

# Testar escrita
print(f"\n4. Testando escrita...")
try:
    with engine.begin() as conn:
        # Criar tabela de teste
        conn.execute(text("CREATE TABLE IF NOT EXISTS test_sqlalchemy (id INTEGER)"))
        conn.execute(text("INSERT INTO test_sqlalchemy (id) VALUES (1)"))
        conn.execute(text("DROP TABLE test_sqlalchemy"))
    print(f"   ✅ Escrita OK!")
except Exception as e:
    print(f"   ❌ Erro na escrita: {e}")
    import traceback
    traceback.print_exc()
    exit(1)

print("\n" + "=" * 60)
print("✅ TODOS OS TESTES PASSARAM!")
print("=" * 60)



