"""
MyEventHub - Plataforma multi-tenant de créditos digitais para eventos.
"""
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, send_file, send_from_directory, session, g, abort
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from models import db, Usuario, Cliente, Barraca, Produto, TransacaoVenda, Venda, Credito, QRCodigoPreGerado, NotificacaoEstoque, ConfiguracaoFesta, Despesa, EntradaExtra, Evento, Plano
from werkzeug.security import generate_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta
from sqlalchemy import distinct
import os
import qrcode
import io
import base64
import uuid
from decimal import Decimal
import pandas as pd

from utils.cracha_generator import (
    gerar_frente_cracha,
    gerar_verso_cracha,
    image_to_bytes,
    gerar_pdf_cracha,
    gerar_pdf_crachas_lote,
)
from types import SimpleNamespace

app = Flask(__name__)
# Configurações de produção - usar variáveis de ambiente
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'festa-fazenda-2024-secret-key-change-in-production')

# Configurar caminho do banco de dados e garantir que o diretório existe
# Novo padrão: festhub.db (antigo: festa_fazenda.db)
database_url = os.environ.get('DATABASE_URL', 'sqlite:///instance/festhub.db')
if database_url.startswith('sqlite:///'):
    # Extrair caminho do arquivo
    db_path = database_url.replace('sqlite:///', '')
    if not os.path.isabs(db_path):
        # Converter caminho relativo para absoluto
        base_dir = os.path.dirname(os.path.abspath(__file__))
        db_path = os.path.join(base_dir, db_path)
    
    # Garantir que o diretório existe e tem permissões
    db_dir = os.path.dirname(db_path)
    if db_dir and not os.path.exists(db_dir):
        os.makedirs(db_dir, exist_ok=True)
        print(f"✅ Diretório criado: {db_dir}")
    
    # Usar caminho absoluto no SQLAlchemy
    database_url = f'sqlite:///{os.path.abspath(db_path)}'

app.config['SQLALCHEMY_DATABASE_URI'] = database_url
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Configurar opções de conexão do SQLite
# Flask-SQLAlchemy 3.0+ suporta SQLALCHEMY_ENGINE_OPTIONS
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
    'connect_args': {
        'check_same_thread': False,
        'timeout': 20
    },
    'pool_pre_ping': True
}

g_evento_cache_key = "_evento_atual"


# Inicializar extensões
db.init_app(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Filtro para formatar valores monetários com separadores de milhar
@app.template_filter('formatar_moeda')
def formatar_moeda(valor):
    """Formata valor monetário com separadores de milhar"""
    try:
        valor_float = float(valor)
        # Formatar com 2 casas decimais e separador de milhar
        return f"{valor_float:,.2f}".replace(',', 'X').replace('.', ',').replace('X', '.')
    except (ValueError, TypeError):
        return "0,00"
login_manager.login_message = 'Por favor, faça login para acessar esta página.'
login_manager.login_message_category = 'info'


@login_manager.user_loader
def load_user(user_id):
    """Carrega usuário para sessão"""
    return db.session.get(Usuario, int(user_id))


ROTAS_LIVRES_PLANO = {'login', 'logout', 'signup', 'planos', 'static', 'index', 'serve_logo'}

# Rotas que organizador pode acessar sem ter um evento selecionado (criar ou escolher evento)
ROTAS_LIVRES_EVENTO_ORGANIZADOR = {
    'meus_eventos', 'meus_eventos_entrar', 'evento_novo', 'logout', 'static', 'login',
    'planos', 'index', 'serve_logo', 'signup'
}


def get_plano_do_evento(evento):
    """
    Retorna o plano do administrador do evento (organizador ou admin do evento).
    Usado para: usuários vinculados ao evento herdarem esse plano e para limites no contexto do evento.
    """
    if not evento:
        return None
    # 1) Plano de um organizador (dono) do evento
    for org in evento.organizadores:
        if getattr(org, 'plano_id', None):
            return db.session.get(Plano, org.plano_id)
    # 2) Fallback: plano de um usuário admin do evento (evento legado/sem organizador)
    admin = Usuario.query.filter_by(evento_id=evento.id, tipo='admin').first()
    if admin and getattr(admin, 'plano_id', None):
        return db.session.get(Plano, admin.plano_id)
    return None


def get_plano_efetivo():
    """
    Retorna o plano vigente no contexto atual: no evento, sempre o plano do adm do evento;
    organizador no próprio evento usa o plano dele. Super_admin não tem limite.
    """
    if not current_user.is_authenticated or getattr(current_user, 'tipo', None) == 'super_admin':
        return None
    evento = obter_evento_atual()
    if not evento:
        return getattr(current_user, 'plano', None)
    # Organizador dono do evento: usa o próprio plano (ele é quem contrata)
    if current_user.tipo == 'organizador' and organizador_possui_evento(current_user, evento):
        return getattr(current_user, 'plano', None)
    # Demais (admin, caixa, barraca, financeiro) no evento: plano do administrador do evento
    return get_plano_do_evento(evento)


@app.before_request
def verificar_plano():
    """
    Usuário logado (exceto super_admin) precisa ter plano para acessar.
    Aceita: plano próprio (plano_id) OU estar vinculado a um evento cujo administrador tem plano
    (nesse caso o usuário usa o plano do evento enquanto trabalha nele).
    """
    if not current_user.is_authenticated:
        return
    if getattr(current_user, 'tipo', None) == 'super_admin':
        return
    if getattr(current_user, 'plano_id', None):
        return
    # Vinculado a um evento cujo adm tem plano? Pode acessar (plano efetivo = plano do evento)
    if getattr(current_user, 'evento_id', None):
        evento = db.session.get(Evento, current_user.evento_id)
        if get_plano_do_evento(evento):
            return
    if request.endpoint and request.endpoint in ROTAS_LIVRES_PLANO:
        return
    flash('Escolha um plano para continuar!', 'warning')
    return redirect(url_for('planos'))


# ==================== MULTI-TENANT (EVENTOS / FESTHUB) ====================

def obter_evento_atual():
    """
    Resolve o evento atual (tenant) para a requisição.

    Estratégia:
    - Se for rota /super/...: não força evento (console global do super_admin)
    - Se sessão tiver evento_id_forcado (usado por super_admin): usa esse
    - Senão: tenta descobrir pelo domínio (Evento.dominio)
    - Fallback: evento padrão (is_default = True)
    """
    if hasattr(g, g_evento_cache_key):
        return getattr(g, g_evento_cache_key)

    caminho = request.path or ""
    if caminho.startswith("/super"):
        setattr(g, g_evento_cache_key, None)
        return None

    evento = None

    # 0) Usuário normal: sempre usar o evento ao qual ele pertence (isolamento garantido)
    if current_user.is_authenticated and getattr(current_user, 'tipo', None) != 'super_admin' and getattr(current_user, 'evento_id', None):
        evento = db.session.get(Evento, current_user.evento_id)

    # 1) Evento forçado em sessão (usado pelo super_admin e pelo organizador ao "entrar" em um evento)
    if not evento:
        evento_id_forcado = session.get("evento_id_forcado")
        if evento_id_forcado:
            evento = db.session.get(Evento, int(evento_id_forcado))

    # Organizador deve estar sempre "logado" em um evento (só sessão); nunca usar domínio/padrão
    if not evento and current_user.is_authenticated and getattr(current_user, 'tipo', None) == 'organizador':
        setattr(g, g_evento_cache_key, None)
        return None

    # 2) Detectar por domínio, se ainda não definido
    if not evento:
        host = request.host.split(":")[0] if request.host else None
        if host:
            evento = Evento.query.filter_by(dominio=host, ativo=True).first()

    # 3) Fallback: evento padrão
    if not evento:
        evento = Evento.query.filter_by(is_default=True).first()

    setattr(g, g_evento_cache_key, evento)
    return evento


def scoped_query(model):
    """
    Retorna uma query já filtrada por evento_id quando aplicável.
    - Se o modelo tiver coluna evento_id e não estivermos no console global (/super),
      filtra por evento_atual.id.
    - Caso contrário, retorna model.query padrão.
    """
    # Console global: não restringe por evento
    caminho = request.path or ""
    if caminho.startswith("/super"):
        return model.query

    evento = obter_evento_atual()
    # Se não há evento atual ou o modelo não tem coluna evento_id, retorna query normal
    if not evento or not hasattr(model, "evento_id"):
        return model.query

    return model.query.filter_by(evento_id=evento.id)


def get_scoped_or_404(model, registro_id: int):
    """
    Busca um registro pelo ID respeitando o escopo de evento.
    Se não encontrar dentro do evento atual, retorna 404.
    """
    query = scoped_query(model)
    objeto = query.filter_by(id=registro_id).first()
    if not objeto:
        abort(404)
    return objeto


@app.before_request
def before_request_tenant():
    """
    Middleware simples para resolver o evento atual antes de cada request.
    Apenas garante que obter_evento_atual() foi avaliado e armazenado em g.
    """
    obter_evento_atual()


@app.before_request
def verificar_evento_organizador():
    """
    Organizador deve estar sempre em um evento (criar o primeiro ou escolher em "Meus eventos").
    Redireciona para evento_novo se não tiver nenhum evento, ou para meus_eventos para escolher um.
    """
    if not current_user.is_authenticated:
        return
    if getattr(current_user, 'tipo', None) != 'organizador':
        return
    if request.endpoint and request.endpoint in ROTAS_LIVRES_EVENTO_ORGANIZADOR:
        return
    evento = obter_evento_atual()
    if evento:
        return
    # Organizador sem evento na sessão: criar o primeiro ou escolher um
    qtd = current_user.eventos_organizados.count()
    if qtd == 0:
        flash('Crie seu primeiro evento para continuar.', 'info')
        return redirect(url_for('evento_novo'))
    flash('Selecione um evento para continuar.', 'info')
    return redirect(url_for('meus_eventos'))


@app.context_processor
def inject_evento_atual():
    """
    Disponibiliza evento_atual, plano_efetivo e informações de contexto nos templates Jinja.
    plano_efetivo: no contexto do evento, é o plano do adm do evento; organizador usa o próprio.
    """
    evento = obter_evento_atual()
    modo_suporte_ativo = False
    if is_super_admin() and session.get("evento_id_forcado") and evento:
        modo_suporte_ativo = True
    plano_efetivo = get_plano_efetivo() if current_user.is_authenticated else None

    return {
        "evento_atual": evento,
        "plano_efetivo": plano_efetivo,
        "is_super_admin": is_super_admin(),
        "modo_suporte_ativo": modo_suporte_ativo
    }


@app.context_processor
def inject_impersonation():
    """Disponibiliza dados da incorporação (ver como outro usuário) nos templates."""
    original_id = session.get('_impersonation_original_user_id') if session else None
    if not original_id:
        return {"impersonation_ativo": False, "impersonation_original_user": None}
    original = db.session.get(Usuario, original_id)
    return {
        "impersonation_ativo": bool(original),
        "impersonation_original_user": original
    }


@app.route('/logos/<path:filename>')
def serve_logo(filename):
    """Serve arquivos da pasta logos/ (identidade visual FestHub e por evento)."""
    logos_dir = os.path.join(app.root_path, 'logos')
    return send_from_directory(logos_dir, filename)


def is_super_admin():
    return current_user.is_authenticated and current_user.tipo == 'super_admin'


def is_organizador():
    return current_user.is_authenticated and current_user.tipo == 'organizador'


def organizador_possui_evento(usuario: Usuario, evento: Evento) -> bool:
    """Verifica se o usuário organizador é dono/organizador de um evento."""
    if not usuario or not evento:
        return False
    if not is_organizador():
        return False
    return usuario.eventos_organizados.filter_by(id=evento.id).first() is not None


def pode_gerenciar_evento(evento_id: int | None = None) -> bool:
    """
    Verifica se o usuário atual pode gerenciar o evento.
    - super_admin: sempre True
    - admin: True se estiver vinculado ao evento atual
    - organizador: True se for organizador do evento
    """
    if not current_user.is_authenticated:
        return False
    if is_super_admin():
        return True

    if current_user.tipo not in ('admin', 'organizador'):
        return False

    evento: Evento | None
    if evento_id is not None:
        evento = db.session.get(Evento, int(evento_id))
    else:
        evento = obter_evento_atual()

    if not evento:
        return False

    if current_user.tipo == 'admin':
        # Admin tradicional: deve estar vinculado ao evento
        return current_user.evento_id == evento.id

    if current_user.tipo == 'organizador':
        # Organizador: usa relação many-to-many
        return organizador_possui_evento(current_user, evento)

    return False


# ==================== ROTAS SUPER ADMIN (PLATAFORMA) ====================


@app.route('/super/eventos')
@login_required
def super_eventos():
    """Console da plataforma: visão global e lista de eventos (super_admin)."""
    if not is_super_admin():
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))

    eventos = Evento.query.order_by(Evento.criado_em.desc()).all()
    total_eventos = len(eventos)
    eventos_ativos = sum(1 for e in eventos if e.ativo)
    return render_template(
        'super_eventos.html',
        eventos=eventos,
        total_eventos=total_eventos,
        eventos_ativos=eventos_ativos,
    )


@app.route('/super/eventos/novo', methods=['GET', 'POST'])
@login_required
def super_evento_novo():
    """Criação de novo evento (wizard simples em uma tela)."""
    if not is_super_admin():
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        nome = request.form.get('nome', '').strip()
        slug = request.form.get('slug', '').strip()
        descricao = request.form.get('descricao', '').strip()
        dominio = request.form.get('dominio', '').strip() or None
        cor_primaria = request.form.get('cor_primaria', '').strip() or None
        cor_secundaria = request.form.get('cor_secundaria', '').strip() or None

        if not nome or not slug:
            flash('Nome e slug são obrigatórios.', 'danger')
            return render_template('super_evento_form.html', modo='novo')

        # Slug simples: lower, substituir espaços por hífen
        slug_normalizado = slug.lower().replace(' ', '-')

        # Verificações básicas de unicidade
        if Evento.query.filter_by(slug=slug_normalizado).first():
            flash('Já existe um evento com esse slug.', 'danger')
            return render_template('super_evento_form.html', modo='novo')

        if dominio and Evento.query.filter_by(dominio=dominio).first():
            flash('Já existe um evento com esse domínio.', 'danger')
            return render_template('super_evento_form.html', modo='novo')

        evento = Evento(
            nome=nome,
            slug=slug_normalizado,
            descricao=descricao or None,
            dominio=dominio,
            cor_primaria=cor_primaria,
            cor_secundaria=cor_secundaria,
            ativo=True
        )
        db.session.add(evento)
        db.session.commit()
        flash('Evento criado com sucesso!', 'success')
        return redirect(url_for('super_eventos'))

    return render_template('super_evento_form.html', modo='novo')


@app.route('/super/eventos/<int:evento_id>/editar', methods=['GET', 'POST'])
@login_required
def super_evento_editar(evento_id):
    """Edição de evento existente (configurações básicas e cores)."""
    if not is_super_admin():
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))

    evento = db.session.get(Evento, evento_id)
    if not evento:
        abort(404)

    if request.method == 'POST':
        nome = request.form.get('nome', '').strip()
        slug = request.form.get('slug', '').strip()
        descricao = request.form.get('descricao', '').strip()
        dominio = request.form.get('dominio', '').strip() or None
        cor_primaria = request.form.get('cor_primaria', '').strip() or None
        cor_secundaria = request.form.get('cor_secundaria', '').strip() or None
        ativo = request.form.get('ativo') == 'on'

        if not nome or not slug:
            flash('Nome e slug são obrigatórios.', 'danger')
            return render_template('super_evento_form.html', modo='editar', evento=evento)

        slug_normalizado = slug.lower().replace(' ', '-')

        # Checar conflitos de slug/domínio com outros eventos
        conflito_slug = Evento.query.filter(Evento.id != evento.id, Evento.slug == slug_normalizado).first()
        if conflito_slug:
            flash('Já existe outro evento com esse slug.', 'danger')
            return render_template('super_evento_form.html', modo='editar', evento=evento)

        if dominio:
            conflito_dom = Evento.query.filter(Evento.id != evento.id, Evento.dominio == dominio).first()
            if conflito_dom:
                flash('Já existe outro evento com esse domínio.', 'danger')
                return render_template('super_evento_form.html', modo='editar', evento=evento)

        evento.nome = nome
        evento.slug = slug_normalizado
        evento.descricao = descricao or None
        evento.dominio = dominio
        evento.cor_primaria = cor_primaria
        evento.cor_secundaria = cor_secundaria
        evento.ativo = ativo
        db.session.commit()
        flash('Evento atualizado com sucesso!', 'success')
        return redirect(url_for('super_eventos'))

    return render_template('super_evento_form.html', modo='editar', evento=evento)


@app.route('/super/eventos/<int:evento_id>/entrar', methods=['POST'])
@login_required
def super_evento_entrar(evento_id):
    """Super admin entra em um evento específico (fixa na sessão)."""
    if not is_super_admin():
        return jsonify({'erro': 'Acesso negado'}), 403

    evento = db.session.get(Evento, evento_id)
    if not evento or not evento.ativo:
        return jsonify({'erro': 'Evento não encontrado ou inativo'}), 404

    session['evento_id_forcado'] = evento.id
    print(f"[SUPER_ADMIN] {current_user.email} entrou no evento {evento.id} - {evento.nome}")
    return jsonify({'sucesso': True, 'mensagem': f'Agora você está visualizando o evento {evento.nome}.'})


@app.route('/super/sair-evento', methods=['GET', 'POST'])
@login_required
def super_sair_evento():
    """Sai do contexto de um evento forçado (modo suporte)."""
    if not is_super_admin():
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))

    session.pop("evento_id_forcado", None)
    flash('Você saiu do modo suporte de evento. Voltando para o console global.', 'info')
    return redirect(url_for('super_eventos'))


@app.route('/super/usuarios')
@login_required
def super_usuarios():
    """Lista todos os usuários da plataforma (super_admin)."""
    if not is_super_admin():
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))

    usuarios = Usuario.query.filter(Usuario.tipo != 'super_admin').order_by(Usuario.nome).all()
    # Enriquecer com nome do evento para exibição
    for u in usuarios:
        if u.evento_id and u.evento:
            u._evento_nome = u.evento.nome
        elif u.tipo == 'organizador' and hasattr(u, 'eventos_organizados'):
            evts = list(u.eventos_organizados.all()[:1])
            u._evento_nome = evts[0].nome if evts else '—'
        else:
            u._evento_nome = '—'
    return render_template('super_usuarios.html', usuarios=usuarios)


@app.route('/super/incorporar/<int:usuario_id>')
@login_required
def super_incorporar_usuario(usuario_id):
    """Super admin entra na visão de qualquer usuário da plataforma (incorporar)."""
    if not is_super_admin():
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))
    if session.get('_impersonation_original_user_id'):
        flash('Saia da visão atual antes de entrar como outro usuário.', 'warning')
        return redirect(url_for('super_usuarios'))
    usuario_alvo = db.session.get(Usuario, usuario_id)
    if not usuario_alvo or usuario_alvo.tipo == 'super_admin':
        flash('Usuário não encontrado ou não pode ser incorporado.', 'danger')
        return redirect(url_for('super_usuarios'))
    if usuario_alvo.id == current_user.id:
        flash('Você já está logado como este usuário.', 'info')
        return redirect(url_for('super_usuarios'))
    session.permanent = True
    session['_impersonation_original_user_id'] = current_user.id
    login_user(usuario_alvo)
    flash(f'Você está vendo a tela como {usuario_alvo.nome}. Use "Voltar à minha visão" para retornar.', 'info')
    return redirect(url_for('dashboard'))


# ==================== ROTAS DE AUTENTICAÇÃO ====================

@app.route('/')
def index():
    """Landing page pública da FestHub ou redireciona para o dashboard, se logado."""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return render_template('landing.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    """Página de login"""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        email = request.form.get('email')
        senha = request.form.get('senha')
        
        usuario = Usuario.query.filter_by(email=email, ativo=True).first()
        
        if usuario and usuario.check_senha(senha):
            login_user(usuario)
            flash('Login realizado com sucesso!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Email ou senha incorretos!', 'danger')
    
    return render_template('login.html')


@app.route('/signup', methods=['GET', 'POST'])
def signup():
    """Cadastro público de organizador (dono de eventos)."""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        nome = request.form.get('nome', '').strip()
        email = request.form.get('email', '').strip().lower()
        senha = request.form.get('senha', '').strip()
        senha_confirmacao = request.form.get('senha_confirmacao', '').strip()
        aceite_termos = request.form.get('aceite_termos')

        # Validações básicas
        if not nome or not email or not senha or not senha_confirmacao:
            flash('Preencha todos os campos obrigatórios.', 'danger')
            return render_template('signup.html')

        if len(senha) < 8:
            flash('A senha deve ter pelo menos 8 caracteres.', 'danger')
            return render_template('signup.html')

        if senha != senha_confirmacao:
            flash('As senhas não conferem.', 'danger')
            return render_template('signup.html')

        if not aceite_termos:
            flash('Você precisa aceitar os Termos de Uso e a Política de Privacidade.', 'warning')
            return render_template('signup.html')

        # Verificar se email já existe
        existente = Usuario.query.filter_by(email=email).first()
        if existente:
            flash('Já existe uma conta com este email. Faça login ou use outro email.', 'warning')
            return render_template('signup.html')

        try:
            usuario = Usuario(
                nome=nome,
                email=email,
                tipo='organizador',
                ativo=True
            )
            usuario.set_senha(senha)
            db.session.add(usuario)
            db.session.commit()

            login_user(usuario)
            flash('Conta criada com sucesso! Escolha seu plano para continuar.', 'success')
            return redirect(url_for('planos'))
        except Exception as e:
            db.session.rollback()
            flash('Ocorreu um erro ao criar sua conta. Tente novamente em instantes.', 'danger')

    return render_template('signup.html')


@app.route('/planos', methods=['GET', 'POST'])
@login_required
def planos():
    """Escolha de plano (obrigatório após cadastro). MVP: todos gratuitos."""
    planos_disponiveis = Plano.query.filter_by(ativo=True).order_by(Plano.preco).all()

    if request.method == 'POST':
        plano_id = request.form.get('plano_id', type=int)
        plano = Plano.query.get(plano_id) if plano_id else None

        if not plano or not plano.ativo:
            flash('Plano inválido!', 'danger')
            return redirect(url_for('planos'))

        current_user.plano_id = plano.id
        current_user.plano_ativo_em = datetime.utcnow()
        db.session.commit()

        flash(f'Plano {plano.nome} ativado!', 'success')
        # Organizador: próxima etapa é criar ou escolher evento (sempre logado em um evento)
        if getattr(current_user, 'tipo', None) == 'organizador':
            qtd_eventos = current_user.eventos_organizados.count()
            if qtd_eventos == 0:
                return redirect(url_for('evento_novo'))
            return redirect(url_for('meus_eventos'))
        return redirect(url_for('dashboard'))

    return render_template('planos.html', planos=planos_disponiveis)


@app.route('/meus-eventos')
@login_required
def meus_eventos():
    """Dashboard de eventos do organizador (self-service)."""
    if not is_organizador():
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))

    eventos_qs = current_user.eventos_organizados.order_by(Evento.criado_em.desc())
    # Se tem só um evento, entra nele automaticamente (cliente sempre logado em um evento)
    if eventos_qs.count() == 1 and not session.get('evento_id_forcado'):
        evento = eventos_qs.first()
        session['evento_id_forcado'] = evento.id
        flash(f'Você está no evento "{evento.nome}".', 'success')
        return redirect(url_for('dashboard'))
    eventos = []
    for evento in eventos_qs:
        metricas = {
            "total_clientes": Cliente.query.filter_by(evento_id=evento.id, ativo=True).count(),
            "total_barracas": Barraca.query.filter_by(evento_id=evento.id, ativo=True).count(),
            "total_produtos": Produto.query.filter_by(evento_id=evento.id, ativo=True).count(),
            "total_vendas": TransacaoVenda.query.filter_by(evento_id=evento.id).count(),
        }
        eventos.append((evento, metricas))

    return render_template('meus_eventos.html', eventos=eventos)


@app.route('/meus-eventos/<int:evento_id>/entrar', methods=['POST'])
@login_required
def meus_eventos_entrar(evento_id):
    """Organizador entra no contexto de um evento que ele possui."""
    if not is_organizador():
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))

    evento = db.session.get(Evento, evento_id)
    if not evento or not organizador_possui_evento(current_user, evento):
        flash('Você não tem permissão para acessar este evento.', 'danger')
        return redirect(url_for('meus_eventos'))

    session['evento_id_forcado'] = evento.id
    flash(f'Agora você está gerenciando o evento "{evento.nome}".', 'success')
    return redirect(url_for('dashboard'))


@app.route('/eventos/novo', methods=['GET', 'POST'])
@login_required
def evento_novo():
    """Wizard de criação de evento para organizadores (self-service)."""
    if not is_organizador():
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        nome = request.form.get('nome', '').strip()
        descricao = request.form.get('descricao', '').strip()
        slug = request.form.get('slug', '').strip()
        data_inicio = request.form.get('data_inicio') or None
        data_fim = request.form.get('data_fim') or None
        limite_percentual_str = request.form.get('limite_credito_percentual') or '110'
        dominio = request.form.get('dominio', '').strip() or None

        if not nome:
            flash('Informe o nome do evento.', 'danger')
            return render_template('evento_wizard.html')

        if not slug:
            slug = nome.lower().replace(' ', '-')
        slug_normalizado = slug.lower().replace(' ', '-')

        if Evento.query.filter_by(slug=slug_normalizado).first():
            flash('Já existe um evento com esse slug. Escolha outro.', 'danger')
            return render_template('evento_wizard.html')

        if dominio and Evento.query.filter_by(dominio=dominio).first():
            flash('Já existe um evento com esse domínio.', 'danger')
            return render_template('evento_wizard.html')

        try:
            from datetime import date

            data_inicio_dt = date.fromisoformat(data_inicio) if data_inicio else None
            data_fim_dt = date.fromisoformat(data_fim) if data_fim else None
        except ValueError:
            flash('Datas de início/fim inválidas.', 'danger')
            return render_template('evento_wizard.html')

        try:
            limite_percentual = Decimal(limite_percentual_str)
        except Exception:
            flash('Limite de crédito percentual inválido.', 'danger')
            return render_template('evento_wizard.html')

        try:
            evento = Evento(
                nome=nome,
                descricao=descricao or None,
                slug=slug_normalizado,
                dominio=dominio,
                data_inicio=data_inicio_dt,
                data_fim=data_fim_dt,
                ativo=True
            )
            db.session.add(evento)
            db.session.flush()  # garante ID para salvar logo

            # Upload de logo opcional
            logo_file = request.files.get('logo')
            if logo_file and logo_file.filename:
                filename = secure_filename(logo_file.filename)
                ext = os.path.splitext(filename)[1].lower()
                if ext not in ['.png', '.jpg', '.jpeg', '.svg']:
                    flash('Formato de logo inválido. Use PNG, JPG ou SVG.', 'danger')
                    db.session.rollback()
                    return render_template('evento_wizard.html')

                uploads_dir = os.path.join(app.root_path, 'static', 'uploads', 'eventos', str(evento.id))
                os.makedirs(uploads_dir, exist_ok=True)
                final_name = f'logo{ext}'
                logo_path_abs = os.path.join(uploads_dir, final_name)
                logo_file.save(logo_path_abs)

                # Caminho relativo para uso em templates
                evento.logo_path = f'uploads/eventos/{evento.id}/{final_name}'

            # Configuração de limite de crédito
            configuracao = ConfiguracaoFesta(
                limite_credito_percentual=limite_percentual,
                evento_id=evento.id
            )
            db.session.add(configuracao)

            # Vincular organizador como dono do evento
            evento.organizadores.append(current_user)

            db.session.commit()

            # Definir evento atual na sessão
            session['evento_id_forcado'] = evento.id
            flash('Evento criado com sucesso! Agora você já pode cadastrar barracas, produtos e usuários internos.', 'success')
            return redirect(url_for('dashboard'))
        except Exception:
            db.session.rollback()
            flash('Ocorreu um erro ao criar o evento. Tente novamente.', 'danger')

    return render_template('evento_wizard.html')


@app.route('/logout')
@login_required
def logout():
    """Logout do usuário"""
    logout_user()
    flash('Logout realizado com sucesso!', 'info')
    return redirect(url_for('login'))


# ==================== ROTAS DO DASHBOARD ====================

@app.route('/dashboard')
@login_required
def dashboard():
    """Dashboard principal (varia conforme tipo de usuário)"""
    # Super admin sem evento: vai para o painel da plataforma
    if current_user.tipo == 'super_admin':
        if not session.get('evento_id_forcado'):
            return redirect(url_for('super_eventos'))
        evento = obter_evento_atual()
        if not evento:
            session.pop('evento_id_forcado', None)
            return redirect(url_for('super_eventos'))
        # Super admin em evento: mesma visão do admin do evento
        total_clientes = scoped_query(Cliente).filter_by(ativo=True).count()
        total_barracas = scoped_query(Barraca).filter_by(ativo=True).count()
        total_produtos = scoped_query(Produto).filter_by(ativo=True).count()
        total_vendas = scoped_query(TransacaoVenda).count()
        vendas_por_barraca = db.session.query(
            Barraca.nome,
            db.func.sum(Venda.valor).label('total')
        ).join(Venda).filter(
            Barraca.evento_id == evento.id,
            Venda.evento_id == evento.id
        ).group_by(Barraca.id, Barraca.nome).all()
        limite_creditos = obter_limite_creditos()
        dados_relatorios = _obter_dados_relatorios() or {}
        return render_template('dashboard_admin.html',
                             limite_creditos=limite_creditos,
                             relatorios_financeiro=False,
                             **dados_relatorios)
    if current_user.tipo in ['admin', 'organizador']:
        evento = obter_evento_atual()
        if not evento:
            if current_user.tipo == 'organizador':
                flash('Você ainda não selecionou um evento. Acesse "Meus eventos" para criar ou escolher um.', 'warning')
                return redirect(url_for('meus_eventos'))
            flash('Seu usuário não está vinculado a um evento. Entre em contato com o administrador.', 'warning')
            return redirect(url_for('logout'))
        # Estatísticas gerais
        total_clientes = scoped_query(Cliente).filter_by(ativo=True).count()
        total_barracas = scoped_query(Barraca).filter_by(ativo=True).count()
        total_produtos = scoped_query(Produto).filter_by(ativo=True).count()
        total_vendas = scoped_query(TransacaoVenda).count()
        
        # Vendas por barraca
        vendas_por_barraca = db.session.query(
            Barraca.nome,
            db.func.sum(Venda.valor).label('total')
        ).join(Venda).filter(
            Barraca.evento_id == evento.id,
            Venda.evento_id == evento.id
        ).group_by(Barraca.id, Barraca.nome).all()
        
        # Limite de créditos (110% do valor em produtos) – necessário para dashboard_admin.html
        limite_creditos = obter_limite_creditos()
        # Dados dos relatórios incorporados ao dashboard (já inclui total_clientes, total_barracas, total_produtos, total_vendas, vendas_por_barraca, etc.)
        dados_relatorios = _obter_dados_relatorios() or {}
        
        return render_template('dashboard_admin.html',
                             limite_creditos=limite_creditos,
                             relatorios_financeiro=False,
                             **dados_relatorios)
    elif current_user.tipo == 'caixa':
        return render_template('dashboard_caixa.html')
    elif current_user.tipo == 'barraca':
        barraca = obter_barraca_atual()
        
        # Buscar notificações não lidas
        notificacoes = []
        if barraca:
            notificacoes = scoped_query(NotificacaoEstoque).filter_by(
                barraca_id=barraca.id,
                lida=False
            ).order_by(NotificacaoEstoque.data_criacao.desc()).all()
        
        return render_template('dashboard_barraca.html', 
                             barraca=barraca,
                             notificacoes=notificacoes)
    elif current_user.tipo == 'financeiro':
        return redirect(url_for('financeiro_dashboard'))
    else:
        flash('Tipo de usuário inválido!', 'danger')
        return redirect(url_for('logout'))


# ==================== ROTAS DO CAIXA ====================

@app.route('/caixa/clientes')
@login_required
def caixa_clientes():
    """Lista de clientes (para caixa e admin)"""
    if current_user.tipo not in ['caixa', 'admin', 'organizador']:
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))
    
    clientes = scoped_query(Cliente).filter_by(ativo=True).order_by(Cliente.nome).all()
    return render_template('caixa_clientes.html', clientes=clientes)


@app.route('/caixa/crachas')
@login_required
def caixa_crachas():
    """Visão de todos os crachás do evento (vinculados e disponíveis) para o caixa."""
    if current_user.tipo not in ['caixa', 'admin', 'organizador']:
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))
    total_qr = scoped_query(QRCodigoPreGerado).count()
    qr_disponiveis = scoped_query(QRCodigoPreGerado).filter_by(ativo=False).count()
    qr_utilizados = scoped_query(QRCodigoPreGerado).filter_by(ativo=True).count()
    qr_codes = scoped_query(QRCodigoPreGerado).order_by(QRCodigoPreGerado.data_geracao.desc()).limit(500).all()
    return render_template(
        'caixa_crachas.html',
        qr_codes=qr_codes,
        total_qr=total_qr,
        qr_disponiveis=qr_disponiveis,
        qr_utilizados=qr_utilizados,
    )


@app.route('/caixa/cliente/novo', methods=['GET', 'POST'])
@login_required
def caixa_novo_cliente():
    """Cadastro de novo cliente usando QR code pré-gerado"""
    if current_user.tipo not in ['caixa', 'admin', 'organizador']:
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))
    
    # Buscar QR codes disponíveis (por evento)
    qr_codes_disponiveis = scoped_query(QRCodigoPreGerado).filter_by(ativo=False).order_by(QRCodigoPreGerado.data_geracao).limit(50).all()
    
    if request.method == 'POST':
        nome = request.form.get('nome', '').strip()
        tipo_cracha = request.form.get('tipo_cracha', 'cliente')
        nome_no_cracha = request.form.get('nome_no_cracha', '').strip() or None
        qr_code_id_selecionado = request.form.get('qr_code_id', '').strip()
        
        if not nome:
            flash('Nome é obrigatório!', 'danger')
            return render_template('caixa_novo_cliente.html', qr_codes_disponiveis=qr_codes_disponiveis)
        
        # Obrigatório vincular a um crachá pré-gerado disponível (não aceita QR aleatório nem atribuição automática)
        if not qr_code_id_selecionado:
            flash('É obrigatório vincular a um crachá: escaneie pela câmera, envie uma imagem do crachá ou selecione um na lista.', 'warning')
            return render_template('caixa_novo_cliente.html', qr_codes_disponiveis=qr_codes_disponiveis)
        
        qr_disponivel = scoped_query(QRCodigoPreGerado).filter_by(qr_code_id=qr_code_id_selecionado, ativo=False).first()
        if not qr_disponivel:
            flash('O crachá selecionado não está mais disponível. Escolha outro crachá da lista ou escaneie novamente.', 'danger')
            return render_template('caixa_novo_cliente.html', qr_codes_disponiveis=qr_codes_disponiveis)
        
        try:
            # Tipo visual do crachá herda do pré-gerado (fallback: seleção do formulário)
            tipo_final = qr_disponivel.tipo or tipo_cracha or "cliente"

            # Criar cliente (ativação do crachá pré-gerado)
            cliente = Cliente(
                nome=nome,
                saldo=0.00,
                qr_code_id=qr_disponivel.qr_code_id,
                evento_id=obter_evento_atual().id,
                tipo_cracha=tipo_final,
                nome_no_cracha=nome_no_cracha,
            )
            db.session.add(cliente)
            db.session.flush()
            
            # Ativar QR code
            qr_disponivel.ativo = True
            qr_disponivel.cliente_id = cliente.id
            qr_disponivel.data_ativacao = datetime.utcnow()
            
            db.session.commit()
            flash(f'Cliente {nome} cadastrado com sucesso!', 'success')
            return redirect(url_for('caixa_adicionar_credito', cliente_id=cliente.id))
        except Exception as e:
            db.session.rollback()
            flash(f'Erro ao cadastrar cliente: {str(e)}', 'danger')
    
    return render_template('caixa_novo_cliente.html', qr_codes_disponiveis=qr_codes_disponiveis)


@app.route('/caixa/cliente/<int:cliente_id>/credito', methods=['GET', 'POST'])
@login_required
def caixa_adicionar_credito(cliente_id):
    """Adicionar créditos ao cliente (limite: 110% do valor em produtos)"""
    if current_user.tipo not in ['caixa', 'admin', 'organizador']:
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))
    
    cliente = get_scoped_or_404(Cliente, cliente_id)
    limite = obter_limite_creditos()
    
    if request.method == 'POST':
        try:
            valor_str = request.form.get('valor', '0').strip()
            if ',' in valor_str:
                valor_str = valor_str.replace('.', '').replace(',', '.')
            valor = Decimal(valor_str)
            
            if valor <= 0:
                flash('Valor deve ser maior que zero!', 'danger')
                return render_template('caixa_adicionar_credito.html', cliente=cliente, limite=limite)
            
            # Regra 110%: não pode vender mais crédito que o permitido
            if valor > limite['creditos_restantes']:
                flash(
                    f'Limite de créditos atingido! Você pode vender no máximo R$ {limite["creditos_restantes"]:.2f} '
                    f'(valor em produtos: R$ {limite["valor_em_produtos"]:.2f}, máx. 110%: R$ {limite["max_creditos_permitidos"]:.2f}, já vendido: R$ {limite["creditos_vendidos"]:.2f}).',
                    'danger'
                )
                return render_template('caixa_adicionar_credito.html', cliente=cliente, limite=limite)
            
            cliente.saldo += valor
            credito = Credito(
                cliente_id=cliente.id,
                valor=valor,
                usuario_id=current_user.id,
                evento_id=obter_evento_atual().id
            )
            db.session.add(credito)
            db.session.commit()
            
            flash(f'Crédito de R$ {valor:.2f} adicionado com sucesso!', 'success')
            return redirect(url_for('caixa_cracha', cliente_id=cliente.id))
        except Exception as e:
            db.session.rollback()
            flash('Erro ao adicionar crédito!', 'danger')
    
    return render_template('caixa_adicionar_credito.html', cliente=cliente, limite=limite)


@app.route('/caixa/cliente/<int:cliente_id>/cracha')
@login_required
def caixa_cracha(cliente_id):
    """Tela de visualização do crachá do cliente (frente/verso + ações)."""
    if current_user.tipo not in ['caixa', 'admin']:
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))

    cliente = get_scoped_or_404(Cliente, cliente_id)
    return render_template('caixa_cracha.html', cliente=cliente)


@app.route('/caixa/cliente/<int:cliente_id>/cracha/imprimir')
@login_required
def imprimir_cracha(cliente_id):
    """Abre o PDF do crachá em modo inline (para imprimir)."""
    if current_user.tipo not in ['caixa', 'admin']:
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))

    return redirect(url_for('cracha_pdf', cliente_id=cliente_id, download=0))


@app.route('/caixa/cliente/<int:cliente_id>/qr-code')
@login_required
def caixa_qr_code(cliente_id):
    """Rota legada. Redireciona para visualização do crachá."""
    if current_user.tipo not in ['caixa', 'admin']:
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))

    return redirect(url_for('caixa_cracha', cliente_id=cliente_id))


@app.route('/caixa/cliente/<int:cliente_id>/cracha/frente')
@login_required
def cracha_frente(cliente_id):
    """Retorna a imagem PNG da frente do crachá do cliente."""
    if current_user.tipo not in ['caixa', 'admin']:
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))

    cliente = get_scoped_or_404(Cliente, cliente_id)
    evento = obter_evento_atual()
    img = gerar_frente_cracha(cliente, evento)
    buf = image_to_bytes(img, "PNG")
    return send_file(buf, mimetype='image/png', download_name=f'cracha_frente_{cliente.id}.png')


@app.route('/caixa/cliente/<int:cliente_id>/cracha/verso')
@login_required
def cracha_verso(cliente_id):
    """Retorna a imagem PNG do verso do crachá do cliente."""
    if current_user.tipo not in ['caixa', 'admin']:
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))

    cliente = get_scoped_or_404(Cliente, cliente_id)
    img = gerar_verso_cracha(cliente)
    buf = image_to_bytes(img, "PNG")
    return send_file(buf, mimetype='image/png', download_name=f'cracha_verso_{cliente.id}.png')


@app.route('/caixa/cliente/<int:cliente_id>/cracha/pdf')
@login_required
def cracha_pdf(cliente_id):
    """Gera um PDF pronto para impressão com frente e verso do crachá."""
    if current_user.tipo not in ['caixa', 'admin']:
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))

    cliente = get_scoped_or_404(Cliente, cliente_id)
    evento = obter_evento_atual()
    pdf_buffer = gerar_pdf_cracha(cliente, evento)
    nome_arquivo = f'cracha_{cliente.id}.pdf'
    download = (request.args.get('download') or '1').strip()
    as_attachment = download not in {'0', 'false', 'no'}
    return send_file(
        pdf_buffer,
        mimetype='application/pdf',
        as_attachment=as_attachment,
        download_name=nome_arquivo,
    )


@app.route('/caixa/preview/cracha/frente')
@login_required
def cracha_preview_frente():
    """Preview da frente do crachá sem salvar cliente (usado no formulário de novo cliente)."""
    if current_user.tipo not in ['caixa', 'admin', 'organizador']:
        abort(403)

    evento = obter_evento_atual()
    if not evento:
        abort(400)

    nome = (request.args.get('nome') or '').strip() or 'Cliente Exemplo'
    nome_no_cracha = (request.args.get('nome_no_cracha') or '').strip() or None
    tipo_cracha = (request.args.get('tipo_cracha') or 'cliente').strip().lower()

    cliente_fake = SimpleNamespace(
        nome=nome,
        nome_no_cracha=nome_no_cracha,
        tipo_cracha=tipo_cracha,
        qr_code_id='PREVIEW-QR',
    )

    img = gerar_frente_cracha(cliente_fake, evento)
    buf = image_to_bytes(img, "PNG")
    return send_file(buf, mimetype='image/png')


@app.route('/caixa/preview/cracha/verso')
@login_required
def cracha_preview_verso():
    """Preview do verso do crachá sem salvar cliente (usado no formulário de novo cliente)."""
    if current_user.tipo not in ['caixa', 'admin', 'organizador']:
        abort(403)

    qr_code_id = (request.args.get('qr_code_id') or '').strip() or 'PREVIEW-QR'
    tipo_cracha = (request.args.get('tipo_cracha') or 'cliente').strip().lower()

    cliente_fake = SimpleNamespace(
        nome='Preview',
        nome_no_cracha=None,
        tipo_cracha=tipo_cracha,
        qr_code_id=qr_code_id,
    )

    img = gerar_verso_cracha(cliente_fake)
    buf = image_to_bytes(img, "PNG")
    return send_file(buf, mimetype='image/png')


@app.route('/caixa/cliente/<int:cliente_id>/saldo')
@login_required
def caixa_ver_saldo(cliente_id):
    """Consulta saldo do cliente"""
    if current_user.tipo != 'caixa':
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))
    
    cliente = get_scoped_or_404(Cliente, cliente_id)
    return jsonify({
        'nome': cliente.nome,
        'saldo': float(cliente.saldo)
    })


# ==================== FUNÇÕES AUXILIARES ====================

def criar_notificacao_estoque(produto, barraca, quantidade_anterior, quantidade_atual):
    """Cria notificação quando estoque fica baixo ou acaba, e remove quando é reabastecido"""
    
    # Se o estoque foi reabastecido (passou de <= 5 para > 5), marcar notificações como lidas
    if quantidade_atual > 5 and quantidade_anterior <= 5:
        # Estoque foi reabastecido - marcar todas as notificações não lidas deste produto como lidas
        notificacoes_para_remover = scoped_query(NotificacaoEstoque).filter_by(
            produto_id=produto.id,
            barraca_id=barraca.id,
            lida=False
        ).all()
        
        for notificacao in notificacoes_para_remover:
            notificacao.lida = True
            print(f"DEBUG: Notificação {notificacao.id} marcada como lida - estoque reabastecido para {quantidade_atual}")  # Debug
    
    # Verificar se já existe notificação não lida para este produto e tipo
    if quantidade_atual == 0:
        # Estoque zerado
        notificacao_existente = scoped_query(NotificacaoEstoque).filter_by(
            produto_id=produto.id,
            barraca_id=barraca.id,
            tipo='estoque_zerado',
            lida=False
        ).first()
        
        if not notificacao_existente and quantidade_anterior > 0:
            # Só cria se não existe e se tinha estoque antes
            notificacao = NotificacaoEstoque(
                barraca_id=barraca.id,
                produto_id=produto.id,
                tipo='estoque_zerado',
                quantidade_anterior=quantidade_anterior,
                quantidade_atual=quantidade_atual,
                lida=False,
                evento_id=barraca.evento_id
            )
            db.session.add(notificacao)
    elif quantidade_atual <= 5 and quantidade_anterior > 5:
        # Estoque baixo (passou de > 5 para <= 5)
        notificacao_existente = scoped_query(NotificacaoEstoque).filter_by(
            produto_id=produto.id,
            barraca_id=barraca.id,
            tipo='estoque_baixo',
            lida=False
        ).first()
        
        if not notificacao_existente:
            notificacao = NotificacaoEstoque(
                barraca_id=barraca.id,
                produto_id=produto.id,
                tipo='estoque_baixo',
                quantidade_anterior=quantidade_anterior,
                quantidade_atual=quantidade_atual,
                lida=False,
                evento_id=barraca.evento_id
            )
            db.session.add(notificacao)

def obter_barraca_atual():
    """Obtém a barraca atual do usuário (da sessão ou primeira disponível)"""
    if current_user.tipo != 'barraca':
        return None
    
    barracas_usuario = current_user.barracas.filter_by(ativo=True).all()
    
    if not barracas_usuario:
        return None
    
    # Se tem apenas uma barraca, retornar ela
    if len(barracas_usuario) == 1:
        return barracas_usuario[0]
    
    # Se tem múltiplas, verificar se há uma na sessão
    barraca_id_sessao = session.get('barraca_id')
    if barraca_id_sessao:
        barraca_sessao = next((b for b in barracas_usuario if b.id == barraca_id_sessao), None)
        if barraca_sessao:
            return barraca_sessao
    
    # Se não há na sessão ou não encontrou, usar a primeira
    return barracas_usuario[0]


# ==================== ROTAS DA BARRACA ====================

@app.route('/barraca/selecionar/<int:barraca_id>', methods=['POST'])
@login_required
def barraca_selecionar(barraca_id):
    """Selecionar barraca ativa para o usuário"""
    if current_user.tipo != 'barraca':
        return jsonify({'erro': 'Acesso negado'}), 403
    
    # Verificar se a barraca pertence ao usuário
    barraca = current_user.barracas.filter_by(id=barraca_id, ativo=True).first()
    
    if not barraca:
        return jsonify({'erro': 'Barraca não encontrada ou não pertence ao usuário'}), 404
    
    # Salvar na sessão
    session['barraca_id'] = barraca_id
    
    return jsonify({
        'sucesso': True,
        'mensagem': f'Barraca {barraca.nome} selecionada!',
        'barraca': {
            'id': barraca.id,
            'nome': barraca.nome
        }
    })


@app.context_processor
def inject_barraca_atual():
    """Injeta a barraca atual no contexto dos templates"""
    if current_user.is_authenticated and current_user.tipo == 'barraca':
        barraca = obter_barraca_atual()
        return {'barraca_atual': barraca}
    return {}


def obter_configuracao_festa():
    """Retorna a configuração da festa (cria com padrão se não existir)."""
    evento = obter_evento_atual()
    if not evento:
        # Fallback para compatibilidade, caso ainda não haja evento resolvido
        config = ConfiguracaoFesta.query.first()
        if not config:
            config = ConfiguracaoFesta(limite_credito_percentual=Decimal('110'))
            db.session.add(config)
            db.session.commit()
        return config

    config = scoped_query(ConfiguracaoFesta).first()
    if not config:
        config = ConfiguracaoFesta(
            limite_credito_percentual=Decimal('110'),
            evento_id=evento.id
        )
        db.session.add(config)
        db.session.commit()
    return config


def obter_limite_creditos():
    """
    Limite de crédito = valor em produtos × (percentual configurado / 100).
    Cálculo: saldo_restante_para_vender = saldo_disponivel_para_vender - saldo_vendido_creditos
    """
    from sqlalchemy import func
    evento = obter_evento_atual()
    config = obter_configuracao_festa()
    percentual = Decimal(str(config.limite_credito_percentual or 110))
    multiplicador = (percentual / Decimal('100')).quantize(Decimal('0.0001'))

    # Somente produtos do evento atual
    valor_em_produtos = db.session.query(
        func.coalesce(func.sum(Produto.preco * Produto.quantidade), 0)
    ).filter(
        Produto.ativo == True,
        Produto.evento_id == evento.id
    ).scalar() or Decimal('0')
    valor_em_produtos = Decimal(str(valor_em_produtos))
    saldo_disponivel_para_vender = (valor_em_produtos * multiplicador).quantize(Decimal('0.01'))
    saldo_clientes = db.session.query(func.coalesce(func.sum(Cliente.saldo), 0)).filter(
        Cliente.evento_id == evento.id
    ).scalar() or Decimal('0')
    total_vendas = db.session.query(func.coalesce(func.sum(Venda.valor), 0)).filter(
        Venda.evento_id == evento.id
    ).scalar() or Decimal('0')
    saldo_vendido_creditos = Decimal(str(saldo_clientes)) + Decimal(str(total_vendas))
    saldo_restante_para_vender = max(Decimal('0'), saldo_disponivel_para_vender - saldo_vendido_creditos)
    return {
        'valor_em_produtos': float(valor_em_produtos),
        'limite_percentual': float(percentual),
        'saldo_disponivel_para_vender': float(saldo_disponivel_para_vender),
        'saldo_vendido_creditos': float(saldo_vendido_creditos),
        'saldo_restante_para_vender': float(saldo_restante_para_vender),
        'max_creditos_permitidos': float(saldo_disponivel_para_vender),
        'creditos_vendidos': float(saldo_vendido_creditos),
        'creditos_restantes': float(saldo_restante_para_vender),
    }


@app.route('/barraca/vendas')
@login_required
def barraca_vendas():
    """Tela de vendas da barraca"""
    if current_user.tipo != 'barraca':
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))
    
    barraca = obter_barraca_atual()
    
    if not barraca:
        flash('Barraca não encontrada!', 'danger')
        return redirect(url_for('dashboard'))
    
    produtos = scoped_query(Produto).filter_by(barraca_id=barraca.id, ativo=True).order_by(Produto.nome).all()
    
    # Converter produtos para dicionários para JSON
    produtos_json = [
        {
            'id': p.id,
            'nome': p.nome,
            'preco': float(p.preco),
            'quantidade': p.quantidade
        }
        for p in produtos
    ]
    
    return render_template('barraca_vendas.html', barraca=barraca, produtos=produtos, produtos_json=produtos_json)


@app.route('/api/cliente/qr/<qr_code_id>')
@login_required
def api_cliente_por_qr(qr_code_id):
    """API para buscar cliente por QR Code (usado pela barraca)"""
    if current_user.tipo != 'barraca':
        return jsonify({'erro': 'Acesso negado'}), 403
    
    cliente = scoped_query(Cliente).filter_by(qr_code_id=qr_code_id, ativo=True).first()
    
    if not cliente:
        return jsonify({'erro': 'Cliente não encontrado'}), 404
    
    return jsonify({
        'id': cliente.id,
        'nome': cliente.nome,
        'saldo': float(cliente.saldo)
    })


@app.route('/api/cliente/qr/<qr_code_id>/recarga')
@login_required
def api_cliente_por_qr_recarga(qr_code_id):
    """API para buscar cliente por QR Code para recarga (usado pelo caixa)"""
    if current_user.tipo != 'caixa':
        return jsonify({'erro': 'Acesso negado'}), 403
    
    cliente = scoped_query(Cliente).filter_by(qr_code_id=qr_code_id, ativo=True).first()
    
    if not cliente:
        return jsonify({'cliente': None})
    
    # Buscar estilo do crachá (pré-gerado)
    qr_pre_gerado = scoped_query(QRCodigoPreGerado).filter_by(qr_code_id=qr_code_id).first()
    estilo_cracha = qr_pre_gerado.tipo if qr_pre_gerado else 'normal'
    
    return jsonify({
        'cliente': {
            'id': cliente.id,
            'nome': cliente.nome,
            'saldo': float(cliente.saldo),
            'qr_code_id': cliente.qr_code_id,
            'estilo_cracha': estilo_cracha
        }
    })


@app.route('/api/cliente/<int:cliente_id>/adicionar-credito', methods=['POST'])
@login_required
def api_adicionar_credito(cliente_id):
    """API para adicionar crédito ao cliente"""
    if current_user.tipo not in ['caixa', 'admin']:
        return jsonify({'erro': 'Acesso negado'}), 403
    
    cliente = get_scoped_or_404(Cliente, cliente_id)
    
    try:
        data = request.get_json()
        valor = Decimal(str(data.get('valor', 0)))
        
        if valor <= 0:
            return jsonify({'erro': 'Valor deve ser maior que zero'}), 400
        
        limite = obter_limite_creditos()
        if valor > limite['creditos_restantes']:
            return jsonify({
                'erro': f'Limite de créditos atingido! Máximo que pode vender: R$ {limite["creditos_restantes"]:.2f}',
                'creditos_restantes': limite['creditos_restantes']
            }), 400
        
        evento = obter_evento_atual()
        if not evento:
            return jsonify({'erro': 'Nenhum evento selecionado. Selecione um evento no menu.'}), 400
        
        cliente.saldo += valor
        credito = Credito(
            cliente_id=cliente.id,
            valor=valor,
            usuario_id=current_user.id,
            evento_id=evento.id
        )
        db.session.add(credito)
        db.session.commit()
        
        return jsonify({
            'sucesso': True,
            'mensagem': f'Crédito de R$ {valor:.2f} adicionado com sucesso! Novo saldo: R$ {cliente.saldo:.2f}',
            'novo_saldo': float(cliente.saldo)
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'erro': f'Erro ao adicionar crédito: {str(e)}'}), 500


@app.route('/api/cliente/<int:cliente_id>/retirar-credito', methods=['POST'])
@login_required
def api_retirar_credito(cliente_id):
    """API para retirar crédito do cliente"""
    if current_user.tipo not in ['caixa', 'admin']:
        return jsonify({'erro': 'Acesso negado'}), 403
    
    cliente = get_scoped_or_404(Cliente, cliente_id)
    
    try:
        data = request.get_json()
        valor = Decimal(str(data.get('valor', 0)))
        
        if valor <= 0:
            return jsonify({'erro': 'Valor deve ser maior que zero'}), 400
        
        # Verificar se o cliente tem saldo suficiente
        if cliente.saldo < valor:
            return jsonify({'erro': f'Saldo insuficiente! Saldo atual: R$ {cliente.saldo:.2f}'}), 400
        
        evento = obter_evento_atual()
        if not evento:
            return jsonify({'erro': 'Nenhum evento selecionado. Selecione um evento no menu.'}), 400
        
        # Retirar saldo (valor negativo)
        cliente.saldo -= valor
        
        # Registrar retirada de crédito (valor negativo)
        credito = Credito(
            cliente_id=cliente.id,
            valor=-valor,  # Valor negativo para indicar retirada
            usuario_id=current_user.id,
            evento_id=evento.id
        )
        db.session.add(credito)
        db.session.commit()
        
        return jsonify({
            'sucesso': True,
            'mensagem': f'Crédito de R$ {valor:.2f} retirado com sucesso! Novo saldo: R$ {cliente.saldo:.2f}',
            'novo_saldo': float(cliente.saldo)
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'erro': f'Erro ao retirar crédito: {str(e)}'}), 500


@app.route('/api/qr-pre-gerado/<qr_code_id>')
@login_required
def api_qr_pre_gerado(qr_code_id):
    """API para buscar QR code pré-gerado (usado pelo caixa)"""
    if current_user.tipo != 'caixa':
        return jsonify({'erro': 'Acesso negado'}), 403
    
    qr_pre_gerado = scoped_query(QRCodigoPreGerado).filter_by(qr_code_id=qr_code_id).first()
    
    if not qr_pre_gerado:
        return jsonify({'erro': 'QR code não encontrado'}), 404
    
    if qr_pre_gerado.ativo:
        # Se já está ativo, retornar informações do cliente
        cliente = qr_pre_gerado.cliente
        if cliente:
            return jsonify({
                'qr_code_id': qr_pre_gerado.qr_code_id,
                'ativo': True,
                'cliente': {
                    'id': cliente.id,
                    'nome': cliente.nome,
                    'saldo': float(cliente.saldo)
                },
                'mensagem': 'Este QR code já está vinculado a um cliente'
            })
        else:
            return jsonify({'erro': 'QR code ativo mas sem cliente associado'}), 400
    
    # QR code disponível
    return jsonify({
        'qr_code_id': qr_pre_gerado.qr_code_id,
        'ativo': False,
        'disponivel': True,
        'data_geracao': qr_pre_gerado.data_geracao.strftime('%d/%m/%Y %H:%M')
    })


@app.route('/api/venda', methods=['POST'])
@login_required
def api_realizar_venda():
    """API para realizar venda com múltiplos itens"""
    if current_user.tipo != 'barraca':
        return jsonify({'erro': 'Acesso negado'}), 403
    
    data = request.get_json()
    cliente_id = data.get('cliente_id')
    itens = data.get('itens', [])  # Lista de itens: [{'produto_id': 1, 'quantidade': 2}, ...]
    
    if not itens:
        return jsonify({'erro': 'Nenhum item para vender'}), 400
    
    # Buscar cliente
    cliente = db.session.get(Cliente, cliente_id)
    if not cliente:
        return jsonify({'erro': 'Cliente não encontrado'}), 404
    
    barraca = obter_barraca_atual()
    if not barraca:
        return jsonify({'erro': 'Barraca não encontrada'}), 404
    
    # Validar itens e calcular total
    valor_total = Decimal('0.00')
    vendas_registros = []
    
    for item in itens:
        produto_id = item.get('produto_id')
        quantidade = int(item.get('quantidade', 1))
        
        produto = db.session.get(Produto, produto_id)
        if not produto:
            return jsonify({'erro': f'Produto {produto_id} não encontrado'}), 404
        
        if produto.barraca_id != barraca.id:
            return jsonify({'erro': f'Produto {produto.nome} não pertence a esta barraca'}), 403
        
        # Validar estoque
        if not produto.tem_estoque(quantidade):
            return jsonify({
                'erro': f'Estoque insuficiente para {produto.nome}',
                'produto': produto.nome,
                'estoque_disponivel': produto.quantidade,
                'quantidade_solicitada': quantidade
            }), 400
        
        valor_item = produto.preco * quantidade
        valor_total += valor_item
        
        vendas_registros.append({
            'produto': produto,
            'quantidade': quantidade,
            'valor': valor_item
        })
    
    # Verificar saldo
    if cliente.saldo < valor_total:
        return jsonify({
            'erro': 'Saldo insuficiente',
            'saldo_atual': float(cliente.saldo),
            'valor_necessario': float(valor_total)
        }), 400
    
    try:
        # Uma transação = uma compra do cliente (todos os itens juntos)
        evento_id = barraca.evento_id
        transacao = TransacaoVenda(
            cliente_id=cliente.id,
            barraca_id=barraca.id,
            usuario_id=current_user.id,
            evento_id=evento_id
        )
        db.session.add(transacao)
        db.session.flush()
        
        # Lista para armazenar produtos com estoque baixo/crítico após a venda
        produtos_estoque_baixo = []
        produtos_estoque_critico = []
        
        # Processar todas as vendas (itens da mesma transação)
        for venda_data in vendas_registros:
            produto = venda_data['produto']
            quantidade = venda_data['quantidade']
            valor = venda_data['valor']
            
            # Guardar quantidade anterior para notificações
            quantidade_anterior = produto.quantidade
            
            # Descontar estoque
            produto.quantidade -= quantidade
            
            # Verificar e criar notificações de estoque
            criar_notificacao_estoque(produto, barraca, quantidade_anterior, produto.quantidade)
            
            # Verificar se precisa notificar sobre estoque baixo ou crítico
            if produto.quantidade == 0 and quantidade_anterior > 0:
                produtos_estoque_critico.append({
                    'id': produto.id,
                    'nome': produto.nome,
                    'quantidade': produto.quantidade,
                    'tipo': 'zerado'
                })
            elif produto.quantidade == 1 and quantidade_anterior > 1:
                produtos_estoque_critico.append({
                    'id': produto.id,
                    'nome': produto.nome,
                    'quantidade': produto.quantidade,
                    'tipo': 'critico'
                })
            elif produto.quantidade <= 5 and quantidade_anterior > 5:
                produtos_estoque_baixo.append({
                    'id': produto.id,
                    'nome': produto.nome,
                    'quantidade': produto.quantidade,
                    'tipo': 'baixo'
                })
            
            # Registrar item da venda (vinculado à mesma transação)
            venda = Venda(
                transacao_id=transacao.id,
                cliente_id=cliente.id,
                barraca_id=barraca.id,
                produto_id=produto.id,
                valor=valor,
                quantidade=quantidade,
                usuario_id=current_user.id,
                evento_id=evento_id
            )
            db.session.add(venda)
        
        # Descontar saldo do cliente
        cliente.saldo -= valor_total
        
        db.session.commit()
        
        # Preparar resposta com informações de estoque
        resposta = {
            'sucesso': True,
            'mensagem': 'Venda realizada com sucesso!',
            'saldo_restante': float(cliente.saldo),
            'valor_total': float(valor_total)
        }
        
        # Adicionar informações de estoque se houver produtos com estoque baixo/crítico
        print(f"DEBUG: Produtos críticos: {len(produtos_estoque_critico)}, Produtos baixos: {len(produtos_estoque_baixo)}")  # Debug
        if produtos_estoque_critico or produtos_estoque_baixo:
            resposta['notificacoes_estoque'] = {
                'critico': produtos_estoque_critico,
                'baixo': produtos_estoque_baixo
            }
            print(f"DEBUG: Notificações adicionadas à resposta: {resposta['notificacoes_estoque']}")  # Debug
        
        return jsonify(resposta)
    except Exception as e:
        db.session.rollback()
        return jsonify({'erro': f'Erro ao processar venda: {str(e)}'}), 500


@app.route('/barraca/vendas/historico')
@login_required
def barraca_historico():
    """Histórico de vendas da barraca agrupado por transação"""
    if current_user.tipo != 'barraca':
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))
    
    barraca = obter_barraca_atual()
    
    if not barraca:
        flash('Barraca não encontrada!', 'danger')
        return redirect(url_for('dashboard'))
    
    # Buscar todas as vendas
    vendas = scoped_query(Venda).filter_by(barraca_id=barraca.id).order_by(Venda.data_hora.desc()).limit(200).all()
    
    # Agrupar vendas por transação (mesmo cliente, mesma data/hora arredondada para segundo)
    transacoes = {}
    for venda in vendas:
        # Usar data_hora arredondada para o segundo como chave de transação
        data_hora_key = venda.data_hora.replace(microsecond=0)
        transacao_key = (venda.cliente_id, data_hora_key)
        
        if transacao_key not in transacoes:
            transacoes[transacao_key] = {
                'cliente': venda.cliente,
                'data_hora': venda.data_hora,
                'vendas': [],
                'total': 0,
                'quantidade_itens': 0
            }
        
        transacoes[transacao_key]['vendas'].append(venda)
        transacoes[transacao_key]['total'] += float(venda.valor)
        transacoes[transacao_key]['quantidade_itens'] += venda.quantidade
    
    # Converter para lista ordenada por data (mais recente primeiro)
    transacoes_lista = sorted(transacoes.values(), key=lambda x: x['data_hora'], reverse=True)
    
    total_vendido = db.session.query(db.func.sum(Venda.valor)).filter_by(barraca_id=barraca.id).scalar() or 0
    
    return render_template('barraca_historico.html', 
                         barraca=barraca, 
                         transacoes=transacoes_lista, 
                         total_vendido=float(total_vendido))


@app.route('/barraca/notificacao/<int:notificacao_id>/marcar-lida', methods=['POST'])
@login_required
def barraca_marcar_notificacao_lida(notificacao_id):
    """Marcar notificação como lida"""
    if current_user.tipo != 'barraca':
        return jsonify({'erro': 'Acesso negado'}), 403
    
    barraca = obter_barraca_atual()
    if not barraca:
        return jsonify({'erro': 'Barraca não encontrada'}), 404
    
    notificacao = scoped_query(NotificacaoEstoque).filter_by(
        id=notificacao_id,
        barraca_id=barraca.id
    ).first()
    
    if not notificacao:
        return jsonify({'erro': 'Notificação não encontrada'}), 404
    
    try:
        notificacao.lida = True
        db.session.commit()
        return jsonify({'sucesso': True, 'mensagem': 'Notificação marcada como lida'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'erro': f'Erro ao marcar notificação: {str(e)}'}), 500


@app.route('/barraca/produtos')
@login_required
def barraca_produtos():
    """Gerenciamento de produtos da barraca"""
    if current_user.tipo != 'barraca':
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))
    
    barraca = obter_barraca_atual()
    
    if not barraca:
        flash('Barraca não encontrada!', 'danger')
        return redirect(url_for('dashboard'))
    
    produtos = scoped_query(Produto).filter_by(barraca_id=barraca.id).order_by(Produto.nome).all()
    
    return render_template('barraca_produtos.html', barraca=barraca, produtos=produtos)


@app.route('/barraca/produto/novo', methods=['POST'])
@login_required
def barraca_novo_produto():
    """API para criar novo produto"""
    if current_user.tipo != 'barraca':
        return jsonify({'erro': 'Acesso negado'}), 403
    
    barraca = obter_barraca_atual()
    
    if not barraca:
        # Se não tem barraca, criar uma automaticamente
        try:
            evento = obter_evento_atual()
            if not evento or not getattr(current_user, 'evento_id', None):
                return jsonify({'erro': 'Usuário não vinculado a um evento.'}), 403
            barraca = Barraca(nome=f'Barraca de {current_user.nome}', evento_id=current_user.evento_id)
            db.session.add(barraca)
            db.session.flush()  # Para obter o ID
            current_user.barracas.append(barraca)  # Associar via many-to-many
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            return jsonify({'erro': 'Erro ao criar barraca associada'}), 500
    
    data = request.get_json()
    nome = data.get('nome', '').strip()
    preco = data.get('preco', '0').replace(',', '.')
    quantidade = int(data.get('quantidade', 0))
    custo_fabricacao = data.get('custo_fabricacao', '0').replace(',', '.')
    
    if not nome or not preco:
        return jsonify({'erro': 'Nome e preço são obrigatórios'}), 400
    
    if quantidade < 0:
        return jsonify({'erro': 'Quantidade não pode ser negativa'}), 400
    
    try:
        preco_decimal = Decimal(preco)
        if preco_decimal <= 0:
            return jsonify({'erro': 'Preço deve ser maior que zero'}), 400
        custo_decimal = Decimal(custo_fabricacao) if custo_fabricacao else Decimal('0')
        if custo_decimal < 0:
            return jsonify({'erro': 'Custo do produto não pode ser negativo'}), 400
        
        produto = Produto(nome=nome, preco=preco_decimal, quantidade=quantidade, custo_fabricacao=custo_decimal, barraca_id=barraca.id, evento_id=barraca.evento_id)
        db.session.add(produto)
        db.session.commit()
        
        return jsonify({
            'sucesso': True,
            'mensagem': 'Produto cadastrado com sucesso!',
            'produto': {
                'id': produto.id,
                'nome': produto.nome,
                'preco': float(produto.preco),
                'custo_fabricacao': float(produto.custo_fabricacao)
            }
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'erro': 'Erro ao cadastrar produto'}), 500


@app.route('/barraca/produto/<int:produto_id>/editar', methods=['POST'])
@login_required
def barraca_editar_produto(produto_id):
    """API para editar produto (barraca)"""
    if current_user.tipo != 'barraca':
        return jsonify({'erro': 'Acesso negado'}), 403
    
    barraca = obter_barraca_atual()
    if not barraca:
        return jsonify({'erro': 'Barraca não encontrada'}), 404
    
    produto = scoped_query(Produto).filter_by(id=produto_id, barraca_id=barraca.id).first()
    if not produto:
        return jsonify({'erro': 'Produto não encontrado'}), 404
    
    data = request.get_json()
    nome = data.get('nome', '').strip()
    preco = data.get('preco', '0').replace(',', '.')
    quantidade = int(data.get('quantidade', 0))
    custo_fabricacao = data.get('custo_fabricacao', '0').replace(',', '.')
    
    if not nome or not preco:
        return jsonify({'erro': 'Nome e preço são obrigatórios'}), 400
    
    if quantidade < 0:
        return jsonify({'erro': 'Quantidade não pode ser negativa'}), 400
    
    try:
        preco_decimal = Decimal(preco)
        if preco_decimal <= 0:
            return jsonify({'erro': 'Preço deve ser maior que zero'}), 400
        custo_decimal = Decimal(custo_fabricacao) if custo_fabricacao else Decimal('0')
        if custo_decimal < 0:
            return jsonify({'erro': 'Custo do produto não pode ser negativo'}), 400
        
        # Guardar quantidade anterior para notificações
        quantidade_anterior = produto.quantidade
        
        produto.nome = nome
        produto.preco = preco_decimal
        produto.quantidade = quantidade
        produto.custo_fabricacao = custo_decimal
        
        # Verificar e criar notificações de estoque
        criar_notificacao_estoque(produto, barraca, quantidade_anterior, quantidade)
        
        db.session.commit()
        
        return jsonify({
            'sucesso': True,
            'mensagem': 'Produto atualizado com sucesso!'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'erro': f'Erro ao atualizar produto: {str(e)}'}), 500


@app.route('/barraca/produto/<int:produto_id>/toggle', methods=['POST'])
@login_required
def barraca_toggle_produto(produto_id):
    """Ativar/desativar produto"""
    if current_user.tipo != 'barraca':
        return jsonify({'erro': 'Acesso negado'}), 403
    
    barraca = obter_barraca_atual()
    
    if not barraca:
        return jsonify({'erro': 'Barraca não encontrada'}), 404
    
    produto = scoped_query(Produto).filter_by(id=produto_id, barraca_id=barraca.id).first()
    
    if not produto:
        return jsonify({'erro': 'Produto não encontrado'}), 404
    
    try:
        produto.ativo = not produto.ativo
        db.session.commit()
        
        return jsonify({
            'sucesso': True,
            'ativo': produto.ativo,
            'mensagem': 'Produto ' + ('ativado' if produto.ativo else 'desativado') + ' com sucesso!'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'erro': 'Erro ao atualizar produto'}), 500


@app.route('/barraca/produto/<int:produto_id>/excluir', methods=['POST'])
@login_required
def barraca_excluir_produto(produto_id):
    """API para excluir produto (barraca)"""
    if current_user.tipo != 'barraca':
        return jsonify({'erro': 'Acesso negado'}), 403
    
    barraca = obter_barraca_atual()
    if not barraca:
        return jsonify({'erro': 'Barraca não encontrada'}), 404
    
    produto = scoped_query(Produto).filter_by(id=produto_id, barraca_id=barraca.id).first()
    if not produto:
        return jsonify({'erro': 'Produto não encontrado'}), 404
    
    # Verificar se há vendas associadas
    vendas_count = scoped_query(Venda).filter_by(produto_id=produto.id).count()
    if vendas_count > 0:
        return jsonify({
            'erro': f'Não é possível excluir este produto. Existem {vendas_count} venda(s) associada(s).'
        }), 400
    
    try:
        db.session.delete(produto)
        db.session.commit()
        
        return jsonify({
            'sucesso': True,
            'mensagem': 'Produto excluído com sucesso!'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'erro': f'Erro ao excluir produto: {str(e)}'}), 500


# ==================== ROTAS DO ADMIN ====================

@app.route('/admin/crachas')
@app.route('/admin/qr-codes')  # legado
@login_required
def admin_qr_codes():
    """Gerenciamento de crachás pré-gerados (identificadores/QR)."""
    if not pode_gerenciar_evento():
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))
    
    # Estatísticas
    total_qr = scoped_query(QRCodigoPreGerado).count()
    qr_disponiveis = scoped_query(QRCodigoPreGerado).filter_by(ativo=False).count()
    qr_utilizados = scoped_query(QRCodigoPreGerado).filter_by(ativo=True).count()
    
    # Listar QR codes disponíveis (últimos 100)
    qr_codes = scoped_query(QRCodigoPreGerado).order_by(QRCodigoPreGerado.data_geracao.desc()).limit(100).all()
    
    return render_template('admin_qr_codes.html', 
                         qr_codes=qr_codes,
                         total_qr=total_qr,
                         qr_disponiveis=qr_disponiveis,
                         qr_utilizados=qr_utilizados)


@app.route('/meucart\u0061o')  # legado
@app.route('/meucracha')
def meu_cracha():
    """Página pública para cliente consultar seu crachá."""
    return render_template('meu_cracha.html')


@app.route('/api/public/qr-code/<qr_code_id>/consultar')
def api_consultar_cracha_publico(qr_code_id):
    """API pública para consultar dados do crachá e transações (sem login)."""
    qr_pre_gerado = scoped_query(QRCodigoPreGerado).filter_by(qr_code_id=qr_code_id).first()
    if not qr_pre_gerado:
        return jsonify({'erro': 'QR code não encontrado'}), 404
    
    try:
        # Dados básicos do QR code
        dados = {
            'qr_code_id': qr_pre_gerado.qr_code_id,
            'ativo': qr_pre_gerado.ativo,
            'data_geracao': qr_pre_gerado.data_geracao.strftime('%d/%m/%Y %H:%M') if qr_pre_gerado.data_geracao else '—',
            'data_ativacao': qr_pre_gerado.data_ativacao.strftime('%d/%m/%Y %H:%M') if qr_pre_gerado.data_ativacao else None,
            'cliente': None,
            'vendas': [],
            'creditos': [],
            'total_gasto': 0.0
        }
        
        # Se está vinculado a um cliente
        if qr_pre_gerado.cliente:
            cliente = qr_pre_gerado.cliente
            dados['cliente'] = {
                'id': cliente.id,
                'nome': cliente.nome,
                'saldo': float(cliente.saldo)
            }
            
            # Buscar vendas do cliente com eager loading do usuario
            vendas = scoped_query(Venda).filter_by(cliente_id=cliente.id).order_by(Venda.data_hora.desc()).all()
            for venda in vendas:
                # Buscar usuario se usuario_id existir
                atendente_nome = '—'
                atendente_id = None
                if venda.usuario_id:
                    usuario = db.session.get(Usuario, venda.usuario_id)
                    if usuario:
                        atendente_nome = usuario.nome
                        atendente_id = usuario.id
                
                dados['vendas'].append({
                    'id': venda.id,
                    'data_hora': venda.data_hora.strftime('%d/%m/%Y %H:%M'),
                    'barraca': venda.barraca.nome if venda.barraca else '—',
                    'produto': venda.produto.nome if venda.produto else '—',
                    'quantidade': venda.quantidade,
                    'valor': float(venda.valor),
                    'atendente_nome': atendente_nome,
                    'atendente_id': atendente_id
                })
                dados['total_gasto'] += float(venda.valor)
            
            # Buscar créditos (recargas) do cliente com eager loading do usuario
            creditos = scoped_query(Credito).filter_by(cliente_id=cliente.id).order_by(Credito.data_hora.desc()).all()
            for credito in creditos:
                # Buscar usuario se usuario_id existir
                caixa_nome = '—'
                caixa_id = None
                if credito.usuario_id:
                    usuario = db.session.get(Usuario, credito.usuario_id)
                    if usuario:
                        caixa_nome = usuario.nome
                        caixa_id = usuario.id
                
                dados['creditos'].append({
                    'id': credito.id,
                    'data_hora': credito.data_hora.strftime('%d/%m/%Y %H:%M'),
                    'valor': float(credito.valor),
                    'caixa_nome': caixa_nome,
                    'caixa_id': caixa_id
                })
        
        return jsonify(dados)
    except Exception as e:
        return jsonify({'erro': f'Erro ao consultar crachá: {str(e)}'}), 500


@app.route('/api/qr-code/<qr_code_id>/consultar')
@login_required
def api_consultar_cracha(qr_code_id):
    """API para consultar dados do crachá e transações (admin e caixa)."""
    if current_user.tipo not in ('admin', 'organizador', 'caixa') or not obter_evento_atual():
        return jsonify({'erro': 'Acesso negado'}), 403
    
    qr_pre_gerado = scoped_query(QRCodigoPreGerado).filter_by(qr_code_id=qr_code_id).first()
    if not qr_pre_gerado:
        return jsonify({'erro': 'QR code não encontrado'}), 404
    
    try:
        # Dados básicos do QR code
        dados = {
            'qr_code_id': qr_pre_gerado.qr_code_id,
            'ativo': qr_pre_gerado.ativo,
            'data_geracao': qr_pre_gerado.data_geracao.strftime('%d/%m/%Y %H:%M') if qr_pre_gerado.data_geracao else '—',
            'data_ativacao': qr_pre_gerado.data_ativacao.strftime('%d/%m/%Y %H:%M') if qr_pre_gerado.data_ativacao else None,
            'cliente': None,
            'vendas': [],
            'creditos': [],
            'total_gasto': 0.0
        }
        
        # Se está vinculado a um cliente
        if qr_pre_gerado.cliente:
            cliente = qr_pre_gerado.cliente
            dados['cliente'] = {
                'id': cliente.id,
                'nome': cliente.nome,
                'saldo': float(cliente.saldo)
            }
            
            # Buscar vendas do cliente com eager loading do usuario
            vendas = scoped_query(Venda).filter_by(cliente_id=cliente.id).order_by(Venda.data_hora.desc()).all()
            for venda in vendas:
                # Buscar usuario se usuario_id existir
                atendente_nome = '—'
                atendente_id = None
                if venda.usuario_id:
                    usuario = db.session.get(Usuario, venda.usuario_id)
                    if usuario:
                        atendente_nome = usuario.nome
                        atendente_id = usuario.id
                
                dados['vendas'].append({
                    'id': venda.id,
                    'data_hora': venda.data_hora.strftime('%d/%m/%Y %H:%M'),
                    'barraca': venda.barraca.nome if venda.barraca else '—',
                    'produto': venda.produto.nome if venda.produto else '—',
                    'quantidade': venda.quantidade,
                    'valor': float(venda.valor),
                    'atendente_nome': atendente_nome,
                    'atendente_id': atendente_id
                })
                dados['total_gasto'] += float(venda.valor)
            
            # Buscar créditos (recargas) do cliente com eager loading do usuario
            creditos = scoped_query(Credito).filter_by(cliente_id=cliente.id).order_by(Credito.data_hora.desc()).all()
            for credito in creditos:
                # Buscar usuario se usuario_id existir
                caixa_nome = '—'
                caixa_id = None
                if credito.usuario_id:
                    usuario = db.session.get(Usuario, credito.usuario_id)
                    if usuario:
                        caixa_nome = usuario.nome
                        caixa_id = usuario.id
                
                dados['creditos'].append({
                    'id': credito.id,
                    'data_hora': credito.data_hora.strftime('%d/%m/%Y %H:%M'),
                    'valor': float(credito.valor),
                    'caixa_nome': caixa_nome,
                    'caixa_id': caixa_id
                })
        
        return jsonify(dados)
    except Exception as e:
        return jsonify({'erro': f'Erro ao consultar crachá: {str(e)}'}), 500


@app.route('/api/qr-code/<qr_code_id>/imagem')
@login_required
def api_qr_code_imagem(qr_code_id):
    """Retorna a imagem PNG do QR code (para exibir ou baixar)."""
    if current_user.tipo not in ['caixa', 'admin', 'organizador']:
        return jsonify({'erro': 'Acesso negado'}), 403
    qr_pre_gerado = scoped_query(QRCodigoPreGerado).filter_by(qr_code_id=qr_code_id).first()
    if not qr_pre_gerado:
        return jsonify({'erro': 'QR code não encontrado'}), 404
    try:
        img = qrcode.make(qr_code_id)
        buf = io.BytesIO()
        img.save(buf, format='PNG')
        buf.seek(0)
        download = request.args.get('download', type=lambda x: x in ('1', 'true', 'yes'), default=False)
        filename = f'qr_{qr_code_id[:8]}.png'
        return send_file(
            buf,
            mimetype='image/png',
            as_attachment=download,
            download_name=filename if download else None,
        )
    except Exception as e:
        return jsonify({'erro': str(e)}), 500


@app.route('/api/qr-code/validar/<qr_code_id>')
@login_required
def api_validar_qr_code(qr_code_id):
    """Validar se um QR code existe e está disponível"""
    if not pode_gerenciar_evento():
        return jsonify({'erro': 'Acesso negado'}), 403
    
    qr_pre_gerado = scoped_query(QRCodigoPreGerado).filter_by(qr_code_id=qr_code_id).first()
    
    if not qr_pre_gerado:
        return jsonify({
            'existe': False,
            'disponivel': False
        })
    
    return jsonify({
        'existe': True,
        'disponivel': not qr_pre_gerado.ativo,
        'tipo': qr_pre_gerado.tipo
    })


@app.route('/api/qr-codes-disponiveis')
@login_required
def api_qr_codes_disponiveis():
    """API para listar QR codes disponíveis (para transferência)"""
    if not pode_gerenciar_evento():
        return jsonify({'erro': 'Acesso negado'}), 403
    
    qr_codes = scoped_query(QRCodigoPreGerado).filter_by(ativo=False).order_by(QRCodigoPreGerado.data_geracao).limit(50).all()
    
    return jsonify([{
        'qr_code_id': qr.qr_code_id,
        'data_geracao': qr.data_geracao.strftime('%d/%m/%Y %H:%M'),
        'tipo': qr.tipo or 'cliente',
    } for qr in qr_codes])


@app.route('/admin/qr-codes/gerar', methods=['POST'])
@login_required
def admin_gerar_qr_codes():
    """Gerar crachás pré-gerados em lote"""
    if not pode_gerenciar_evento():
        return jsonify({'erro': 'Acesso negado'}), 403
    
    quantidade_cliente = int(request.form.get('quantidade_normal', 0))
    quantidade_vip = int(request.form.get('quantidade_black', 0))
    quantidade_funcionario = int(request.form.get('quantidade_funcionario', 0))
    
    total = quantidade_cliente + quantidade_vip + quantidade_funcionario
    
    if total < 1:
        return jsonify({'erro': 'Você deve gerar pelo menos 1 crachá pré-gerado'}), 400
    
    if total > 1000:
        return jsonify({'erro': 'Total de crachás pré-gerados não pode exceder 1000 por vez'}), 400
    
    if quantidade_cliente < 0 or quantidade_vip < 0 or quantidade_funcionario < 0:
        return jsonify({'erro': 'Quantidades não podem ser negativas'}), 400
    
    try:
        qr_codes_gerados = []
        
        evento = obter_evento_atual()
        if not evento:
            return jsonify({'erro': 'Nenhum evento selecionado.'}), 400

        # Cliente / participante
        for _ in range(quantidade_cliente):
            qr_code_id = str(uuid.uuid4())
            qr_pre_gerado = QRCodigoPreGerado(qr_code_id=qr_code_id, ativo=False, tipo='cliente', evento_id=evento.id)
            db.session.add(qr_pre_gerado)
            qr_codes_gerados.append(qr_code_id)
        
        # VIP
        for _ in range(quantidade_vip):
            qr_code_id = str(uuid.uuid4())
            qr_pre_gerado = QRCodigoPreGerado(qr_code_id=qr_code_id, ativo=False, tipo='vip', evento_id=evento.id)
            db.session.add(qr_pre_gerado)
            qr_codes_gerados.append(qr_code_id)

        # Funcionário / staff
        for _ in range(quantidade_funcionario):
            qr_code_id = str(uuid.uuid4())
            qr_pre_gerado = QRCodigoPreGerado(qr_code_id=qr_code_id, ativo=False, tipo='funcionario', evento_id=evento.id)
            db.session.add(qr_pre_gerado)
            qr_codes_gerados.append(qr_code_id)
        
        db.session.commit()
        
        mensagem = f'{total} crachá(s) pré-gerado(s) criado(s) com sucesso!'
        return jsonify({
            'sucesso': True,
            'mensagem': mensagem,
            'quantidade': total,
            'quantidade_cliente': quantidade_cliente,
            'quantidade_vip': quantidade_vip,
            'quantidade_funcionario': quantidade_funcionario,
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'erro': f'Erro ao gerar crachás pré-gerados: {str(e)}'}), 500


@app.route('/admin/qr-code/<qr_code_id>/imprimir')
@login_required
def admin_imprimir_qr_code(qr_code_id):
    """Imprimir crachá pré-gerado (PDF)."""
    if not pode_gerenciar_evento():
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))
    
    qr_pre_gerado = scoped_query(QRCodigoPreGerado).filter_by(qr_code_id=qr_code_id).first()
    if not qr_pre_gerado:
        abort(404)

    evento = obter_evento_atual()
    if not evento:
        flash('Nenhum evento selecionado.', 'warning')
        return redirect(url_for('admin_qr_codes'))

    # Se estiver vinculado, imprime o crachá do cliente; caso contrário, imprime um crachá "em branco" com o QR.
    cliente = qr_pre_gerado.cliente if (qr_pre_gerado.ativo and qr_pre_gerado.cliente) else None
    if not cliente:
        cliente = SimpleNamespace(
            nome='',
            nome_no_cracha=None,
            tipo_cracha=(qr_pre_gerado.tipo or 'cliente'),
            qr_code_id=qr_pre_gerado.qr_code_id,
        )

    pdf_buffer = gerar_pdf_cracha(cliente, evento)
    nome_arquivo = f'cracha_{qr_pre_gerado.qr_code_id[:8].upper()}.pdf'
    download = (request.args.get('download') or '0').strip()
    as_attachment = download not in {'0', 'false', 'no'}
    return send_file(
        pdf_buffer,
        mimetype='application/pdf',
        as_attachment=as_attachment,
        download_name=nome_arquivo,
    )


@app.route('/admin/crachas/imprimir/<qr_code_id>')
@login_required
def admin_imprimir_cracha(qr_code_id):
    """Rota nova. Compatível com a impressão de crachá pré-gerado."""
    return admin_imprimir_qr_code(qr_code_id)


@app.route('/admin/qr-codes/imprimir-disponiveis')
@login_required
def admin_imprimir_qr_codes_disponiveis():
    """Imprimir todos os crachás pré-gerados disponíveis em lote (PDF)."""
    if not pode_gerenciar_evento():
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))
    
    qr_codes_disponiveis = scoped_query(QRCodigoPreGerado).filter_by(ativo=False).order_by(QRCodigoPreGerado.data_geracao).all()
    
    if not qr_codes_disponiveis:
        flash('Não há crachás pré-gerados disponíveis para imprimir!', 'warning')
        return redirect(url_for('admin_qr_codes'))

    evento = obter_evento_atual()
    if not evento:
        flash('Nenhum evento selecionado.', 'warning')
        return redirect(url_for('admin_qr_codes'))

    clientes_fake = [
        SimpleNamespace(
            nome='',
            nome_no_cracha=None,
            tipo_cracha=(qr_pre_gerado.tipo or 'cliente'),
            qr_code_id=qr_pre_gerado.qr_code_id,
        )
        for qr_pre_gerado in qr_codes_disponiveis
    ]

    pdf_buffer = gerar_pdf_crachas_lote(
        clientes_fake,
        evento,
        por_pagina=4,
        mirror_back=False,
        incluir_guias=True,
    )
    nome_arquivo = f'crachas_pre_gerados_disponiveis_evento_{evento.id}.pdf'
    download = (request.args.get('download') or '0').strip()
    as_attachment = download not in {'0', 'false', 'no'}
    return send_file(
        pdf_buffer,
        mimetype='application/pdf',
        as_attachment=as_attachment,
        download_name=nome_arquivo,
    )


@app.route('/admin/crachas/imprimir-disponiveis')
@login_required
def admin_imprimir_crachas_disponiveis():
    """Rota nova. Compatível com impressão em lote (disponíveis)."""
    return admin_imprimir_qr_codes_disponiveis()


@app.route('/admin/qr-codes/imprimir-selecionados')
@login_required
def admin_imprimir_qr_codes_selecionados():
    """Imprimir crachás pré-gerados selecionados (PDF)."""
    if not pode_gerenciar_evento():
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))
    
    # Obter IDs dos QR codes selecionados
    ids_str = request.args.get('ids', '')
    if not ids_str:
        flash('Nenhum QR code selecionado!', 'warning')
        return redirect(url_for('admin_qr_codes'))
    
    ids = ids_str.split(',')
    
    # Buscar QR codes
    qr_codes_selecionados = scoped_query(QRCodigoPreGerado).filter(
        QRCodigoPreGerado.qr_code_id.in_(ids)
    ).order_by(QRCodigoPreGerado.data_geracao).all()
    
    if not qr_codes_selecionados:
        flash('Nenhum crachá pré-gerado encontrado!', 'warning')
        return redirect(url_for('admin_qr_codes'))

    evento = obter_evento_atual()
    if not evento:
        flash('Nenhum evento selecionado.', 'warning')
        return redirect(url_for('admin_qr_codes'))

    clientes_fake = [
        SimpleNamespace(
            nome='',
            nome_no_cracha=None,
            tipo_cracha=(qr_pre_gerado.tipo or 'cliente'),
            qr_code_id=qr_pre_gerado.qr_code_id,
        )
        for qr_pre_gerado in qr_codes_selecionados
    ]

    pdf_buffer = gerar_pdf_crachas_lote(
        clientes_fake,
        evento,
        por_pagina=4,
        mirror_back=False,
        incluir_guias=True,
    )
    nome_arquivo = f'crachas_pre_gerados_selecionados_evento_{evento.id}.pdf'
    download = (request.args.get('download') or '0').strip()
    as_attachment = download not in {'0', 'false', 'no'}
    return send_file(
        pdf_buffer,
        mimetype='application/pdf',
        as_attachment=as_attachment,
        download_name=nome_arquivo,
    )


@app.route('/admin/crachas/imprimir-selecionados')
@login_required
def admin_imprimir_crachas_selecionados():
    """Rota nova. Compatível com impressão em lote (selecionados)."""
    return admin_imprimir_qr_codes_selecionados()


@app.route('/admin/crachas/lote', methods=['GET', 'POST'])
@login_required
def admin_crachas_lote():
    """Impressão de crachás em lote (clientes selecionados) em PDF pronto para A4/duplex."""
    if not pode_gerenciar_evento():
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))

    evento = obter_evento_atual()
    if not evento:
        flash('Nenhum evento selecionado.', 'warning')
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        ids = request.form.getlist('cliente_ids')
        mirror_back = bool(request.form.get('mirror_back'))
        incluir_guias = bool(request.form.get('incluir_guias', '1'))

        if not ids:
            flash('Selecione pelo menos 1 cliente para gerar o PDF.', 'warning')
            return redirect(url_for('admin_crachas_lote'))

        clientes = (
            scoped_query(Cliente)
            .filter(Cliente.ativo.is_(True), Cliente.id.in_(ids))
            .order_by(Cliente.nome.asc())
            .all()
        )

        if not clientes:
            flash('Nenhum cliente encontrado para os IDs selecionados.', 'warning')
            return redirect(url_for('admin_crachas_lote'))

        pdf_buffer = gerar_pdf_crachas_lote(
            clientes,
            evento,
            por_pagina=4,
            mirror_back=mirror_back,
            incluir_guias=incluir_guias,
        )
        nome_arquivo = f'crachas_lote_evento_{evento.id}.pdf'
        return send_file(
            pdf_buffer,
            mimetype='application/pdf',
            as_attachment=True,
            download_name=nome_arquivo,
        )

    # GET: tela de seleção
    tipo = (request.args.get('tipo') or '').strip().lower()
    q = (request.args.get('q') or '').strip()

    qs = scoped_query(Cliente).filter_by(ativo=True)
    if tipo in {'cliente', 'funcionario', 'vip'}:
        qs = qs.filter(Cliente.tipo_cracha == tipo)
    if q:
        qs = qs.filter(Cliente.nome.ilike(f'%{q}%'))

    clientes = qs.order_by(Cliente.nome.asc()).all()

    contadores = {
        'total': scoped_query(Cliente).filter_by(ativo=True).count(),
        'cliente': scoped_query(Cliente).filter_by(ativo=True, tipo_cracha='cliente').count(),
        'funcionario': scoped_query(Cliente).filter_by(ativo=True, tipo_cracha='funcionario').count(),
        'vip': scoped_query(Cliente).filter_by(ativo=True, tipo_cracha='vip').count(),
    }

    return render_template(
        'admin_crachas_lote.html',
        clientes=clientes,
        contadores=contadores,
        filtro_tipo=tipo,
        filtro_q=q,
        evento_atual=evento,
    )


@app.route('/admin/qr-code/<qr_code_id>/desvincular', methods=['POST'])
@login_required
def admin_desvincular_qr_code(qr_code_id):
    """Desvincular QR code de um cliente"""
    if not pode_gerenciar_evento():
        return jsonify({'erro': 'Acesso negado'}), 403
    
    qr_pre_gerado = scoped_query(QRCodigoPreGerado).filter_by(qr_code_id=qr_code_id).first()
    if not qr_pre_gerado:
        abort(404)
    
    if not qr_pre_gerado.ativo:
        return jsonify({'erro': 'QR code já está disponível'}), 400
    
    cliente = qr_pre_gerado.cliente
    if not cliente:
        return jsonify({'erro': 'Cliente não encontrado'}), 404
    
    try:
        nome_cliente = cliente.nome
        
        # Deletar o cliente
        db.session.delete(cliente)
        
        # Desvincular QR code
        qr_pre_gerado.ativo = False
        qr_pre_gerado.cliente_id = None
        qr_pre_gerado.data_ativacao = None
        
        db.session.commit()
        
        return jsonify({
            'sucesso': True,
            'mensagem': f'Cliente {nome_cliente} e QR code desvinculados com sucesso!'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'erro': f'Erro ao desvincular QR code: {str(e)}'}), 500


@app.route('/admin/qr-code/<qr_code_id>/transferir', methods=['POST'])
@login_required
def admin_transferir_qr_code(qr_code_id):
    """Transferir cliente de um QR code para outro"""
    if not pode_gerenciar_evento():
        return jsonify({'erro': 'Acesso negado'}), 403
    
    qr_origem = scoped_query(QRCodigoPreGerado).filter_by(qr_code_id=qr_code_id).first()
    if not qr_origem:
        abort(404)
    
    if not qr_origem.ativo or not qr_origem.cliente:
        return jsonify({'erro': 'QR code de origem não está vinculado a um cliente'}), 400
    
    novo_qr_code_id = request.json.get('novo_qr_code_id', '').strip()
    if not novo_qr_code_id:
        return jsonify({'erro': 'Novo QR code é obrigatório'}), 400
    
    qr_destino = scoped_query(QRCodigoPreGerado).filter_by(qr_code_id=novo_qr_code_id).first()
    if not qr_destino:
        return jsonify({'erro': 'QR code de destino não encontrado'}), 404
    
    if qr_destino.ativo:
        return jsonify({'erro': 'QR code de destino já está vinculado a outro cliente'}), 400
    
    cliente = qr_origem.cliente
    
    try:
        # Desvincular do QR origem
        qr_origem.ativo = False
        qr_origem.cliente_id = None
        qr_origem.data_ativacao = None
        
        # Vincular ao QR destino
        qr_destino.ativo = True
        qr_destino.cliente_id = cliente.id
        qr_destino.data_ativacao = datetime.utcnow()
        
        # Atualizar cliente
        cliente.qr_code_id = novo_qr_code_id
        
        db.session.commit()
        
        return jsonify({
            'sucesso': True,
            'mensagem': f'Cliente {cliente.nome} transferido com sucesso!'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'erro': f'Erro ao transferir QR code: {str(e)}'}), 500


@app.route('/admin/dashboard')
@login_required
def admin_dashboard():
    """Dashboard do admin com estatísticas"""
    if not pode_gerenciar_evento():
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))
    
    # Estatísticas gerais
    total_clientes = scoped_query(Cliente).filter_by(ativo=True).count()
    total_barracas = scoped_query(Barraca).filter_by(ativo=True).count()
    total_produtos = scoped_query(Produto).filter_by(ativo=True).count()
    
    evento = obter_evento_atual()
    if not evento:
        flash('Nenhum evento selecionado.', 'danger')
        return redirect(url_for('dashboard'))
    # Total arrecadado (créditos vendidos)
    total_arrecadado = db.session.query(db.func.sum(Credito.valor)).filter(Credito.evento_id == evento.id).scalar() or 0
    
    # Total usado (vendas)
    total_usado = db.session.query(db.func.sum(Venda.valor)).filter(Venda.evento_id == evento.id).scalar() or 0
    
    # Saldo restante (soma dos saldos dos clientes)
    saldo_restante = db.session.query(db.func.sum(Cliente.saldo)).filter(Cliente.evento_id == evento.id).scalar() or 0
    
    # Total de vendas (número de transações = 1 compra do cliente = 1 venda)
    total_vendas = scoped_query(TransacaoVenda).count()
    
    # Vendas por barraca
    vendas_por_barraca = db.session.query(
        Barraca.nome,
        db.func.sum(Venda.valor).label('total')
    ).join(Venda).filter(Barraca.evento_id == evento.id, Venda.evento_id == evento.id).group_by(Barraca.id, Barraca.nome).all()
    
    # Limite de créditos (110% do valor em produtos)
    limite_creditos = obter_limite_creditos()
    
    return render_template('dashboard_admin.html',
                         total_clientes=total_clientes,
                         total_barracas=total_barracas,
                         total_produtos=total_produtos,
                         total_arrecadado=float(total_arrecadado),
                         total_usado=float(total_usado),
                         saldo_restante=float(saldo_restante),
                         total_vendas=total_vendas,
                         vendas_por_barraca=vendas_por_barraca,
                         limite_creditos=limite_creditos)


@app.route('/admin/resetar-creditos', methods=['POST'])
@login_required
def admin_resetar_creditos():
    """Zera o saldo de créditos de todos os clientes (apenas admin)."""
    if not pode_gerenciar_evento():
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))
    try:
        scoped_query(Cliente).update({Cliente.saldo: 0})
        db.session.commit()
        flash('Créditos de todos os clientes foram zerados.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Erro ao resetar créditos: {str(e)}', 'danger')
    return redirect(url_for('admin_dashboard'))


# ==================== PERFIL FINANCEIRO ====================

def financeiro_ou_admin():
    """Verifica se o usuário pode acessar rotas financeiras."""
    if not current_user.is_authenticated:
        return False
    if is_super_admin():
        return True
    # Usuário tipo financeiro sempre acessa a área financeira do seu evento (evita loop ao incorporar)
    if current_user.tipo == 'financeiro':
        return True
    # Admin ou organizador: precisa poder gerenciar o evento
    if current_user.tipo in ('admin', 'organizador'):
        return pode_gerenciar_evento()
    return False


@app.route('/financeiro')
@login_required
def financeiro_dashboard():
    """Dashboard do perfil financeiro."""
    if not financeiro_ou_admin():
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))
    from sqlalchemy import func
    evento = obter_evento_atual()
    if not evento:
        flash('Nenhum evento selecionado.', 'danger')
        return redirect(url_for('dashboard'))
    limite = obter_limite_creditos()
    config = obter_configuracao_festa()
    vendas_por_barraca = db.session.query(
        Barraca.nome,
        db.func.sum(Venda.valor).label('total'),
        db.func.count(Venda.id).label('qtd')
    ).join(Venda).filter(Barraca.evento_id == evento.id, Venda.evento_id == evento.id).group_by(Barraca.id, Barraca.nome).all()
    total_vendas = db.session.query(func.coalesce(func.sum(Venda.valor), 0)).filter(Venda.evento_id == evento.id).scalar() or 0
    total_custo_produtos = db.session.query(
        func.coalesce(func.sum(Produto.preco * Produto.quantidade), 0)
    ).filter(Produto.ativo == True, Produto.evento_id == evento.id).scalar() or 0
    total_custo_fabricacao = db.session.query(
        func.coalesce(func.sum(Produto.custo_fabricacao * Produto.quantidade), 0)
    ).filter(Produto.ativo == True, Produto.evento_id == evento.id).scalar() or 0
    total_creditos_vendidos = db.session.query(func.coalesce(func.sum(Credito.valor), 0)).filter(Credito.evento_id == evento.id).scalar() or 0
    total_entradas_extras = db.session.query(func.coalesce(func.sum(EntradaExtra.valor), 0)).filter(EntradaExtra.evento_id == evento.id).scalar() or 0
    valor_arrecadado = float(total_creditos_vendidos) + float(total_entradas_extras)
    total_despesas = db.session.query(func.coalesce(func.sum(Despesa.valor), 0)).filter(Despesa.pago == True, Despesa.evento_id == evento.id).scalar() or 0
    despesas_pendentes = db.session.query(func.coalesce(func.sum(Despesa.valor), 0)).filter(Despesa.pago == False, Despesa.evento_id == evento.id).scalar() or 0
    ultimas_despesas = scoped_query(Despesa).order_by(Despesa.data_lancamento.desc()).limit(8).all()
    ultimas_entradas = scoped_query(EntradaExtra).order_by(EntradaExtra.data_entrada.desc()).limit(8).all()
    total_despesas_pagas = float(total_despesas)
    total_custo_produto = float(total_custo_fabricacao)
    resultado_evento = valor_arrecadado - total_despesas_pagas - total_custo_produto  # arrecadado − despesas pagas − custo do produto
    return render_template('financeiro_dashboard.html',
        limite_creditos=limite,
        limite_percentual=float(config.limite_credito_percentual or 110),
        vendas_por_barraca=vendas_por_barraca,
        total_vendas=float(total_vendas),
        total_custo_produtos=float(total_custo_produtos),
        total_custo_fabricacao=float(total_custo_fabricacao),
        valor_arrecadado=valor_arrecadado,
        total_creditos_vendidos=float(total_creditos_vendidos),
        total_entradas_extras=float(total_entradas_extras),
        total_despesas_pagas=total_despesas_pagas,
        despesas_pendentes=float(despesas_pendentes),
        resultado_evento=resultado_evento,
        ultimas_despesas=ultimas_despesas,
        ultimas_entradas=ultimas_entradas,
    )


@app.route('/financeiro/limite', methods=['GET', 'POST'])
@login_required
def financeiro_limite():
    """Configurar percentual do limite de crédito."""
    if not financeiro_ou_admin():
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))
    config = obter_configuracao_festa()
    if request.method == 'POST':
        try:
            pct = request.form.get('percentual', '110').strip().replace(',', '.')
            pct_decimal = Decimal(pct)
            if pct_decimal < 100 or pct_decimal > 200:
                flash('O percentual deve estar entre 100 e 200.', 'danger')
                return redirect(url_for('financeiro_limite'))
            config.limite_credito_percentual = pct_decimal
            db.session.commit()
            flash(f'Limite de crédito atualizado para {pct_decimal}% do valor em produtos.', 'success')
            return redirect(url_for('financeiro_dashboard'))
        except Exception as e:
            db.session.rollback()
            flash(f'Erro ao salvar: {str(e)}', 'danger')
    limite_creditos = obter_limite_creditos()
    return render_template('financeiro_limite.html', config=config, limite_creditos=limite_creditos)


@app.route('/financeiro/despesas')
@login_required
def financeiro_despesas():
    """Listar despesas e contas a pagar."""
    if not financeiro_ou_admin():
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))
    despesas = scoped_query(Despesa).order_by(Despesa.data_vencimento.asc().nullslast(), Despesa.data_lancamento.desc()).all()
    return render_template('financeiro_despesas.html', despesas=despesas)


@app.route('/financeiro/despesa/nova', methods=['POST'])
@login_required
def financeiro_despesa_nova():
    """Lançar despesa ou conta a pagar (formulário HTML)."""
    if not financeiro_ou_admin():
        return jsonify({'erro': 'Acesso negado'}), 403
    try:
        descricao = (request.form.get('descricao') or '').strip()
        valor_str = (request.form.get('valor') or '0').replace(',', '.')
        tipo = (request.form.get('tipo') or 'despesa').strip() or 'despesa'
        if tipo not in ('despesa', 'conta_a_pagar'):
            tipo = 'despesa'
        vencimento = request.form.get('data_vencimento')
        observacao = (request.form.get('observacao') or '').strip() or None
        if not descricao:
            flash('Descrição é obrigatória.', 'danger')
            return redirect(url_for('financeiro_despesas'))
        valor = Decimal(valor_str)
        if valor <= 0:
            flash('Valor deve ser maior que zero.', 'danger')
            return redirect(url_for('financeiro_despesas'))
        evento = obter_evento_atual()
        if not evento:
            flash('Nenhum evento selecionado.', 'danger')
            return redirect(url_for('financeiro_despesas'))
        d = Despesa(
            descricao=descricao,
            valor=valor,
            tipo=tipo,
            usuario_id=current_user.id,
            observacao=observacao,
            evento_id=evento.id,
        )
        if vencimento:
            try:
                from datetime import datetime as dt
                d.data_vencimento = dt.strptime(vencimento[:10], '%Y-%m-%d').date()
            except Exception:
                pass
        db.session.add(d)
        db.session.commit()
        flash('Despesa registrada com sucesso.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Erro ao registrar: {str(e)}', 'danger')
    return redirect(url_for('financeiro_despesas'))


@app.route('/financeiro/despesa/<int:despesa_id>/pagar', methods=['POST'])
@login_required
def financeiro_despesa_pagar(despesa_id):
    """Marcar despesa como paga."""
    if not financeiro_ou_admin():
        return jsonify({'erro': 'Acesso negado'}), 403
    d = get_scoped_or_404(Despesa, despesa_id)
    d.pago = True
    d.data_pagamento = datetime.utcnow()
    db.session.commit()
    flash('Despesa marcada como paga.', 'success')
    return redirect(url_for('financeiro_despesas'))


@app.route('/financeiro/entradas')
@login_required
def financeiro_entradas():
    """Listar entradas extras (patrocínio, doação)."""
    if not financeiro_ou_admin():
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))
    entradas = scoped_query(EntradaExtra).order_by(EntradaExtra.data_entrada.desc()).all()
    return render_template('financeiro_entradas.html', entradas=entradas)


@app.route('/financeiro/entrada/nova', methods=['POST'])
@login_required
def financeiro_entrada_nova():
    """Lançar entrada extra (patrocínio, doação) — formulário HTML."""
    if not financeiro_ou_admin():
        return jsonify({'erro': 'Acesso negado'}), 403
    try:
        descricao = (request.form.get('descricao') or '').strip()
        valor_str = (request.form.get('valor') or '0').replace(',', '.')
        tipo = (request.form.get('tipo') or 'doacao').strip() or 'doacao'
        if tipo not in ('patrocinio', 'doacao', 'outro'):
            tipo = 'doacao'
        observacao = (request.form.get('observacao') or '').strip() or None
        if not descricao:
            flash('Descrição é obrigatória.', 'danger')
            return redirect(url_for('financeiro_entradas'))
        valor = Decimal(valor_str)
        if valor <= 0:
            flash('Valor deve ser maior que zero.', 'danger')
            return redirect(url_for('financeiro_entradas'))
        evento = obter_evento_atual()
        if not evento:
            flash('Nenhum evento selecionado.', 'danger')
            return redirect(url_for('financeiro_entradas'))
        e = EntradaExtra(
            descricao=descricao,
            valor=valor,
            tipo=tipo,
            usuario_id=current_user.id,
            observacao=observacao,
            evento_id=evento.id,
        )
        db.session.add(e)
        db.session.commit()
        flash('Entrada registrada com sucesso. Ela entra no valor arrecadado e não compõe o limite de crédito.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Erro ao registrar: {str(e)}', 'danger')
    return redirect(url_for('financeiro_entradas'))


@app.route('/financeiro/vendas')
@login_required
def financeiro_vendas():
    """Visão de vendas por barraca (somente leitura)."""
    if not financeiro_ou_admin():
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))
    from sqlalchemy import func
    evento = obter_evento_atual()
    if not evento:
        flash('Nenhum evento selecionado.', 'danger')
        return redirect(url_for('financeiro_dashboard'))
    vendas_por_barraca = db.session.query(
        Barraca.nome,
        db.func.sum(Venda.valor).label('total'),
        db.func.count(distinct(Venda.transacao_id)).label('qtd')
    ).join(Venda).filter(Barraca.evento_id == evento.id, Venda.evento_id == evento.id).group_by(Barraca.id, Barraca.nome).all()
    vendas_recentes = scoped_query(Venda).order_by(Venda.data_hora.desc()).limit(100).all()
    return render_template('financeiro_vendas.html',
        vendas_por_barraca=vendas_por_barraca,
        vendas_recentes=vendas_recentes,
    )


@app.route('/admin/barracas')
@login_required
def admin_barracas():
    """Gerenciamento de barracas"""
    if not pode_gerenciar_evento():
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))
    
    # Mostrar todas as barracas (ativas e inativas)
    barracas = scoped_query(Barraca).order_by(Barraca.ativo.desc(), Barraca.nome).all()
    return render_template('admin_barracas.html', barracas=barracas)


@app.route('/admin/barraca/nova', methods=['GET', 'POST'])
@login_required
def admin_nova_barraca():
    """Cadastro de nova barraca"""
    if not pode_gerenciar_evento():
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        nome = request.form.get('nome', '').strip()
        
        if not nome:
            flash('Nome é obrigatório!', 'danger')
            return render_template('admin_nova_barraca.html')
        
        evento = obter_evento_atual()
        if not evento:
            flash('Nenhum evento selecionado.', 'danger')
            return redirect(url_for('admin_barracas'))
        barraca = Barraca(nome=nome, evento_id=evento.id)
        
        try:
            db.session.add(barraca)
            db.session.commit()
            flash(f'Barraca {nome} cadastrada com sucesso!', 'success')
            return redirect(url_for('admin_barracas'))
        except Exception as e:
            db.session.rollback()
            flash('Erro ao cadastrar barraca!', 'danger')
    
    return render_template('admin_nova_barraca.html')


@app.route('/admin/barraca/<int:barraca_id>/editar', methods=['GET', 'POST'])
@login_required
def admin_editar_barraca(barraca_id):
    """Editar barraca"""
    if not pode_gerenciar_evento():
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))
    
    barraca = get_scoped_or_404(Barraca, barraca_id)
    
    if request.method == 'POST':
        nome = request.form.get('nome', '').strip()
        
        if not nome:
            flash('Nome é obrigatório!', 'danger')
            return render_template('admin_editar_barraca.html', barraca=barraca)
        
        try:
            barraca.nome = nome
            db.session.commit()
            flash(f'Barraca {nome} atualizada com sucesso!', 'success')
            return redirect(url_for('admin_barracas'))
        except Exception as e:
            db.session.rollback()
            flash('Erro ao atualizar barraca!', 'danger')
    
    return render_template('admin_editar_barraca.html', barraca=barraca)


@app.route('/admin/barraca/<int:barraca_id>/toggle', methods=['POST'])
@login_required
def admin_toggle_barraca(barraca_id):
    """Ativar/desativar barraca"""
    if not pode_gerenciar_evento():
        return jsonify({'erro': 'Acesso negado'}), 403
    
    barraca = get_scoped_or_404(Barraca, barraca_id)
    
    try:
        barraca.ativo = not barraca.ativo
        db.session.commit()
        
        return jsonify({
            'sucesso': True,
            'ativo': barraca.ativo,
            'mensagem': 'Barraca ' + ('ativada' if barraca.ativo else 'desativada') + ' com sucesso!'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'erro': 'Erro ao atualizar barraca'}), 500


@app.route('/admin/barraca/<int:barraca_id>/excluir', methods=['POST'])
@login_required
def admin_excluir_barraca(barraca_id):
    """Excluir barraca"""
    if not pode_gerenciar_evento():
        return jsonify({'erro': 'Acesso negado'}), 403
    
    barraca = db.session.get(Barraca, barraca_id)
    if not barraca:
        return jsonify({'erro': 'Barraca não encontrada'}), 404
    
    # Verificar se há produtos ou vendas associadas
    produtos_count = scoped_query(Produto).filter_by(barraca_id=barraca_id).count()
    vendas_count = scoped_query(Venda).filter_by(barraca_id=barraca_id).count()
    usuarios_count = barraca.usuarios.count()
    
    if produtos_count > 0 or vendas_count > 0 or usuarios_count > 0:
        return jsonify({
            'erro': 'Não é possível excluir esta barraca pois possui produtos, vendas ou usuários associados. Desative-a ao invés de excluir.',
            'produtos': produtos_count,
            'vendas': vendas_count,
            'usuarios': usuarios_count
        }), 400
    
    try:
        db.session.delete(barraca)
        db.session.commit()
        
        return jsonify({
            'sucesso': True,
            'mensagem': 'Barraca excluída com sucesso!'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'erro': f'Erro ao excluir barraca: {str(e)}'}), 500


@app.route('/admin/barraca/<int:barraca_id>/produtos', methods=['GET', 'POST'])
@login_required
def admin_produtos_barraca(barraca_id):
    """Gerenciamento de produtos da barraca"""
    if not pode_gerenciar_evento():
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))
    
    barraca = get_scoped_or_404(Barraca, barraca_id)
    
    if request.method == 'POST':
        nome = request.form.get('nome', '').strip()
        preco = request.form.get('preco', '0').replace(',', '.')
        quantidade = int(request.form.get('quantidade', 0))
        custo_fabricacao = request.form.get('custo_fabricacao', '0').replace(',', '.')
        
        if not nome or not preco:
            flash('Nome e preço são obrigatórios!', 'danger')
            return render_template('admin_produtos_barraca.html', barraca=barraca)
        
        if quantidade < 0:
            flash('Quantidade não pode ser negativa!', 'danger')
            return render_template('admin_produtos_barraca.html', barraca=barraca)
        
        try:
            preco_decimal = Decimal(preco)
            custo_decimal = Decimal(custo_fabricacao) if custo_fabricacao else Decimal('0')
            if custo_decimal < 0:
                flash('Custo do produto não pode ser negativo!', 'danger')
                return render_template('admin_produtos_barraca.html', barraca=barraca)
            produto = Produto(nome=nome, preco=preco_decimal, quantidade=quantidade, custo_fabricacao=custo_decimal, barraca_id=barraca.id, evento_id=barraca.evento_id)
            db.session.add(produto)
            db.session.commit()
            flash('Produto cadastrado com sucesso!', 'success')
            return redirect(url_for('admin_produtos_barraca', barraca_id=barraca.id))
        except Exception as e:
            db.session.rollback()
            flash('Erro ao cadastrar produto!', 'danger')
    
    produtos = scoped_query(Produto).filter_by(barraca_id=barraca.id).order_by(Produto.nome).all()
    return render_template('admin_produtos_barraca.html', barraca=barraca, produtos=produtos)


@app.route('/admin/produto/<int:produto_id>/editar', methods=['POST'])
@login_required
def admin_editar_produto(produto_id):
    """API para editar produto (admin)"""
    if not pode_gerenciar_evento():
        return jsonify({'erro': 'Acesso negado'}), 403
    
    produto = db.session.get(Produto, produto_id)
    if not produto:
        return jsonify({'erro': 'Produto não encontrado'}), 404
    
    data = request.get_json()
    nome = data.get('nome', '').strip()
    preco = data.get('preco', '0').replace(',', '.')
    quantidade = int(data.get('quantidade', 0))
    custo_fabricacao = data.get('custo_fabricacao', '0').replace(',', '.')
    
    if not nome or not preco:
        return jsonify({'erro': 'Nome e preço são obrigatórios'}), 400
    
    if quantidade < 0:
        return jsonify({'erro': 'Quantidade não pode ser negativa'}), 400
    
    try:
        preco_decimal = Decimal(preco)
        if preco_decimal <= 0:
            return jsonify({'erro': 'Preço deve ser maior que zero'}), 400
        custo_decimal = Decimal(custo_fabricacao) if custo_fabricacao else Decimal('0')
        if custo_decimal < 0:
            return jsonify({'erro': 'Custo do produto não pode ser negativo'}), 400
        
        # Guardar quantidade anterior para notificações
        quantidade_anterior = produto.quantidade
        
        produto.nome = nome
        produto.preco = preco_decimal
        produto.quantidade = quantidade
        produto.custo_fabricacao = custo_decimal
        
        # Verificar e criar notificações de estoque
        criar_notificacao_estoque(produto, produto.barraca, quantidade_anterior, quantidade)
        
        db.session.commit()
        
        return jsonify({
            'sucesso': True,
            'mensagem': 'Produto atualizado com sucesso!'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'erro': f'Erro ao atualizar produto: {str(e)}'}), 500


@app.route('/admin/produto/<int:produto_id>/toggle', methods=['POST'])
@login_required
def admin_toggle_produto(produto_id):
    """API para ativar/desativar produto (admin)"""
    if not pode_gerenciar_evento():
        return jsonify({'erro': 'Acesso negado'}), 403
    
    produto = db.session.get(Produto, produto_id)
    if not produto:
        return jsonify({'erro': 'Produto não encontrado'}), 404
    
    try:
        produto.ativo = not produto.ativo
        db.session.commit()
        
        return jsonify({
            'sucesso': True,
            'ativo': produto.ativo,
            'mensagem': 'Produto ' + ('ativado' if produto.ativo else 'desativado') + ' com sucesso!'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'erro': 'Erro ao atualizar produto'}), 500


@app.route('/admin/produto/<int:produto_id>/excluir', methods=['POST'])
@login_required
def admin_excluir_produto(produto_id):
    """API para excluir produto (admin)"""
    if not pode_gerenciar_evento():
        return jsonify({'erro': 'Acesso negado'}), 403
    
    produto = db.session.get(Produto, produto_id)
    if not produto:
        return jsonify({'erro': 'Produto não encontrado'}), 404
    
    # Verificar se há vendas associadas
    vendas_count = scoped_query(Venda).filter_by(produto_id=produto.id).count()
    if vendas_count > 0:
        return jsonify({
            'erro': f'Não é possível excluir este produto. Existem {vendas_count} venda(s) associada(s).'
        }), 400
    
    try:
        db.session.delete(produto)
        db.session.commit()
        
        return jsonify({
            'sucesso': True,
            'mensagem': 'Produto excluído com sucesso!'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'erro': f'Erro ao excluir produto: {str(e)}'}), 500


def _obter_dados_relatorios():
    """Monta todos os dados necessários para a página de relatórios (admin e financeiro)."""
    evento = obter_evento_atual()
    if not evento:
        return None
    total_clientes = scoped_query(Cliente).filter_by(ativo=True).count()
    total_barracas = scoped_query(Barraca).filter_by(ativo=True).count()
    total_produtos = scoped_query(Produto).filter_by(ativo=True).count()
    total_arrecadado = db.session.query(db.func.sum(Credito.valor)).filter(Credito.evento_id == evento.id).scalar() or 0
    total_usado = db.session.query(db.func.sum(Venda.valor)).filter(Venda.evento_id == evento.id).scalar() or 0
    saldo_restante = db.session.query(db.func.sum(Cliente.saldo)).filter(Cliente.evento_id == evento.id).scalar() or 0
    total_vendas = scoped_query(TransacaoVenda).count()
    vendas_por_barraca_raw = db.session.query(
        Barraca.nome,
        db.func.sum(Venda.valor).label('total'),
        db.func.count(distinct(Venda.transacao_id)).label('quantidade')
    ).join(Venda).filter(Barraca.evento_id == evento.id, Venda.evento_id == evento.id).group_by(Barraca.id, Barraca.nome).order_by(db.func.sum(Venda.valor).desc()).all()
    vendas_por_barraca = [(nome, float(total), quantidade) for nome, total, quantidade in vendas_por_barraca_raw]
    top_produtos_raw = db.session.query(
        Produto.nome,
        Barraca.nome.label('barraca'),
        db.func.sum(Venda.valor).label('total'),
        db.func.sum(Venda.quantidade).label('quantidade_vendida')
    ).select_from(Venda).join(Produto).join(Barraca).filter(Venda.evento_id == evento.id, Produto.evento_id == evento.id, Barraca.evento_id == evento.id).group_by(Produto.id, Produto.nome, Barraca.nome).order_by(db.func.sum(Venda.valor).desc()).limit(10).all()
    top_produtos = [
        {'nome': p.nome, 'barraca': p.barraca, 'total': float(p.total), 'quantidade_vendida': int(p.quantidade_vendida) if p.quantidade_vendida else 0}
        for p in top_produtos_raw
    ]
    data_limite = datetime.now() - timedelta(days=7)
    vendas_por_dia_raw = db.session.query(
        db.func.date(Venda.data_hora).label('data'),
        db.func.sum(Venda.valor).label('total'),
        db.func.count(distinct(Venda.transacao_id)).label('quantidade')
    ).filter(Venda.evento_id == evento.id, Venda.data_hora >= data_limite).group_by(db.func.date(Venda.data_hora)).order_by(db.func.date(Venda.data_hora)).all()
    vendas_por_dia = []
    for v in vendas_por_dia_raw:
        data_str = str(v.data) if v.data else None
        data_formatada = 'N/A'
        if data_str:
            try:
                data_obj = datetime.strptime(data_str, '%Y-%m-%d')
                data_formatada = data_obj.strftime('%d/%m/%Y')
            except Exception:
                data_formatada = data_str
        vendas_por_dia.append({'data': data_formatada, 'total': float(v.total), 'quantidade': int(v.quantidade)})
    top_clientes_raw = db.session.query(
        Cliente.nome,
        db.func.sum(Venda.valor).label('total_gasto'),
        db.func.count(distinct(Venda.transacao_id)).label('quantidade_compras'),
        Cliente.saldo
    ).select_from(Venda).join(Cliente).filter(Venda.evento_id == evento.id, Cliente.evento_id == evento.id).group_by(Cliente.id, Cliente.nome, Cliente.saldo).order_by(db.func.sum(Venda.valor).desc()).limit(10).all()
    top_clientes = [
        {'nome': c.nome, 'total_gasto': float(c.total_gasto), 'quantidade_compras': int(c.quantidade_compras), 'saldo': float(c.saldo)}
        for c in top_clientes_raw
    ]
    total_creditos_vendidos = scoped_query(Credito).count()
    clientes_com_saldo = scoped_query(Cliente).filter(Cliente.saldo > 0).count()
    clientes_sem_saldo = scoped_query(Cliente).filter(Cliente.saldo == 0).count()
    media_venda = (float(total_usado) / total_vendas) if total_vendas else 0
    produto_mais_caro = None
    venda_mais_cara = scoped_query(Venda).order_by(Venda.valor.desc()).first()
    if venda_mais_cara:
        produto_mais_caro = {'nome': venda_mais_cara.produto.nome, 'valor': float(venda_mais_cara.valor), 'data_hora': venda_mais_cara.data_hora}
    barracas_detalhadas = []
    todas_barracas = scoped_query(Barraca).filter_by(ativo=True).order_by(Barraca.nome).all()
    for barraca in todas_barracas:
        total_vendas_barraca = db.session.query(db.func.sum(Venda.valor)).filter_by(barraca_id=barraca.id, evento_id=evento.id).scalar() or 0
        quantidade_vendas_barraca = scoped_query(TransacaoVenda).filter_by(barraca_id=barraca.id).count()
        clientes_unicos = db.session.query(db.func.count(db.func.distinct(Venda.cliente_id))).filter_by(barraca_id=barraca.id, evento_id=evento.id).scalar() or 0
        total_produtos_b = scoped_query(Produto).filter_by(barraca_id=barraca.id, ativo=True).count()
        produtos_com_estoque = scoped_query(Produto).filter_by(barraca_id=barraca.id, ativo=True).filter(Produto.quantidade > 0).count()
        produtos_sem_estoque = scoped_query(Produto).filter_by(barraca_id=barraca.id, ativo=True).filter(Produto.quantidade == 0).count()
        ticket_medio = float(total_vendas_barraca) / quantidade_vendas_barraca if quantidade_vendas_barraca > 0 else 0
        top_produtos_barraca_raw = db.session.query(
            Produto.nome,
            db.func.sum(Venda.valor).label('total'),
            db.func.sum(Venda.quantidade).label('quantidade_vendida')
        ).select_from(Venda).join(Produto).filter(Venda.barraca_id == barraca.id, Venda.evento_id == evento.id).group_by(Produto.id, Produto.nome).order_by(db.func.sum(Venda.valor).desc()).limit(5).all()
        top_produtos_barraca = [
            {'nome': p.nome, 'total': float(p.total), 'quantidade_vendida': int(p.quantidade_vendida) if p.quantidade_vendida else 0}
            for p in top_produtos_barraca_raw
        ]
        vendas_por_dia_barraca_raw = db.session.query(
            db.func.date(Venda.data_hora).label('data'),
            db.func.sum(Venda.valor).label('total'),
            db.func.count(distinct(Venda.transacao_id)).label('quantidade')
        ).filter(Venda.barraca_id == barraca.id, Venda.evento_id == evento.id, Venda.data_hora >= data_limite).group_by(db.func.date(Venda.data_hora)).order_by(db.func.date(Venda.data_hora)).all()
        vendas_por_dia_barraca = []
        for v in vendas_por_dia_barraca_raw:
            data_str = str(v.data) if v.data else None
            data_formatada = 'N/A'
            if data_str:
                try:
                    data_obj = datetime.strptime(data_str, '%Y-%m-%d')
                    data_formatada = data_obj.strftime('%d/%m/%Y')
                except Exception:
                    data_formatada = data_str
            vendas_por_dia_barraca.append({'data': data_formatada, 'total': float(v.total), 'quantidade': int(v.quantidade)})
        barracas_detalhadas.append({
            'barraca': barraca,
            'total_vendas': float(total_vendas_barraca),
            'quantidade_vendas': quantidade_vendas_barraca,
            'clientes_unicos': clientes_unicos,
            'total_produtos': total_produtos_b,
            'produtos_com_estoque': produtos_com_estoque,
            'produtos_sem_estoque': produtos_sem_estoque,
            'ticket_medio': ticket_medio,
            'top_produtos': top_produtos_barraca,
            'vendas_por_dia': vendas_por_dia_barraca
        })
    return {
        'total_clientes': total_clientes,
        'total_barracas': total_barracas,
        'total_produtos': total_produtos,
        'total_arrecadado': float(total_arrecadado),
        'total_usado': float(total_usado),
        'saldo_restante': float(saldo_restante),
        'total_vendas': total_vendas,
        'vendas_por_barraca': vendas_por_barraca,
        'top_produtos': top_produtos,
        'vendas_por_dia': vendas_por_dia,
        'top_clientes': top_clientes,
        'total_creditos_vendidos': total_creditos_vendidos,
        'clientes_com_saldo': clientes_com_saldo,
        'clientes_sem_saldo': clientes_sem_saldo,
        'media_venda': float(media_venda),
        'produto_mais_caro': produto_mais_caro,
        'barracas_detalhadas': barracas_detalhadas,
    }


@app.route('/admin/relatorios')
@login_required
def admin_relatorios():
    """Relatórios incorporados ao dashboard; redireciona para lá."""
    if not pode_gerenciar_evento():
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))
    return redirect(url_for('dashboard') + '#relatorios')


@app.route('/financeiro/relatorios')
@login_required
def financeiro_relatorios():
    """Página de relatórios (perfil financeiro)."""
    if not financeiro_ou_admin():
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))
    dados = _obter_dados_relatorios()
    if dados is None:
        flash('Nenhum evento selecionado.', 'danger')
        return redirect(url_for('financeiro_dashboard'))
    dados['relatorios_financeiro'] = True
    return render_template('admin_relatorios.html', **dados)


@app.route('/admin/usuarios')
@login_required
def admin_usuarios():
    """Gerenciamento de usuários"""
    if not pode_gerenciar_evento():
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))
    
    # Carregar usuários ordenados por tipo (admin, caixa, barraca) e depois por nome
    # Usar CASE para ordenar: admin=1, caixa=2, barraca=3
    from sqlalchemy import case
    tipo_ordem = case(
        (Usuario.tipo == 'admin', 1),
        (Usuario.tipo == 'caixa', 2),
        (Usuario.tipo == 'barraca', 3),
        (Usuario.tipo == 'financeiro', 4),
        else_=5
    )
    usuarios = scoped_query(Usuario).order_by(tipo_ordem, Usuario.nome).all()
    # Garantir que as barracas sejam carregadas
    for usuario in usuarios:
        if usuario.tipo == 'barraca':
            _ = usuario.barracas.all()  # Forçar carregamento
    return render_template('admin_usuarios.html', usuarios=usuarios)


@app.route('/admin/incorporar/<int:usuario_id>')
@login_required
def admin_incorporar_usuario(usuario_id):
    """Administrador/organizador entra na visão de outro usuário do evento (incorporar)."""
    if not pode_gerenciar_evento():
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))
    # Só pode incorporar se não estiver já incorporando (evitar encadeamento)
    if session.get('_impersonation_original_user_id'):
        flash('Saia da visão atual antes de entrar como outro usuário.', 'warning')
        return redirect(url_for('admin_usuarios'))
    usuario_alvo = scoped_query(Usuario).filter_by(id=usuario_id).first()
    if not usuario_alvo:
        flash('Usuário não encontrado ou não pertence a este evento.', 'danger')
        return redirect(url_for('admin_usuarios'))
    if usuario_alvo.id == current_user.id:
        flash('Você já está logado como este usuário.', 'info')
        return redirect(url_for('admin_usuarios'))
    session.permanent = True  # evita perder o estado de incorporação quando a sessão expira
    session['_impersonation_original_user_id'] = current_user.id
    login_user(usuario_alvo)
    flash(f'Você está vendo a tela como {usuario_alvo.nome}. Use "Voltar à minha visão" para retornar.', 'info')
    return redirect(url_for('dashboard'))


@app.route('/admin/sair-incorporacao')
@login_required
def admin_sair_incorporacao():
    """Volta à visão do administrador (sai da incorporação)."""
    original_id = session.pop('_impersonation_original_user_id', None)
    if not original_id:
        return redirect(url_for('dashboard'))
    original = db.session.get(Usuario, original_id)
    if not original:
        return redirect(url_for('dashboard'))
    login_user(original)
    flash('Você voltou à sua visão de administrador.', 'success')
    return redirect(url_for('dashboard'))


@app.route('/api/usuario/<int:usuario_id>/historico')
@login_required
def api_usuario_historico(usuario_id):
    """API para buscar histórico de atividades do usuário"""
    if not pode_gerenciar_evento():
        return jsonify({'erro': 'Acesso negado'}), 403
    
    usuario = db.session.get(Usuario, usuario_id)
    if not usuario:
        return jsonify({'erro': 'Usuário não encontrado'}), 404
    
    try:
        dados = {
            'usuario': {
                'id': usuario.id,
                'nome': usuario.nome,
                'email': usuario.email,
                'tipo': usuario.tipo
            },
            'recargas': [],
            'clientes_cadastrados': [],
            'vendas': []
        }
        
        if usuario.tipo == 'caixa':
            # Buscar recargas de crédito realizadas por este caixa
            creditos = scoped_query(Credito).filter_by(usuario_id=usuario.id).order_by(Credito.data_hora.desc()).limit(100).all()
            for credito in creditos:
                dados['recargas'].append({
                    'id': credito.id,
                    'data_hora': credito.data_hora.strftime('%d/%m/%Y %H:%M'),
                    'cliente_nome': credito.cliente.nome if credito.cliente else '—',
                    'cliente_id': credito.cliente_id,
                    'valor': float(credito.valor)
                })
            
            # Buscar clientes cadastrados (aproximação: clientes criados no mesmo período das recargas)
            # Como não temos usuario_id em Cliente, vamos usar uma aproximação baseada nas recargas
            cliente_ids = [c.cliente_id for c in creditos]
            if cliente_ids:
                clientes = scoped_query(Cliente).filter(Cliente.id.in_(cliente_ids)).order_by(Cliente.data_criacao.desc()).all()
                for cliente in clientes:
                    dados['clientes_cadastrados'].append({
                        'id': cliente.id,
                        'nome': cliente.nome,
                        'data_criacao': cliente.data_criacao.strftime('%d/%m/%Y %H:%M') if cliente.data_criacao else '—',
                        'saldo': float(cliente.saldo),
                        'qr_code_id': cliente.qr_code_id
                    })
        
        elif usuario.tipo == 'barraca':
            # Buscar vendas realizadas por este atendente de barraca
            vendas = scoped_query(Venda).filter_by(usuario_id=usuario.id).order_by(Venda.data_hora.desc()).limit(100).all()
            for venda in vendas:
                dados['vendas'].append({
                    'id': venda.id,
                    'data_hora': venda.data_hora.strftime('%d/%m/%Y %H:%M'),
                    'cliente_nome': venda.cliente.nome if venda.cliente else '—',
                    'cliente_id': venda.cliente_id,
                    'barraca_nome': venda.barraca.nome if venda.barraca else '—',
                    'produto_nome': venda.produto.nome if venda.produto else '—',
                    'quantidade': venda.quantidade,
                    'valor': float(venda.valor)
                })
        
        return jsonify(dados)
    except Exception as e:
        return jsonify({'erro': f'Erro ao buscar histórico: {str(e)}'}), 500


@app.route('/admin/usuario/novo', methods=['GET', 'POST'])
@login_required
def admin_novo_usuario():
    """Cadastro de novo usuário"""
    if not pode_gerenciar_evento():
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))
    
    # Buscar todas as barracas (agora pode ter múltiplos usuários)
    barracas_todas = scoped_query(Barraca).filter_by(ativo=True).order_by(Barraca.nome).all()
    
    if request.method == 'POST':
        nome = request.form.get('nome', '').strip()
        email = request.form.get('email', '').strip()
        senha = request.form.get('senha', '').strip()
        tipo = request.form.get('tipo', '').strip()
        barraca_id = request.form.get('barraca_id', '').strip()
        
        if not nome or not email or not senha or not tipo:
            flash('Todos os campos são obrigatórios!', 'danger')
            return render_template('admin_novo_usuario.html', 
                                 barracas_todas=barracas_todas)
        
        if tipo not in ['admin', 'caixa', 'barraca', 'financeiro']:
            flash('Tipo de usuário inválido!', 'danger')
            return render_template('admin_novo_usuario.html',
                                 barracas_todas=barracas_todas)
        
        # Se for barraca, verificar se barraca foi selecionada
        barracas_selecionadas = []
        if tipo == 'barraca':
            barraca_ids = request.form.getlist('barraca_id')  # Permite múltiplas seleções
            if not barraca_ids:
                flash('Selecione pelo menos uma barraca para o usuário!', 'danger')
                return render_template('admin_novo_usuario.html',
                                     barracas_todas=barracas_todas)
            
            for barraca_id_str in barraca_ids:
                try:
                    barraca = db.session.get(Barraca, int(barraca_id_str))
                    if not barraca:
                        flash(f'Barraca ID {barraca_id_str} não encontrada!', 'danger')
                        return render_template('admin_novo_usuario.html',
                                             barracas_todas=barracas_todas)
                    barracas_selecionadas.append(barraca)
                except ValueError:
                    flash(f'ID de barraca inválido: {barraca_id_str}', 'danger')
                    return render_template('admin_novo_usuario.html',
                                         barracas_todas=barracas_todas)
        
        # Verificar se email já existe
        if Usuario.query.filter_by(email=email).first():
            flash('Email já cadastrado!', 'danger')
            return render_template('admin_novo_usuario.html',
                                 barracas_todas=barracas_todas)
        
        evento = obter_evento_atual()
        if not evento:
            flash('Nenhum evento selecionado.', 'danger')
            return redirect(url_for('admin_usuarios'))
        # Usuários vinculados ao evento têm por padrão o mesmo plano do administrador do evento
        plano_evento = get_plano_do_evento(evento)
        plano_id = plano_evento.id if plano_evento else None
        try:
            usuario = Usuario(
                nome=nome,
                email=email,
                senha_hash=generate_password_hash(senha),
                tipo=tipo,
                evento_id=evento.id,
                plano_id=plano_id
            )
            if plano_id:
                usuario.plano_ativo_em = datetime.utcnow()
            db.session.add(usuario)
            db.session.flush()  # Para obter o ID do usuário
            
            # Se for barraca, associar às barracas selecionadas (usando relação many-to-many)
            if tipo == 'barraca' and barracas_selecionadas:
                for barraca in barracas_selecionadas:
                    usuario.barracas.append(barraca)
            
            db.session.commit()
            flash(f'Usuário {nome} cadastrado com sucesso!', 'success')
            return redirect(url_for('admin_usuarios'))
        except Exception as e:
            db.session.rollback()
            flash(f'Erro ao cadastrar usuário: {str(e)}', 'danger')
    
    return render_template('admin_novo_usuario.html',
                         barracas_todas=barracas_todas)


@app.route('/admin/usuario/<int:usuario_id>/editar', methods=['GET', 'POST'])
@login_required
def admin_editar_usuario(usuario_id):
    """Editar usuário"""
    if not pode_gerenciar_evento():
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))
    
    usuario = get_scoped_or_404(Usuario, usuario_id)
    
    # Buscar todas as barracas
    barracas_todas = scoped_query(Barraca).filter_by(ativo=True).order_by(Barraca.nome).all()
    # Buscar barracas do usuário (usando relação many-to-many)
    barracas_usuario = usuario.barracas.all()
    barracas_usuario_ids = [b.id for b in barracas_usuario]
    
    if request.method == 'POST':
        nome = request.form.get('nome', '').strip()
        email = request.form.get('email', '').strip()
        senha = request.form.get('senha', '').strip()
        tipo = request.form.get('tipo', '').strip()
        ativo = request.form.get('ativo') == 'on'
        
        if not nome or not email or not tipo:
            flash('Nome, email e tipo são obrigatórios!', 'danger')
            return render_template('admin_editar_usuario.html',
                                 usuario=usuario,
                                 barracas_todas=barracas_todas,
                                 barracas_usuario_ids=barracas_usuario_ids)
        
        if tipo not in ['admin', 'caixa', 'barraca', 'financeiro']:
            flash('Tipo de usuário inválido!', 'danger')
            return render_template('admin_editar_usuario.html',
                                 usuario=usuario,
                                 barracas_todas=barracas_todas,
                                 barracas_usuario_ids=barracas_usuario_ids)
        
        # Verificar se email já existe (exceto o próprio usuário)
        outro_usuario = Usuario.query.filter_by(email=email).first()
        if outro_usuario and outro_usuario.id != usuario.id:
            flash('Email já cadastrado para outro usuário!', 'danger')
            return render_template('admin_editar_usuario.html',
                                 usuario=usuario,
                                 barracas_todas=barracas_todas,
                                 barracas_usuario_ids=barracas_usuario_ids)
        
        try:
            # Atualizar dados básicos
            usuario.nome = nome
            usuario.email = email
            usuario.tipo = tipo
            usuario.ativo = ativo
            # Manter usuário do evento sempre com o mesmo plano do administrador do evento
            if usuario.evento_id:
                plano_evento = get_plano_do_evento(usuario.evento)
                if plano_evento:
                    usuario.plano_id = plano_evento.id
                    usuario.plano_ativo_em = datetime.utcnow()
            
            # Atualizar senha se fornecida
            if senha:
                usuario.senha_hash = generate_password_hash(senha)
            
            # Se for barraca, atualizar barracas associadas (usando relação many-to-many)
            if tipo == 'barraca':
                barraca_ids = [int(bid) for bid in request.form.getlist('barraca_id')]
                
                # Remover associações não selecionadas
                barracas_atuais = usuario.barracas.all()
                barracas_para_remover = [b for b in barracas_atuais if b.id not in barraca_ids]
                for barraca in barracas_para_remover:
                    usuario.barracas.remove(barraca)
                
                # Adicionar novas associações (permite múltiplos usuários por barraca)
                barracas_atuais_ids = [b.id for b in barracas_atuais]
                barracas_para_adicionar = [bid for bid in barraca_ids if bid not in barracas_atuais_ids]
                for barraca_id in barracas_para_adicionar:
                    barraca = db.session.get(Barraca, barraca_id)
                    if barraca:
                        usuario.barracas.append(barraca)
            else:
                # Se mudou de barraca para outro tipo, remover todas as associações
                barracas_atuais = usuario.barracas.all()
                for barraca in barracas_atuais:
                    usuario.barracas.remove(barraca)
            
            db.session.commit()
            flash(f'Usuário {nome} atualizado com sucesso!', 'success')
            return redirect(url_for('admin_usuarios'))
        except Exception as e:
            db.session.rollback()
            flash(f'Erro ao atualizar usuário: {str(e)}', 'danger')
    
    return render_template('admin_editar_usuario.html',
                         usuario=usuario,
                         barracas_todas=barracas_todas,
                         barracas_usuario_ids=barracas_usuario_ids)


@app.route('/admin/usuario/<int:usuario_id>/toggle', methods=['POST'])
@login_required
def admin_toggle_usuario(usuario_id):
    """Ativar/Desativar usuário"""
    if not pode_gerenciar_evento():
        return jsonify({'erro': 'Acesso negado'}), 403
    
    usuario = db.session.get(Usuario, usuario_id)
    if not usuario:
        return jsonify({'erro': 'Usuário não encontrado'}), 404
    
    # Não permitir desativar a si mesmo
    if usuario.id == current_user.id:
        return jsonify({'erro': 'Você não pode desativar a si mesmo'}), 400
    
    try:
        usuario.ativo = not usuario.ativo
        db.session.commit()
        acao = 'ativado' if usuario.ativo else 'desativado'
        return jsonify({
            'sucesso': True,
            'mensagem': f'Usuário {acao} com sucesso!',
            'ativo': usuario.ativo
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'erro': 'Erro ao atualizar usuário'}), 500


@app.route('/admin/usuario/<int:usuario_id>/excluir', methods=['POST'])
@login_required
def admin_excluir_usuario(usuario_id):
    """Excluir usuário"""
    if not pode_gerenciar_evento():
        return jsonify({'erro': 'Acesso negado'}), 403
    
    usuario = db.session.get(Usuario, usuario_id)
    if not usuario:
        return jsonify({'erro': 'Usuário não encontrado'}), 404
    
    # Não permitir excluir a si mesmo
    if usuario.id == current_user.id:
        return jsonify({'erro': 'Você não pode excluir a si mesmo'}), 400
    
    try:
        # Remover associações de barracas (usando relação many-to-many)
        barracas_atuais = list(usuario.barracas.all())
        for barraca in barracas_atuais:
            usuario.barracas.remove(barraca)
        
        # Excluir usuário
        db.session.delete(usuario)
        db.session.commit()
        return jsonify({
            'sucesso': True,
            'mensagem': 'Usuário excluído com sucesso!'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'erro': f'Erro ao excluir usuário: {str(e)}'}), 500


@app.route('/admin/relatorio/exportar')
@login_required
def admin_exportar_relatorio():
    """Exporta relatório em Excel (admin e financeiro)."""
    if not (financeiro_ou_admin()):
        flash('Acesso negado!', 'danger')
        return redirect(url_for('dashboard'))
    
    # Buscar todas as vendas
    vendas = scoped_query(Venda).order_by(Venda.data_hora.desc()).all()
    
    # Preparar dados
    dados = []
    for venda in vendas:
        dados.append({
            'Data/Hora': venda.data_hora.strftime('%d/%m/%Y %H:%M:%S'),
            'Cliente': venda.cliente.nome,
            'Barraca': venda.barraca.nome,
            'Produto': venda.produto.nome,
            'Quantidade': venda.quantidade,
            'Valor Unitário': float(venda.produto.preco),
            'Valor Total': float(venda.valor)
        })
    
    # Criar DataFrame
    df = pd.DataFrame(dados)
    
    # Criar arquivo Excel em memória
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name='Vendas', index=False)
        
        # Adicionar resumo (escopo do evento atual)
        evento = obter_evento_atual()
        if evento:
            total_c = db.session.query(db.func.sum(Credito.valor)).filter(Credito.evento_id == evento.id).scalar() or 0
            total_v = db.session.query(db.func.sum(Venda.valor)).filter(Venda.evento_id == evento.id).scalar() or 0
            total_cl = db.session.query(db.func.sum(Cliente.saldo)).filter(Cliente.evento_id == evento.id).scalar() or 0
            qtd_tv = scoped_query(TransacaoVenda).count()
        else:
            total_c = total_v = total_cl = 0
            qtd_tv = 0
        resumo = {
            'Métrica': ['Total Arrecadado (Créditos)', 'Total Usado (Vendas)', 'Saldo Restante', 'Total de Vendas'],
            'Valor': [float(total_c), float(total_v), float(total_cl), qtd_tv]
        }
        df_resumo = pd.DataFrame(resumo)
        df_resumo.to_excel(writer, sheet_name='Resumo', index=False)
    
    output.seek(0)
    
    return send_file(
        output,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name=f'relatorio_festa_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
    )


# ==================== INICIALIZAÇÃO ====================

def seed_planos():
    """Cria planos iniciais (Starter, Pro, Enterprise) se a tabela estiver vazia."""
    if Plano.query.first():
        return
    planos = [
        Plano(nome='Starter', descricao='Ideal para começar', preco=0, max_eventos=1, max_crachas=100, max_usuarios=5, destaque=False, ativo=True),
        Plano(nome='Pro', descricao='Para eventos maiores', preco=Decimal('49.00'), max_eventos=5, max_crachas=500, max_usuarios=20, destaque=True, ativo=True),
        Plano(nome='Enterprise', descricao='Ilimitado e suporte prioritário', preco=Decimal('149.00'), max_eventos=999, max_crachas=99999, max_usuarios=999, destaque=False, ativo=True),
    ]
    for p in planos:
        db.session.add(p)
    db.session.commit()
    print("✅ Planos criados: Starter, Pro, Enterprise")


def criar_usuario_admin():
    """Cria usuário admin inicial se não existir"""
    admin = Usuario.query.filter_by(email='admin@myeventhub.com').first()
    if not admin:
        admin = Usuario(
            nome='Administrador',
            email='admin@myeventhub.com',
            tipo='admin'
        )
        admin.set_senha('admin123')
        db.session.add(admin)
        db.session.commit()
        print("✅ Usuário admin criado: admin@myeventhub.com / admin123")


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        seed_planos()
        criar_usuario_admin()
    
    print("\n" + "="*50)
    print("🎉 MyEventHub iniciado!")
    print("="*50)
    print("📱 Acesse: http://127.0.0.1:5000")
    print("👤 Login admin padrão: admin@myeventhub.com / admin123")
    print("="*50 + "\n")
    
    app.run(debug=True, host='0.0.0.0', port=5000)

