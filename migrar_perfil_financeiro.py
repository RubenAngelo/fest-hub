"""
Script para criar tabelas do perfil financeiro: configuracao_festa, despesas, entradas_extras.
Execute uma vez: python migrar_perfil_financeiro.py
"""
from app import app, db

def migrar():
    with app.app_context():
        try:
            db.create_all()
            from models import ConfiguracaoFesta
            if not ConfiguracaoFesta.query.first():
                from decimal import Decimal
                c = ConfiguracaoFesta(limite_credito_percentual=Decimal('110'))
                db.session.add(c)
                db.session.commit()
                print("Configuração inicial criada: limite 110%")
            print("SUCESSO: Tabelas do perfil financeiro criadas/verificadas!")
        except Exception as e:
            db.session.rollback()
            print(f"ERRO: {e}")
            import traceback
            traceback.print_exc()
            raise

if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("Migração: Perfil Financeiro (configuracao_festa, despesas, entradas_extras)")
    print("=" * 60 + "\n")
    migrar()
    print("\n" + "=" * 60 + "\n")
