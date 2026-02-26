/**
 * JavaScript para escaneamento de QR Code no Caixa
 * Permite escanear QR code do crachá pré-gerado para vincular ao cliente
 */

let streamScan = null;
let scanningQR = false;
let qrCodeEscaneado = null;

// Elementos do DOM
let videoScan, canvasScan, ctxScan;
let btnToggleScan, btnPararCamera, btnLimparQR;
let scanContainer, scanStatus, qrCodeInfo, qrCodeDetails;
let qrCodeIdInput, formNovoCliente, selectCrachaDisponivel, inputImagemCracha;

// Inicializar quando DOM estiver pronto
document.addEventListener('DOMContentLoaded', function() {
    inicializarElementos();
    configurarEventListeners();
});

function inicializarElementos() {
    videoScan = document.getElementById('video-scan');
    canvasScan = document.getElementById('canvas-scan');
    btnToggleScan = document.getElementById('btn-toggle-scan');
    btnPararCamera = document.getElementById('btn-parar-camera');
    btnLimparQR = document.getElementById('btn-limpar-qr');
    scanContainer = document.getElementById('scan-container');
    scanStatus = document.getElementById('scan-status');
    qrCodeInfo = document.getElementById('qr-code-info');
    qrCodeDetails = document.getElementById('qr-code-details');
    qrCodeIdInput = document.getElementById('qr_code_id_escanado');
    formNovoCliente = document.getElementById('form-novo-cliente');
    selectCrachaDisponivel = document.getElementById('select-cracha-disponivel');
    inputImagemCracha = document.getElementById('input-imagem-cracha');
    
    if (canvasScan) {
        ctxScan = canvasScan.getContext('2d');
    }
}

function configurarEventListeners() {
    if (btnToggleScan) {
        btnToggleScan.addEventListener('click', iniciarScan);
    }
    
    if (btnPararCamera) {
        btnPararCamera.addEventListener('click', pararScan);
    }
    
    if (btnLimparQR) {
        btnLimparQR.addEventListener('click', limparQRCode);
    }
    
    if (selectCrachaDisponivel) {
        selectCrachaDisponivel.addEventListener('change', onSelectCrachaChange);
    }
    
    if (inputImagemCracha) {
        inputImagemCracha.addEventListener('change', onImagemCrachaChange);
    }
}

// Seleção de crachá na lista (dropdown)
async function onSelectCrachaChange() {
    const valor = selectCrachaDisponivel ? selectCrachaDisponivel.value : '';
    if (!valor) {
        limparQRCode();
        return;
    }
    await buscarQRPreGerado(valor);
}

// Enviar imagem do crachá: decodificar QR na imagem e vincular
function onImagemCrachaChange(e) {
    const file = e.target && e.target.files && e.target.files[0];
    if (!file || !file.type.startsWith('image/')) {
        if (inputImagemCracha) inputImagemCracha.value = '';
        return;
    }
    const img = new Image();
    const url = URL.createObjectURL(file);
    img.onload = function() {
        URL.revokeObjectURL(url);
        const canvas = document.createElement('canvas');
        canvas.width = img.width;
        canvas.height = img.height;
        const ctx = canvas.getContext('2d');
        ctx.drawImage(img, 0, 0);
        const imageData = ctx.getImageData(0, 0, canvas.width, canvas.height);
        if (typeof jsQR === 'undefined') {
            mostrarModal('Erro', 'Biblioteca de QR code não carregada.', 'danger');
            if (inputImagemCracha) inputImagemCracha.value = '';
            return;
        }
        const code = jsQR(imageData.data, imageData.width, imageData.height);
        if (inputImagemCracha) inputImagemCracha.value = '';
        if (!code) {
            mostrarModal('Atenção', 'Nenhum QR code encontrado na imagem. Envie uma foto nítida do crachá.', 'warning');
            return;
        }
        buscarQRPreGerado(code.data);
    };
    img.onerror = function() {
        URL.revokeObjectURL(url);
        mostrarModal('Erro', 'Não foi possível carregar a imagem.', 'danger');
        if (inputImagemCracha) inputImagemCracha.value = '';
    };
    img.src = url;
}

// Iniciar escaneamento
async function iniciarScan() {
    if (!videoScan || !canvasScan || !ctxScan) {
        mostrarModal('Erro', 'Elementos de vídeo não encontrados. Recarregue a página.', 'danger');
        return;
    }
    
    try {
        // Mostrar área de scan
        if (scanContainer) {
            scanContainer.style.display = 'block';
        }
        
        // Solicitar acesso à câmera
        streamScan = await navigator.mediaDevices.getUserMedia({
            video: { facingMode: 'environment' }
        });
        
        videoScan.srcObject = streamScan;
        await videoScan.play();
        
        videoScan.style.display = 'block';
        if (scanStatus) {
            scanStatus.style.display = 'none';
        }
        
        if (btnToggleScan) {
            btnToggleScan.style.display = 'none';
        }
        if (btnPararCamera) {
            btnPararCamera.style.display = 'inline-block';
        }
        
        scanningQR = true;
        qrCodeEscaneado = null;
        
        // Iniciar loop de escaneamento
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
        mostrarModal('Erro', mensagem, 'danger');
    }
}

// Parar escaneamento
function pararScan() {
    scanningQR = false;
    
    if (streamScan) {
        streamScan.getTracks().forEach(track => track.stop());
        streamScan = null;
    }
    
    if (videoScan) {
        videoScan.srcObject = null;
        videoScan.style.display = 'none';
    }
    
    if (scanStatus) {
        scanStatus.style.display = 'block';
    }
    
    if (btnToggleScan) {
        btnToggleScan.style.display = 'inline-block';
    }
    if (btnPararCamera) {
        btnPararCamera.style.display = 'none';
    }
}

// Limpar QR code escaneado
function limparQRCode() {
    qrCodeEscaneado = null;
    if (qrCodeIdInput) {
        qrCodeIdInput.value = '';
    }
    if (selectCrachaDisponivel) {
        selectCrachaDisponivel.value = '';
    }
    if (qrCodeInfo) {
        qrCodeInfo.style.display = 'none';
    }
    if (btnLimparQR) {
        btnLimparQR.style.display = 'none';
    }
    
    // Ocultar card de crachá vinculado
    const crachaInfo = document.getElementById('cracha-vinculado-info');
    if (crachaInfo) {
        crachaInfo.style.display = 'none';
    }
    
    pararScan();

    // Atualizar preview, se função global existir
    if (typeof window.__atualizarPreviewCracha === 'function') {
        window.__atualizarPreviewCracha();
    }
}

// Exibir informações do crachá de forma permanente
function exibirCrachaVinculado(data) {
    const crachaInfo = document.getElementById('cracha-vinculado-info');
    const crachaDetalhes = document.getElementById('cracha-info-detalhes');
    
    if (crachaInfo && crachaDetalhes) {
        crachaDetalhes.innerHTML = `
            <div class="row">
                <div class="col-12">
                    <div class="d-flex align-items-center mb-3">
                        <div class="bg-primary text-white rounded-circle d-flex align-items-center justify-content-center me-3" 
                             style="width: 50px; height: 50px;">
                            <i class="bi bi-person-badge fs-4"></i>
                        </div>
                        <div>
                            <h6 class="mb-0 fw-bold">Crachá Pré-Gerado</h6>
                            <small class="text-muted">ID: <code>${data.qr_code_id.substring(0, 16).toUpperCase()}...</code></small>
                        </div>
                    </div>
                    <div class="bg-light p-3 rounded">
                        <div class="row g-2">
                            <div class="col-6">
                                <small class="text-muted d-block">Status</small>
                                <span class="badge bg-success">Disponível</span>
                            </div>
                            <div class="col-6">
                                <small class="text-muted d-block">Data de Geração</small>
                                <strong>${data.data_geracao || 'N/A'}</strong>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        `;
        crachaInfo.style.display = 'block';
        crachaInfo.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
    
    // Configurar botão de remover crachá
    const btnRemoverCracha = document.getElementById('btn-remover-cracha');
    if (btnRemoverCracha) {
        btnRemoverCracha.onclick = async function() {
            const confirmado = await confirmarAcao('Remover Crachá', 'Deseja remover o crachá escaneado? Você poderá escanear outro.');
            if (confirmado) {
                limparQRCode();
            }
        };
    }
}

// Escanear QR Code
function scanQRCode() {
    if (!scanningQR || qrCodeEscaneado) return;
    
    if (!videoScan || !canvasScan || !ctxScan) {
        console.error('Elementos de vídeo não disponíveis!');
        return;
    }
    
    if (videoScan.readyState === videoScan.HAVE_ENOUGH_DATA) {
        canvasScan.height = videoScan.videoHeight;
        canvasScan.width = videoScan.videoWidth;
        ctxScan.drawImage(videoScan, 0, 0, canvasScan.width, canvasScan.height);
        
        const imageData = ctxScan.getImageData(0, 0, canvasScan.width, canvasScan.height);
        
        if (typeof jsQR === 'undefined') {
            console.error('Biblioteca jsQR não carregada!');
            return;
        }
        
        const code = jsQR(imageData.data, imageData.width, imageData.height);
        
        if (code && !qrCodeEscaneado) {
            console.log('QR Code detectado:', code.data);
            buscarQRPreGerado(code.data);
            return;
        }
    }
    
    if (scanningQR && !qrCodeEscaneado) {
        requestAnimationFrame(scanQRCode);
    }
}

// Buscar QR code pré-gerado
async function buscarQRPreGerado(qrCodeId) {
    if (qrCodeEscaneado) return;
    
    try {
        console.log('Buscando QR code pré-gerado:', qrCodeId);
        const response = await fetch(`/api/qr-pre-gerado/${qrCodeId}`);
        
        if (response.ok) {
            const data = await response.json();
            console.log('QR code encontrado:', data);
            
            if (data.ativo && data.cliente) {
                // QR code já está vinculado a um cliente
                mostrarModal('Atenção', 
                    `Este QR code já está vinculado ao cliente: ${data.cliente.nome}\n` +
                    `Saldo atual: R$ ${data.cliente.saldo.toFixed(2)}`, 
                    'warning');
                pararScan();
                return;
            }
            
            if (data.disponivel) {
                // QR code disponível - vincular
                qrCodeEscaneado = data;
                
                if (qrCodeIdInput) {
                    qrCodeIdInput.value = data.qr_code_id;
                }
                if (selectCrachaDisponivel) {
                    selectCrachaDisponivel.value = data.qr_code_id;
                }
                
                // Exibir informações do QR code na área de scan
                if (qrCodeDetails) {
                    qrCodeDetails.innerHTML = `
                        <div class="small mt-2">
                            <div class="d-flex align-items-center mb-2">
                                <i class="bi bi-qr-code me-2"></i>
                                <strong>Crachá escaneado</strong>
                            </div>
                            <div class="bg-light p-2 rounded">
                                <div><strong>ID do crachá:</strong> <code>${data.qr_code_id.substring(0, 12).toUpperCase()}...</code></div>
                                <div class="mt-1"><strong>Status:</strong> <span class="badge bg-success">Disponível</span></div>
                                <div class="mt-1"><strong>Gerado em:</strong> ${data.data_geracao || 'N/A'}</div>
                            </div>
                        </div>
                    `;
                }
                
                if (qrCodeInfo) {
                    qrCodeInfo.className = 'alert alert-success border-0 shadow-sm';
                    qrCodeInfo.style.display = 'block';
                }
                
                if (btnLimparQR) {
                    btnLimparQR.style.display = 'inline-block';
                }
                
                // Exibir card permanente com informações do crachá
                exibirCrachaVinculado(data);
                
                // Parar escaneamento mas manter informações visíveis
                pararScan();

                // Atualizar preview, se função global existir
                if (typeof window.__atualizarPreviewCracha === 'function') {
                    window.__atualizarPreviewCracha();
                }
                
                // Focar no campo de nome
                setTimeout(() => {
                    const nomeInput = document.getElementById('nome');
                    if (nomeInput) {
                        nomeInput.focus();
                    }
                }, 300);
            }
        } else {
            const error = await response.json();
            console.error('Erro na resposta:', error);
            mostrarModal('Erro', error.erro || 'QR code não encontrado', 'danger');
        }
    } catch (error) {
        console.error('Erro ao buscar QR code:', error);
        mostrarModal('Erro', 'Erro ao buscar QR code. Tente novamente.', 'danger');
    }
}

// Atualizar resumo quando nome for digitado
document.addEventListener('DOMContentLoaded', function() {
    const nomeInput = document.getElementById('nome');
    const resumoCard = document.getElementById('resumo-cadastro');
    const resumoDetalhes = document.getElementById('resumo-detalhes');
    
    if (nomeInput && resumoCard && resumoDetalhes) {
        nomeInput.addEventListener('input', function() {
            const nome = this.value.trim();
            const qrCodeId = qrCodeIdInput ? qrCodeIdInput.value : '';
            
            if (nome && qrCodeEscaneado) {
                resumoDetalhes.innerHTML = `
                    <div class="row g-3">
                        <div class="col-12">
                            <div class="d-flex align-items-center mb-2">
                                <i class="bi bi-person-check text-primary me-2 fs-5"></i>
                                <strong>Cliente:</strong>
                            </div>
                            <div class="bg-light p-2 rounded">
                                <strong class="text-primary">${nome}</strong>
                            </div>
                        </div>
                        <div class="col-12">
                            <div class="d-flex align-items-center mb-2">
                                <i class="bi bi-person-badge text-success me-2 fs-5"></i>
                                <strong>Crachá:</strong>
                            </div>
                            <div class="bg-light p-2 rounded">
                                <code class="text-success">${qrCodeEscaneado.qr_code_id.substring(0, 16).toUpperCase()}...</code>
                                <br>
                                <small class="text-muted">Status: <span class="badge bg-success">Disponível</span></small>
                            </div>
                        </div>
                    </div>
                `;
                resumoCard.style.display = 'block';
            } else if (!nome) {
                resumoCard.style.display = 'none';
            }
        });
    }
    
    // Prevenir submit se não houver QR code e não houver pré-gerados disponíveis
    if (formNovoCliente) {
        formNovoCliente.addEventListener('submit', function(e) {
            const qrCodeId = qrCodeIdInput ? qrCodeIdInput.value : '';
            const nome = nomeInput ? nomeInput.value.trim() : '';
            
            if (!nome) {
                e.preventDefault();
                mostrarModal('Atenção', 'Por favor, preencha o nome do cliente.', 'warning');
                return;
            }
            
            // Obrigatório vincular a um crachá (câmera, imagem ou lista)
            if (!qrCodeId) {
                e.preventDefault();
                mostrarModal('Atenção', 'É obrigatório vincular a um crachá: escaneie pela câmera, envie uma imagem do crachá ou selecione um na lista.', 'warning');
                return;
            }
        });
    }
});

