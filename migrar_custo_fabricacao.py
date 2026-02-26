"""
Script para adicionar a coluna custo_fabricacao na tabela produtos.
Execute uma vez: python migrar_custo_fabricacao.py
"""
from sqlalchemy import text
from app import app, db

def migrar():
    """Adiciona a coluna custo_fabricacao na tabela produtos se não existir"""
    with app.app_context():
        try:
            dialect = db.engine.url.get_dialect().name
            if dialect == 'sqlite':
                result = db.session.execute(text("PRAGMA table_info(produtos)"))
                colunas = [row[1] for row in result]
                if 'custo_fabricacao' in colunas:
                    print("A coluna custo_fabricacao já existe. Nada a fazer.")
                    return
            db.session.execute(text("ALTER TABLE produtos ADD COLUMN custo_fabricacao NUMERIC(10, 2) DEFAULT 0"))
            db.session.commit()
            print("SUCESSO: Coluna custo_fabricacao adicionada à tabela produtos!")
        except Exception as e:
            db.session.rollback()
            if 'duplicate column' in str(e).lower() or 'already exists' in str(e).lower():
                print("A coluna custo_fabricacao já existe. Nada a fazer.")
            else:
                print(f"ERRO na migração: {e}")
                import traceback
                traceback.print_exc()
                raise

if __name__ == '__main__':
    print("\n" + "="*60)
    print("Migração: Adicionar custo_fabricacao em produtos")
    print("="*60 + "\n")
    migrar()
    print("\n" + "="*60 + "\n")
