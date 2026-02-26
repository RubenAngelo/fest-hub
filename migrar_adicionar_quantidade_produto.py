"""
Script para adicionar campo quantidade ao modelo Produto
"""
from app import app, db

def migrar():
    """Adiciona campo quantidade à tabela produtos"""
    with app.app_context():
        try:
            # Verificar se a coluna já existe
            conn = db.engine.connect()
            inspector = db.inspect(db.engine)
            columns = [col['name'] for col in inspector.get_columns('produtos')]
            
            if 'quantidade' not in columns:
                # Adicionar coluna quantidade
                with db.engine.connect() as conn:
                    conn.execute(db.text('ALTER TABLE produtos ADD COLUMN quantidade INTEGER DEFAULT 0'))
                    conn.commit()
                print("SUCESSO: Coluna 'quantidade' adicionada à tabela produtos!")
            else:
                print("INFO: Coluna 'quantidade' já existe na tabela produtos.")
        except Exception as e:
            print(f"ERRO na migracao: {e}")
            import traceback
            traceback.print_exc()
            raise

if __name__ == '__main__':
    print("\n" + "="*60)
    print("Migracao: Adicionar campo quantidade ao modelo Produto")
    print("="*60 + "\n")
    migrar()
    print("\n" + "="*60 + "\n")

