'use strict';
const announce = (message) => {
  const status = document.getElementById('copy-status');
  if (!status) return;
  status.textContent = message;
  clearTimeout(announce.timer);
  announce.timer = setTimeout(() => { status.textContent = ''; }, 6500);
};
document.querySelectorAll('[data-copy-target]').forEach((button) => {
  button.hidden = false;
  button.addEventListener('click', async () => {
    const field = document.getElementById(button.dataset.copyTarget);
    if (!field) return;
    try {
      await navigator.clipboard.writeText(field.value);
      announce(`${field.labels?.[0]?.textContent || 'Texte'} copié.`);
    } catch {
      field.focus();
      field.select();
      announce('Texte sélectionné. Utilisez Copier dans votre navigateur ou Ctrl/Cmd + C.');
    }
  });
});
document.querySelectorAll('[data-library]').forEach((library) => {
  const controls = library.querySelector('[data-filters]');
  if (!controls) return;
  controls.hidden = false;
  const search = controls.querySelector('input[type=search]');
  const collection = controls.querySelector('select');
  const cards = [...library.querySelectorAll('[data-story]')];
  const count = library.querySelector('[data-count]');
  const empty = library.querySelector('[data-empty]');
  const normalize = (value) => value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const filter = () => {
    const query = normalize(search.value.trim());
    let visible = 0;
    cards.forEach((card) => {
      const matches = normalize(card.dataset.search).includes(query) && (!collection?.value || card.dataset.collection === collection.value);
      card.hidden = !matches;
      visible += Number(matches);
    });
    if (count) count.textContent = `${visible} histoire${visible === 1 ? '' : 's'} à découvrir`;
    if (empty) empty.hidden = visible !== 0;
  };
  search.addEventListener('input', filter);
  collection?.addEventListener('change', filter);
  filter();
});
// Une seule histoire joue à la fois, sans démarrage automatique.
document.querySelectorAll('audio').forEach((player) => {
  player.addEventListener('play', () => {
    document.querySelectorAll('audio').forEach((other) => { if (other !== player) other.pause(); });
  });
});
const tools = document.querySelector('[data-reader-tools]');
if (tools) {
  tools.hidden = false;
  const smaller = tools.querySelector('[data-font="smaller"]');
  const larger = tools.querySelector('[data-font="larger"]');
  const night = tools.querySelector('[data-night-toggle]');
  let fontSize = 19;
  const applySize = () => {
    document.documentElement.style.setProperty('--reader-size', `${fontSize}px`);
    smaller.disabled = fontSize <= 16;
    larger.disabled = fontSize >= 28;
  };
  const save = (key, value) => { try { localStorage.setItem(key, value); } catch { /* Préférence temporaire si le stockage est indisponible. */ } };
  try {
    const stored = Number(localStorage.getItem('stories-font-size'));
    if (stored >= 16 && stored <= 28) fontSize = stored;
    if (localStorage.getItem('stories-night') === 'true') document.documentElement.dataset.night = 'true';
  } catch { /* Le lecteur fonctionne sans stockage. */ }
  applySize();
  night.setAttribute('aria-pressed', String(document.documentElement.dataset.night === 'true'));
  [smaller, larger].forEach((button) => button.addEventListener('click', () => {
    fontSize = Math.max(16, Math.min(28, fontSize + (button === larger ? 1 : -1)));
    applySize();
    save('stories-font-size', String(fontSize));
  }));
  night.addEventListener('click', () => {
    const enabled = document.documentElement.dataset.night !== 'true';
    document.documentElement.dataset.night = String(enabled);
    night.setAttribute('aria-pressed', String(enabled));
    save('stories-night', String(enabled));
  });
}

// Un lien depuis le lecteur ouvre directement le bon épisode dans l’espace Spotify.
const openLinkedEpisode = () => {
  let id;
  try { id = decodeURIComponent(location.hash.slice(1)); } catch { return; }
  const target = document.getElementById(id);
  if (target?.matches('details.studio-episode')) {
    target.open = true;
    target.scrollIntoView({ block: 'start' });
  }
};
openLinkedEpisode();
window.addEventListener('hashchange', openLinkedEpisode);
