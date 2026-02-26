/**
 * JavaScript para Gerenciamento de Produtos da Barraca
 */

document.addEventListener('DOMContentLoaded', function() {
    // Máscara de preço no formulário de novo produto
    const inputPreco = document.getElementById('produtoPreco');
    if (inputPreco) {
        // Garantir que a função existe antes de chamar
        if (typeof aplicarMascaraValor === 'function') {
            aplicarMascaraValor(inputPreco);
        } else {
            // Fallback se a função não estiver disponível
            inputPreco.addEventListener('input', function(e) {
                let valor = e.target.value.replace(/\D/g, '');
                valor = (valor / 100).toFixed(2) + '';
                valor = valor.replace('.', ',');
                valor = valor.replace(/\B(?=(\d{3})+(?!\d))/g, '.');
                e.target.value = valor;
            });
        }
    }
    // Máscara de custo do produto no formulário de novo produto
    const inputCustoFab = document.getElementById('produtoCustoFabricacao');
    if (inputCustoFab && typeof aplicarMascaraValor === 'function') {
        aplicarMascaraValor(inputCustoFab);
    }
    
    // Formulário de novo produto
    const formNovoProduto = document.getElementById('formNovoProduto');
    if (formNovoProduto) {
        formNovoProduto.addEventListener('submit', async function(e) {
            e.preventDefault();
            
            const nome = document.getElementById('produtoNome').value.trim();
            const preco = document.getElementById('produtoPreco').value.trim();
            const custoFabricacao = (document.getElementById('produtoCustoFabricacao') && document.getElementById('produtoCustoFabricacao').value.trim()) || '0';
            const quantidade = parseInt(document.getElementById('produtoQuantidade').value) || 0;
            
            if (!nome || !preco) {
                mostrarModal('Erro', 'Por favor, preencha todos os campos obrigatórios.', 'danger');
                return;
            }
            
            if (quantidade < 0) {
                mostrarModal('Erro', 'A quantidade não pode ser negativa.', 'danger');
                return;
            }
            
            const btnSubmit = formNovoProduto.querySelector('button[type="submit"]');
            const textoOriginal = btnSubmit.innerHTML;
            btnSubmit.disabled = true;
            btnSubmit.innerHTML = '<span class="spinner-border spinner-border-sm"></span> Cadastrando...';
            
            try {
                const response = await fetch('/barraca/produto/novo', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify({ nome, preco, quantidade, custo_fabricacao: custoFabricacao })
                });
                
                const data = await response.json();
                
                if (response.ok) {
                    mostrarModal('Sucesso', data.mensagem, 'success');
                    formNovoProduto.reset();
                    const modal = bootstrap.Modal.getInstance(document.getElementById('modalNovoProduto'));
                    modal.hide();
                    
                    // Recarregar página após 1 segundo
                    setTimeout(() => {
                        location.reload();
                    }, 1000);
                } else {
                    mostrarModal('Erro', data.erro || 'Erro ao cadastrar produto', 'danger');
                }
            } catch (error) {
                console.error('Erro:', error);
                mostrarModal('Erro', 'Erro ao processar requisição. Tente novamente.', 'danger');
            } finally {
                btnSubmit.disabled = false;
                btnSubmit.innerHTML = textoOriginal;
            }
        });
    }
    
    // Botões de editar produto
    document.querySelectorAll('.editar-produto').forEach(btn => {
        btn.addEventListener('click', function() {
            const produtoId = this.dataset.produtoId;
            const produtoNome = this.dataset.produtoNome;
            const produtoPreco = parseFloat(this.dataset.produtoPreco).toFixed(2).replace('.', ',');
            const produtoQuantidade = this.dataset.produtoQuantidade;
            const produtoCustoFab = this.dataset.produtoCustoFabricacao != null ? parseFloat(this.dataset.produtoCustoFabricacao).toFixed(2).replace('.', ',') : '0,00';
            
            // Preencher modal de edição (se existir)
            const modalEditar = document.getElementById('modalEditarProduto');
            if (modalEditar) {
                document.getElementById('editar-produto-id').value = produtoId;
                document.getElementById('editar-produto-nome').value = produtoNome;
                document.getElementById('editar-produto-preco').value = produtoPreco;
                document.getElementById('editar-produto-quantidade').value = produtoQuantidade;
                const inputCustoEditar = document.getElementById('editar-produto-custo-fabricacao');
                if (inputCustoEditar) inputCustoEditar.value = produtoCustoFab;
                if (inputCustoEditar && typeof aplicarMascaraValor === 'function') aplicarMascaraValor(inputCustoEditar);
                
                const modal = new bootstrap.Modal(modalEditar);
                modal.show();
            }
        });
    });
    
    // Botões de ativar/desativar produto
    document.querySelectorAll('.toggle-produto').forEach(btn => {
        btn.addEventListener('click', function() {
            const produtoId = this.dataset.produtoId;
            const ativo = this.dataset.produtoAtivo === 'true';
            
            // Usar modal de confirmação
            confirmarAcao(
                `${ativo ? 'Desativar' : 'Ativar'} Produto`,
                `Deseja ${ativo ? 'desativar' : 'ativar'} este produto?`
            ).then(confirmar => {
                if (!confirmar) return;
                executarToggleProduto(produtoId, this);
            });
        });
    });
    
    // Botões de excluir produto
    document.querySelectorAll('.excluir-produto').forEach(btn => {
        btn.addEventListener('click', async function() {
            const produtoId = this.dataset.produtoId;
            const produtoNome = this.dataset.produtoNome;
            
            const confirmado = await confirmarAcao(
                'Excluir Produto',
                `Tem certeza que deseja excluir o produto <strong>${produtoNome}</strong>?<br><small class="text-muted">Esta ação não pode ser desfeita.</small>`
            );
            
            if (!confirmado) return;
            
            this.disabled = true;
            const textoOriginal = this.innerHTML;
            this.innerHTML = '<span class="spinner-border spinner-border-sm"></span>';
            
            try {
                const response = await fetch(`/barraca/produto/${produtoId}/excluir`, {
                    method: 'POST'
                });
                
                const data = await response.json();
                
                if (response.ok) {
                    mostrarModal('Sucesso', data.mensagem, 'success');
                    setTimeout(() => {
                        location.reload();
                    }, 1000);
                } else {
                    mostrarModal('Erro', data.erro || 'Erro ao excluir produto', 'danger');
                    this.disabled = false;
                    this.innerHTML = textoOriginal;
                }
            } catch (error) {
                console.error('Erro:', error);
                mostrarModal('Erro', 'Erro ao processar requisição. Tente novamente.', 'danger');
                this.disabled = false;
                this.innerHTML = textoOriginal;
            }
        });
    });
});

// Função para executar toggle do produto
async function executarToggleProduto(produtoId, btnElement) {
    btnElement.disabled = true;
    const textoOriginal = btnElement.innerHTML;
    btnElement.innerHTML = '<span class="spinner-border spinner-border-sm"></span>';
    
    try {
        const response = await fetch(`/barraca/produto/${produtoId}/toggle`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            }
        });
        
        const data = await response.json();
        
        if (response.ok) {
            mostrarModal('Sucesso', data.mensagem, 'success');
            setTimeout(() => {
                location.reload();
            }, 1000);
        } else {
            mostrarModal('Erro', data.erro || 'Erro ao atualizar produto', 'danger');
            btnElement.disabled = false;
            btnElement.innerHTML = textoOriginal;
        }
    } catch (error) {
        console.error('Erro:', error);
        mostrarModal('Erro', 'Erro ao processar requisição. Tente novamente.', 'danger');
        btnElement.disabled = false;
        btnElement.innerHTML = textoOriginal;
    }
}
