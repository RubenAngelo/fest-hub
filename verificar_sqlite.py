#!/usr/bin/env python3
"""
Script para verificar se SQLite está disponível no Python
Execute: python3 verificar_sqlite.py
"""
import sys

print("=" * 60)
print("VERIFICAÇÃO DO SQLITE")
print("=" * 60)

# 1. Verificar versão do Python
print("\n1. Versão do Python:")
print(f"   {sys.version}")
print(f"   Executável: {sys.executable}")

# 2. Tentar importar sqlite3
print("\n2. Verificando módulo sqlite3:")
try:
    import sqlite3
    print(f"   ✅ sqlite3 importado com sucesso")
    print(f"   Versão: {sqlite3.sqlite_version}")
    print(f"   Versão do módulo: {sqlite3.version}")
except ImportError as e:
    print(f"   ❌ ERRO: sqlite3 não está disponível!")
    print(f"   {e}")
    print("\n   💡 SOLUÇÃO:")
    print("   SQLite geralmente vem com Python, mas pode precisar ser instalado:")
    print("   sudo apt install python3-dev libsqlite3-dev")
    sys.exit(1)

# 3. Testar criação de banco
print("\n3. Testando criação de banco SQLite:")
try:
    import tempfile
    import os
    
    # Criar banco temporário
    temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
    temp_db.close()
    
    conn = sqlite3.connect(temp_db.name)
    cursor = conn.cursor()
    cursor.execute("CREATE TABLE test (id INTEGER PRIMARY KEY, nome TEXT)")
    cursor.execute("INSERT INTO test (nome) VALUES ('teste')")
    conn.commit()
    
    cursor.execute("SELECT * FROM test")
    result = cursor.fetchone()
    conn.close()
    
    os.unlink(temp_db.name)
    
    print(f"   ✅ SQLite funciona corretamente!")
    print(f"   Teste: {result}")
except Exception as e:
    print(f"   ❌ ERRO ao testar SQLite: {e}")
    print("\n   💡 Pode ser problema de permissões ou instalação")
    sys.exit(1)

# 4. Verificar se Flask-SQLAlchemy está instalado
print("\n4. Verificando Flask-SQLAlchemy:")
try:
    import flask_sqlalchemy
    print(f"   ✅ Flask-SQLAlchemy instalado")
    print(f"   Versão: {flask_sqlalchemy.__version__}")
except ImportError:
    print(f"   ❌ Flask-SQLAlchemy NÃO está instalado!")
    print("\n   💡 SOLUÇÃO:")
    print("   pip install Flask-SQLAlchemy")
    sys.exit(1)

# 5. Verificar SQLAlchemy
print("\n5. Verificando SQLAlchemy:")
try:
    import sqlalchemy
    print(f"   ✅ SQLAlchemy instalado")
    print(f"   Versão: {sqlalchemy.__version__}")
except ImportError:
    print(f"   ❌ SQLAlchemy NÃO está instalado!")
    print("\n   💡 SOLUÇÃO:")
    print("   pip install SQLAlchemy")
    sys.exit(1)

print("\n" + "=" * 60)
print("✅ TODOS OS TESTES PASSARAM!")
print("=" * 60)
print("\nSQLite está funcionando corretamente.")
print("Se ainda houver erro, o problema é de permissões ou caminho do arquivo.")



