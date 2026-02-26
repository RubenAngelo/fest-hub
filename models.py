"""
Modelos de dados para a plataforma MyEventHub
"""
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

db = SQLAlchemy()


# Tabela de associação many-to-many entre Usuario e Barraca
barraca_usuarios = db.Table(
    'barraca_usuarios',
    db.Column('usuario_id', db.Integer, db.ForeignKey('usuarios.id'), primary_key=True),
    db.Column('barraca_id', db.Integer, db.ForeignKey('barracas.id'), primary_key=True)
)


# Tabela de associação many-to-many entre organizadores e eventos
evento_organizadores = db.Table(
    'evento_organizadores',
    db.Column('usuario_id', db.Integer, db.ForeignKey('usuarios.id'), primary_key=True),
    db.Column('evento_id', db.Integer, db.ForeignKey('eventos.id'), primary_key=True)
)


class Evento(db.Model):
    """Evento / Festa (tenant da plataforma MyEventHub)"""
    __tablename__ = 'eventos'

    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(150), nullable=False)
    descricao = db.Column(db.Text, nullable=True)
    slug = db.Column(db.String(100), unique=True, nullable=False)
    dominio = db.Column(db.String(255), unique=True, nullable=True)

    # Branding básico
    cor_primaria = db.Column(db.String(7), nullable=True)   # ex: #10B981
    cor_secundaria = db.Column(db.String(7), nullable=True) # ex: #FFFFFF
    logo_path = db.Column(db.String(255), nullable=True)    # caminho relativo em static

    # Período e status do evento
    data_inicio = db.Column(db.Date, nullable=True)
    data_fim = db.Column(db.Date, nullable=True)
    ativo = db.Column(db.Boolean, default=True)
    is_default = db.Column(db.Boolean, default=False)  # Evento padrão (migração dos dados atuais)

    criado_em = db.Column(db.DateTime, default=datetime.utcnow)
    atualizado_em = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Organizadores/donos do evento (usuários tipo "organizador")
    organizadores = db.relationship(
        'Usuario',
        secondary=evento_organizadores,
        backref=db.backref('eventos_organizados', lazy='dynamic'),
        lazy='dynamic'
    )

    def __repr__(self):
        return f'<Evento {self.nome} ({self.slug})>'


class Plano(db.Model):
    """Planos de assinatura (Starter, Pro, Enterprise). MVP: todos gratuitos."""
    __tablename__ = 'planos'

    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(50), nullable=False)
    descricao = db.Column(db.Text)
    preco = db.Column(db.Numeric(10, 2), default=0)
    max_eventos = db.Column(db.Integer, default=1)
    max_crachas = db.Column(db.Integer, default=100)
    max_usuarios = db.Column(db.Integer, default=5)
    destaque = db.Column(db.Boolean, default=False)
    ativo = db.Column(db.Boolean, default=True)


class Usuario(UserMixin, db.Model):
    """Modelo de usuário do sistema"""
    __tablename__ = 'usuarios'
    
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    senha_hash = db.Column(db.String(255), nullable=False)
    tipo = db.Column(db.String(20), nullable=False)  # admin, caixa, barraca, financeiro, super_admin, organizador
    ativo = db.Column(db.Boolean, default=True)
    data_criacao = db.Column(db.DateTime, default=datetime.utcnow)

    # Evento ao qual o usuário pertence (NULL para super_admin)
    evento_id = db.Column(db.Integer, db.ForeignKey('eventos.id'), nullable=True)
    evento = db.relationship('Evento', backref=db.backref('usuarios', lazy=True))
    
    # Plano escolhido (obrigatório para acessar o sistema, exceto super_admin)
    plano_id = db.Column(db.Integer, db.ForeignKey('planos.id'), nullable=True)
    plano = db.relationship('Plano', backref=db.backref('usuarios', lazy=True))
    plano_ativo_em = db.Column(db.DateTime, nullable=True)
    
    # Relacionamento many-to-many com barracas
    barracas = db.relationship('Barraca', secondary=barraca_usuarios, backref=db.backref('usuarios', lazy='dynamic'), lazy='dynamic')
    
    def set_senha(self, senha):
        """Gera hash da senha"""
        self.senha_hash = generate_password_hash(senha)
    
    def check_senha(self, senha):
        """Verifica senha"""
        return check_password_hash(self.senha_hash, senha)
    
    def __repr__(self):
        return f'<Usuario {self.nome}>'


class Cliente(db.Model):
    """Modelo de cliente (pessoa que compra créditos e possui crachá)"""
    __tablename__ = 'clientes'
    
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    saldo = db.Column(db.Numeric(10, 2), default=0.00)
    qr_code_id = db.Column(db.String(50), unique=True, nullable=False)
    data_criacao = db.Column(db.DateTime, default=datetime.utcnow)
    ativo = db.Column(db.Boolean, default=True)

    # Configuração de crachá
    tipo_cracha = db.Column(db.String(20), nullable=False, default='cliente')  # 'cliente', 'funcionario', 'vip'
    nome_no_cracha = db.Column(db.String(100), nullable=True)

    evento_id = db.Column(db.Integer, db.ForeignKey('eventos.id'), nullable=False)
    evento = db.relationship('Evento', backref=db.backref('clientes', lazy=True))
    
    # Relacionamentos
    vendas = db.relationship('Venda', backref='cliente', lazy=True)
    
    def __repr__(self):
        return f'<Cliente {self.nome}>'


class Barraca(db.Model):
    """Modelo de barraca"""
    __tablename__ = 'barracas'
    
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    # Mantém usuario_id para compatibilidade durante migração, mas será removido depois
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=True)
    ativo = db.Column(db.Boolean, default=True)
    data_criacao = db.Column(db.DateTime, default=datetime.utcnow)

    evento_id = db.Column(db.Integer, db.ForeignKey('eventos.id'), nullable=False)
    evento = db.relationship('Evento', backref=db.backref('barracas', lazy=True))
    
    # Relacionamentos
    produtos = db.relationship('Produto', backref='barraca', lazy=True)
    vendas = db.relationship('Venda', backref='barraca', lazy=True)
    
    def __repr__(self):
        return f'<Barraca {self.nome}>'


class Produto(db.Model):
    """Modelo de produto vendido nas barracas"""
    __tablename__ = 'produtos'
    
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    preco = db.Column(db.Numeric(10, 2), nullable=False)
    custo_fabricacao = db.Column(db.Numeric(10, 2), default=0)  # Custo do produto por unidade
    quantidade = db.Column(db.Integer, default=0)  # Estoque disponível
    barraca_id = db.Column(db.Integer, db.ForeignKey('barracas.id'), nullable=False)
    ativo = db.Column(db.Boolean, default=True)
    data_criacao = db.Column(db.DateTime, default=datetime.utcnow)

    evento_id = db.Column(db.Integer, db.ForeignKey('eventos.id'), nullable=False)
    evento = db.relationship('Evento', backref=db.backref('produtos', lazy=True))
    
    # Relacionamentos
    vendas = db.relationship('Venda', backref='produto', lazy=True)
    
    def __repr__(self):
        return f'<Produto {self.nome}>'
    
    def tem_estoque(self, quantidade_solicitada=1):
        """Verifica se há estoque suficiente"""
        return self.quantidade >= quantidade_solicitada


class TransacaoVenda(db.Model):
    """Uma transação de venda = uma compra do cliente (pode ter vários itens)."""
    __tablename__ = 'transacoes_venda'
    id = db.Column(db.Integer, primary_key=True)
    cliente_id = db.Column(db.Integer, db.ForeignKey('clientes.id'), nullable=False)
    barraca_id = db.Column(db.Integer, db.ForeignKey('barracas.id'), nullable=False)
    data_hora = db.Column(db.DateTime, default=datetime.utcnow)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=True)

    evento_id = db.Column(db.Integer, db.ForeignKey('eventos.id'), nullable=False)
    cliente = db.relationship('Cliente', backref='transacoes_venda')
    barraca = db.relationship('Barraca', backref='transacoes_venda')
    usuario = db.relationship('Usuario', backref='transacoes_venda_realizadas', lazy='joined')


class Venda(db.Model):
    """Modelo de venda = um item dentro de uma transação (uma compra pode ter N itens)."""
    __tablename__ = 'vendas'
    
    id = db.Column(db.Integer, primary_key=True)
    transacao_id = db.Column(db.Integer, db.ForeignKey('transacoes_venda.id'), nullable=True)  # NULL = venda antiga (1 item = 1 transação)
    cliente_id = db.Column(db.Integer, db.ForeignKey('clientes.id'), nullable=False)
    barraca_id = db.Column(db.Integer, db.ForeignKey('barracas.id'), nullable=False)
    produto_id = db.Column(db.Integer, db.ForeignKey('produtos.id'), nullable=False)
    valor = db.Column(db.Numeric(10, 2), nullable=False)
    quantidade = db.Column(db.Integer, default=1)
    data_hora = db.Column(db.DateTime, default=datetime.utcnow)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=True)  # Atendente que realizou a venda

    evento_id = db.Column(db.Integer, db.ForeignKey('eventos.id'), nullable=False)
    
    # Relacionamentos
    transacao = db.relationship('TransacaoVenda', backref='itens', foreign_keys=[transacao_id])
    usuario = db.relationship('Usuario', backref='vendas_realizadas', lazy='joined')
    
    def __repr__(self):
        return f'<Venda {self.id}>'


class Credito(db.Model):
    """Modelo para registrar compras de créditos"""
    __tablename__ = 'creditos'
    
    id = db.Column(db.Integer, primary_key=True)
    cliente_id = db.Column(db.Integer, db.ForeignKey('clientes.id'), nullable=False)
    valor = db.Column(db.Numeric(10, 2), nullable=False)
    data_hora = db.Column(db.DateTime, default=datetime.utcnow)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=False)

    evento_id = db.Column(db.Integer, db.ForeignKey('eventos.id'), nullable=False)
    
    # Relacionamentos
    cliente = db.relationship('Cliente', backref='creditos')
    usuario = db.relationship('Usuario', backref='creditos_vendidos', lazy='joined')
    
    def __repr__(self):
        return f'<Credito {self.id}>'


class QRCodigoPreGerado(db.Model):
    """Modelo para QR codes/crachás pré-gerados que podem ser ativados."""
    __tablename__ = 'qr_codigos_pre_gerados'
    
    id = db.Column(db.Integer, primary_key=True)
    qr_code_id = db.Column(db.String(50), unique=True, nullable=False)
    ativo = db.Column(db.Boolean, default=False)  # False = disponível, True = já usado
    # Tipo visual do crachá: 'cliente', 'funcionario', 'vip'
    tipo = db.Column(db.String(20), default='cliente')
    cliente_id = db.Column(db.Integer, db.ForeignKey('clientes.id'), nullable=True)
    data_geracao = db.Column(db.DateTime, default=datetime.utcnow)
    data_ativacao = db.Column(db.DateTime, nullable=True)

    evento_id = db.Column(db.Integer, db.ForeignKey('eventos.id'), nullable=False)
    
    # Relacionamento
    cliente = db.relationship('Cliente', backref='qr_code_pre_gerado', uselist=False)
    
    def __repr__(self):
        return f'<QRCodigoPreGerado {self.qr_code_id}>'


class NotificacaoEstoque(db.Model):
    """Modelo para notificações de estoque"""
    __tablename__ = 'notificacoes_estoque'
    
    id = db.Column(db.Integer, primary_key=True)
    barraca_id = db.Column(db.Integer, db.ForeignKey('barracas.id'), nullable=False)
    produto_id = db.Column(db.Integer, db.ForeignKey('produtos.id'), nullable=False)
    tipo = db.Column(db.String(20), nullable=False)  # 'estoque_baixo' ou 'estoque_zerado'
    quantidade_anterior = db.Column(db.Integer, nullable=True)  # Quantidade antes da mudança
    quantidade_atual = db.Column(db.Integer, nullable=False)  # Quantidade atual
    lida = db.Column(db.Boolean, default=False)  # Se a notificação foi visualizada
    data_criacao = db.Column(db.DateTime, default=datetime.utcnow)

    evento_id = db.Column(db.Integer, db.ForeignKey('eventos.id'), nullable=False)
    
    # Relacionamentos
    barraca = db.relationship('Barraca', backref='notificacoes_estoque')
    produto = db.relationship('Produto', backref='notificacoes_estoque')
    
    def __repr__(self):
        return f'<NotificacaoEstoque {self.id} - {self.tipo}>'


class ConfiguracaoFesta(db.Model):
    """Configurações da festa (uma única linha: limite % de crédito, etc.)"""
    __tablename__ = 'configuracao_festa'
    
    id = db.Column(db.Integer, primary_key=True)
    limite_credito_percentual = db.Column(db.Numeric(5, 2), default=110)  # ex: 110 = 110%
    data_atualizacao = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    evento_id = db.Column(db.Integer, db.ForeignKey('eventos.id'), nullable=False)
    evento = db.relationship('Evento', backref=db.backref('configuracoes_festa', lazy=True))
    
    def __repr__(self):
        return f'<ConfiguracaoFesta limite={self.limite_credito_percentual}%>'


class Despesa(db.Model):
    """Despesas e contas a pagar da festa"""
    __tablename__ = 'despesas'
    
    id = db.Column(db.Integer, primary_key=True)
    descricao = db.Column(db.String(200), nullable=False)
    valor = db.Column(db.Numeric(10, 2), nullable=False)  # positivo = valor da despesa
    tipo = db.Column(db.String(30), nullable=False)  # 'despesa' ou 'conta_a_pagar'
    data_lancamento = db.Column(db.DateTime, default=datetime.utcnow)
    data_vencimento = db.Column(db.Date, nullable=True)
    pago = db.Column(db.Boolean, default=False)
    data_pagamento = db.Column(db.DateTime, nullable=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=True)
    observacao = db.Column(db.String(500), nullable=True)

    evento_id = db.Column(db.Integer, db.ForeignKey('eventos.id'), nullable=False)
    
    usuario = db.relationship('Usuario', backref='despesas_lancadas', lazy='joined')
    
    def __repr__(self):
        return f'<Despesa {self.descricao} R$ {self.valor}>'


class EntradaExtra(db.Model):
    """Entradas que não fazem parte do limite de crédito: patrocínio, doação, etc."""
    __tablename__ = 'entradas_extras'
    
    id = db.Column(db.Integer, primary_key=True)
    descricao = db.Column(db.String(200), nullable=False)
    valor = db.Column(db.Numeric(10, 2), nullable=False)  # sempre positivo
    tipo = db.Column(db.String(30), nullable=False)  # 'patrocinio', 'doacao', 'outro'
    data_entrada = db.Column(db.DateTime, default=datetime.utcnow)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=True)
    observacao = db.Column(db.String(500), nullable=True)

    evento_id = db.Column(db.Integer, db.ForeignKey('eventos.id'), nullable=False)
    
    usuario = db.relationship('Usuario', backref='entradas_extras_lancadas', lazy='joined')
    
    def __repr__(self):
        return f'<EntradaExtra {self.descricao} R$ {self.valor}>'

