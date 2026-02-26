# MyEventHub – Como rodar na sua máquina

Este guia explica como instalar, configurar e rodar o **MyEventHub** na sua máquina (desenvolvimento local ou teste). Para deploy em produção, veja a seção 11.

---

## Rodar na sua máquina (resumo rápido)

Se você acabou de clonar ou baixar o projeto e quer ver o app funcionando:

```bash
# 1. Entrar na pasta do projeto
cd fest-hub

# 2. (Opcional) Criar e ativar ambiente virtual
python3 -m venv venv
source venv/bin/activate          # Linux/macOS/WSL
# .\venv\Scripts\Activate.ps1   # Windows PowerShell

# 3. Instalar dependências
pip install -r requirements.txt

# 4. Subir o servidor (na primeira vez ele cria o banco e o usuário admin)
python app.py
```

Abra o navegador em **http://127.0.0.1:5000** e faça login com:

- **Email:** `admin@myeventhub.com`  
- **Senha:** `admin123`

O comando `python app.py` já cria as tabelas, os planos e o usuário admin na primeira execução. Se preferir preparar o banco antes, use `python inicializar_banco.py` e depois `python app.py`.

---

## 1. Pré-requisitos

- **Python** 3.8 ou superior (testado com 3.10+)
- **pip** para instalar dependências

---

## 2. Ambiente virtual (recomendado)

```bash
# Criar ambiente virtual
python -m venv venv

# Ativar
# Linux/macOS (WSL):
source venv/bin/activate
# Windows (PowerShell):
.\venv\Scripts\Activate.ps1
```

---

## 3. Instalar dependências

```bash
pip install -r requirements.txt
```

Principais pacotes: Flask, Flask-SQLAlchemy, Flask-Login, qrcode, Pillow, pandas, openpyxl.

---

## 4. Banco de dados

### 4.1 Instalação nova (primeira vez)

Se você está começando do zero:

```bash
python inicializar_banco.py
```

Isso vai:

- Criar a pasta `instance/` (se não existir)
- Criar o arquivo SQLite `instance/festhub.db`
- Criar todas as tabelas (incluindo `eventos`)
- Criar o **evento padrão** para testes iniciais (ex.: “Evento Demo MyEventHub”)
- Criar o usuário **admin** inicial:
  - Email: `admin@myeventhub.com`
  - Senha: `admin123`

### 4.2 Já tenho banco antigo (migração para multi-tenant)

Se você já usa o sistema e quer virar MyEventHub (vários eventos):

1. **Faça backup** do banco:
   ```bash
   cp instance/festa_fazenda.db instance/festa_fazenda.db.backup
   ```

2. Rode a migração:
   ```bash
   python migrar_para_multitenant.py
   ```

Isso vai:

- Criar a tabela `eventos` (se não existir)
- Criar o evento padrão e associar **todos os dados atuais** a ele
- Adicionar a coluna `evento_id` nas tabelas necessárias e preencher com o evento padrão

**Não apaga dados.** Depois da migração, o sistema continua funcionando como antes, mas já preparado para múltiplos eventos.

---

## 5. Variáveis de ambiente (opcional)

| Variável        | Descrição                          | Padrão                    |
|-----------------|------------------------------------|---------------------------|
| `SECRET_KEY`    | Chave secreta da aplicação         | (valor padrão no código)  |
| `DATABASE_URL`  | URL do banco (SQLite ou outro)     | `sqlite:///instance/festhub.db` |

Para produção, defina pelo menos:

```bash
export SECRET_KEY="sua-chave-secreta-forte"
```

---

## 6. Logos (opcional)

A pasta **`logos/`** na raiz do projeto é usada para a identidade visual. O app serve os arquivos em `/logos/<arquivo>`.

Arquivos usados pelos templates:

- **`logos/myeventhub_logo.png`** – landing e login (logo colorida)
- **`logos/myeventhub_logo_branco.png`** – navbar quando logado (logo branca)

Se a pasta ou os arquivos não existirem, a navbar e a landing podem exibir imagem quebrada; o resto do sistema funciona normalmente. Não é preciso copiar nada para `static/`.

---

## 7. Rodar a aplicação

```bash
python app.py
```

Na **primeira execução** o app:

- Cria a pasta `instance/` e o banco SQLite `instance/festhub.db`
- Cria todas as tabelas
- Insere os planos (Starter, Pro, Enterprise) e o usuário admin

Saída esperada (exemplo):

```
==================================================
🎉 MyEventHub iniciado!
==================================================
📱 Acesse: http://127.0.0.1:5000
👤 Login admin padrão: admin@myeventhub.com / admin123
==================================================
```

- **Na sua máquina:** http://127.0.0.1:5000  
- **Na rede (outros dispositivos):** o servidor escuta em `0.0.0.0:5000`, então você pode acessar de outro celular/PC na mesma rede em http://SEU_IP:5000 (substitua SEU_IP pelo IP da máquina onde o app está rodando).  

---

## 8. Primeiro acesso e tipos de usuário

### Login inicial (após `inicializar_banco.py`)

- **Email:** `admin@myeventhub.com`  
- **Senha:** `admin123`  

Altere a senha após o primeiro acesso.

### Tipos de usuário

| Tipo          | Descrição |
|---------------|-----------|
| **admin**     | Admin do **evento**: barracas, usuários do evento, crachás pré-gerados, relatórios, financeiro. |
| **caixa**     | Cadastra clientes, vende créditos, gera e imprime crachás. |
| **barraca**   | Realiza vendas (escaneia QR code do crachá), gerencia produtos da(s) barraca(s). |
| **financeiro** | Dashboard financeiro, limite de crédito, despesas, entradas extras, relatórios. |
| **super_admin** | Admin da **plataforma**: vê todos os eventos, cria/edita eventos, pode “entrar” em um evento. |

Usuários **admin**, **caixa**, **barraca** e **financeiro** estão sempre vinculados a **um evento**. O **super_admin** não pertence a evento; ele gerencia eventos e pode assumir o contexto de um evento.

---

## 9. Criar mais usuários (incluindo super_admin)

Use o script interativo:

```bash
python criar_usuario.py
```

O script pergunta: nome, email, senha e **tipo (1–5)**. O tipo **5** é **Super Admin**. Usuários não–super_admin são vinculados ao **evento padrão** (ou ao primeiro evento existente).

Para criar um **super_admin** manualmente depois de ter evento e admin:

1. Rode `python criar_usuario.py`
2. Escolha tipo **5 – Super Admin**
3. Use um email que não exista no sistema

O super_admin, ao logar, é redirecionado para **Eventos** (lista de eventos). De lá pode criar novos eventos e usar **“Entrar”** em um evento para trabalhar como se fosse admin daquele evento.

---

## 10. Fluxo resumido (checklist)

1. **Instalar:** `pip install -r requirements.txt`
2. **Banco novo:** `python inicializar_banco.py`
3. **Banco antigo (migrar):** `python migrar_para_multitenant.py` (com backup antes)
4. **Rodar:** `python app.py`
5. **Acessar:** http://127.0.0.1:5000
6. **Login:** `admin@myeventhub.com` / `admin123` (e trocar a senha)
7. **Super_admin (opcional):** `python criar_usuario.py` → tipo 5

---

## 11. Produção (resumo)

- Use **Gunicorn** (ou outro WSGI). Exemplo:
  ```bash
  gunicorn -w 4 -b 0.0.0.0:5000 "app:app"
  ```
- Defina `SECRET_KEY` e, se quiser, `DATABASE_URL` (ex.: PostgreSQL).
- Faça backup regular do banco (ex.: `instance/festhub.db`).
- Para muitos acessos ou vários eventos, considere migrar do SQLite para PostgreSQL e revisar a documentação de deploy do Flask.

---

## 12. Solução rápida de problemas

| Problema | O que fazer |
|----------|-------------|
| `no such column: usuarios.plano_id` | Banco criado antes da feature de planos. Rode: `python migrar_planos.py` (ou `poetry run python migrar_planos.py`). Depois suba o app de novo. |
| “Nenhum evento selecionado” | Usuário admin/caixa/barraca/financeiro precisa ter `evento_id` no banco. Rode a migração ou crie/associe um evento padrão e vincule o usuário a ele. |
| Logo não aparece | Verifique se existem `logos/myeventhub_logo.png` e `logos/myeventhub_logo_branco.png` (veja seção 6). |
| Erro ao criar tabelas | Confira permissão de escrita na pasta do projeto e em `instance/`. Rode `python inicializar_banco.py` de novo. |
| Migração falha | Restaure o backup de `instance/festhub.db` e confira a mensagem de erro; em geral é conflito de coluna já existente (pode indicar migração já aplicada). |

---

**MyEventHub** – Plataforma de créditos digitais para eventos.
