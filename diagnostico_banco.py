#!/usr/bin/env python3
"""
Script de diagnóstico para problemas com banco de dados
Execute: python diagnostico_banco.py
"""
import os
import sys
from pathlib import Path

print("=" * 60)
print("DIAGNÓSTICO DO BANCO DE DADOS")
print("=" * 60)

# 1. Verificar diretório atual
print("\n1. Diretório atual:")
print(f"   {os.getcwd()}")

# 2. Verificar se o diretório instance existe
print("\n2. Verificando diretório 'instance':")
instance_dir = Path("instance")
if instance_dir.exists():
    print(f"   ✅ Diretório existe: {instance_dir.absolute()}")
    print(f"   Permissões: {oct(instance_dir.stat().st_mode)[-3:]}")
else:
    print(f"   ❌ Diretório NÃO existe: {instance_dir.absolute()}")
    print("   Tentando criar...")
    try:
        instance_dir.mkdir(parents=True, exist_ok=True)
        print(f"   ✅ Diretório criado: {instance_dir.absolute()}")
    except Exception as e:
        print(f"   ❌ Erro ao criar: {e}")

# 3. Verificar permissões de escrita
print("\n3. Verificando permissões de escrita:")
try:
    test_file = instance_dir / "test_write.tmp"
    test_file.write_text("test")
    test_file.unlink()
    print("   ✅ Permissão de escrita: OK")
except Exception as e:
    print(f"   ❌ Sem permissão de escrita: {e}")

# 4. Verificar variáveis de ambiente
print("\n4. Variáveis de ambiente:")
db_url = os.environ.get('DATABASE_URL', 'sqlite:///instance/festa_fazenda.db')
print(f"   DATABASE_URL: {db_url}")

# 5. Verificar caminho do banco
print("\n5. Caminho do banco de dados:")
if db_url.startswith('sqlite:///'):
    db_path = db_url.replace('sqlite:///', '')
    if not os.path.isabs(db_path):
        db_path = os.path.join(os.getcwd(), db_path)
    print(f"   Caminho: {db_path}")
    print(f"   Diretório: {os.path.dirname(db_path)}")
    
    # Verificar se o diretório existe
    db_dir = os.path.dirname(db_path)
    if os.path.exists(db_dir):
        print(f"   ✅ Diretório existe")
        print(f"   Permissões: {oct(os.stat(db_dir).st_mode)[-3:]}")
    else:
        print(f"   ❌ Diretório NÃO existe")
        print(f"   Tentando criar...")
        try:
            os.makedirs(db_dir, exist_ok=True)
            print(f"   ✅ Diretório criado")
        except Exception as e:
            print(f"   ❌ Erro: {e}")

# 6. Verificar usuário atual
print("\n6. Usuário e permissões:")
print(f"   Usuário: {os.getenv('USER', 'desconhecido')}")
print(f"   UID: {os.getuid()}")
print(f"   GID: {os.getgid()}")

# 7. Tentar criar banco de teste
print("\n7. Teste de criação de banco:")
try:
    import sqlite3
    test_db = instance_dir / "test.db"
    conn = sqlite3.connect(str(test_db))
    conn.execute("CREATE TABLE test (id INTEGER)")
    conn.close()
    test_db.unlink()
    print("   ✅ SQLite funciona corretamente")
except Exception as e:
    print(f"   ❌ Erro ao testar SQLite: {e}")

print("\n" + "=" * 60)
print("FIM DO DIAGNÓSTICO")
print("=" * 60)



