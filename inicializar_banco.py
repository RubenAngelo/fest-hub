"""
Script para inicializar o banco de dados (MyEventHub multi-tenant).
Execute este script antes de usar o sistema pela primeira vez.
Uso: python inicializar_banco.py
"""
from app import app, db
from models import Usuario, Evento

def inicializar():
    print("\n" + "="*50)
    print("Inicializando Banco de Dados")
    print("="*50 + "\n")
    
    # Verificar se o arquivo do banco existe e tem permissões
    import os
    db_path = os.path.abspath('instance/festhub.db')
    db_dir = os.path.dirname(db_path)
    
    print(f"📁 Caminho do banco: {db_path}")
    print(f"📁 Diretório: {db_dir}")
    
    # Garantir que o diretório existe e tem permissões
    if not os.path.exists(db_dir):
        os.makedirs(db_dir, exist_ok=True)
        print(f"✅ Diretório criado: {db_dir}")
    
    # Verificar permissões
    if os.path.exists(db_path):
        stat = os.stat(db_path)
        print(f"✅ Arquivo existe. Permissões: {oct(stat.st_mode)}")
    else:
        print(f"ℹ️  Arquivo não existe, será criado.")
    
    with app.app_context():
        try:
            # Criar todas as tabelas
            print("🔧 Criando tabelas do banco de dados...")
            db.create_all()
            print("✅ Tabelas criadas com sucesso!")
            
            # Garantir evento padrão (multi-tenant MyEventHub)
            evento_padrao = Evento.query.filter_by(is_default=True).first()
            if not evento_padrao:
                print("\n🔧 Criando evento padrão (MyEventHub)...")
                evento_padrao = Evento(
                    nome='Evento Demo MyEventHub',
                    slug='festa-da-fazenda',
                    descricao='Evento padrão',
                    is_default=True,
                    ativo=True,
                    cor_primaria='#10B981',
                    cor_secundaria='#FFFFFF'
                )
                db.session.add(evento_padrao)
                db.session.commit()
                print("✅ Evento padrão criado!")
            else:
                print("\n✅ Evento padrão já existe.")
            
            # Criar usuário admin inicial se não existir
            admin = Usuario.query.filter_by(email='admin@myeventhub.com').first()
            if not admin:
                print("\n🔧 Criando usuário administrador inicial...")
                admin = Usuario(
                    nome='Administrador',
                    email='admin@myeventhub.com',
                    tipo='admin',
                    evento_id=evento_padrao.id
                )
                admin.set_senha('admin123')
                db.session.add(admin)
                db.session.commit()
                print("✅ Usuário admin criado!")
                print("   Email: admin@myeventhub.com")
                print("   Senha: admin123")
            else:
                print("\n✅ Usuário admin já existe.")
            
            print("\n" + "="*50)
            print("✅ Banco de dados inicializado com sucesso!")
            print("="*50 + "\n")
            print("🚀 Agora você pode:")
            print("   1. Executar o sistema: python app.py")
            print("   2. Criar novos usuários: python criar_usuario.py")
            print("\n")
            
        except Exception as e:
            print(f"\n❌ Erro ao inicializar banco de dados: {e}")
            print("\n💡 Solução:")
            print("   - Verifique se tem permissão de escrita na pasta")
            print("   - Certifique-se de que todas as dependências estão instaladas")
            print("   - Execute: pip install -r requirements.txt")
            return False
    
    return True

if __name__ == '__main__':
    sucesso = inicializar()
    exit(0 if sucesso else 1)


