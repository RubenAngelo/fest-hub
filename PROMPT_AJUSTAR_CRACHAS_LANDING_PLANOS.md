# 🎯 MISSÃO: Landing Page + Planos + Navbar + Polish Visual

## 👤 SEU PAPEL
Você é um desenvolvedor full-stack sênior especializado em produtos SaaS, UX/UI e atenção a detalhes. Sua missão é criar uma landing page profissional, implementar seleção de planos e eliminar todos os bugs visuais do sistema.

## 📊 SITUAÇÃO ATUAL

Sistema MyEventHub funcionando, com as seguintes pendências:

### ❌ Pendências

- Landing page ausente ou incompleta
- Sem fluxo de planos após cadastro
- Navbar sem atalhos rápidos
- Logo com miniatura e nome escrito
- Bugs visuais espalhados pelo sistema

---

## 🎯 PARTE 1: LANDING PAGE PROFISSIONAL

### Rota

**`/`** → Se não logado, mostra landing page
**`/`** → Se logado, redireciona para dashboard

### Estrutura da Página

#### Seção 1: Hero (Topo)
```
┌─────────────────────────────────────────────────┐
│  [Logo MyEventHub]                [Entrar]       │  ← Navbar simples
├─────────────────────────────────────────────────┤
│                                                 │
│   Gerencie créditos digitais do seu evento     │
│   com QR Codes e Crachás profissionais         │
│                                                 │
│   Sem fichas físicas. Controle total.           │
│   Do cadastro ao relatório, tudo em um lugar.  │
│                                                 │
│   ┌─────────────────┐  ┌───────────────────┐   │
│   │ Criar conta      │  │  Já tenho conta   │   │  ← CTA duplo
│   └─────────────────┘  └───────────────────┘   │
│                                                 │
└─────────────────────────────────────────────────┘
```

#### Seção 2: Benefícios (Como Funciona)
```
┌───────────────┐  ┌───────────────┐  ┌───────────────┐
│  🎫 Crachás   │  │  💳 Créditos  │  │  📊 Relatórios│
│  Profissionais│  │  Digitais     │  │  em Tempo Real│
│               │  │               │  │               │
│  Gere e       │  │  Sem dinheiro │  │  Veja tudo    │
│  imprima      │  │  físico.      │  │  acontecendo  │
│  crachás VIP, │  │  Créditos por │  │  ao vivo.     │
│  Funcionário  │  │  QR Code.     │  │  Barracas,    │
│  e Cliente.   │  │               │  │  vendas, etc. │
└───────────────┘  └───────────────┘  └───────────────┘
```

#### Seção 3: Como Funciona (3 Passos)
```
1️⃣ Crie seu evento
   Configure nome, barracas e produtos

2️⃣ Gere os crachás
   Imprima crachás com QR codes únicos

3️⃣ Gerencie no dia
   Ative crachás, venda créditos, acompanhe
```

#### Seção 4: CTA Central (Meio da Página)
```
┌─────────────────────────────────────────────┐
│  Pronto para modernizar seu evento?         │
│                                             │
│  ┌──────────────────┐  ┌────────────────┐  │
│  │  Criar conta     │  │ Já tenho conta │  │
│  └──────────────────┘  └────────────────┘  │
└─────────────────────────────────────────────┘
```

#### Seção 5: Depoimentos / Prova Social (opcional)
- Cards simples com frases de impacto
- Ou métricas: "X eventos gerenciados", "Y crachás impressos"

#### Seção 6: CTA Final (Rodapé)
```
┌─────────────────────────────────────────────┐
│  Comece hoje. Grátis para testar.           │
│                                             │
│  ┌──────────────────┐  ┌────────────────┐  │
│  │  Criar conta     │  │ Já tenho conta │  │
│  └──────────────────┘  └────────────────┘  │
│                                             │
│  Footer: Links, contato, copyright          │
└─────────────────────────────────────────────┘
```

### Design

- Verde MyEventHub como cor primária
- Layout clean, espaçamento generoso
- Mobile-first e responsiva
- Animações suaves no scroll (AOS ou CSS puro)
- Imagens/ícones do Bootstrap Icons
- Sem imagens externas (usar SVGs ou ícones)

---

## 🎯 PARTE 2: FLUXO DE PLANOS (PÓS-CADASTRO)

### Regra de Negócio

```
Usuário se cadastra → Redireciona para /planos → DEVE escolher plano → Acessa sistema
```

**Se não escolheu plano:**
- Middleware bloqueia acesso ao sistema
- Redireciona para `/planos` com mensagem
- Exceções: logout, /planos, /login, /cadastro, rotas estáticas

### Modelo de Dados

**Tabela `planos`:**

```python
class Plano(db.Model):
    __tablename__ = 'planos'

    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(50), nullable=False)       # 'Starter', 'Pro', 'Enterprise'
    descricao = db.Column(db.Text)
    preco = db.Column(db.Numeric(10, 2), default=0)       # 0 = gratuito
    max_eventos = db.Column(db.Integer, default=1)
    max_crachas = db.Column(db.Integer, default=100)
    max_usuarios = db.Column(db.Integer, default=5)
    destaque = db.Column(db.Boolean, default=False)       # Plano recomendado
    ativo = db.Column(db.Boolean, default=True)
```

**Campo em `Usuario`:**

```python
plano_id = db.Column(db.Integer, db.ForeignKey('planos.id'), nullable=True)
plano = db.relationship('Plano')
plano_ativo_em = db.Column(db.DateTime, nullable=True)
```

### Página de Planos (`/planos`)

**Layout:**

```
┌──────────────────────────────────────────────────────┐
│  Escolha seu plano                                   │
│  Comece grátis, expanda conforme crescer             │
├──────────────┬───────────────┬───────────────────────┤
│  STARTER     │     PRO       │     ENTERPRISE        │
│  Grátis      │   R$ 49/mês   │    R$ 149/mês         │
│              │   ⭐ Popular  │                       │
│ 1 evento     │ 5 eventos     │ Ilimitado             │
│ 100 crachás  │ 500 crachás   │ Crachás ilimitados    │
│ 5 usuários   │ 20 usuários   │ Usuários ilimitados   │
│              │               │ Suporte prioritário   │
│ [Escolher]   │ [Escolher]    │ [Escolher]            │
└──────────────┴───────────────┴───────────────────────┘
```

**Notas:**
- MVP: Todos os planos são "gratuitos" (não há cobrança real ainda)
- Planos servem para limitar uso e preparar para monetização futura
- Ao escolher, vincula `plano_id` ao usuário e redireciona para dashboard

**Lógica:**

```python
@app.route('/planos', methods=['GET', 'POST'])
@login_required
def planos():
    planos_disponiveis = Plano.query.filter_by(ativo=True).order_by(Plano.preco).all()

    if request.method == 'POST':
        plano_id = request.form.get('plano_id')
        plano = Plano.query.get(plano_id)

        if not plano:
            flash('Plano inválido!', 'danger')
            return redirect(url_for('planos'))

        current_user.plano_id = plano.id
        current_user.plano_ativo_em = datetime.utcnow()
        db.session.commit()

        flash(f'Plano {plano.nome} ativado!', 'success')
        return redirect(url_for('dashboard'))

    return render_template('planos.html', planos=planos_disponiveis)
```

**Middleware de verificação:**

```python
@app.before_request
def verificar_plano():
    rotas_livres = ['login', 'logout', 'cadastro', 'planos', 'static',
                    'index', 'serve_logo', 'landing']

    if current_user.is_authenticated:
        if current_user.tipo not in ['super_admin']:
            if not current_user.plano_id:
                if request.endpoint not in rotas_livres:
                    flash('Escolha um plano para continuar!', 'warning')
                    return redirect(url_for('planos'))
```

---

## 🎯 PARTE 3: NAVBAR COM AÇÕES RÁPIDAS

### Nova Navbar

**Estrutura:**

```
┌─────────────────────────────────────────────────────────────────────┐
│  [Logo]   Dashboard  Barracas  Caixa    [+ Crachá] [+ Cliente]  👤  │
└─────────────────────────────────────────────────────────────────────┘
```

**Ações rápidas por tipo de usuário:**

**Admin/Organizador:**
```html
<div class="navbar-nav ms-auto">

    <a href="{{ url_for('admin_gerar_crachas_lote') }}"
       class="btn btn-outline-light btn-sm me-2">
        <i class="bi bi-person-badge"></i>
        <span class="d-none d-md-inline">Gerar Crachás</span>
    </a>

    <a href="{{ url_for('caixa_novo_cliente') }}"
       class="btn btn-light btn-sm me-2">
        <i class="bi bi-person-plus"></i>
        <span class="d-none d-md-inline">Novo Cliente</span>
    </a>

    <div class="dropdown">
        <button class="btn btn-outline-light btn-sm dropdown-toggle">
            <i class="bi bi-person-circle"></i>
            {{ current_user.nome }}
        </button>
        <ul class="dropdown-menu dropdown-menu-end">
            <li><a href="{{ url_for('meu_perfil') }}">Meu Perfil</a></li>
            <li><a href="{{ url_for('planos') }}">Meu Plano</a></li>
            <li><hr class="dropdown-divider"></li>
            <li><a href="{{ url_for('logout') }}">Sair</a></li>
        </ul>
    </div>
</div>
```

**Caixa:**
```html
<a href="{{ url_for('caixa_ativar_cracha') }}" class="btn btn-light btn-sm me-2">
    <i class="bi bi-qr-code-scan"></i> Ativar Crachá
</a>
<a href="{{ url_for('caixa_novo_cliente') }}" class="btn btn-outline-light btn-sm me-2">
    <i class="bi bi-person-plus"></i> Novo Cliente
</a>
```

**Regras:**
- Mobile: Mostrar só ícones (sem texto)
- Desktop: Mostrar ícone + texto
- Tooltip no hover (mobile)

---

## 🎯 PARTE 4: AJUSTE DA LOGO NA NAVBAR

### Problema

- Logo atual: miniatura + texto "MyEventHub"
- A logo JÁ contém o nome — não precisa de texto ao lado

### Solução

**Antes:**
```html
<a class="navbar-brand" href="...">
    <img src="miniatura-festhub.png" height="32"> MyEventHub
</a>
```

**Depois:**
```html
<a class="navbar-brand" href="...">
    <img src="{{ url_for('serve_logo', filename='myeventhub_logo.png') }}"
         alt="MyEventHub"
         style="height: 40px; width: auto;">
</a>
```

**Regras:**
- Usar `myeventhub_logo.png` (logo completa, não miniatura)
- Sem texto ao lado
- Altura: 36-44px
- Versão branca: `myeventhub_logo_branco.png` (se navbar escura)

**Verificar em:**
- `base.html` (navbar principal)
- `login.html` (logo de acesso)
- Qualquer template com logo

---

## 🎯 PARTE 5: CAÇA AOS BUGS VISUAIS

### Estratégia

Percorra CADA tela do sistema como usuário real e identifique todos os problemas visuais.

### Checklist de Telas

**Autenticação:**
- [ ] Login: layout, campos, botão, logo, responsivo
- [ ] Cadastro: formulário, validações, mensagens de erro
- [ ] Planos: cards alinhados, botões, responsivo

**Dashboard:**
- [ ] Cards de métricas alinhados
- [ ] Gráficos (se houver) renderizando
- [ ] Responsivo em mobile

**Caixa:**
- [ ] Lista de clientes: tabela responsiva
- [ ] Novo cliente: campos, validações
- [ ] Adicionar crédito: valor, feedback
- [ ] Ativar crachá: form limpo

**Admin:**
- [ ] Lista de barracas
- [ ] Criar/editar barraca
- [ ] Lista de produtos
- [ ] Criar/editar produto
- [ ] Lista de usuários
- [ ] Criar usuário
- [ ] Gerar crachás: form, feedback
- [ ] Imprimir crachás: layout de impressão

**Financeiro:**
- [ ] Dashboard financeiro
- [ ] Despesas
- [ ] Entradas extras

**Barraca:**
- [ ] Dashboard da barraca
- [ ] Fazer venda
- [ ] Histórico

**Crachás:**
- [ ] Visualizar crachá: frente e verso
- [ ] Imprimir crachá: página limpa
- [ ] Impressão em lote: grid correto

### Bugs Comuns para Procurar

**Layout:**
- Elementos saindo da tela
- Overflow horizontal
- Padding/margin inconsistentes
- Cards com alturas diferentes
- Tabelas não responsivas

**Tipografia:**
- Textos cortados (text-overflow)
- Fontes inconsistentes
- Tamanhos de texto errados em mobile

**Cores:**
- Botões com cor errada
- Texto com contraste insuficiente
- Elementos sem hover state
- Links sem estilo

**Formulários:**
- Labels desalinhados
- Campos sem placeholder
- Mensagens de erro sem estilo
- Botão submit sem loading state

**Navbar:**
- Menu mobile não fecha ao clicar fora
- Links quebrados
- Dropdown não fecha
- Logo deformada em diferentes tamanhos

**Modais:**
- Não fecha ao clicar fora
- Conteúdo vaza para fora
- Botões desalinhados

**Impressão:**
- QR code cortado
- Crachás com tamanho errado
- Elementos desnecessários aparecendo

**Mobile (< 768px):**
- Botões pequenos demais (< 44px)
- Texto pequeno demais (< 14px)
- Tabelas com scroll visível

---

## ✅ CRITÉRIOS DE SUCESSO

### Landing Page
- [ ] Página acessível sem login em `/`
- [ ] 3 CTAs (topo, meio, final)
- [ ] Cada CTA tem: "Criar conta" e "Já tenho conta"
- [ ] Design profissional e responsivo
- [ ] Seção de benefícios clara
- [ ] Como funciona em 3 passos

### Planos
- [ ] Página `/planos` com 3 opções
- [ ] Usuário sem plano não acessa o sistema
- [ ] Ao escolher plano, acessa normalmente
- [ ] Super_admin ignora verificação de plano

### Navbar
- [ ] Ações rápidas visíveis (Gerar Crachás, Novo Cliente, etc)
- [ ] Logo correta: `myeventhub_logo.png` sem texto
- [ ] Mobile: só ícones; Desktop: ícone + texto
- [ ] Dropdown do usuário com opções úteis

### Visual
- [ ] Zero overflow horizontal em qualquer tela
- [ ] Todas as tabelas responsivas
- [ ] Formulários com feedback de erro/sucesso
- [ ] Consistência de cores e tipografia
- [ ] Mobile-friendly em todas as telas
- [ ] Impressão de crachás limpa e sem bugs

---

## ⚠️ CUIDADOS ESPECIAIS

1. **Não quebrar fluxos existentes** ao ativar verificação de plano
2. **Super_admin** nunca deve ser bloqueado por falta de plano
3. **Performance** da landing page: carregar em < 2s
4. **Impressão CSS**: `@media print` deve ocultar navbar, botões, etc.

## 🚀 ABORDAGEM SUGERIDA

### Fase 1: Landing Page (30%)
1. Criar rota `/` pública
2. Estruturar seções (hero, benefícios, como funciona, CTAs)
3. Estilizar com CSS responsivo
4. Testar em mobile e desktop

### Fase 2: Planos (25%)
1. Criar model `Plano` e popular banco
2. Criar página `/planos`
3. Adicionar campo `plano_id` em `Usuario`
4. Implementar middleware de verificação
5. Testar fluxo completo

### Fase 3: Navbar (20%)
1. Substituir logo (sem texto, logo completa)
2. Adicionar botões de ação rápida por tipo
3. Implementar dropdown do usuário
4. Testar responsividade

### Fase 4: Bug Hunt (25%)
1. Percorrer cada tela sistematicamente
2. Listar todos os bugs encontrados
3. Corrigir um por um
4. Verificar em mobile

---

## 🎯 RESULTADO ESPERADO

Após completar:
- ✅ Landing page profissional convertendo visitantes
- ✅ Fluxo de planos bloqueando acesso sem seleção
- ✅ Navbar com ações rápidas e logo correta
- ✅ Sistema visualmente polido e sem bugs

**Comece pela landing page. 🚀**
