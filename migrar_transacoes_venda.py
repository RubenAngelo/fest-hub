"""
Cria tabela transacoes_venda e coluna vendas.transacao_id.
Preenche: para cada venda existente sem transacao_id, cria uma transação e associa.
Assim "total de vendas" = número de transações (1 compra do cliente = 1 venda), não itens.
Execute uma vez: python migrar_transacoes_venda.py
"""
import sys
from app import app, db
from models import TransacaoVenda, Venda

def migrar():
    with app.app_context():
        try:
            db.create_all()
            from sqlalchemy import text, inspect
            insp = inspect(db.engine)
            if 'transacoes_venda' not in insp.get_table_names():
                db.session.execute(text("""
                    CREATE TABLE transacoes_venda (
                        id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
                        cliente_id INTEGER NOT NULL REFERENCES clientes(id),
                        barraca_id INTEGER NOT NULL REFERENCES barracas(id),
                        data_hora DATETIME DEFAULT CURRENT_TIMESTAMP,
                        usuario_id INTEGER REFERENCES usuarios(id)
                    )
                """))
                db.session.commit()
                print("Tabela transacoes_venda criada.")
            if 'vendas' in insp.get_table_names():
                cols = [c['name'] for c in insp.get_columns('vendas')]
                if 'transacao_id' not in cols:
                    db.session.execute(text("ALTER TABLE vendas ADD COLUMN transacao_id INTEGER REFERENCES transacoes_venda(id)"))
                    db.session.commit()
                    print("Coluna vendas.transacao_id criada.")
            for venda in Venda.query.filter(Venda.transacao_id == None).all():
                trans = TransacaoVenda(
                    cliente_id=venda.cliente_id,
                    barraca_id=venda.barraca_id,
                    data_hora=venda.data_hora,
                    usuario_id=venda.usuario_id
                )
                db.session.add(trans)
                db.session.flush()
                venda.transacao_id = trans.id
            db.session.commit()
            print("Backfill: todas as vendas antigas vinculadas a uma transação.")
            print("SUCESSO: Migração transacoes_venda concluída.")
        except Exception as e:
            db.session.rollback()
            print(f"ERRO: {e}")
            import traceback
            traceback.print_exc()
            sys.exit(1)

if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("Migração: Transações de Venda (1 compra = 1 venda)")
    print("=" * 60 + "\n")
    migrar()
    print("\n" + "=" * 60 + "\n")
