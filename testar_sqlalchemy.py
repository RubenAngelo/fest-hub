#!/usr/bin/env python3
"""
Script para testar SQLAlchemy diretamente
"""
import os
import sys

print("=" * 60)
print("TESTE SQLALCHEMY")
print("=" * 60)

# Verificar caminho atual
print(f"\n1. Diretório atual: {os.getcwd()}")

# Verificar arquivo do banco
db_file = "instance/festa_fazenda.db"
print(f"\n2. Arquivo do banco: {db_file}")
print(f"   Existe: {os.path.exists(db_file)}")
print(f"   Caminho absoluto: {os.path.abspath(db_file)}")

# Verificar permissões
if os.path.exists(db_file):
    stat = os.stat(db_file)
    print(f"   Proprietário UID: {stat.st_uid}")
    print(f"   Proprietário GID: {stat.st_gid}")
    print(f"   Permissões: {oct(stat.st_mode)}")

# Verificar diretório instance
instance_dir = "instance"
print(f"\n3. Diretório instance: {instance_dir}")
if os.path.exists(instance_dir):
    stat = os.stat(instance_dir)
    print(f"   Existe: Sim")
    print(f"   Proprietário UID: {stat.st_uid}")
    print(f"   Permissões: {oct(stat.st_mode)}")
    
    # Verificar se consegue escrever
    test_file = os.path.join(instance_dir, "test_write.tmp")
    try:
        with open(test_file, 'w') as f:
            f.write("test")
        os.remove(test_file)
        print(f"   ✅ Permissão de escrita: OK")
    except Exception as e:
        print(f"   ❌ Sem permissão de escrita: {e}")

# Tentar usar SQLAlchemy
print(f"\n4. Testando SQLAlchemy:")
try:
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    
    # Usar caminho absoluto
    abs_db_path = os.path.abspath(db_file)
    db_url = f"sqlite:///{abs_db_path}"
    
    print(f"   URL: {db_url}")
    
    engine = create_engine(db_url, echo=False)
    
    # Tentar conectar
    with engine.connect() as conn:
        result = conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = result.fetchall()
        print(f"   ✅ SQLAlchemy conectou! Tabelas: {len(tables)}")
        
    # Tentar criar uma tabela de teste
    print(f"\n5. Testando criação de tabela:")
    with engine.begin() as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS test_sqlalchemy (id INTEGER)")
        conn.execute("INSERT INTO test_sqlalchemy (id) VALUES (1)")
        conn.execute("DROP TABLE test_sqlalchemy")
    print(f"   ✅ Criação de tabela: OK")
    
except Exception as e:
    print(f"   ❌ Erro no SQLAlchemy: {e}")
    import traceback
    traceback.print_exc()

# Verificar arquivos auxiliares do SQLite
print(f"\n6. Arquivos no diretório instance:")
if os.path.exists(instance_dir):
    files = os.listdir(instance_dir)
    for f in files:
        filepath = os.path.join(instance_dir, f)
        stat = os.stat(filepath)
        print(f"   {f} - UID: {stat.st_uid}, Perm: {oct(stat.st_mode)}")

print("\n" + "=" * 60)



