"""
Migration: Adicionar campo 'tipo' na tabela qr_codigos_pre_gerados
"""
import sqlite3
import os

def migrar():
    # Tentar diferentes caminhos possíveis
    possiveis_caminhos = [
        os.path.join('instance', 'festa_fazenda.db'),
        'festa_fazenda.db',
        os.path.join(os.path.dirname(__file__), 'instance', 'festa_fazenda.db'),
        os.path.join(os.path.dirname(__file__), 'festa_fazenda.db')
    ]
    
    db_path = None
    for caminho in possiveis_caminhos:
        if os.path.exists(caminho):
            db_path = caminho
            break
    
    if not db_path:
        print("Banco de dados não encontrado. Tentando criar conexão direta...")
        # Tentar usar SQLAlchemy
        try:
            from app import app, db
            from models import QRCodigoPreGerado
            with app.app_context():
                # Verificar se a coluna existe
                from sqlalchemy import inspect
                inspector = inspect(QRCodigoPreGerado)
                colunas = [col['name'] for col in inspector.columns]
                if 'tipo' not in colunas:
                    print("Adicionando coluna 'tipo' via SQLAlchemy...")
                    db.engine.execute("ALTER TABLE qr_codigos_pre_gerados ADD COLUMN tipo VARCHAR(20) DEFAULT 'normal'")
                    db.engine.execute("UPDATE qr_codigos_pre_gerados SET tipo = 'normal' WHERE tipo IS NULL")
                    print("Coluna 'tipo' adicionada com sucesso!")
                else:
                    print("Coluna 'tipo' já existe.")
            return
        except Exception as e:
            print(f"Erro ao usar SQLAlchemy: {e}")
            return
    
    print(f"Usando banco de dados: {db_path}")
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        # Verificar se a coluna já existe
        cursor.execute("PRAGMA table_info(qr_codigos_pre_gerados)")
        colunas = [col[1] for col in cursor.fetchall()]
        
        if 'tipo' not in colunas:
            print("Adicionando coluna 'tipo' na tabela qr_codigos_pre_gerados...")
            cursor.execute("ALTER TABLE qr_codigos_pre_gerados ADD COLUMN tipo VARCHAR(20) DEFAULT 'normal'")
            conn.commit()
            print("Coluna 'tipo' adicionada com sucesso!")
        else:
            print("Coluna 'tipo' já existe na tabela.")
        
        # Atualizar registros existentes para 'normal' se estiverem NULL
        cursor.execute("UPDATE qr_codigos_pre_gerados SET tipo = 'normal' WHERE tipo IS NULL")
        conn.commit()
        print("Registros existentes atualizados para tipo 'normal'.")
        
    except Exception as e:
        print(f"Erro na migração: {e}")
        conn.rollback()
    finally:
        conn.close()

if __name__ == '__main__':
    migrar()

