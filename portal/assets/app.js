/* Interactions locales : aucune requête réseau ni exécution des services Python. */
'use strict';
document.documentElement.classList.add('js');
const nav = document.getElementById('nav');
const navToggle = document.getElementById('nav-toggle');
navToggle.addEventListener('click', () => {
  const open = nav.classList.toggle('open');
  navToggle.setAttribute('aria-expanded', String(open));
});
nav.addEventListener('click', event => {
  if (event.target.closest('a')) {
    nav.classList.remove('open');
    navToggle.setAttribute('aria-expanded', 'false');
  }
});
function markNavigation() {
  const current = location.hash || '#accueil';
  nav.querySelectorAll('a').forEach(link => {
    if (link.hash === current) link.setAttribute('aria-current', 'location');
    else link.removeAttribute('aria-current');
  });
}
window.addEventListener('hashchange', markNavigation);
markNavigation();

/* Filtrer la matrice sans modifier les données ni masquer les catégories par défaut. */
const search = document.getElementById('search');
const statusFilter = document.getElementById('status-filter');
const rows = Array.from(document.querySelectorAll('#coverage-table tbody tr'));
const normalized = text => text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
function filterCoverage() {
  const term = normalized(search.value.trim());
  let count = 0;
  rows.forEach(row => {
    const visible = (statusFilter.value === 'all' || row.dataset.status === statusFilter.value) && normalized(row.textContent).includes(term);
    row.hidden = !visible;
    if (visible) count += 1;
  });
  document.getElementById('filter-count').textContent = `${count} domaine${count === 1 ? '' : 's'} affiché${count === 1 ? '' : 's'} sur ${rows.length}`;
}
search.addEventListener('input', filterCoverage);
statusFilter.addEventListener('change', filterCoverage);
document.getElementById('reset-filter').addEventListener('click', () => {
  search.value = ''; statusFilter.value = 'all'; filterCoverage(); search.focus();
});
filterCoverage();

/* Zoom et déplacement sur des SVG pré-rendus : la source Mermaid reste consultable. */
const dialog = document.getElementById('diagram-dialog');
const dialogContent = document.getElementById('dialog-content');
let returnFocus;
function wireDiagram(figure, isDialog = false) {
  const image = figure.querySelector('img');
  const viewport = figure.querySelector('.diagram-viewport');
  const output = figure.querySelector('output');
  let zoom = 100;
  function update(value) {
    zoom = Math.max(50, Math.min(350, value));
    image.style.width = image.naturalWidth ? `min(${zoom}%, ${image.naturalWidth * zoom / 100}px)` : `${zoom}%`;
    output.textContent = `${zoom} %`;
    figure.querySelector('[data-zoom="out"]').disabled = zoom === 50;
    figure.querySelector('[data-zoom="in"]').disabled = zoom === 350;
    if (zoom === 100) { viewport.scrollLeft = 0; viewport.scrollTop = 0; }
  }
  figure.querySelectorAll('[data-zoom]').forEach(button => button.addEventListener('click', () => {
    update(button.dataset.zoom === 'reset' ? 100 : zoom + (button.dataset.zoom === 'in' ? 25 : -25));
  }));
  image.draggable = false;
  let drag = null;
  viewport.addEventListener('pointerdown', event => {
    if (event.pointerType !== 'mouse' || event.button !== 0 || (viewport.scrollWidth <= viewport.clientWidth && viewport.scrollHeight <= viewport.clientHeight)) return;
    drag = {x: event.clientX, y: event.clientY, left: viewport.scrollLeft, top: viewport.scrollTop};
    viewport.setPointerCapture(event.pointerId);
    viewport.classList.add('dragging');
    event.preventDefault();
  });
  viewport.addEventListener('pointermove', event => {
    if (!drag) return;
    viewport.scrollLeft = drag.left - (event.clientX - drag.x);
    viewport.scrollTop = drag.top - (event.clientY - drag.y);
  });
  for (const type of ['pointerup', 'pointercancel', 'lostpointercapture']) viewport.addEventListener(type, () => { drag = null; viewport.classList.remove('dragging'); });
  const expand = figure.querySelector('[data-expand]');
  if (isDialog) expand.hidden = true;
  else expand.addEventListener('click', () => {
    returnFocus = expand;
    const clone = figure.cloneNode(true);
    clone.querySelector('img').style.width = '100%';
    clone.querySelector('img').loading = 'eager';
    dialogContent.replaceChildren(clone);
    wireDiagram(clone, true);
    document.getElementById('dialog-title').textContent = figure.querySelector('figcaption strong').textContent;
    dialog.showModal();
    document.getElementById('dialog-close').focus();
  });
  image.addEventListener('load', () => update(zoom));
  update(100);
}
document.querySelectorAll('[data-diagram]').forEach(figure => wireDiagram(figure));
document.getElementById('dialog-close').addEventListener('click', () => dialog.close());
dialog.addEventListener('close', () => { dialogContent.replaceChildren(); if (returnFocus) returnFocus.focus(); });

/* Copier les commandes ; si le navigateur refuse l'accès au presse-papiers, sélectionner le texte. */
const toast = document.getElementById('toast');
let toastTimer;
function notify(message) { toast.textContent = message; clearTimeout(toastTimer); toastTimer = setTimeout(() => { toast.textContent = ''; }, 4500); }
document.querySelectorAll('[data-copy]').forEach(button => button.addEventListener('click', async () => {
  const code = button.closest('.command').querySelector('code');
  try { await navigator.clipboard.writeText(code.textContent); notify('Commandes copiées.'); }
  catch (_) { const range = document.createRange(); range.selectNodeContents(code); const selection = window.getSelection(); selection.removeAllRanges(); selection.addRange(range); notify('Texte sélectionné : Ctrl+C pour copier.'); }
}));

/* Les chemins de sources restent lisibles hors GitHub Pages et deviennent des liens sur le site GitHub. */
const repo = 'laboratoire-experimental-Schneider-Electric';
const segments = location.pathname.split('/').filter(Boolean);
if (location.hostname.endsWith('.github.io') && segments[0] === repo) {
  const owner = location.hostname.slice(0, -'.github.io'.length);
  document.querySelectorAll('[data-repo-path]').forEach(element => {
    const path = element.dataset.repoPath;
    const link = document.createElement('a');
    link.href = `https://github.com/${owner}/${repo}/${path.endsWith('/') ? 'tree' : 'blob'}/main/${path}`;
    link.textContent = path;
    element.replaceChildren(link);
  });
}
