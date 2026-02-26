"""
Script para migrar o banco de dados e permitir múltiplos usuários por barraca
Remove a constraint UNIQUE do campo usuario_id na tabela barracas
"""
from app import app, db
from sqlalchemy import text

def migrar():
    """Remove a constraint UNIQUE do usuario_id"""
    with app.app_context():
        try:
            # Verificar se a constraint existe
            result = db.session.execute(text("""
                SELECT sql FROM sqlite_master 
                WHERE type='table' AND name='barracas'
            """))
            table_sql = result.fetchone()
            
            if table_sql and 'UNIQUE' in table_sql[0] and 'usuario_id' in table_sql[0]:
                print("AVISO: Constraint UNIQUE encontrada. Recriando tabela...")
                
                # Criar nova tabela sem constraint UNIQUE
                db.session.execute(text("""
                    CREATE TABLE barracas_new (
                        id INTEGER NOT NULL PRIMARY KEY,
                        nome VARCHAR(100) NOT NULL,
                        usuario_id INTEGER,
                        ativo BOOLEAN,
                        data_criacao DATETIME,
                        FOREIGN KEY(usuario_id) REFERENCES usuarios (id)
                    )
                """))
                
                # Copiar dados
                db.session.execute(text("""
                    INSERT INTO barracas_new 
                    SELECT id, nome, usuario_id, ativo, data_criacao 
                    FROM barracas
                """))
                
                # Remover tabela antiga
                db.session.execute(text("DROP TABLE barracas"))
                
                # Renomear nova tabela
                db.session.execute(text("ALTER TABLE barracas_new RENAME TO barracas"))
                
                db.session.commit()
                print("SUCESSO: Migracao concluida! Multiplos usuarios podem ser associados a mesma barraca.")
            else:
                print("OK: Tabela ja esta sem constraint UNIQUE. Nenhuma migracao necessaria.")
                
        except Exception as e:
            db.session.rollback()
            print(f"ERRO na migracao: {e}")
            print("\nTentando método alternativo...")
            
            # Método alternativo: usar PRAGMA para desabilitar foreign keys temporariamente
            try:
                db.session.execute(text("PRAGMA foreign_keys=OFF"))
                db.session.execute(text("BEGIN TRANSACTION"))
                
                # Recriar tabela
                db.session.execute(text("DROP TABLE IF EXISTS barracas_backup"))
                db.session.execute(text("""
                    CREATE TABLE barracas_backup AS 
                    SELECT * FROM barracas
                """))
                
                db.session.execute(text("DROP TABLE barracas"))
                db.session.execute(text("""
                    CREATE TABLE barracas (
                        id INTEGER NOT NULL PRIMARY KEY,
                        nome VARCHAR(100) NOT NULL,
                        usuario_id INTEGER,
                        ativo BOOLEAN,
                        data_criacao DATETIME,
                        FOREIGN KEY(usuario_id) REFERENCES usuarios (id)
                    )
                """))
                
                db.session.execute(text("""
                    INSERT INTO barracas 
                    SELECT id, nome, usuario_id, ativo, data_criacao 
                    FROM barracas_backup
                """))
                
                db.session.execute(text("DROP TABLE barracas_backup"))
                db.session.execute(text("COMMIT"))
                db.session.execute(text("PRAGMA foreign_keys=ON"))
                
                db.session.commit()
                print("SUCESSO: Migracao concluida com metodo alternativo!")
            except Exception as e2:
                db.session.rollback()
                print(f"ERRO no metodo alternativo: {e2}")
                raise

if __name__ == '__main__':
    print("\n" + "="*60)
    print("Migração: Permitir múltiplos usuários por barraca")
    print("="*60 + "\n")
    migrar()
    print("\n" + "="*60 + "\n")

