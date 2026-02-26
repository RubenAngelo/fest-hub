"""
Migration: Adicionar coluna usuario_id na tabela vendas
"""
import sqlite3
import os
from pathlib import Path

def migrar():
    """Adiciona coluna usuario_id na tabela vendas"""
    
    # Caminho do banco de dados
    base_dir = Path(__file__).parent
    db_path = base_dir / 'instance' / 'festa_fazenda.db'
    
    if not db_path.exists():
        print(f"ERRO: Banco de dados nao encontrado em: {db_path}")
        return False
    
    try:
        conn = sqlite3.connect(str(db_path))
        cursor = conn.cursor()
        
        # Verificar se a coluna já existe
        cursor.execute("PRAGMA table_info(vendas)")
        colunas = [col[1] for col in cursor.fetchall()]
        
        if 'usuario_id' in colunas:
            print("OK: Coluna usuario_id ja existe na tabela vendas")
            conn.close()
            return True
        
        # Adicionar coluna usuario_id
        print("Adicionando coluna usuario_id na tabela vendas...")
        cursor.execute("""
            ALTER TABLE vendas 
            ADD COLUMN usuario_id INTEGER REFERENCES usuarios(id)
        """)
        
        conn.commit()
        conn.close()
        
        print("OK: Migration concluida com sucesso!")
        return True
        
    except Exception as e:
        print(f"ERRO na migration: {e}")
        return False

if __name__ == '__main__':
    print("=" * 60)
    print("MIGRATION: Adicionar usuario_id na tabela vendas")
    print("=" * 60)
    migrar()

