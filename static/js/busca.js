/**
 * JavaScript para busca em tabelas
 * Funcionalidade genérica de busca/filtro em tempo real
 */

/**
 * JavaScript para busca em tabelas
 * Funcionalidade genérica de busca/filtro em tempo real
 * Compatível com mobile (touch + input/keyup)
 */

function initCampoBusca(campo) {
    const tabelaId = campo.dataset.tabela;
    if (!tabelaId) return;
    
    function aplicarFiltro() {
        const termo = campo.value;
        filtrarTabela(tabelaId, termo);
    }
    
    // input + keyup para funcionar em mobile (alguns dispositivos atrasam ou não disparam input)
    campo.addEventListener('input', aplicarFiltro);
    campo.addEventListener('keyup', aplicarFiltro);
    
    // Mobile: ao tocar no ícone ou na área do campo, focar o input (ajuda em alguns dispositivos)
    const container = campo.closest('.input-group');
    if (container && 'ontouchstart' in window) {
        container.style.cursor = 'text';
        container.addEventListener('click', function(e) {
            if (e.target === campo) return;
            if (e.target.closest('.btn-limpar-busca')) return;
            e.preventDefault();
            campo.focus();
        });
    }
    
    // Botão limpar
    if (!container) return;
    if (container.querySelector('.btn-limpar-busca')) return;
    
    const btnLimpar = document.createElement('button');
    btnLimpar.type = 'button';
    btnLimpar.className = 'btn btn-sm btn-outline-secondary btn-limpar-busca';
    btnLimpar.innerHTML = '<i class="bi bi-x"></i>';
    btnLimpar.style.display = 'none';
    btnLimpar.setAttribute('aria-label', 'Limpar busca');
    btnLimpar.addEventListener('click', function() {
        campo.value = '';
        filtrarTabela(tabelaId, '');
        this.style.display = 'none';
        campo.focus();
    });
    campo.addEventListener('input', function() {
        btnLimpar.style.display = this.value ? 'block' : 'none';
        btnLimpar.style.pointerEvents = this.value ? 'auto' : 'none';
    });
    container.appendChild(btnLimpar);
}

document.addEventListener('DOMContentLoaded', function() {
    const camposBusca = document.querySelectorAll('.campo-busca');
    camposBusca.forEach(initCampoBusca);
});

/**
 * Filtrar tabela por termo de busca
 * @param {string} tabelaId - ID da tabela
 * @param {string} termo - Termo de busca
 */
function filtrarTabela(tabelaId, termo) {
    const tabela = document.getElementById(tabelaId);
    if (!tabela) return;
    
    const linhas = tabela.querySelectorAll('tbody tr');
    const termoLower = termo.toLowerCase().trim();
    let linhasVisiveis = 0;
    
    linhas.forEach(linha => {
        const texto = linha.textContent.toLowerCase();
        const corresponde = texto.includes(termoLower);
        
        if (corresponde) {
            linha.style.display = '';
            linhasVisiveis++;
        } else {
            linha.style.display = 'none';
        }
    });
    
    // Mostrar mensagem se não houver resultados
    const tbody = tabela.querySelector('tbody');
    let mensagemVazia = tbody.querySelector('.mensagem-sem-resultados');
    
    if (termo && linhasVisiveis === 0) {
        if (!mensagemVazia) {
            mensagemVazia = document.createElement('tr');
            mensagemVazia.className = 'mensagem-sem-resultados';
            mensagemVazia.innerHTML = `
                <td colspan="100%" class="text-center py-5">
                    <i class="bi bi-search fs-1 text-muted"></i>
                    <p class="text-muted mt-3 mb-0">Nenhum resultado encontrado para "<strong>${termo}</strong>"</p>
                </td>
            `;
            tbody.appendChild(mensagemVazia);
        }
    } else {
        if (mensagemVazia) {
            mensagemVazia.remove();
        }
    }
    
    // Atualizar contador se existir
    const contador = document.getElementById(tabelaId + '-contador');
    if (contador) {
        const total = linhas.length;
        contador.textContent = termo ? `${linhasVisiveis} de ${total}` : total;
    }
}




