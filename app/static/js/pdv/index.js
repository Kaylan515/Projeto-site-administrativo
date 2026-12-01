// ── Estado Global do PDV ─────────────────────────────────────
let carrinho = [];
let clienteAtual = {
    id: 0,
    associado: false
};
let cartoesSalvosCliente = [];

// Obtém a percentagem de desconto configurada no body
const descontoAssociadoPercent = parseFloat(document.body.dataset.descontoAssociado || 0);

document.addEventListener('DOMContentLoaded', () => {
    // 1. Inicializar Dropdown Customizado de Clientes
    initCartoesSalvos();
    initCustomDropdown();

    // 2. Inicializar Filtro de Busca de Produtos
    initBuscaProdutos();
    initPagamentoDinheiro();
    initPagamentoPix();
    document.querySelectorAll('.payment-amount').forEach(input => input.addEventListener('input', atualizarPagamentos));
    document.querySelectorAll('[data-remove-payment]').forEach(button => {
        button.addEventListener('click', () => {
            const pix = button.dataset.removePayment === 'PIX';
            const remover = () => {
                document.getElementById(pix ? 'payment-pix' : 'payment-dinheiro').value = '';
                if (pix) document.getElementById('input-pix-recebido').value = 'false';
                else cashPayment = null;
                atualizarPagamentos();
            };
            if (pix) {
                window.showAppConfirm('Remover o PIX desta venda? Isso não estorna um valor já recebido no banco.', remover);
            } else {
                remover();
            }
        });
    });
    atualizarPagamentos();
});

// ── 1. DROPDOWN CUSTOMIZADO DE CLIENTES ───────────────────────
function initCustomDropdown() {
    const dropdown = document.getElementById('cliente-dropdown');
    if (!dropdown) return;

    const selectedText = document.getElementById('dropdown-selected-text');
    const optionsList = document.getElementById('dropdown-options-list');
    const hiddenInput = document.getElementById('input-cliente-id');

    dropdown.querySelector('.dropdown-selected').addEventListener('click', (e) => {
        e.stopPropagation();
        dropdown.classList.toggle('ativo');
    });

    document.addEventListener('click', () => {
        dropdown.classList.remove('ativo');
    });

    optionsList.addEventListener('click', (e) => {
        const option = e.target.closest('.dropdown-option');
        if (!option) return;

        optionsList.querySelectorAll('.dropdown-option').forEach(opt => opt.classList.remove('selected'));
        option.classList.add('selected');
        selectedText.textContent = option.textContent.trim();

        const valorId = option.dataset.value;
        const isAssociado = option.dataset.associado === 'true';

        hiddenInput.value = valorId;
        clienteAtual.id = parseInt(valorId);
        clienteAtual.associado = isAssociado;
        document.querySelectorAll('[data-card-type]').forEach(fieldset => {
            fieldset.querySelectorAll('input').forEach(input => { input.value = ''; });
            const savedCardSelect = fieldset.querySelector('.saved-card-select');
            if (savedCardSelect) savedCardSelect.value = '';
        });
        carregarCartoesSalvos(clienteAtual.id);

        const badge = document.getElementById('badge-desconto');
        if (badge) {
            badge.style.display = isAssociado ? 'block' : 'none';
        }

        renderizarCarrinho();
        dropdown.classList.remove('ativo');
    });
}

function initCartoesSalvos() {
    const dialog = document.getElementById('saved-cards-dialog');
    const abrir = document.getElementById('manage-saved-cards');
    const fechar = document.getElementById('saved-cards-close');
    const form = document.getElementById('saved-card-form');
    if (!dialog || !abrir || !form) return;

    abrir.addEventListener('click', () => {
        if (!clienteAtual.id) return;
        dialog.showModal();
        carregarCartoesSalvos(clienteAtual.id);
    });
    fechar?.addEventListener('click', () => dialog.close());
    form.addEventListener('submit', async event => {
        event.preventDefault();
        if (!clienteAtual.id) return;
        const dados = Object.fromEntries(new FormData(form));
        dados.consentimento = form.elements.consentimento.checked;
        const status = document.getElementById('saved-cards-status');
        try {
            const response = await fetch(`/pdv/cartoes-salvos/${clienteAtual.id}`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(dados),
            });
            if (!response.ok) {
                const detalhe = await response.json().catch(() => ({}));
                throw new Error(detalhe.detail || 'Não foi possível salvar o cartão.');
            }
            form.reset();
            status.textContent = 'Referência do cartão salva para este cliente.';
            await carregarCartoesSalvos(clienteAtual.id);
        } catch (error) {
            status.textContent = error.message || 'Não foi possível salvar o cartão.';
        }
    });

    document.querySelectorAll('.saved-card-select').forEach(select => {
        select.addEventListener('change', () => {
            const card = cartoesSalvosCliente.find(item => String(item.id) === select.value);
            if (!card) return;
            const tipo = select.dataset.cardType;
            const fieldset = select.closest('fieldset');
            fieldset.querySelector(`[name="final_${tipo}"]`).value = card.ultimos_quatro;
            fieldset.querySelector(`[name="bandeira_${tipo}"]`).value = card.bandeira;
            fieldset.querySelector(`[name="titular_${tipo}"]`).value = card.titular;
            fieldset.querySelector(`[name="validade_${tipo}"]`).value = card.validade;
        });
    });
}

async function carregarCartoesSalvos(clienteId) {
    const abrir = document.getElementById('manage-saved-cards');
    const status = document.getElementById('saved-cards-status');
    const lista = document.getElementById('saved-cards-list');
    cartoesSalvosCliente = [];
    abrir.disabled = !clienteId;
    if (!clienteId) {
        status.textContent = 'Selecione um cliente para gerenciar cartões salvos.';
        desenharOpcoesCartaoSalvo();
        renderizarCartoesSalvos();
        return;
    }

    status.textContent = 'Carregando referências salvas…';
    try {
        const response = await fetch(`/pdv/cartoes-salvos/${clienteId}`);
        if (!response.ok) throw new Error('Não foi possível carregar os cartões salvos.');
        cartoesSalvosCliente = await response.json();
        status.textContent = cartoesSalvosCliente.length
            ? 'Selecione um cartão salvo nos detalhes do pagamento ou cadastre outro abaixo.'
            : 'Este cliente ainda não tem cartões salvos.';
        desenharOpcoesCartaoSalvo();
        renderizarCartoesSalvos();
    } catch {
        status.textContent = 'Não foi possível carregar os cartões salvos.';
    }
}

function desenharOpcoesCartaoSalvo() {
    document.querySelectorAll('.saved-card-select').forEach(select => {
        const tipo = select.dataset.cardType;
        const opcoes = cartoesSalvosCliente.filter(card => card.tipo === tipo).map(card =>
            new Option(`${card.bandeira} •••• ${card.ultimos_quatro} · ${card.validade}`, String(card.id))
        );
        select.replaceChildren(new Option('Preencher manualmente', ''), ...opcoes);
    });
}

function renderizarCartoesSalvos() {
    const lista = document.getElementById('saved-cards-list');
    if (!lista) return;
    if (!cartoesSalvosCliente.length) {
        lista.replaceChildren();
        return;
    }
    lista.replaceChildren(...cartoesSalvosCliente.map(card => {
        const linha = document.createElement('div');
        linha.className = 'saved-card-row';
        const descricao = document.createElement('span');
        descricao.textContent = `${card.tipo === 'debito' ? 'Débito' : 'Crédito'} · ${card.bandeira} ·•••• ${card.ultimos_quatro} · ${card.titular} · ${card.validade}`;
        const remover = document.createElement('button');
        remover.type = 'button';
        remover.className = 'btn-secondary';
        remover.textContent = 'Remover';
        remover.addEventListener('click', () => excluirCartaoSalvo(card.id));
        linha.append(descricao, remover);
        return linha;
    }));
}

async function excluirCartaoSalvo(cartaoId) {
    const status = document.getElementById('saved-cards-status');
    try {
        const response = await fetch(`/pdv/cartoes-salvos/${clienteAtual.id}/${cartaoId}`, { method: 'DELETE' });
        if (!response.ok) throw new Error('Não foi possível remover o cartão.');
        status.textContent = 'Cartão removido.';
        await carregarCartoesSalvos(clienteAtual.id);
    } catch {
        status.textContent = 'Não foi possível remover o cartão.';
    }
}

// ── 2. SELECIONAR FORMA DE PAGAMENTO (BOTÕES) ────────────────
function selecionarPagamento(botaoElement) {
    if (!carrinho.length) return;
    if (botaoElement.dataset.value === 'Dinheiro') { abrirPagamentoDinheiro(); return; }
    if (botaoElement.dataset.value === 'PIX') { abrirPagamentoPix(); return; }
    return abrirCartoesTeste(botaoElement);
}

async function abrirCartoesTeste(botao) {
    const metodo = botao.dataset.value;
    const tipo = metodo === 'Cartão de Débito' ? 'debito' : 'credito';
    const clienteId = clienteAtual.id;
    const dialog = document.getElementById('card-test-dialog');
    const form = document.getElementById('card-test-form');
    const status = document.getElementById('card-test-status');
    const lista = document.getElementById('card-test-profile');
    const valor = document.getElementById('card-test-amount');
    const salvar = document.getElementById('card-test-save');
    const pagar = document.getElementById('card-test-pay');
    const campoManual = document.getElementById('payment-' + tipo);
    const url = '/pdv/cartoes-teste/' + clienteId;
    const sessao = new AbortController();
    const { valores, pago } = lerPagamentos();
    let cartoes = [];
    let ocupado = false;

    function atualizarBotoes() {
        const cartao = cartoes.find(item => item.perfil === lista.value);
        salvar.disabled = ocupado || !cartao || cartao.salvo;
        pagar.disabled = ocupado || !cartao?.salvo;
    }

    async function consultar(caminho, dados) {
        const opcoes = { signal: sessao.signal };
        if (dados) {
            opcoes.method = 'POST';
            opcoes.headers = { 'Content-Type': 'application/json' };
            opcoes.body = JSON.stringify(dados);
        }
        const resposta = await fetch(url + caminho, opcoes);
        if (!resposta.ok) throw new Error('Falha na operação');
        return resposta.json();
    }

    async function executar(acao) {
        ocupado = true;
        atualizarBotoes();
        try {
            await acao();
        } catch {
            if (!sessao.signal.aborted) status.textContent = 'Não foi possível concluir. Tente novamente.';
        } finally {
            if (!sessao.signal.aborted) {
                ocupado = false;
                atualizarBotoes();
            }
        }
    }

    function renderizarCartoes(selecionado) {
        lista.replaceChildren(...cartoes.map(cartao =>
            new Option(cartao.rotulo + (cartao.salvo ? ' (salvo)' : ''), cartao.perfil)
        ));
        if (selecionado) lista.value = selecionado;
    }

    document.getElementById('card-test-title').textContent = metodo + ' · Ambiente de teste';
    status.textContent = clienteId ? 'Carregando cartões…' : 'Selecione um cliente no PDV para cadastrar um cartão de teste.';
    form.hidden = !clienteId;
    lista.replaceChildren();
    valor.value = (Math.max(0, totalVendaCentavos() - pago + valores[metodo]) / 100).toFixed(2).replace('.', ',');
    lista.onchange = atualizarBotoes;
    salvar.onclick = () => executar(async () => {
        const perfil = lista.value;
        await consultar('', { perfil });
        cartoes.find(cartao => cartao.perfil === perfil).salvo = true;
        renderizarCartoes(perfil);
        status.textContent = 'Cartão de teste salvo para este cliente.';
    });
    form.onsubmit = evento => {
        evento.preventDefault();
        if (pagar.disabled) return;
        const centavos = valorEmCentavos(valor.value);
        if (!centavos) {
            status.textContent = 'Informe um valor válido para simular o pagamento.';
            valor.focus();
            return;
        }
        return executar(async () => {
            const resultado = await consultar('/simular', { perfil: lista.value, centavos });
            status.textContent = resultado.aprovado
                ? 'Simulação aprovada no valor de ' + moedaBRL(resultado.centavos) + '.'
                : 'Pagamento recusado na simulação.';
        });
    };
    dialog.onclose = () => {
        sessao.abort();
        if (dialog.returnValue === 'manual') campoManual.focus();
    };
    dialog.returnValue = '';
    atualizarBotoes();
    dialog.showModal();
    if (clienteId) {
        await executar(async () => {
            const perfis = await consultar('');
            cartoes = perfis.filter(cartao => cartao.perfil.split('_')[0] === tipo);
            renderizarCartoes(cartoes.find(cartao => cartao.salvo)?.perfil);
            status.textContent = 'Escolha um cartão salvo ou adicione um novo cartão de teste.';
        });
    }
}

// ── 3. BUSCA / FILTRO DE PRODUTOS ─────────────────────────────
function initBuscaProdutos() {
    const inputBusca = document.getElementById('busca-produto');
    if (!inputBusca) return;

    inputBusca.addEventListener('input', (e) => {
        const termo = e.target.value.toLowerCase().trim();
        const cards = document.querySelectorAll('.produto-card');

        cards.forEach(card => {
            const nomeLower = card.dataset.nomeLower || '';
            if (nomeLower.includes(termo)) {
                card.style.display = 'flex';
            } else {
                card.style.display = 'none';
            }
        });
    });
}

// ── 4. GESTÃO DO CARRINHO ─────────────────────────────────────
function adicionarAoCarrinho(cardElement) {
    const id = parseInt(cardElement.dataset.id);
    const nome = cardElement.dataset.nome;
    const preco = parseFloat(cardElement.dataset.preco);
    const estoque = parseInt(cardElement.dataset.estoque);

    if (estoque <= 0) {
        alert('Este produto está sem estoque.');
        return;
    }

    const itemExistente = carrinho.find(item => item.id === id);

    if (itemExistente) {
        if (itemExistente.quantidade < estoque) {
            itemExistente.quantidade++;
        } else {
            alert('Quantidade máxima atingida para o estoque atual.');
        }
    } else {
        carrinho.push({
            id: id,
            nome: nome,
            preco: preco,
            quantidade: 1,
            estoque: estoque
        });
    }

    renderizarCarrinho();
}

function alterarQuantidade(id, delta) {
    const item = carrinho.find(i => i.id === id);
    if (!item) return;

    const novaQtd = item.quantidade + delta;

    if (novaQtd <= 0) {
        removerItem(id);
    } else if (novaQtd <= item.estoque) {
        item.quantidade = novaQtd;
        renderizarCarrinho();
    } else {
        alert('Estoque insuficiente.');
    }
}

function removerItem(id) {
    carrinho = carrinho.filter(i => i.id !== id);
    renderizarCarrinho();
}

function renderizarCarrinho() {
    const listaContainer = document.getElementById('lista-carrinho');
    const msgVazio = document.getElementById('msg-vazio');
    const totaisContainer = document.getElementById('totais');
    const btnFinalizar = document.getElementById('btn-finalizar');

    if (carrinho.length === 0) {
        listaContainer.innerHTML = `
            <div class="carrinho-vazio" id="msg-vazio">
                <span class="carrinho-vazio-icon">🛒</span>
                Clique nos produtos para adicionar
            </div>
        `;
        totaisContainer.style.display = 'none';
        btnFinalizar.disabled = true;
        document.getElementById('input-carrinho').value = '';
        atualizarPagamentos();
        return;
    }

    let htmlItens = '';
    let subtotal = 0;

    carrinho.forEach(item => {
        const totalItem = item.preco * item.quantidade;
        subtotal += totalItem;

        htmlItens += `
            <div class="carrinho-item">
                <div class="carrinho-item-info">
                    <span class="carrinho-item-nome">${item.nome}</span>
                    <span class="carrinho-item-preco">R$ ${item.preco.toFixed(2)} un</span>
                </div>
                <div class="carrinho-item-controlo">
                    <button type="button" class="carrinho-item-btn" onclick="alterarQuantidade(${item.id}, -1)">-</button>
                    <span>${item.quantidade}</span>
                    <button type="button" class="carrinho-item-btn" onclick="alterarQuantidade(${item.id}, 1)">+</button>
                    <button type="button" class="btn-remover" onclick="removerItem(${item.id})">🗑️</button>
                </div>
            </div>
        `;
    });

    listaContainer.innerHTML = htmlItens;
    totaisContainer.style.display = 'block';
    btnFinalizar.disabled = true;

    let descontoValor = 0;
    const linhaDesconto = document.getElementById('linha-desconto');
    const labelDesconto = document.getElementById('label-desconto');
    const valDesconto = document.getElementById('val-desconto');

    if (clienteAtual.associado && descontoAssociadoPercent > 0) {
        descontoValor = subtotal * (descontoAssociadoPercent / 100);
        labelDesconto.textContent = `Desconto (${descontoAssociadoPercent}%)`;
        valDesconto.textContent = `- R$ ${descontoValor.toFixed(2)}`;
        linhaDesconto.style.display = 'flex';
    } else {
        linhaDesconto.style.display = 'none';
    }

    const totalFinal = totalVendaCentavos() / 100;
    atualizarPagamentos();

    document.getElementById('val-subtotal').textContent = `R$ ${subtotal.toFixed(2)}`;
    document.getElementById('val-total').textContent = `R$ ${totalFinal.toFixed(2)}`;

    document.getElementById('input-carrinho').value = JSON.stringify(
        carrinho.map(item => ({
            produto_id: item.id,
            nome: item.nome,
            preco: item.preco,
            quantidade: item.quantidade
        }))
    );
}

// ── 5. FINALIZAR VENDA COM MODAL ESTILIZADO ───────────────────
function finalizarVenda() {
    if (carrinho.length === 0) {
        alert('O carrinho está vazio.');
        return;
    }

    if (!atualizarPagamentos()) return;
    if (!document.getElementById('form-venda').reportValidity()) return;
    const dinheiro = lerPagamentos().valores.Dinheiro;
    if (dinheiro > 0 && (!cashPayment || cashPayment.portion !== dinheiro)) { abrirPagamentoDinheiro(); return; }
    const resumo = dinheiro > 0 ? `\nDinheiro: ${moedaBRL(dinheiro)}\nRecebido: ${moedaBRL(cashPayment.received)}\nTroco: ${moedaBRL(cashPayment.received - dinheiro)}` : '';
    window.showAppConfirm(`Total da venda: ${moedaBRL(totalVendaCentavos())}${resumo}\n\nDeseja finalizar esta venda?`, submeterVenda);
}

function submeterVenda() {
    if (!atualizarPagamentos()) return;
    const obsInput = document.getElementById('obs-input');
    const inputObs = document.getElementById('input-obs');
    if (obsInput && inputObs) {
        inputObs.value = obsInput.value;
    }

    document.getElementById('form-venda').submit();
}
// Cash values use integer cents so the displayed change has no floating-point residue.
function valorEmCentavos(value) {
    const normalized = String(value).trim().replace(/\s/g, '');
    if (!/^(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d{1,2})?$/.test(normalized) && !/^\d+(?:\.\d{1,2})?$/.test(normalized)) return null;
    const grouped = /^\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?$/.test(normalized);
    const number = Number(normalized.includes(',') || grouped ? normalized.replace(/\./g, '').replace(',', '.') : normalized);
    const cents = Math.round(number * 100);
    return Number.isSafeInteger(cents) && cents >= 0 ? cents : null;
}
function totalVendaCentavos() {
    const subtotal = carrinho.reduce((sum, item) => sum + item.preco * item.quantidade, 0);
    const discount = clienteAtual.associado ? descontoAssociadoPercent : 0;
    return Math.round(Math.max(0, subtotal * (1 - discount / 100)) * 100);
}
const moedaBRL = cents => (cents / 100).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
let cashTotal = 0;
let cashPayment = null;
function atualizarTroco() {
    const withChange = document.getElementById('cash-with-change').checked;
    const exact = document.getElementById('cash-without-change').checked;
    const input = document.getElementById('cash-change-amount');
    document.getElementById('cash-change-field').hidden = !withChange;
    input.disabled = !withChange;
    input.required = withChange;
    const change = exact ? 0 : valorEmCentavos(input.value);
    const pagamentos = lerPagamentos();
    const outros = pagamentos.pago - pagamentos.valores.Dinheiro;
    cashTotal = Math.max(0, totalVendaCentavos() - outros);
    const invalid = !pagamentos.valido || cashTotal <= 0 || (!exact && !withChange) || change === null || (withChange && change <= 0) || !Number.isSafeInteger(cashTotal + change);
    const error = document.getElementById('cash-error');
    error.hidden = cashTotal > 0 && (!invalid || (!withChange && !exact) || (withChange && input.value.trim() === ''));
    error.textContent = cashTotal <= 0 ? 'Não há saldo restante para pagar em dinheiro.' : 'Informe um valor de troco válido e maior que zero, ou selecione que não haverá troco.';
    document.getElementById('cash-confirm').disabled = invalid;
    return invalid ? null : cashTotal + change;
}
function abrirPagamentoDinheiro() {
    const pagamentos = lerPagamentos();
    cashTotal = Math.max(0, totalVendaCentavos() - (pagamentos.pago - pagamentos.valores.Dinheiro));
    document.getElementById('cash-total').textContent = moedaBRL(cashTotal);
    const change = cashPayment ? cashPayment.received - cashPayment.portion : null;
    document.getElementById('cash-with-change').checked = change !== null && change > 0;
    document.getElementById('cash-without-change').checked = change === 0;
    document.getElementById('cash-change-amount').value = change > 0 ? (change / 100).toFixed(2).replace('.', ',') : '';
    atualizarTroco();
    document.getElementById('cash-dialog').showModal();
    document.getElementById(change > 0 ? 'cash-change-amount' : 'cash-with-change').focus();
}
function initPagamentoDinheiro() {
    const dialog = document.getElementById('cash-dialog');
    if (!dialog) return;
    const cancel = () => dialog.close();
    document.getElementById('cash-close').addEventListener('click', cancel);
    document.getElementById('cash-cancel').addEventListener('click', cancel);
    document.getElementById('cash-change-amount').addEventListener('input', atualizarTroco);
    ['cash-with-change', 'cash-without-change'].forEach(id => {
        document.getElementById(id).addEventListener('change', () => {
            atualizarTroco();
            if (id === 'cash-with-change') document.getElementById('cash-change-amount').focus();
        });
    });
    document.getElementById('cash-form').addEventListener('submit', event => {
        event.preventDefault();
        const received = atualizarTroco();
        if (received === null) return;
        cashPayment = { portion: cashTotal, received };
        document.getElementById('payment-dinheiro').value = (cashTotal / 100).toFixed(2).replace('.', ',');
        dialog.close();
        atualizarPagamentos();
    });
}

function lerPagamentos() {
    const valores = {};
    let valido = true;
    document.querySelectorAll('.payment-amount').forEach(input => {
        const cents = input.value.trim() === '' ? 0 : valorEmCentavos(input.value);
        if (cents === null) valido = false;
        valores[input.dataset.method] = cents ?? 0;
    });
    const pago = Object.values(valores).reduce((sum, cents) => sum + cents, 0);
    return { valores, pago, valido: valido && Number.isSafeInteger(pago) };
}
function atualizarPagamentos() {
    const { valores, pago, valido } = lerPagamentos();
    const total = totalVendaCentavos();
    const restante = total - pago;
    const pixConfirmado = !valores.PIX || document.getElementById('input-pix-recebido').value === 'true';
    const fechado = carrinho.length > 0 && valido && restante === 0 && pixConfirmado;
    document.getElementById('payment-total').textContent = moedaBRL(total);
    document.getElementById('payment-paid').textContent = moedaBRL(pago);
    document.getElementById('payment-balance-label').textContent = restante < 0 ? 'Valor excedente' : 'Saldo restante';
    document.getElementById('payment-remaining').textContent = moedaBRL(Math.abs(restante));
    const summary = document.getElementById('cash-payment-summary');
    summary.hidden = !valores.Dinheiro;
    summary.textContent = cashPayment && valores.Dinheiro ? `Dinheiro: ${moedaBRL(valores.Dinheiro)} | Recebido: ${moedaBRL(cashPayment.received)} | Troco: ${moedaBRL(cashPayment.received - valores.Dinheiro)}` : '';
    const pixSummary = document.getElementById('pix-payment-summary');
    pixSummary.hidden = !valores.PIX;
    pixSummary.textContent = valores.PIX ? 'PIX: ' + moedaBRL(valores.PIX) : '';
    document.querySelectorAll('[data-remove-payment]').forEach(button => {
        button.parentElement.hidden = !valores[button.dataset.removePayment];
    });
    const message = document.getElementById('payment-message');
    message.textContent = !carrinho.length ? 'Adicione produtos ao carrinho para escolher o pagamento.' : !pixConfirmado ? 'Confira o recebimento do PIX no banco antes de finalizar.' : !valido ? 'Informe valores monetários válidos.' : fechado ? 'Pagamento completo. Você pode finalizar.' : restante < 0 ? 'A soma excede o total. Ajuste os valores; o troco é informado na etapa de dinheiro.' : 'Informe os valores até quitar o saldo restante.';
    message.classList.toggle('is-complete', fechado);
    document.getElementById('btn-finalizar').disabled = !fechado;
    document.getElementById('input-pagamentos').value = JSON.stringify(valores);
    document.querySelectorAll('[data-card-method]').forEach(fieldset => {
        const ativo = valores[fieldset.dataset.cardMethod] > 0;
        fieldset.hidden = !ativo;
        fieldset.disabled = !ativo;
    });
    document.querySelectorAll('.pagamento-btn').forEach(button => {
        button.disabled = carrinho.length === 0;
        button.classList.toggle('selected', valores[button.dataset.value] > 0);
        button.setAttribute('aria-pressed', String(valores[button.dataset.value] > 0));
    });
    return fechado;
}

let pixGerado = null;
let pixRequest = null;
function invalidarPix() {
    pixRequest?.abort();
    pixGerado = null;
    document.getElementById('pix-code-area').hidden = true;
    document.getElementById('pix-received').checked = false;
    document.getElementById('pix-confirm').disabled = true;
}
function abrirPagamentoPix() {
    invalidarPix();
    const pagamentos = lerPagamentos();
    const remaining = Math.max(0, totalVendaCentavos() - (pagamentos.pago - pagamentos.valores.PIX));
    document.getElementById('pix-amount').value = (remaining / 100).toFixed(2).replace('.', ',');
    document.getElementById('pix-error').hidden = true;
    document.getElementById('pix-dialog').returnValue = '';
    document.getElementById('pix-dialog').showModal();
    gerarCodigoPix();
}
async function gerarCodigoPix() {
    invalidarPix();
    const amount = valorEmCentavos(document.getElementById('pix-amount').value);
    const pagamentos = lerPagamentos();
    const available = totalVendaCentavos() - (pagamentos.pago - pagamentos.valores.PIX);
    const error = document.getElementById('pix-error');
    error.hidden = true;
    if (!pagamentos.valido || amount === null || amount <= 0 || amount > available) {
        error.textContent = 'Informe um valor PIX maior que zero e dentro do saldo restante.';
        error.hidden = false;
        return;
    }
    const controller = new AbortController();
    pixRequest = controller;
    const button = document.getElementById('pix-generate');
    button.disabled = true;
    button.textContent = 'Gerando...';
    try {
        const response = await fetch('/pdv/pix/qr', {
            method: 'POST', body: new URLSearchParams({ valor_centavos: String(amount) }), signal: controller.signal
        });
        if (!response.headers.get('content-type')?.includes('application/json')) throw new Error('QR indisponivel');
        const data = await response.json();
        if (controller.signal.aborted || !document.getElementById('pix-dialog').open) return;
        if (response.status === 400 && data.detail === 'A chave PIX ainda nao foi configurada.') {
            error.textContent = 'A chave PIX do recebedor ainda não foi configurada no servidor.';
            error.hidden = false;
            return;
        }
        if (!response.ok) throw new Error('QR indisponivel');
        pixGerado = data.valor_centavos;
        document.getElementById('pix-total').textContent = moedaBRL(pixGerado);
        document.getElementById('pix-qr-image').src = data.qr_code;
        document.getElementById('pix-copy-code').value = data.codigo;
        document.getElementById('pix-code-area').hidden = false;
    } catch (exc) {
        if (exc.name !== 'AbortError') {
            error.textContent = 'Não foi possível gerar o PIX. Confira a configuração ou tente novamente.';
            error.hidden = false;
        }
    } finally {
        if (pixRequest === controller) { button.disabled = false; button.textContent = 'Gerar QR Code'; }
    }
}
function initPagamentoPix() {
    const dialog = document.getElementById('pix-dialog');
    ['pix-close', 'pix-cancel'].forEach(id => document.getElementById(id).addEventListener('click', () => dialog.close()));
    dialog.addEventListener('close', invalidarPix);
    document.getElementById('pix-amount').addEventListener('input', invalidarPix);
    document.getElementById('pix-generate').addEventListener('click', gerarCodigoPix);
    document.getElementById('pix-received').addEventListener('change', event => {
        document.getElementById('pix-confirm').disabled = !event.target.checked || pixGerado === null;
    });
    document.getElementById('pix-confirm').addEventListener('click', () => {
        if (pixGerado === null || !document.getElementById('pix-received').checked) return;
        document.getElementById('payment-pix').value = (pixGerado / 100).toFixed(2).replace('.', ',');
        document.getElementById('input-pix-recebido').value = 'true';
        atualizarPagamentos();
        dialog.close('registrado');
    });
    document.getElementById('pix-copy').addEventListener('click', async event => {
        const code = document.getElementById('pix-copy-code');
        try { await navigator.clipboard.writeText(code.value); event.target.textContent = 'Código copiado'; }
        catch { code.focus(); code.select(); event.target.textContent = 'Selecione e copie o código'; }
    });
}
