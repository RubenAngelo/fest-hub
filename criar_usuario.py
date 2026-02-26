"""
Script auxiliar para criar usuários no sistema MyEventHub (multi-tenant).
Uso: python criar_usuario.py
"""
from app import app, db
from models import Usuario, Barraca, Evento

def criar_usuario():
    print("\n" + "="*50)
    print("MyEventHub - Criar Novo Usuário")
    print("="*50 + "\n")
    
    nome = input("Nome do usuário: ").strip()
    email = input("Email: ").strip()
    senha = input("Senha: ").strip()
    
    print("\nTipos disponíveis:")
    print("1 - Admin (do evento)")
    print("2 - Caixa")
    print("3 - Barraca")
    print("4 - Financeiro")
    print("5 - Super Admin (plataforma)")
    
    tipo_opcao = input("\nEscolha o tipo (1-5): ").strip()
    
    tipos = {
        '1': 'admin',
        '2': 'caixa',
        '3': 'barraca',
        '4': 'financeiro',
        '5': 'super_admin'
    }
    
    tipo = tipos.get(tipo_opcao, 'caixa')
    
    with app.app_context():
        db.create_all()
        
        # Super admin não pertence a evento; demais precisam de evento
        evento_id = None
        if tipo != 'super_admin':
            evento_padrao = Evento.query.filter_by(is_default=True).first()
            if not evento_padrao:
                evento_padrao = Evento.query.first()
            if evento_padrao:
                evento_id = evento_padrao.id
                print(f"   Evento: {evento_padrao.nome} (id={evento_id})")
            else:
                print("⚠️  Nenhum evento no banco. Crie um evento antes ou execute migrar_para_multitenant.py")
        
        if Usuario.query.filter_by(email=email).first():
            print(f"\n❌ Erro: Email {email} já está cadastrado!")
            return
        
        usuario = Usuario(
            nome=nome,
            email=email,
            tipo=tipo,
            evento_id=evento_id
        )
        usuario.set_senha(senha)
        
        db.session.add(usuario)
        db.session.commit()
        
        if tipo == 'barraca':
            barracas = Barraca.query.filter_by(ativo=True, evento_id=evento_id).all() if evento_id else []
            if barracas:
                print("\nBarracas disponíveis:")
                for i, barraca in enumerate(barracas, 1):
                    print(f"{i} - {barraca.nome}")
                
                opcao = input("\nAssociar a uma barraca? (número ou Enter para pular): ").strip()
                if opcao.isdigit():
                    idx = int(opcao) - 1
                    if 0 <= idx < len(barracas):
                        barraca = barracas[idx]
                        usuario.barracas.append(barraca)
                        db.session.commit()
                        print(f"✅ Usuário associado à barraca: {barraca.nome}")
        
        print(f"\n✅ Usuário criado com sucesso!")
        print(f"   Nome: {usuario.nome}")
        print(f"   Email: {usuario.email}")
        print(f"   Tipo: {usuario.tipo}")
        print("\n" + "="*50 + "\n")

if __name__ == '__main__':
    criar_usuario()

