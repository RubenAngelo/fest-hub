"""
Migração: adiciona tabela planos e campos plano_id / plano_ativo_em em usuarios.
Execute uma vez: python migrar_planos.py
"""
import os
import sys

# Adicionar raiz do projeto ao path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app
from models import db, Plano, Usuario
from decimal import Decimal

def migrar():
    with app.app_context():
        print("Migração: Planos e vínculo em usuários")
        print("-" * 40)
        db.create_all()
        print("Tabelas garantidas (planos criada se não existia).")

        # Adicionar colunas em usuarios se não existirem (SQLite)
        from sqlalchemy import text
        conn = db.engine.connect()
        try:
            r = conn.execute(text("PRAGMA table_info(usuarios)"))
            colunas = [row[1] for row in r]
            if 'plano_id' not in colunas:
                conn.execute(text("ALTER TABLE usuarios ADD COLUMN plano_id INTEGER REFERENCES planos(id)"))
                conn.commit()
                print("Coluna usuarios.plano_id adicionada.")
            if 'plano_ativo_em' not in colunas:
                conn.execute(text("ALTER TABLE usuarios ADD COLUMN plano_ativo_em DATETIME"))
                conn.commit()
                print("Coluna usuarios.plano_ativo_em adicionada.")
        except Exception as e:
            print(f"Aviso: {e}")
        finally:
            conn.close()

        # Seed planos
        if Plano.query.first():
            print("Planos já existem.")
        else:
            for p in [
                Plano(nome='Starter', descricao='Ideal para começar', preco=0, max_eventos=1, max_crachas=100, max_usuarios=5, destaque=False, ativo=True),
                Plano(nome='Pro', descricao='Para eventos maiores', preco=Decimal('49.00'), max_eventos=5, max_crachas=500, max_usuarios=20, destaque=True, ativo=True),
                Plano(nome='Enterprise', descricao='Ilimitado e suporte prioritário', preco=Decimal('149.00'), max_eventos=999, max_crachas=99999, max_usuarios=999, destaque=False, ativo=True),
            ]:
                db.session.add(p)
            db.session.commit()
            print("Planos Starter, Pro, Enterprise criados.")
        print("Migração concluída.")

if __name__ == '__main__':
    migrar()
