/**
 * Sistema de seleção de barracas com busca e filtros
 * Melhora a UX/UI para seleção múltipla de barracas
 */

document.addEventListener('DOMContentLoaded', function() {
    const container = document.getElementById('barraca-select-container');
    if (!container) return;

    // Elementos
    const searchInput = container.querySelector('#barraca-search');
    const selectAllBtn = container.querySelector('#select-all-barracas');
    const deselectAllBtn = container.querySelector('#deselect-all-barracas');
    const counter = container.querySelector('#barraca-counter');
    const barracasList = container.querySelector('#barracas-list');
    const checkboxes = container.querySelectorAll('input[type="checkbox"][name="barraca_id"]');

    if (!searchInput || !barracasList) return;

    // Atualizar contador
    function updateCounter() {
        const checked = container.querySelectorAll('input[type="checkbox"][name="barraca_id"]:checked').length;
        const total = checkboxes.length;
        const visible = container.querySelectorAll('#barracas-list .barraca-item:not(.d-none)').length;
        
        if (counter) {
            counter.textContent = `${checked} de ${total} selecionada${checked !== 1 ? 's' : ''}`;
            counter.className = checked > 0 ? 'badge bg-success' : 'badge bg-secondary';
        }
    }

    // Busca em tempo real
    searchInput.addEventListener('input', function(e) {
        const searchTerm = e.target.value.toLowerCase().trim();
        const items = barracasList.querySelectorAll('.barraca-item');
        let visibleCount = 0;
        const clearBtn = container.querySelector('#clear-search');

        // Mostrar/ocultar botão de limpar
        if (clearBtn) {
            if (searchTerm !== '') {
                clearBtn.classList.remove('d-none');
            } else {
                clearBtn.classList.add('d-none');
            }
        }

        items.forEach(item => {
            const nome = item.querySelector('.barraca-nome')?.textContent.toLowerCase() || '';
            const usuarios = item.querySelector('.barraca-usuarios')?.textContent.toLowerCase() || '';
            
            if (nome.includes(searchTerm) || usuarios.includes(searchTerm) || searchTerm === '') {
                item.classList.remove('d-none');
                visibleCount++;
            } else {
                item.classList.add('d-none');
            }
        });

        // Mostrar mensagem se não houver resultados
        const noResults = barracasList.querySelector('.no-results');
        if (visibleCount === 0 && searchTerm !== '') {
            if (!noResults) {
                const msg = document.createElement('div');
                msg.className = 'no-results text-center py-4 text-muted';
                msg.innerHTML = '<i class="bi bi-search me-2"></i>Nenhuma barraca encontrada';
                barracasList.appendChild(msg);
            }
        } else if (noResults) {
            noResults.remove();
        }
    });

    // Selecionar todas as visíveis
    if (selectAllBtn) {
        selectAllBtn.addEventListener('click', function() {
            const visibleItems = barracasList.querySelectorAll('.barraca-item:not(.d-none)');
            visibleItems.forEach(item => {
                const checkbox = item.querySelector('input[type="checkbox"]');
                if (checkbox && !checkbox.checked) {
                    checkbox.checked = true;
                    checkbox.dispatchEvent(new Event('change'));
                }
            });
            updateCounter();
        });
    }

    // Desmarcar todas
    if (deselectAllBtn) {
        deselectAllBtn.addEventListener('click', function() {
            checkboxes.forEach(cb => {
                if (cb.checked) {
                    cb.checked = false;
                    cb.dispatchEvent(new Event('change'));
                }
            });
            updateCounter();
        });
    }

    // Atualizar contador ao mudar checkboxes
    checkboxes.forEach(checkbox => {
        checkbox.addEventListener('change', function() {
            const item = this.closest('.barraca-item');
            if (item) {
                if (this.checked) {
                    item.classList.add('selected');
                    item.style.borderColor = '#32CD32';
                    item.style.background = '#E6FFE6';
                } else {
                    item.classList.remove('selected');
                    item.style.borderColor = '#e5e7eb';
                    item.style.background = 'white';
                }
            }
            updateCounter();
        });

        // Marcar como selecionado se já estiver checked
        if (checkbox.checked) {
            const item = checkbox.closest('.barraca-item');
            if (item) {
                item.classList.add('selected');
                item.style.borderColor = '#32CD32';
                item.style.background = '#E6FFE6';
            }
        }
    });
    
    // Tornar o card inteiro clicável (se não tiver onclick já definido)
    const barracaItems = barracasList.querySelectorAll('.barraca-item');
    barracaItems.forEach(item => {
        // Verificar se já tem onclick definido no HTML
        if (!item.getAttribute('onclick')) {
            item.addEventListener('click', function(e) {
                // Evitar duplo clique se clicar diretamente no checkbox ou label
                if (e.target.tagName === 'INPUT' || e.target.tagName === 'LABEL') {
                    return;
                }
                const checkbox = this.querySelector('input[type="checkbox"]');
                if (checkbox) {
                    checkbox.checked = !checkbox.checked;
                    checkbox.dispatchEvent(new Event('change'));
                }
            });
        }
    });

    // Inicializar contador
    updateCounter();

    // Limpar busca ao clicar no X
    const clearBtn = container.querySelector('#clear-search');
    if (clearBtn) {
        clearBtn.addEventListener('click', function() {
            searchInput.value = '';
            searchInput.dispatchEvent(new Event('input'));
            searchInput.focus();
        });
    }
});

