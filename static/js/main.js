/**
* JavaScript Principal - MyEventHub
*/

// Auto-dismiss alerts após 5 segundos
document.addEventListener('DOMContentLoaded', function() {
    const alerts = document.querySelectorAll('.alert:not(.alert-permanent)');
    alerts.forEach(function(alert) {
        setTimeout(function() {
            const bsAlert = new bootstrap.Alert(alert);
            bsAlert.close();
        }, 5000);
    });
    
    // Corrigir posicionamento do dropdown do navbar no desktop
    const navbarDropdown = document.getElementById('navbarDropdown');
    if (navbarDropdown) {
        const dropdownElement = navbarDropdown.closest('.dropdown');
        const dropdownMenu = dropdownElement?.querySelector('.dropdown-menu');
        
        if (dropdownMenu && window.innerWidth >= 992) {
            // Forçar posicionamento estático no desktop para desabilitar Popper.js
            dropdownMenu.setAttribute('data-bs-popper', 'static');
            
            // Função para corrigir posicionamento
            function corrigirPosicionamentoDropdown() {
                if (window.innerWidth >= 992) {
                    // Remover qualquer estilo inline que o Popper.js possa ter adicionado
                    dropdownMenu.style.removeProperty('position');
                    dropdownMenu.style.removeProperty('top');
                    dropdownMenu.style.removeProperty('left');
                    dropdownMenu.style.removeProperty('right');
                    dropdownMenu.style.removeProperty('bottom');
                    dropdownMenu.style.removeProperty('transform');
                    dropdownMenu.style.removeProperty('inset');
                    dropdownMenu.style.removeProperty('margin-top');
                    
                    // Aplicar posicionamento correto
                    dropdownMenu.style.position = 'absolute';
                    dropdownMenu.style.right = '0';
                    dropdownMenu.style.left = 'auto';
                    dropdownMenu.style.top = '100%';
                    dropdownMenu.style.marginTop = '0.125rem';
                    dropdownMenu.style.transform = 'none';
                }
            }
            
            // Corrigir quando o dropdown é aberto
            navbarDropdown.addEventListener('show.bs.dropdown', function() {
                corrigirPosicionamentoDropdown();
            });
            
            // Corrigir após o dropdown ser mostrado
            navbarDropdown.addEventListener('shown.bs.dropdown', function() {
                corrigirPosicionamentoDropdown();
                // Forçar novamente após um pequeno delay para garantir
                setTimeout(corrigirPosicionamentoDropdown, 10);
            });
            
            // Corrigir quando a janela é redimensionada
            window.addEventListener('resize', function() {
                if (dropdownMenu.classList.contains('show')) {
                    corrigirPosicionamentoDropdown();
                }
            });
        }
    }
});

// Formatação de valores monetários
function formatarMoeda(valor) {
    return new Intl.NumberFormat('pt-BR', {
        style: 'currency',
        currency: 'BRL'
    }).format(valor);
}

// Máscara para input de valor
function aplicarMascaraValor(input) {
    input.addEventListener('input', function(e) {
        let valor = e.target.value.replace(/\D/g, '');
        valor = (valor / 100).toFixed(2) + '';
        valor = valor.replace('.', ',');
        valor = valor.replace(/\B(?=(\d{3})+(?!\d))/g, '.');
        e.target.value = valor;
    });
}

// Aplicar máscara em todos os inputs de valor
document.addEventListener('DOMContentLoaded', function() {
    const inputsValor = document.querySelectorAll('input[name="valor"], input[name="preco"]');
    inputsValor.forEach(function(input) {
        // Não aplicar máscara se o input tiver o atributo data-no-mask
        if (!input.hasAttribute('data-no-mask')) {
            aplicarMascaraValor(input);
        }
    });
});

// Função global para mostrar modal de mensagem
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
    
    // Definir cor do header baseado no tipo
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

// Função para confirmar ação (retorna Promise)
function confirmarAcao(titulo, mensagem) {
    return new Promise((resolve) => {
        const modalEl = document.getElementById('modalMensagem');
        if (!modalEl) {
            resolve(confirm(mensagem));
            return;
        }
        
        const modal = new bootstrap.Modal(modalEl);
        const header = document.getElementById('modalMensagemHeader');
        const tituloEl = document.getElementById('modalMensagemTitulo');
        const corpoEl = document.getElementById('modalMensagemCorpo');
        const footer = modalEl.querySelector('.modal-footer');
        
        header.className = 'modal-header bg-warning text-dark';
        tituloEl.textContent = titulo;
        corpoEl.innerHTML = mensagem;
        
        // Salvar HTML original do footer
        const footerOriginal = footer.innerHTML;
        
        // Criar botões de confirmação
        footer.innerHTML = `
            <button type="button" class="btn btn-secondary" data-bs-dismiss="modal" id="btnCancelarAcao">Cancelar</button>
            <button type="button" class="btn btn-primary" id="btnConfirmarAcao">Confirmar</button>
        `;
        
        modal.show();
        
        const btnConfirmar = document.getElementById('btnConfirmarAcao');
        const btnCancelar = document.getElementById('btnCancelarAcao');
        
        btnConfirmar.addEventListener('click', function() {
            footer.innerHTML = footerOriginal;
            modal.hide();
            resolve(true);
        }, { once: true });
        
        btnCancelar.addEventListener('click', function() {
            footer.innerHTML = footerOriginal;
            modal.hide();
            resolve(false);
        }, { once: true });
        
        // Resolver como false se fechar o modal de outra forma
        modalEl.addEventListener('hidden.bs.modal', function() {
            footer.innerHTML = footerOriginal;
            resolve(false);
        }, { once: true });
    });
}

