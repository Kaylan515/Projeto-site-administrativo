/**
 * ==========================================================================
 * PRODUTO FORM SCRIPT — AAPM SENAI
 * Marca a variação como preenchida quando embalagem/volume é informado.
 * ==========================================================================
 */

(function () {
    'use strict';

    document.addEventListener('DOMContentLoaded', () => {
        setupVariacaoToggle();
    });

    function setupVariacaoToggle() {
        const possuiVariacao = document.getElementById('possui-variacao');
        const inputVariacao = document.getElementById('input-variacao');

        if (!possuiVariacao || !inputVariacao) return;

        const sincronizarVariacao = () => {
            possuiVariacao.value = inputVariacao.value.trim() ? 'sim' : 'nao';
        };

        inputVariacao.addEventListener('input', sincronizarVariacao);
        sincronizarVariacao();
    }
})();
