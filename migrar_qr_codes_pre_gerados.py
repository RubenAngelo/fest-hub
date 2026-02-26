"""
Script para criar a tabela de QR codes pré-gerados
"""
from app import app, db

def migrar():
    """Cria a tabela de QR codes pré-gerados"""
    with app.app_context():
        try:
            # Criar todas as tabelas (incluindo a nova)
            db.create_all()
            print("SUCESSO: Tabela de QR codes pre-gerados criada!")
        except Exception as e:
            print(f"ERRO na migracao: {e}")
            import traceback
            traceback.print_exc()
            raise

if __name__ == '__main__':
    print("\n" + "="*60)
    print("Migracao: Criar tabela de QR codes pre-gerados")
    print("="*60 + "\n")
    migrar()
    print("\n" + "="*60 + "\n")




