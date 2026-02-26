"""
Script para criar a tabela de notificações de estoque
"""
import sqlite3
import os

db_path = 'instance/festa_fazenda.db'

if not os.path.exists(db_path):
    print(f"ERRO: Banco de dados {db_path} nao encontrado!")
    exit(1)

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

try:
    # Verificar se a tabela já existe
    cursor.execute("""
        SELECT name FROM sqlite_master 
        WHERE type='table' AND name='notificacoes_estoque'
    """)
    
    if cursor.fetchone():
        print("OK: Tabela 'notificacoes_estoque' ja existe!")
    else:
        # Criar tabela de notificações
        cursor.execute("""
            CREATE TABLE notificacoes_estoque (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                barraca_id INTEGER NOT NULL,
                produto_id INTEGER NOT NULL,
                tipo VARCHAR(20) NOT NULL,
                quantidade_anterior INTEGER,
                quantidade_atual INTEGER NOT NULL,
                lida BOOLEAN DEFAULT 0,
                data_criacao DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (barraca_id) REFERENCES barracas(id),
                FOREIGN KEY (produto_id) REFERENCES produtos(id)
            )
        """)
        
        conn.commit()
        print("OK: Tabela 'notificacoes_estoque' criada com sucesso!")
    
    conn.close()
    print("OK: Migracao concluida!")
    
except Exception as e:
    print(f"ERRO: Erro ao criar tabela: {e}")
    conn.rollback()
    conn.close()
    exit(1)

