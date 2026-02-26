/**
 * JavaScript para Gerenciamento de Produtos (Admin)
 */

document.addEventListener('DOMContentLoaded', function() {
    // Máscara de preço e custo no formulário de novo produto
    const inputPreco = document.getElementById('preco');
    if (inputPreco && typeof aplicarMascaraValor === 'function') {
        aplicarMascaraValor(inputPreco);
    }
    const inputCustoFab = document.getElementById('custo_fabricacao');
    if (inputCustoFab && typeof aplicarMascaraValor === 'function') {
        aplicarMascaraValor(inputCustoFab);
    }
    
    // Máscara de preço e custo no formulário de editar produto
    const inputPrecoEditar = document.getElementById('editar-produto-preco-admin');
    if (inputPrecoEditar && typeof aplicarMascaraValor === 'function') {
        aplicarMascaraValor(inputPrecoEditar);
    }
    const inputCustoEditar = document.getElementById('editar-produto-custo-fabricacao-admin');
    if (inputCustoEditar && typeof aplicarMascaraValor === 'function') {
        aplicarMascaraValor(inputCustoEditar);
    }
    
    // Botões de editar produto
    document.querySelectorAll('.editar-produto-admin').forEach(btn => {
        btn.addEventListener('click', function() {
            const produtoId = this.dataset.produtoId;
            const produtoNome = this.dataset.produtoNome;
            const produtoPreco = parseFloat(this.dataset.produtoPreco).toFixed(2).replace('.', ',');
            const produtoQuantidade = this.dataset.produtoQuantidade;
            const produtoCustoFab = this.dataset.produtoCustoFabricacao != null ? parseFloat(this.dataset.produtoCustoFabricacao).toFixed(2).replace('.', ',') : '0,00';
            
            document.getElementById('editar-produto-id-admin').value = produtoId;
            document.getElementById('editar-produto-nome-admin').value = produtoNome;
            document.getElementById('editar-produto-preco-admin').value = produtoPreco;
            document.getElementById('editar-produto-quantidade-admin').value = produtoQuantidade;
            const inputCusto = document.getElementById('editar-produto-custo-fabricacao-admin');
            if (inputCusto) inputCusto.value = produtoCustoFab;
            
            const modal = new bootstrap.Modal(document.getElementById('modalEditarProdutoAdmin'));
            modal.show();
        });
    });
    
    // Formulário de editar produto
    const formEditarProduto = document.getElementById('formEditarProdutoAdmin');
    if (formEditarProduto) {
        formEditarProduto.addEventListener('submit', async function(e) {
            e.preventDefault();
            
            const produtoId = document.getElementById('editar-produto-id-admin').value;
            const nome = document.getElementById('editar-produto-nome-admin').value.trim();
            const preco = document.getElementById('editar-produto-preco-admin').value.trim();
            const custoFabricacao = (document.getElementById('editar-produto-custo-fabricacao-admin') && document.getElementById('editar-produto-custo-fabricacao-admin').value.trim()) || '0';
            const quantidade = parseInt(document.getElementById('editar-produto-quantidade-admin').value) || 0;
            
            if (!nome || !preco) {
                mostrarModal('Erro', 'Por favor, preencha todos os campos obrigatórios.', 'danger');
                return;
            }
            
            if (quantidade < 0) {
                mostrarModal('Erro', 'A quantidade não pode ser negativa.', 'danger');
                return;
            }
            
            const btnSubmit = this.querySelector('button[type="submit"]');
            const textoOriginal = btnSubmit.innerHTML;
            btnSubmit.disabled = true;
            btnSubmit.innerHTML = '<span class="spinner-border spinner-border-sm"></span> Salvando...';
            
            try {
                const response = await fetch(`/admin/produto/${produtoId}/editar`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify({ nome, preco, quantidade, custo_fabricacao: custoFabricacao })
                });
                
                const data = await response.json();
                
                if (response.ok) {
                    mostrarModal('Sucesso', data.mensagem, 'success');
                    const modal = bootstrap.Modal.getInstance(document.getElementById('modalEditarProdutoAdmin'));
                    modal.hide();
                    
                    setTimeout(() => {
                        location.reload();
                    }, 1000);
                } else {
                    mostrarModal('Erro', data.erro || 'Erro ao atualizar produto', 'danger');
                    btnSubmit.disabled = false;
                    btnSubmit.innerHTML = textoOriginal;
                }
            } catch (error) {
                console.error('Erro:', error);
                mostrarModal('Erro', 'Erro ao processar requisição. Tente novamente.', 'danger');
                btnSubmit.disabled = false;
                btnSubmit.innerHTML = textoOriginal;
            }
        });
    }
    
    // Botões de ativar/desativar produto
    document.querySelectorAll('.toggle-produto-admin').forEach(btn => {
        btn.addEventListener('click', async function() {
            const produtoId = this.dataset.produtoId;
            const ativo = this.dataset.produtoAtivo === 'true';
            
            const confirmado = await confirmarAcao(
                `${ativo ? 'Desativar' : 'Ativar'} Produto`,
                `Deseja ${ativo ? 'desativar' : 'ativar'} este produto?`
            );
            
            if (!confirmado) return;
            
            this.disabled = true;
            const textoOriginal = this.innerHTML;
            this.innerHTML = '<span class="spinner-border spinner-border-sm"></span>';
            
            try {
                const response = await fetch(`/admin/produto/${produtoId}/toggle`, {
                    method: 'POST'
                });
                
                const data = await response.json();
                
                if (response.ok) {
                    mostrarModal('Sucesso', data.mensagem, 'success');
                    setTimeout(() => {
                        location.reload();
                    }, 1000);
                } else {
                    mostrarModal('Erro', data.erro || 'Erro ao atualizar produto', 'danger');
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
    
    // Botões de excluir produto
    document.querySelectorAll('.excluir-produto-admin').forEach(btn => {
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
                const response = await fetch(`/admin/produto/${produtoId}/excluir`, {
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




