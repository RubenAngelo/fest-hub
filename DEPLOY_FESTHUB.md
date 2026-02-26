# 🚀 Guia de Deploy - FestHub (Produção)

Guia recomendado para colocar o **FestHub** em produção em uma VM Linux (ex.: Ubuntu 22.04/24.04) com **Nginx + Gunicorn**.

> Este guia é **genérico** (sem domínio ou usuário específicos). Adapte nomes de usuário, caminhos e domínio ao seu ambiente.

---

## 📋 Visão geral da arquitetura

- **App**: Flask + Gunicorn
- **Proxy reverso**: Nginx (porta 80/443)
- **Banco padrão**: SQLite (pode trocar via `DATABASE_URL`)
- **Sistema operacional sugerido**: Ubuntu 22.04 ou 24.04

Fluxo:

1. Navegador → Nginx (`https://seu-dominio.com`)
2. Nginx → Gunicorn (`127.0.0.1:8000`)
3. Gunicorn → Flask (`app:app`)

---

## ✅ Pré-requisitos

- VM Linux (Ubuntu) com IP público
- Domínio configurado (ex.: `seu-dominio.com`)
- Acesso SSH com usuário que tenha `sudo`

---

## 1. Atualizar servidor e instalar dependências

```bash
ssh usuario@SEU_IP_PUBLICO

sudo apt update && sudo apt upgrade -y

sudo apt install -y python3 python3-pip python3-venv nginx certbot python3-certbot-nginx git ufw
```

---

## 2. Criar usuário de aplicação (opcional, recomendado)

```bash
sudo adduser --disabled-password --gecos "" festhub
sudo usermod -aG sudo festhub

su - festhub

mkdir -p /home/festhub/app
cd /home/festhub/app
```

---

## 3. Obter o código da aplicação

### Opção A – Git (recomendado)

```bash
cd /home/festhub/app
git clone SEU_REPOSITORIO_GIT .
```

### Opção B – Upload (SCP / SFTP)

Envie os arquivos do projeto para o diretório `/home/festhub/app`.

---

## 4. Criar ambiente virtual e instalar dependências

```bash
cd /home/festhub/app

python3 -m venv venv
source venv/bin/activate

pip install --upgrade pip
pip install -r requirements.txt
pip install gunicorn
```

---

## 5. Configurar variáveis de ambiente (.env)

```bash
cd /home/festhub/app
nano .env
```

Exemplo mínimo:

```env
FLASK_APP=app.py
FLASK_ENV=production
SECRET_KEY=UMA_CHAVE_SECRETA_BEM_FORTE_AQUI
DATABASE_URL=sqlite:///instance/festhub.db
```

Para gerar uma `SECRET_KEY` segura:

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

---

## 6. Arquivo de configuração do Gunicorn

```bash
cd /home/festhub/app
nano gunicorn_config.py
```

Conteúdo sugerido:

```python
bind = "127.0.0.1:8000"
workers = 4
worker_class = "sync"
worker_connections = 1000
timeout = 30
keepalive = 2
max_requests = 1000
max_requests_jitter = 50
preload_app = True
```

---

## 7. Serviço systemd para o FestHub

Como **root** ou com `sudo`:

```bash
sudo nano /etc/systemd/system/festhub.service
```

Conteúdo:

```ini
[Unit]
Description=FestHub Gunicorn daemon
After=network.target

[Service]
User=festhub
Group=festhub
WorkingDirectory=/home/festhub/app
Environment="PATH=/home/festhub/app/venv/bin"
EnvironmentFile=/home/festhub/app/.env
ExecStart=/home/festhub/app/venv/bin/gunicorn \
    --config /home/festhub/app/gunicorn_config.py \
    app:app

Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

Ativar e iniciar:

```bash
sudo systemctl daemon-reload
sudo systemctl enable festhub
sudo systemctl start festhub
sudo systemctl status festhub
```

---

## 8. Configurar Nginx como proxy reverso

```bash
sudo nano /etc/nginx/sites-available/festhub
```

Conteúdo (ajuste `seu-dominio.com`):

```nginx
server {
    listen 80;
    server_name seu-dominio.com www.seu-dominio.com;

    client_max_body_size 10M;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_redirect off;
    }

    location /static {
        alias /home/festhub/app/static;
        expires 30d;
        add_header Cache-Control "public, immutable";
    }
}
```

Ativar site:

```bash
sudo ln -s /etc/nginx/sites-available/festhub /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx
```

---

## 9. HTTPS com Let’s Encrypt

Certifique-se de que o DNS do seu domínio aponta para o IP da VM, então:

```bash
sudo certbot --nginx -d seu-dominio.com -d www.seu-dominio.com

sudo certbot renew --dry-run
```

O Certbot vai atualizar automaticamente a configuração do Nginx com SSL.

---

## 10. Firewall (UFW)

```bash
sudo ufw allow 22/tcp        # SSH
sudo ufw allow 80/tcp        # HTTP
sudo ufw allow 443/tcp       # HTTPS
sudo ufw enable
sudo ufw status
```

---

## 11. Inicializar banco de dados

```bash
cd /home/festhub/app
source venv/bin/activate

mkdir -p instance

python inicializar_banco.py         # instalação nova
# python migrar_para_multitenant.py  # se estiver migrando de banco antigo (backup antes!)

python criar_usuario.py             # criar super_admin inicial, se necessário
```

---

## 12. Verificação rápida

```bash
sudo systemctl status festhub
sudo systemctl status nginx

sudo journalctl -u festhub -f
sudo tail -f /var/log/nginx/error.log
```

Teste no navegador:

- `http://seu-dominio.com`  
- `https://seu-dominio.com`

---

## 13. Manutenção diária

### Reiniciar aplicação

```bash
sudo systemctl restart festhub
```

### Ver logs da aplicação

```bash
sudo journalctl -u festhub -f
```

### Atualizar código

```bash
cd /home/festhub/app
source venv/bin/activate
# git pull ou upload de novos arquivos
sudo systemctl restart festhub
```

### Backup do banco SQLite

```bash
mkdir -p /home/festhub/app/backups
cp /home/festhub/app/instance/festhub.db /home/festhub/app/backups/festhub_$(date +%Y%m%d_%H%M%S).db
```

---

## 14. Troubleshooting rápido

- **502 Bad Gateway (Nginx):**
  - Verifique se o serviço está ativo: `sudo systemctl status festhub`
  - Veja logs: `sudo journalctl -u festhub -n 50`

- **Erro de permissão em `static/`:**
  ```bash
  sudo chown -R festhub:festhub /home/festhub/app
  sudo chmod -R 755 /home/festhub/app
  ```

- **Certificado SSL vencido:**
  ```bash
  sudo certbot renew
  sudo systemctl restart nginx
  ```

---

## 15. Resumo rápido (checklist)

- [ ] VM atualizada (apt upgrade)
- [ ] Python, venv, Nginx, Certbot instalados
- [ ] Código em `/home/festhub/app`
- [ ] `venv` criado e `requirements.txt` instalado
- [ ] `.env` configurado com `SECRET_KEY` e `DATABASE_URL`
- [ ] `festhub.service` criado, ativo e rodando
- [ ] Nginx configurado (`festhub` em `sites-available` + `sites-enabled`)
- [ ] Certificado SSL válido (Let’s Encrypt)
- [ ] Banco inicializado e super_admin criado

Seu **FestHub** estará pronto para atender múltiplos eventos em produção. 🎉

