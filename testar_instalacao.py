"""
Script para testar se todas as dependências estão instaladas corretamente
Execute: python testar_instalacao.py
"""
import sys

def testar_importacoes():
    """Testa se todas as bibliotecas necessárias podem ser importadas"""
    print("="*50)
    print("Testando Instalação - Python", sys.version.split()[0])
    print("="*50 + "\n")
    
    dependencias = {
        'Flask': 'flask',
        'Flask-SQLAlchemy': 'flask_sqlalchemy',
        'Flask-Login': 'flask_login',
        'Werkzeug': 'werkzeug',
        'QRCode': 'qrcode',
        'Pillow': 'PIL',
        'Pandas': 'pandas',
        'OpenPyXL': 'openpyxl'
    }
    
    erros = []
    sucessos = []
    
    for nome, modulo in dependencias.items():
        try:
            __import__(modulo)
            print(f"✅ {nome:20} - OK")
            sucessos.append(nome)
        except ImportError as e:
            print(f"❌ {nome:20} - ERRO: {e}")
            erros.append(nome)
    
    print("\n" + "="*50)
    if erros:
        print(f"❌ {len(erros)} dependência(s) com problema:")
        for erro in erros:
            print(f"   - {erro}")
        print("\n💡 Solução:")
        print("   pip install -r requirements.txt")
        print("   ou")
        print("   pip install --upgrade pip")
        print("   pip install -r requirements.txt --upgrade")
        return False
    else:
        print(f"✅ Todas as {len(sucessos)} dependências instaladas corretamente!")
        print("\n🚀 Você pode executar o sistema com:")
        print("   python app.py")
        return True
    print("="*50)

if __name__ == '__main__':
    sucesso = testar_importacoes()
    sys.exit(0 if sucesso else 1)




