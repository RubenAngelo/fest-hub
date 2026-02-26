"""
Script para migrar dados de usuario_id para tabela de associação many-to-many
Cria a tabela barraca_usuarios e migra os dados existentes
"""
from app import app, db
from sqlalchemy import text
from models import barraca_usuarios

def migrar():
    """Migra dados de usuario_id para tabela de associação many-to-many"""
    with app.app_context():
        try:
            # Verificar se a tabela de associação já existe
            result = db.session.execute(text("""
                SELECT name FROM sqlite_master 
                WHERE type='table' AND name='barraca_usuarios'
            """))
            tabela_existe = result.fetchone() is not None
            
            if not tabela_existe:
                print("Criando tabela de associacao barraca_usuarios...")
                # Criar tabela de associação
                db.session.execute(text("""
                    CREATE TABLE barraca_usuarios (
                        usuario_id INTEGER NOT NULL,
                        barraca_id INTEGER NOT NULL,
                        PRIMARY KEY (usuario_id, barraca_id),
                        FOREIGN KEY(usuario_id) REFERENCES usuarios (id),
                        FOREIGN KEY(barraca_id) REFERENCES barracas (id)
                    )
                """))
                db.session.commit()
                print("Tabela criada com sucesso!")
            else:
                print("Tabela barraca_usuarios ja existe.")
            
            # Migrar dados existentes de usuario_id para a tabela de associação
            print("\nMigrando dados existentes...")
            result = db.session.execute(text("""
                SELECT id, usuario_id FROM barracas 
                WHERE usuario_id IS NOT NULL
            """))
            barracas_com_usuario = result.fetchall()
            
            if barracas_com_usuario:
                print(f"Encontradas {len(barracas_com_usuario)} barracas com usuario associado.")
                
                for barraca_id, usuario_id in barracas_com_usuario:
                    # Verificar se a associação já existe
                    check = db.session.execute(text("""
                        SELECT COUNT(*) FROM barraca_usuarios 
                        WHERE usuario_id = :usuario_id AND barraca_id = :barraca_id
                    """), {'usuario_id': usuario_id, 'barraca_id': barraca_id})
                    
                    if check.scalar() == 0:
                        # Inserir associação
                        db.session.execute(text("""
                            INSERT INTO barraca_usuarios (usuario_id, barraca_id)
                            VALUES (:usuario_id, :barraca_id)
                        """), {'usuario_id': usuario_id, 'barraca_id': barraca_id})
                        print(f"  - Barraca {barraca_id} associada ao usuario {usuario_id}")
                    else:
                        print(f"  - Barraca {barraca_id} ja esta associada ao usuario {usuario_id}")
                
                db.session.commit()
                print(f"\nMigracao concluida! {len(barracas_com_usuario)} associacoes criadas.")
            else:
                print("Nenhuma barraca com usuario associado encontrada.")
            
            print("\nSUCESSO: Migracao concluida! Agora multiplos usuarios podem ser associados a mesma barraca.")
            print("NOTA: O campo usuario_id na tabela barracas sera mantido para compatibilidade,")
            print("      mas o sistema agora usa a tabela barraca_usuarios para as associacoes.")
            
        except Exception as e:
            db.session.rollback()
            print(f"ERRO na migracao: {e}")
            import traceback
            traceback.print_exc()
            raise

if __name__ == '__main__':
    print("\n" + "="*60)
    print("Migracao: usuario_id -> tabela de associacao many-to-many")
    print("="*60 + "\n")
    migrar()
    print("\n" + "="*60 + "\n")




