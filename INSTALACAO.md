# 📦 Guia de Instalação - Python 3.13.7

Este guia é específico para usuários com **Python 3.13.7**.

## ✅ Verificação Inicial

Primeiro, confirme sua versão do Python:

```bash
python --version
```

Deve mostrar: `Python 3.13.7`

## 🔧 Passo a Passo

### 1. Criar Ambiente Virtual (Recomendado)

Criar um ambiente virtual isola as dependências do projeto:

**Windows:**
```bash
python -m venv venv
venv\Scripts\activate
```

**Linux/Mac:**
```bash
python -m venv venv
source venv/bin/activate
```

Você verá `(venv)` no início da linha do terminal quando estiver ativo.

### 2. Atualizar pip

```bash
python -m pip install --upgrade pip
```

### 3. Instalar Dependências

```bash
pip install -r requirements.txt
```

### 4. Se Encontrar Erros de Compatibilidade

Python 3.13 é muito recente. Se alguma biblioteca der erro, tente:

```bash
# Instalar versões mais recentes
pip install --upgrade Flask Flask-SQLAlchemy Flask-Login Werkzeug
pip install --upgrade qrcode[pil] Pillow pandas openpyxl
```

### 5. Executar o Sistema

```bash
python app.py
```

## ⚠️ Problemas Comuns com Python 3.13

### Erro: "No module named 'X'"

**Solução:**
```bash
pip install --upgrade pip setuptools wheel
pip install -r requirements.txt --upgrade
```

### Erro com SQLAlchemy

Se houver problemas com SQLAlchemy:
```bash
pip install --upgrade SQLAlchemy Flask-SQLAlchemy
```

### Erro com Pillow

Se houver problemas com Pillow:
```bash
pip install --upgrade Pillow
```

### Erro: "distutils not found"

Python 3.13 removeu distutils. Algumas bibliotecas antigas podem ter problemas.

**Solução:**
```bash
pip install setuptools
```

## 🔍 Verificar Instalação

Após instalar, verifique se tudo está OK:

```bash
python -c "import flask; import flask_sqlalchemy; import qrcode; print('✅ Todas as dependências instaladas!')"
```

Se não houver erros, está tudo certo!

## 🚀 Alternativa: Usar Python 3.11 ou 3.12

Se encontrar muitos problemas com Python 3.13, você pode usar uma versão anterior:

1. Instale Python 3.11 ou 3.12
2. Crie um ambiente virtual com essa versão:
   ```bash
   py -3.11 -m venv venv
   # ou
   py -3.12 -m venv venv
   ```

## 📞 Precisa de Ajuda?

Se encontrar erros específicos, compartilhe a mensagem de erro completa para que possamos ajudar!

---

**Nota:** Python 3.13.7 é uma versão muito recente. A maioria das bibliotecas modernas funciona, mas se encontrar problemas, considere usar Python 3.11 ou 3.12 que são mais estáveis e amplamente testados.




