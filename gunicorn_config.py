# Configuração do Gunicorn para produção
# Este arquivo será usado pelo systemd service

bind = "127.0.0.1:5000"
workers = 4
worker_class = "sync"
worker_connections = 1000
timeout = 30
keepalive = 2
max_requests = 1000
max_requests_jitter = 50
preload_app = True
accesslog = "/home/myeventhub/app/logs/access.log"
errorlog = "/home/myeventhub/app/logs/error.log"
loglevel = "info"

