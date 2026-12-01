document.addEventListener('DOMContentLoaded', () => {
    const selectProduto = document.getElementById('select-produto');
    const selectTipo = document.getElementById('select-tipo');
    const inputQuantidade = document.getElementById('input-quantidade');
    const inputPreco = document.getElementById('input-preco');
    const infoEstoque = document.getElementById('info-estoque');
    const valorEstoque = document.getElementById('valor-estoque');
    const infoSubtotal = document.getElementById('info-subtotal');
    const valorSubtotal = document.getElementById('valor-subtotal');

    if (!selectProduto) return;

    // Ao selecionar ou carregar um produto: mostra estoque e preço atuais.
    function atualizarProdutoSelecionado() {
        const option = selectProduto.options[selectProduto.selectedIndex];
        const estoque = option.dataset.estoque;
        const preco = option.dataset.preco;

        if (estoque !== undefined && option.value !== "") {
            valorEstoque.textContent = estoque;
            infoEstoque.style.display = 'block';
            inputPreco.value = Number(preco) > 0 ? Number(preco).toFixed(2) : '';
        } else {
            infoEstoque.style.display = 'none';
            inputPreco.value = '';
        }

        atualizarSubtotal();
    }

    selectProduto.addEventListener('change', atualizarProdutoSelecionado);

    function atualizarPrecoMinimo() {
        inputPreco.min = selectTipo.value === 'entrada' ? '0.01' : '0';
    }

    selectTipo.addEventListener('change', atualizarPrecoMinimo);

    // Atualiza o subtotal ao digitar quantidade ou preço
    function atualizarSubtotal() {
        const qtd = parseFloat(inputQuantidade.value) || 0;
        const preco = parseFloat(inputPreco.value) || 0;
        const total = qtd * preco;

        if (qtd > 0 && preco > 0) {
            valorSubtotal.textContent = total.toLocaleString('pt-BR', {
                style: 'currency',
                currency: 'BRL'
            });
            infoSubtotal.style.display = 'block';
        } else {
            infoSubtotal.style.display = 'none';
        }
    }

    inputQuantidade.addEventListener('input', atualizarSubtotal);
    inputPreco.addEventListener('input', atualizarSubtotal);
    atualizarProdutoSelecionado();
    atualizarPrecoMinimo();
});
