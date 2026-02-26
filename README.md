# MyEventHub – Plataforma de Créditos Digitais para Eventos

Sistema web **multi-tenant** para gerenciamento de créditos digitais com **crachás** e **QR code**. Vários eventos (festas, festivais) podem rodar na mesma instalação, com dados totalmente isolados por evento.

## O que o MyEventHub faz

- Venda de créditos no caixa e geração/impressão de crachá por cliente  
- Vendas nas barracas escaneando o QR code do crachá  
- Controle automático de saldo e limite de crédito (ex.: 110% do valor em produtos)  
- Relatórios financeiros e exportação em Excel  
- Interface responsiva (uso em celular/tablet)  
- **Multi-tenant:** múltiplos eventos na mesma plataforma, com isolamento de dados  
- **Super-admin:** gestão de eventos, criação/edição e “entrar” em um evento para operar como admin  

## Tipos de usuário

| Tipo | Função |
|------|--------|
| **Super Admin** | Gerencia todos os eventos da plataforma; pode criar eventos e “entrar” em um para operar como admin. |
| **Admin** | Admin do evento: barracas, usuários, crachás pré-gerados, relatórios, financeiro. |
| **Caixa** | Cadastro de clientes, venda de créditos, geração/impressão de crachás. |
| **Barraca** | Vendas (leitura de QR code do crachá), produtos e histórico da(s) barraca(s). |
| **Financeiro** | Dashboard financeiro, limite de crédito, despesas, patrocínios/doações, relatórios. |

## Como rodar (desenvolvimento)

**Guia completo (instalação, migração, primeiro acesso, produção):**  
**[COMO_RODAR.md](COMO_RODAR.md)**

Resumo rápido:

```bash
# 1. Dependências
pip install -r requirements.txt

# 2. Banco (escolha um)
python inicializar_banco.py              # instalação nova
python migrar_para_multitenant.py       # banco antigo → multi-tenant (faça backup antes!)

# 3. Subir o app
python app.py
```

Acesse http://127.0.0.1:5000 e faça login (ex.: `admin@myeventhub.com` / `admin123`).

## Deploy em produção

- **Guia (Nginx + Gunicorn):** [`DEPLOY_FESTHUB.md`](DEPLOY_FESTHUB.md)

## Stack

- **Backend:** Flask, Flask-SQLAlchemy, Flask-Login  
- **Banco:** SQLite (desenvolvimento) – suporta outro via `DATABASE_URL`  
- **Front:** Bootstrap 5, Jinja2  
- **Identidade:** MyEventHub; cores por evento opcionais  

## Estrutura principal

- `app.py` – Rotas, multi-tenant (evento atual, escopo por evento), super-admin  
- `models.py` – Modelos (Evento, Usuario, Cliente, Barraca, Produto, Venda, Credito, etc.)  
- `templates/` – Páginas HTML (base, dashboards, caixa, barraca, admin, super)  
- `static/` – CSS, JS, imagens  
- `logos/` – Logos MyEventHub (servidas em `/logos/...`)  
- `migrar_para_multitenant.py` – Migração do banco antigo para multi-tenant  
- `inicializar_banco.py` – Criação inicial do banco e evento padrão  
- `criar_usuario.py` – Script para criar usuários (incluindo super_admin)  

## Segurança e isolamento

- Cada dado de negócio (cliente, barraca, venda, crédito, etc.) está ligado a um **evento** (`evento_id`).  
- Usuários normais só acessam o evento ao qual estão vinculados.  
- Super-admin acessa a área `/super/eventos` e pode “entrar” em um evento para operar nele.  
- Senhas armazenadas com hash (Werkzeug).  

## Licença e suporte

Sistema desenvolvido para uso em eventos (festas, festivais). Para dúvidas sobre instalação e execução, consulte **[COMO_RODAR.md](COMO_RODAR.md)**.

---

**MyEventHub** – Créditos digitais para eventos.
