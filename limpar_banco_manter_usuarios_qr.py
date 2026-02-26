"""
Script para manter USUÁRIOS, CLIENTES e QR CODES (vinculados), sem recargas nem vendas.
Remove: vendas, créditos (recargas), barracas, produtos, notificações de estoque
e a associação barraca-usuários. Zera o saldo de todos os clientes.
Clientes e seus vínculos com QR codes são preservados.

ATENÇÃO: Esta ação é IRREVERSÍVEL. Faça backup do banco antes de executar.

Uso: python limpar_banco_manter_usuarios_qr.py
     ou: python3 limpar_banco_manter_usuarios_qr.py
"""
from decimal import Decimal
from app import app, db
from models import (
    barraca_usuarios,
    TransacaoVenda,
    Venda,
    Credito,
    NotificacaoEstoque,
    Produto,
    Cliente,
    Barraca,
)


def limpar():
    with app.app_context():
        try:
            print("Removendo vendas (itens)...")
            Venda.query.delete()
            db.session.commit()
            print("Removendo transações de venda...")
            TransacaoVenda.query.delete()
            db.session.commit()

            print("Removendo créditos (recargas)...")
            Credito.query.delete()
            db.session.commit()

            print("Zerando saldo de todos os clientes...")
            db.session.query(Cliente).update({Cliente.saldo: Decimal("0")})
            db.session.commit()

            print("Removendo notificações de estoque...")
            NotificacaoEstoque.query.delete()
            db.session.commit()

            print("Removendo produtos...")
            Produto.query.delete()
            db.session.commit()

            print("Removendo vínculos barraca-usuários...")
            db.session.execute(barraca_usuarios.delete())
            db.session.commit()

            print("Removendo barracas...")
            Barraca.query.delete()
            db.session.commit()

            print("\nSUCESSO: O banco foi limpo.")
            print("Mantidos: usuários, clientes (vinculados aos QR codes) e QR codes. Sem recargas nem vendas.")
        except Exception as e:
            db.session.rollback()
            print(f"\nERRO: {e}")
            import traceback
            traceback.print_exc()
            raise


if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("LIMPAR BANCO - Manter usuários, clientes e QR codes (sem recargas/vendas)")
    print("=" * 60)
    print("\nSerão REMOVIDOS: vendas, créditos (recargas), barracas, produtos,")
    print("notificações e vínculos barraca-usuário. Saldo dos clientes será zerado.")
    print("MANTIDOS: usuários, clientes (vinculados aos QR codes) e QR codes.\n")
    resp = input("Tem certeza? Digite SIM em maiúsculas para confirmar: ")
    if resp != "SIM":
        print("Operação cancelada.")
        exit(0)
    limpar()
    print("\n" + "=" * 60 + "\n")
