document.querySelectorAll('[data-password-toggle]').forEach(button => {
    const campo = document.getElementById(button.getAttribute('aria-controls'));
    if (!campo) return;

    function mostrarSenha(mostrar) {
        campo.type = mostrar ? 'text' : 'password';
        const rotulo = mostrar ? 'Ocultar senha' : 'Mostrar senha';
        button.setAttribute('aria-label', rotulo);
        button.title = rotulo;
        button.classList.toggle('password-visible', mostrar);
    }

    button.addEventListener('click', () => mostrarSenha(campo.type === 'password'));
    window.addEventListener('pagehide', () => mostrarSenha(false));
    button.hidden = false;
});
