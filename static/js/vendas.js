/**
 * JavaScript para Tela de Vendas da Barraca com Carrinho
 * Sistema melhorado: escaneia o QR code do crachá uma vez e adiciona múltiplos produtos
 */

let stream = null;
let clienteAtual = null;
let carrinho = [];
let scanning = false;

// Elementos do DOM
let video, canvas, ctx, btnIniciarCamera, btnPararCamera, inputImagemCracha;
let areaQRCode, areaVenda, clienteInfo, erroInfo;
let produtosContainer, carrinhoItens, carrinhoResumo, carrinhoCount, carrinhoTotal;
let btnNovaVenda, btnFinalizarVenda;

// Inicializar quando DOM estiver pronto
document.addEventListener('DOMContentLoaded', function() {
    inicializarElementos();
    configurarEventListeners();
});

function inicializarElementos() {
    video = document.getElementById('video');
    canvas = document.getElementById('canvas');
    if (canvas) {
        ctx = canvas.getContext('2d');
    }
    btnIniciarCamera = document.getElementById('btn-iniciar-camera');
    btnPararCamera = document.getElementById('btn-parar-camera');
    areaQRCode = document.getElementById('area-qr-code');
    areaVenda = document.getElementById('area-venda');
    erroInfo = document.getElementById('erro-info');
    produtosContainer = document.getElementById('produtos-container');
    carrinhoItens = document.getElementById('carrinho-itens');
    carrinhoResumo = document.getElementById('carrinho-resumo');
    carrinhoCount = document.getElementById('carrinho-count');
    carrinhoTotal = document.getElementById('carrinho-total');
    btnNovaVenda = document.getElementById('btn-nova-venda');
    btnFinalizarVenda = document.getElementById('btn-finalizar-venda');
    inputImagemCracha = document.getElementById('input-imagem-cracha-venda');
}

function configurarEventListeners() {
    if (btnIniciarCamera) {
        btnIniciarCamera.addEventListener('click', iniciarCamera);
    }
    if (btnPararCamera) {
        btnPararCamera.addEventListener('click', pararCameraECancelar);
    }
    if (inputImagemCracha) {
        inputImagemCracha.addEventListener('change', onImagemCrachaVenda);
    }
    if (btnNovaVenda) {
        btnNovaVenda.addEventListener('click', novaVenda);
    }
    if (btnFinalizarVenda) {
        btnFinalizarVenda.addEventListener('click', finalizarVenda);
    }
    
    // Delegar eventos de adicionar ao carrinho - toda a área do card é clicável
    if (produtosContainer) {
        produtosContainer.addEventListener('click', function(e) {
            // Verificar se clicou no card do produto (não em produtos indisponíveis)
            const card = e.target.closest('.produto-clicavel');
            if (card) {
                const produtoId = parseInt(card.dataset.produtoId);
                if (produtoId && !isNaN(produtoId)) {
                    adicionarAoCarrinho(produtoId);
                }
            }
        });
    }
}

// Iniciar câmera
async function iniciarCamera() {
    console.log('Iniciando câmera...');
    
    if (!video || !canvas || !ctx) {
        console.error('Elementos de vídeo não encontrados!');
        mostrarModal('Erro', 'Elementos de vídeo não encontrados. Recarregue a página.', 'danger');
        return;
    }
    
    try {
        console.log('Solicitando acesso à câmera...');
        stream = await navigator.mediaDevices.getUserMedia({
            video: { facingMode: 'environment' }
        });
        
        console.log('Câmera acessada com sucesso!');
        video.srcObject = stream;
        await video.play();
        
        if (btnIniciarCamera) {
            btnIniciarCamera.style.display = 'none';
        }
        if (btnPararCamera) {
            btnPararCamera.style.display = 'inline-block';
        }
        
        scanning = true;
        clienteAtual = null;
        
        setTimeout(() => {
            scanQRCode();
        }, 500);
    } catch (error) {
        console.error('Erro ao acessar câmera:', error);
        let mensagem = 'Não foi possível acessar a câmera. ';
        if (error.name === 'NotAllowedError') {
            mensagem += 'Permissão negada. Permita o acesso à câmera nas configurações do navegador.';
        } else if (error.name === 'NotFoundError') {
            mensagem += 'Nenhuma câmera encontrada.';
        } else {
            mensagem += 'Erro: ' + error.message;
        }
        mostrarErro(mensagem);
    }
}

// Parar câmera e cancelar
function pararCameraECancelar() {
    pararCamera();
    resetarVenda();
}

// Escanear QR Code
function scanQRCode() {
    if (!scanning || clienteAtual) return;
    
    if (!video || !canvas || !ctx) {
        console.error('Elementos de vídeo não disponíveis!');
        return;
    }
    
    if (video.readyState === video.HAVE_ENOUGH_DATA) {
        canvas.height = video.videoHeight;
        canvas.width = video.videoWidth;
        ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
        
        const imageData = ctx.getImageData(0, 0, canvas.width, canvas.height);
        
        if (typeof jsQR === 'undefined') {
            console.error('Biblioteca jsQR não carregada!');
            return;
        }
        
        const code = jsQR(imageData.data, imageData.width, imageData.height);
        
        if (code && !clienteAtual) {
            console.log('QR Code detectado:', code.data);
            buscarCliente(code.data);
            return;
        }
    }
    
    if (scanning && !clienteAtual) {
        requestAnimationFrame(scanQRCode);
    }
}

// Enviar imagem do crachá: decodificar QR e buscar cliente
function onImagemCrachaVenda(e) {
    const file = e.target && e.target.files && e.target.files[0];
    if (!file || !file.type.startsWith('image/')) {
        if (inputImagemCracha) inputImagemCracha.value = '';
        return;
    }
    const img = new Image();
    const url = URL.createObjectURL(file);
    img.onload = function() {
        URL.revokeObjectURL(url);
        const c = document.createElement('canvas');
        c.width = img.width;
        c.height = img.height;
        const ctxImg = c.getContext('2d');
        ctxImg.drawImage(img, 0, 0);
        const imageData = ctxImg.getImageData(0, 0, c.width, c.height);
        if (typeof jsQR === 'undefined') {
            mostrarErro('Biblioteca de QR code não carregada.');
            if (inputImagemCracha) inputImagemCracha.value = '';
            return;
        }
        const code = jsQR(imageData.data, imageData.width, imageData.height);
        if (inputImagemCracha) inputImagemCracha.value = '';
        if (!code) {
            mostrarErro('Nenhum QR code encontrado na imagem. Envie uma foto nítida do crachá.');
            return;
        }
        buscarCliente(code.data);
    };
    img.onerror = function() {
        URL.revokeObjectURL(url);
        mostrarErro('Não foi possível carregar a imagem.');
        if (inputImagemCracha) inputImagemCracha.value = '';
    };
    img.src = url;
}

// Buscar cliente por QR Code
async function buscarCliente(qrCodeId) {
    if (clienteAtual) return;
    
    try {
        console.log('Buscando cliente com QR Code:', qrCodeId);
        const response = await fetch(`/api/cliente/qr/${qrCodeId}`);
        
        if (response.ok) {
            const data = await response.json();
            console.log('Cliente encontrado:', data);
            clienteAtual = data;
            mostrarCliente(data);
            pararCamera();
            mostrarAreaVenda();
        } else {
            const error = await response.json();
            console.error('Erro na resposta:', error);
            mostrarErro(error.erro || 'Cliente não encontrado');
        }
    } catch (error) {
        console.error('Erro ao buscar cliente:', error);
        mostrarErro('Erro ao buscar cliente. Tente novamente.');
    }
}

// Mostrar informações do cliente
function mostrarCliente(cliente) {
    const nomeEl = document.getElementById('cliente-nome');
    const saldoEl = document.getElementById('cliente-saldo');
    
    if (nomeEl) nomeEl.textContent = cliente.nome;
    if (saldoEl) saldoEl.textContent = formatarMoeda(cliente.saldo);
}

// Mostrar erro
function mostrarErro(mensagem) {
    if (!erroInfo) {
        mostrarModal('Erro', mensagem, 'danger');
        return;
    }
    
    const erroMsgEl = document.getElementById('erro-mensagem');
    if (erroMsgEl) {
        erroMsgEl.textContent = mensagem;
    }
    
    erroInfo.style.display = 'block';
}

// Mostrar área de venda
function mostrarAreaVenda() {
    if (areaQRCode) {
        areaQRCode.style.display = 'none';
    }
    if (areaVenda) {
        areaVenda.style.display = 'block';
        areaVenda.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
}

// Adicionar produto ao carrinho
function adicionarAoCarrinho(produtoId) {
    if (!clienteAtual) {
        mostrarModal('Atenção', 'Escaneie o QR code do crachá primeiro!', 'warning');
        return;
    }
    
    // Buscar produto na lista
    const produto = produtos.find(p => p.id === produtoId);
    if (!produto) {
        console.error('Produto não encontrado:', produtoId);
        return;
    }
    
    // Verificar estoque
    if (produto.quantidade === undefined || produto.quantidade === null) {
        produto.quantidade = parseInt(document.querySelector(`[data-produto-id="${produtoId}"]`)?.dataset.produtoQuantidade || 0);
    }
    
    if (produto.quantidade <= 0) {
        mostrarModal('Produto Indisponível', `O produto "${produto.nome}" está sem estoque e não pode ser vendido.`, 'danger');
        return;
    }
    
    // Verificar se já está no carrinho
    const itemExistente = carrinho.find(item => item.id === produtoId);
    const quantidadeTotal = itemExistente ? itemExistente.quantidade + 1 : 1;
    
    // Verificar se há estoque suficiente
    if (quantidadeTotal > produto.quantidade) {
        mostrarModal('Estoque Insuficiente', 
            `Estoque disponível de "${produto.nome}": ${produto.quantidade} unidades.\nVocê já tem ${itemExistente ? itemExistente.quantidade : 0} no carrinho.`, 
            'warning');
        return;
    }
    
    if (itemExistente) {
        // Aumentar quantidade
        itemExistente.quantidade += 1;
    } else {
        // Adicionar novo item
        carrinho.push({
            id: produto.id,
            nome: produto.nome,
            preco: produto.preco,
            quantidade: 1,
            quantidade_estoque: produto.quantidade
        });
    }
    
    atualizarCarrinho();
    
    // Feedback visual
    const card = document.querySelector(`[data-produto-id="${produtoId}"]`);
    if (card) {
        card.style.transform = 'scale(0.95)';
        setTimeout(() => {
            card.style.transform = '';
        }, 200);
    }
}

// Remover item do carrinho (global para uso em onclick)
window.removerDoCarrinho = function(produtoId) {
    carrinho = carrinho.filter(item => item.id !== produtoId);
    atualizarCarrinho();
}

// Alterar quantidade (global para uso em onclick)
window.alterarQuantidade = function(produtoId, delta) {
    const item = carrinho.find(item => item.id === produtoId);
    if (!item) return;
    
    const novaQuantidade = item.quantidade + delta;
    
    if (novaQuantidade <= 0) {
        removerDoCarrinho(produtoId);
        return;
    }
    
    // Verificar estoque se estiver aumentando
    if (delta > 0) {
        const produto = produtos.find(p => p.id === produtoId);
        if (produto) {
            // Atualizar estoque do produto se necessário
            if (produto.quantidade === undefined || produto.quantidade === null) {
                produto.quantidade = parseInt(document.querySelector(`[data-produto-id="${produtoId}"]`)?.dataset.produtoQuantidade || 0);
            }
            
            if (novaQuantidade > produto.quantidade) {
                mostrarModal('Estoque Insuficiente', 
                    `Estoque disponível de "${produto.nome}": ${produto.quantidade} unidades.\nVocê já tem ${item.quantidade} no carrinho.`, 
                    'warning');
                return;
            }
        }
    }
    
    item.quantidade = novaQuantidade;
    atualizarCarrinho();
}

// Atualizar exibição do carrinho
function atualizarCarrinho() {
    if (!carrinhoItens || !carrinhoResumo || !carrinhoCount || !carrinhoTotal) return;
    
    const totalItens = carrinho.reduce((sum, item) => sum + item.quantidade, 0);
    const totalValor = carrinho.reduce((sum, item) => sum + (item.preco * item.quantidade), 0);
    
    // Atualizar contador
    if (carrinhoCount) {
        carrinhoCount.textContent = totalItens;
    }
    
    // Atualizar total
    if (carrinhoTotal) {
        carrinhoTotal.textContent = formatarMoeda(totalValor);
    }
    
    // Renderizar itens
    if (carrinho.length === 0) {
        carrinhoItens.innerHTML = `
            <div class="carrinho-vazio">
                <i class="bi bi-cart-x fs-1"></i>
                <p class="mt-3 mb-0">Carrinho vazio</p>
                <small>Adicione produtos para começar</small>
            </div>
        `;
        carrinhoResumo.style.display = 'none';
    } else {
        carrinhoItens.innerHTML = carrinho.map(item => `
            <div class="carrinho-item">
                <div class="d-flex justify-content-between align-items-start mb-2">
                    <div class="flex-grow-1">
                        <h6 class="mb-1">${item.nome}</h6>
                        <small class="text-muted">${formatarMoeda(item.preco)} cada</small>
                    </div>
                    <button class="btn btn-sm btn-outline-danger" onclick="removerDoCarrinho(${item.id})">
                        <i class="bi bi-trash"></i>
                    </button>
                </div>
                <div class="d-flex justify-content-between align-items-center">
                    <div class="btn-group btn-group-sm">
                        <button class="btn btn-outline-secondary" onclick="alterarQuantidade(${item.id}, -1)">
                            <i class="bi bi-dash"></i>
                        </button>
                        <span class="btn btn-outline-secondary disabled">${item.quantidade}</span>
                        <button class="btn btn-outline-secondary" onclick="alterarQuantidade(${item.id}, 1)">
                            <i class="bi bi-plus"></i>
                        </button>
                    </div>
                    <div class="text-end">
                        <strong class="text-success d-block">${formatarMoeda(item.preco * item.quantidade)}</strong>
                        ${item.quantidade_estoque !== undefined ? `<small class="text-muted">Estoque: ${item.quantidade_estoque}</small>` : ''}
                    </div>
                </div>
            </div>
        `).join('');
        
        carrinhoResumo.style.display = 'block';
    }
}

// Finalizar venda
async function finalizarVenda() {
    console.log('🚀 FINALIZAR VENDA - Função chamada'); // Debug
    
    if (!clienteAtual || carrinho.length === 0) {
        console.warn('⚠️ Cliente ou carrinho vazio'); // Debug
        mostrarModal('Atenção', 'Adicione produtos ao carrinho antes de finalizar!', 'warning');
        return;
    }
    
    const totalValor = carrinho.reduce((sum, item) => sum + (item.preco * item.quantidade), 0);
    console.log('💰 Total da venda:', totalValor); // Debug
    
    // Verificar saldo
    if (clienteAtual.saldo < totalValor) {
        console.warn('⚠️ Saldo insuficiente'); // Debug
        mostrarModal('Erro', 
            `Saldo insuficiente!\n\nSaldo atual: ${formatarMoeda(clienteAtual.saldo)}\nTotal necessário: ${formatarMoeda(totalValor)}`, 
            'danger');
        return;
    }
    
    // Confirmar venda
    const confirmar = await confirmarAcao(
        'Confirmar Venda',
        `Deseja finalizar esta compra?\n\nCliente: ${clienteAtual.nome}\nTotal: ${formatarMoeda(totalValor)}\nSaldo após: ${formatarMoeda(clienteAtual.saldo - totalValor)}`
    );
    
    if (!confirmar) {
        console.log('❌ Venda cancelada pelo usuário'); // Debug
        return;
    }
    
    console.log('✅ Venda confirmada, processando...'); // Debug
    
    const btn = btnFinalizarVenda;
    if (!btn) {
        console.error('❌ Botão finalizar venda não encontrado'); // Debug
        return;
    }
    
    btn.disabled = true;
    const textoOriginal = btn.innerHTML;
    btn.innerHTML = '<span class="spinner-border spinner-border-sm"></span> Processando...';
    
    try {
        // Preparar itens para envio
        const itens = carrinho.map(item => ({
            produto_id: item.id,
            quantidade: item.quantidade
        }));
        
        console.log('📦 Enviando venda para API:', { cliente_id: clienteAtual.id, itens }); // Debug
        
        // Enviar todos os itens de uma vez
        const response = await fetch('/api/venda', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                cliente_id: clienteAtual.id,
                itens: itens
            })
        });
        
        console.log('📡 Resposta recebida, status:', response.status); // Debug
        
        const data = await response.json();
        console.log('📦 Dados da resposta:', data); // Debug
        
        if (!response.ok) {
            console.error('❌ Erro na resposta:', data.erro); // Debug
            throw new Error(data.erro || 'Erro ao processar venda');
        }
        
        console.log('✅ Venda processada com sucesso!'); // Debug
        
        // Atualizar saldo do cliente
        clienteAtual.saldo = data.saldo_restante;
        
        // Mostrar resumo da venda
        const resumo = `
            <div class="text-start">
                <p><strong>Cliente:</strong> ${clienteAtual.nome}</p>
                <p><strong>Itens vendidos:</strong> ${carrinho.reduce((sum, item) => sum + item.quantidade, 0)}</p>
                <p><strong>Total:</strong> ${formatarMoeda(totalValor)}</p>
                <p><strong>Saldo restante:</strong> ${formatarMoeda(data.saldo_restante || clienteAtual.saldo)}</p>
                <hr>
                <h6>Produtos:</h6>
                <ul class="mb-0">
                    ${carrinho.map(item => `<li>${item.nome} - ${item.quantidade}x ${formatarMoeda(item.preco)}</li>`).join('')}
                </ul>
            </div>
        `;
        
        // Atualizar saldo do cliente com o valor retornado
        if (data.saldo_restante !== undefined) {
            clienteAtual.saldo = data.saldo_restante;
        }
        
        // Mostrar resumo da venda
        mostrarModal('Venda Realizada!', resumo, 'success');
        
        // Verificar notificações de estoque
        console.log('Dados da resposta:', data); // Debug
        if (data.notificacoes_estoque) {
            console.log('Notificações de estoque encontradas:', data.notificacoes_estoque); // Debug
            const notificacoes = data.notificacoes_estoque;
            let temNotificacao = false;
            let conteudoNotificacao = '';
            
            // Produtos com estoque crítico (zerado ou vai acabar na próxima venda)
            if (notificacoes.critico && notificacoes.critico.length > 0) {
                console.log('Produtos críticos:', notificacoes.critico); // Debug
                temNotificacao = true;
                const produtosCriticos = notificacoes.critico;
                conteudoNotificacao += `
                    <div class="alert alert-danger border-0 shadow-sm mb-3">
                        <div class="d-flex align-items-start">
                            <i class="bi bi-exclamation-triangle-fill fs-4 me-3 mt-1"></i>
                            <div class="flex-grow-1">
                                <h6 class="alert-heading fw-bold mb-2">
                                    <i class="bi bi-exclamation-triangle me-2"></i> Atenção: Estoque Crítico!
                                </h6>
                                <ul class="mb-0">
                                    ${produtosCriticos.map(produto => {
                                        if (produto.tipo === 'zerado') {
                                            return `<li><strong>${produto.nome}</strong> - Estoque esgotado (0 unidades)</li>`;
                                        } else {
                                            return `<li><strong>${produto.nome}</strong> - Restam apenas <strong>${produto.quantidade} unidade(s)</strong>. Estoque vai acabar na próxima venda!</li>`;
                                        }
                                    }).join('')}
                                </ul>
                            </div>
                        </div>
                    </div>
                `;
            }
            
            // Produtos com estoque baixo (<= 5)
            if (notificacoes.baixo && notificacoes.baixo.length > 0) {
                console.log('Produtos com estoque baixo:', notificacoes.baixo); // Debug
                temNotificacao = true;
                const produtosBaixos = notificacoes.baixo;
                conteudoNotificacao += `
                    <div class="alert alert-warning border-0 shadow-sm mb-0">
                        <div class="d-flex align-items-start">
                            <i class="bi bi-exclamation-circle-fill fs-4 me-3 mt-1"></i>
                            <div class="flex-grow-1">
                                <h6 class="alert-heading fw-bold mb-2">
                                    <i class="bi bi-info-circle me-2"></i> Estoque Baixo
                                </h6>
                                <ul class="mb-0">
                                    ${produtosBaixos.map(produto => 
                                        `<li><strong>${produto.nome}</strong> - Restam apenas <strong>${produto.quantidade} unidade(s)</strong></li>`
                                    ).join('')}
                                </ul>
                            </div>
                        </div>
                    </div>
                `;
            }
            
            // Exibir modal de notificação de estoque APÓS o modal de sucesso ser fechado
            if (temNotificacao) {
                console.log('🔔 Preparando para exibir modal de notificação de estoque após modal de sucesso'); // Debug
                
                // Armazenar o conteúdo da notificação para exibir depois
                window.notificacaoEstoquePendente = conteudoNotificacao;
                
                // Aguardar o modal de sucesso fechar antes de exibir o de estoque
                const modalSucesso = document.getElementById('modalMensagem');
                if (modalSucesso) {
                    // Verificar se já existe uma instância do modal
                    let modalInstance = bootstrap.Modal.getInstance(modalSucesso);
                    if (!modalInstance) {
                        modalInstance = new bootstrap.Modal(modalSucesso);
                    }
                    
                    // Remover listeners anteriores para evitar duplicação
                    const novoListener = function() {
                        console.log('✅ Modal de sucesso fechado, exibindo modal de estoque em 500ms'); // Debug
                        setTimeout(() => {
                            if (window.notificacaoEstoquePendente) {
                                console.log('🔔 Exibindo modal de estoque agora'); // Debug
                                mostrarModalEstoque(window.notificacaoEstoquePendente);
                                window.notificacaoEstoquePendente = null;
                            } else {
                                console.warn('⚠️ Notificação pendente não encontrada');
                            }
                        }, 500);
                    };
                    
                    // Remover listener anterior se existir
                    modalSucesso.removeEventListener('hidden.bs.modal', novoListener);
                    modalSucesso.addEventListener('hidden.bs.modal', novoListener, { once: true });
                    
                    console.log('👂 Listener adicionado ao modal de sucesso'); // Debug
                } else {
                    console.warn('⚠️ Modal de sucesso não encontrado, exibindo notificação diretamente em 2s');
                    setTimeout(() => {
                        mostrarModalEstoque(conteudoNotificacao);
                    }, 2000);
                }
            } else {
                console.log('ℹ️ Nenhuma notificação para exibir'); // Debug
            }
        } else {
            console.log('Nenhuma notificação de estoque na resposta'); // Debug
        }
        
        // Limpar carrinho e preparar para nova venda
        setTimeout(() => {
            carrinho = [];
            atualizarCarrinho();
            mostrarCliente(clienteAtual);
            btn.disabled = false;
            btn.innerHTML = textoOriginal;
        }, 2000);
        
    } catch (error) {
        console.error('❌ ERRO ao realizar venda:', error);
        console.error('Stack trace:', error.stack); // Debug
        mostrarModal('Erro', 'Erro ao processar venda: ' + error.message, 'danger');
        if (btn) {
            btn.disabled = false;
            btn.innerHTML = textoOriginal;
        }
    }
}

// Nova venda (resetar tudo e recarregar página)
function novaVenda() {
    confirmarAcao('Nova Venda', 'Deseja iniciar uma nova venda? O carrinho atual será limpo e a página será recarregada para atualizar as informações.').then(confirmar => {
        if (confirmar) {
            // Recarregar a página para atualizar todas as informações (estoque, etc)
            window.location.reload();
        }
    });
}

// Resetar venda
function resetarVenda() {
    clienteAtual = null;
    carrinho = [];
    atualizarCarrinho();
    
    if (areaQRCode) {
        areaQRCode.style.display = 'block';
    }
    if (areaVenda) {
        areaVenda.style.display = 'none';
    }
    if (erroInfo) {
        erroInfo.style.display = 'none';
    }
    
    pararCamera();
}

// Parar câmera
function pararCamera() {
    scanning = false;
    if (stream) {
        stream.getTracks().forEach(track => track.stop());
        stream = null;
    }
    if (video) {
        video.srcObject = null;
    }
    if (btnIniciarCamera) {
        btnIniciarCamera.style.display = 'inline-block';
    }
    if (btnPararCamera) {
        btnPararCamera.style.display = 'none';
    }
}

// Limpar ao sair da página
window.addEventListener('beforeunload', function() {
    pararCamera();
});

// Formatar moeda
function formatarMoeda(valor) {
    return new Intl.NumberFormat('pt-BR', {
        style: 'currency',
        currency: 'BRL'
    }).format(valor);
}

// Função para mostrar modal de mensagem
// Função para mostrar modal de notificação de estoque
function mostrarModalEstoque(conteudo) {
    console.log('mostrarModalEstoque chamado com:', conteudo); // Debug
    const modalEl = document.getElementById('modalMensagem');
    if (!modalEl) {
        console.error('Modal não encontrado!');
        alert('Erro: Modal não encontrado');
        return;
    }
    
    // Fechar modal anterior se estiver aberto
    const modalAnterior = bootstrap.Modal.getInstance(modalEl);
    if (modalAnterior) {
        modalAnterior.hide();
        // Aguardar o modal anterior fechar completamente
        modalEl.addEventListener('hidden.bs.modal', function onHidden() {
            modalEl.removeEventListener('hidden.bs.modal', onHidden);
            exibirModalEstoque(modalEl, conteudo);
        }, { once: true });
    } else {
        // Se não houver modal anterior, exibir diretamente
        exibirModalEstoque(modalEl, conteudo);
    }
}

// Função auxiliar para exibir o modal de estoque
function exibirModalEstoque(modalEl, conteudo) {
    const modal = new bootstrap.Modal(modalEl);
    const header = document.getElementById('modalMensagemHeader');
    const tituloEl = document.getElementById('modalMensagemTitulo');
    const corpoEl = document.getElementById('modalMensagemCorpo');
    
    if (!header || !tituloEl || !corpoEl) {
        console.error('Elementos do modal não encontrados!');
        return;
    }
    
    // Configurar header com ícone de alerta
    header.className = 'modal-header bg-warning text-dark';
    tituloEl.innerHTML = '<i class="bi bi-exclamation-triangle-fill me-2"></i> Notificação de Estoque';
    corpoEl.innerHTML = conteudo;
    
    console.log('Exibindo modal de estoque'); // Debug
    modal.show();
}

// Função para atualizar estoque nos cards de produtos após venda
function atualizarEstoqueProdutos(carrinhoVendido, produtosAtualizados) {
    console.log('🔄 INICIANDO atualização de estoque'); // Debug
    console.log('Carrinho vendido:', carrinhoVendido); // Debug
    console.log('Produtos atualizados recebidos:', produtosAtualizados); // Debug
    
    // Se não tiver lista de produtos atualizados, calcular a partir do carrinho
    if (!produtosAtualizados || produtosAtualizados.length === 0) {
        console.log('Calculando estoque a partir do carrinho vendido'); // Debug
        produtosAtualizados = carrinhoVendido.map(item => {
            // Buscar quantidade atual do produto na variável global
            const produtoGlobal = typeof produtos !== 'undefined' && Array.isArray(produtos) 
                ? produtos.find(p => p.id === item.id) 
                : null;
            const quantidadeAtual = produtoGlobal ? produtoGlobal.quantidade - item.quantidade : (item.quantidade_estoque || item.quantidade_estoque) - item.quantidade;
            return {
                id: item.id,
                quantidade: Math.max(0, quantidadeAtual) // Garantir que não seja negativo
            };
        });
    }
    
    let atualizados = 0;
    let naoEncontrados = [];
    
    produtosAtualizados.forEach(produtoAtualizado => {
        const card = document.querySelector(`[data-produto-id="${produtoAtualizado.id}"]`);
        if (!card) {
            console.warn(`❌ Card do produto ${produtoAtualizado.id} não encontrado`);
            naoEncontrados.push(produtoAtualizado.id);
            return;
        }
        
        const novaQuantidade = parseInt(produtoAtualizado.quantidade) || 0;
        const cardBody = card.querySelector('.card-body');
        if (!cardBody) {
            console.warn(`❌ Card body do produto ${produtoAtualizado.id} não encontrado`);
            return;
        }
        
        console.log(`📦 Atualizando produto ${produtoAtualizado.id}: ${novaQuantidade} unidades`); // Debug
        
        // Atualizar atributo data
        card.setAttribute('data-produto-quantidade', novaQuantidade);
        
        // Buscar o primeiro badge (badge de estoque)
        const badges = cardBody.querySelectorAll('.badge');
        let badgeEstoque = null;
        // O badge de estoque é sempre o primeiro
        if (badges.length > 0) {
            badgeEstoque = badges[0];
        }
        
        // Se não encontrar badge, criar um novo
        if (!badgeEstoque) {
            console.log(`⚠️ Badge não encontrado, criando novo para produto ${produtoAtualizado.id}`); // Debug
            badgeEstoque = document.createElement('div');
            badgeEstoque.className = 'badge mb-2 w-100';
            const primeiroElemento = cardBody.firstElementChild;
            if (primeiroElemento) {
                cardBody.insertBefore(badgeEstoque, primeiroElemento);
            } else {
                cardBody.appendChild(badgeEstoque);
            }
        }
        
        // Remover todas as classes de estado do card
        card.classList.remove('produto-indisponivel', 'produto-estoque-baixo', 'produto-clicavel');
        
        // Atualizar badge e classes do card baseado na nova quantidade
        if (novaQuantidade === 0) {
            badgeEstoque.className = 'badge bg-danger mb-2 w-100';
            badgeEstoque.innerHTML = 'Indisponível';
            card.classList.add('produto-indisponivel');
        } else if (novaQuantidade <= 5) {
            badgeEstoque.className = 'badge bg-warning text-dark mb-2 w-100';
            badgeEstoque.innerHTML = `<i class="bi bi-exclamation-triangle"></i> Estoque Baixo (${novaQuantidade})`;
            card.classList.add('produto-estoque-baixo', 'produto-clicavel');
        } else {
            badgeEstoque.className = 'badge bg-info mb-2 w-100';
            badgeEstoque.innerHTML = `<i class="bi bi-box"></i> Estoque: ${novaQuantidade}`;
            card.classList.add('produto-clicavel');
        }
        
        // Atualizar botão
        const btn = cardBody.querySelector('.btn');
        if (btn) {
            if (novaQuantidade === 0) {
                btn.className = 'btn btn-sm btn-secondary w-100';
                btn.style.pointerEvents = 'none';
                btn.style.opacity = '0.6';
                btn.innerHTML = '<i class="bi bi-x-circle"></i> Indisponível';
            } else {
                btn.className = 'btn btn-sm btn-primary w-100';
                btn.style.pointerEvents = '';
                btn.style.opacity = '';
                btn.innerHTML = '<i class="bi bi-cart-plus"></i> Adicionar';
            }
        }
        
        // Atualizar variável global de produtos
        if (typeof produtos !== 'undefined' && Array.isArray(produtos)) {
            const produtoIndex = produtos.findIndex(p => p.id === produtoAtualizado.id);
            if (produtoIndex !== -1) {
                produtos[produtoIndex].quantidade = novaQuantidade;
                console.log(`✅ Variável global atualizada: produto ${produtoAtualizado.id} = ${novaQuantidade}`); // Debug
            }
        }
        
        atualizados++;
        console.log(`✅ Estoque do produto ${produtoAtualizado.id} atualizado para ${novaQuantidade}`); // Debug
    });
    
    console.log(`✅ Atualização concluída: ${atualizados} produtos atualizados`); // Debug
    if (naoEncontrados.length > 0) {
        console.warn(`⚠️ Produtos não encontrados: ${naoEncontrados.join(', ')}`); // Debug
    }
}

function mostrarModal(titulo, mensagem, tipo = 'info') {
    const modalEl = document.getElementById('modalMensagem');
    if (!modalEl) {
        alert(titulo + ': ' + mensagem);
        return;
    }
    
    const modal = new bootstrap.Modal(modalEl);
    const header = document.getElementById('modalMensagemHeader');
    const tituloEl = document.getElementById('modalMensagemTitulo');
    const corpoEl = document.getElementById('modalMensagemCorpo');
    
    header.className = 'modal-header';
    if (tipo === 'success') {
        header.classList.add('bg-success', 'text-white');
    } else if (tipo === 'danger') {
        header.classList.add('bg-danger', 'text-white');
    } else if (tipo === 'warning') {
        header.classList.add('bg-warning', 'text-dark');
    } else {
        header.classList.add('bg-primary', 'text-white');
    }
    
    tituloEl.textContent = titulo;
    corpoEl.innerHTML = mensagem.replace(/\n/g, '<br>');
    
    modal.show();
}
