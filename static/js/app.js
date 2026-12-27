function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute('content') : '';
}

async function srqFetch(url, options = {}) {
    const headers = Object.assign(
        {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCsrfToken(),
        },
        options.headers || {}
    );
    const resp = await fetch(url, Object.assign({}, options, { headers }));
    const data = await resp.json().catch(() => ({}));
    return { ok: resp.ok, status: resp.status, data };
}

function copyTextToClipboard(text, btnEl) {
    navigator.clipboard.writeText(text).then(() => {
        if (btnEl) {
            const orig = btnEl.innerHTML;
            btnEl.innerHTML = '<i class="bi bi-check2"></i> Copied';
            setTimeout(() => { btnEl.innerHTML = orig; }, 1500);
        }
    });
}
