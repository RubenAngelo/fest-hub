# 🖥️ Rodar o MyEventHub no seu computador (desenvolvimento rápido)

Este guia é um **resumo prático** para subir o MyEventHub em ambiente local (Linux, macOS ou WSL/Windows).

> Para uma versão mais completa, consulte também `COMO_RODAR.md`.

---

## 1. Pré-requisitos

- Python 3.8+ instalado (`python --version` ou `python3 --version`)
- `pip` instalado

Opcional (recomendado): rodar dentro do WSL2 no Windows (Ubuntu).

---

## 2. Clonar o projeto (ou entrar na pasta)

Se ainda não tiver o código:

```bash
git clone SEU_REPOSITORIO_MYEVENTHUB.git
cd fest-hub
```

Se já estiver dentro da pasta do projeto, só garanta que está em `fest-hub`.

---

## 3. Criar e ativar ambiente virtual

```bash
python -m venv venv

# Linux / macOS / WSL
source venv/bin/activate

# (opcional) Windows PowerShell:
.\venv\Scripts\Activate.ps1
```

Você deve ver `(venv)` no começo da linha do terminal.

---

## 4. Instalar dependências

```bash
pip install -r requirements.txt
```

---

## 5. Inicializar o banco de dados

### Instalação nova (do zero)

```bash
python inicializar_banco.py
```

Isso vai:

- Criar a pasta `instance/` (se não existir)
- Criar o SQLite `instance/festhub.db`
- Criar um **evento padrão de teste**
- Criar o usuário admin:
  - Email: `admin@myeventhub.com`
  - Senha: `admin123`

Se você já tiver um banco antigo, veja a parte de migração em `COMO_RODAR.md`.

---

## 6. (Opcional) Variáveis de ambiente locais

Para desenvolvimento, você pode usar os padrões do código.  
Se quiser, exporte uma `SECRET_KEY` própria:

```bash
export SECRET_KEY="uma-chave-secreta-para-dev"
```

No Windows PowerShell:

```powershell
$env:SECRET_KEY="uma-chave-secreta-para-dev"
```

---

## 7. Rodar o servidor Flask em modo desenvolvimento

Com o venv **ativo**:

```bash
python app.py
```

Saída esperada (algo como):

```text
==================================================
MyEventHub iniciado!
==================================================
Acesse: http://127.0.0.1:5000
==================================================
```

Abra no navegador:

- `http://127.0.0.1:5000`

---

## 8. Fluxo de uso local

1. Acesse a **landing page** (`/`).
2. Clique em **“Criar minha conta grátis”** ou vá direto em `/signup` para criar um **organizador**.
3. Após o cadastro, você será levado ao **wizard de criação de evento** (`/eventos/novo`).
4. Crie seu primeiro evento e você será redirecionado para o **dashboard**.
5. Para acesso “clássico” com admin de evento fixo:
   - Use `admin@myeventhub.com` / `admin123` criado pelo `inicializar_banco.py`.

---

## 9. Comandos úteis no dia a dia

- Ativar venv:

  ```bash
  cd /caminho/para/fest-hub
  source venv/bin/activate
  ```

- Rodar app:

  ```bash
  python app.py
  ```

- Criar mais usuários (admin, caixa, barraca, financeiro, super_admin):

  ```bash
  python criar_usuario.py
  ```

---

## 10. Problemas comuns (local)

| Erro / Sintoma                               | Possível solução                                      |
|----------------------------------------------|-------------------------------------------------------|
| `ModuleNotFoundError` ao rodar `python app.py` | Verifique se o venv está ativo e rode `pip install -r requirements.txt`. |
| Erro de permissão ao criar banco             | Confirme que está dentro da pasta do projeto e que tem permissão de escrita; rode `python inicializar_banco.py` de novo. |
| Página abre mas está vazia ou com erro 500   | Veja o console onde `python app.py` está rodando para a stacktrace. |

---

## 11. Saindo do ambiente virtual

```bash
deactivate
```

Isso volta o terminal para o Python global.

--- 

Pronto, com esses passos você consegue subir o **MyEventHub** rapidamente no seu computador para desenvolvimento e testes. 🎉

