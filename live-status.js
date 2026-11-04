(() => {
    const STATUS_URL = 'https://api.jsonbin.io/v3/b/6ad0da85ac6210605a33fee6/latest';
    const UPDATE_INTERVAL_MS = 60 * 1000;
    const MAX_STATUS_AGE_MS = 15 * 60 * 1000;

    function atualizarSelo(plataforma, estado) {
        const selo = document.querySelector(`.live-status-item[data-platform="${plataforma}"]`);
        if (!selo) return;

        const online = estado && typeof estado.online === 'boolean' ? estado.online : null;
        const verificadoEm = estado?.checked_at ? Date.parse(estado.checked_at) : NaN;
        const recente = Number.isFinite(verificadoEm) && Date.now() - verificadoEm <= MAX_STATUS_AGE_MS;
        const statusValido = recente ? online : null;
        const texto = selo.querySelector('.live-status-label');

        selo.classList.toggle('is-live', statusValido === true);
        selo.dataset.online = statusValido === true ? 'true' : statusValido === false ? 'false' : 'unknown';
        if (texto) {
            texto.textContent = statusValido === true ? 'AO VIVO' : statusValido === false ? 'OFFLINE' : 'SEM DADOS';
        }
        selo.setAttribute('aria-label', `${plataforma === 'youtube' ? 'YouTube' : 'Kick'}: ${texto?.textContent || 'status indisponível'}`);
    }

    async function atualizarStatusLives() {
        try {
            const resposta = await fetch(`${STATUS_URL}?_=${Date.now()}`, { cache: 'no-store' });
            if (!resposta.ok) throw new Error(`HTTP ${resposta.status}`);

            const dados = await resposta.json();
            const registro = dados.record ?? dados;
            const status = registro.streams || {};
            atualizarSelo('kick', status.kick);
            atualizarSelo('youtube', status.youtube);
        } catch (erro) {
            console.error('Não foi possível consultar o status das lives:', erro);
            atualizarSelo('kick', null);
            atualizarSelo('youtube', null);
        }
    }

    atualizarStatusLives();
    window.setInterval(atualizarStatusLives, UPDATE_INTERVAL_MS);
})();
