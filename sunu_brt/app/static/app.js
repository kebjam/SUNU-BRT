document.querySelectorAll('.toast').forEach(t => new bootstrap.Toast(t).show());
const table = document.getElementById('liste');
if (table) {
  const corps = table.tBodies[0], lignes = [...corps.rows], champ = document.getElementById('recherche');
  let page = 0, sens = 1;
  const afficher = () => {
    const q = champ.value.toLowerCase();
    const ok = lignes.filter(l => l.textContent.toLowerCase().includes(q));
    const nb = Math.max(1, Math.ceil(ok.length / 15));
    page = Math.min(Math.max(page, 0), nb - 1);
    corps.replaceChildren(...ok.slice(page * 15, page * 15 + 15));
    document.getElementById('page').textContent = `${page + 1} / ${nb}`;
  };
  champ.addEventListener('input', () => { page = 0; afficher(); });
  document.getElementById('prec').onclick = () => { page--; afficher(); };
  document.getElementById('suiv').onclick = () => { page++; afficher(); };
  table.tHead.addEventListener('click', e => {
    const i = e.target.cellIndex;
    if (e.target.dataset.fixe !== undefined) return;
    lignes.sort((a, b) => sens * a.cells[i].textContent.trim().localeCompare(b.cells[i].textContent.trim(), 'fr', {numeric: true}));
    sens = -sens; afficher();
  });
  afficher();
}

// formulaire en modale : création, modification et reprise après erreur
const modale = document.getElementById('fiche');
function remplir(valeurs) {
  const form = modale.querySelector('form');
  form.reset();
  form.elements.pk.value = valeurs.pk || '';
  for (const champ of form.querySelectorAll('[data-champ]')) {
    const v = valeurs[champ.name];
    if (champ.type === 'checkbox') champ.checked = !!Number(v) || v === 'on';
    else if (v !== undefined) champ.value = v ?? '';
  }
}
if (modale) {
  modale.addEventListener('show.bs.modal', e => { if (e.relatedTarget) remplir(JSON.parse(e.relatedTarget.dataset.ligne || '{}')); });
  if (modale.dataset.saisie) { remplir(JSON.parse(modale.dataset.saisie)); new bootstrap.Modal(modale).show(); }
}
document.addEventListener('submit', e => {
  const question = e.target.dataset.confirmer;
  if (question && !confirm(question)) e.preventDefault();
});
// menu latéral : position conservée et onglet actif visible
const nav = document.querySelector('#barre nav');
if (nav) {
  const montrer = () => {
    try { nav.scrollTop = Number(sessionStorage.getItem('menu-y')) || 0; } catch (e) {}
    const actif = nav.querySelector('a.actif');
    if (!actif) return;
    const n = nav.getBoundingClientRect(), a = actif.getBoundingClientRect();
    if (a.top < n.top || a.bottom > n.bottom) nav.scrollTop += a.top - n.top - n.height / 2;
  };
  nav.addEventListener('scroll', () => { try { sessionStorage.setItem('menu-y', nav.scrollTop); } catch (e) {} });
  document.getElementById('barre').addEventListener('shown.bs.offcanvas', montrer);
  montrer();
}
// thème et disposition du menu, mémorisés dans le navigateur
const racine = document.documentElement;
const memoriser = (cle, valeur) => { try { localStorage.setItem(cle, valeur); } catch (e) {} };
document.getElementById('btn-theme')?.addEventListener('click', () => {
  const theme = racine.dataset.bsTheme === 'dark' ? 'light' : 'dark';
  racine.dataset.bsTheme = theme;
  memoriser('theme', theme);
  if (document.querySelector('canvas')) location.reload();
});
document.getElementById('btn-menu')?.addEventListener('click', () => {
  const mode = racine.dataset.menu === 'h' ? 'v' : 'h';
  racine.dataset.menu = mode;
  memoriser('menu', mode);
});
// double envoi : jeton unique par formulaire et boutons désactivés après l'envoi
document.querySelectorAll('form[method="post"]').forEach(form => {
  if (form.querySelector('[name="_jeton"]')) return;
  const champ = document.createElement('input');
  champ.type = 'hidden';
  champ.name = '_jeton';
  champ.value = Array.from(crypto.getRandomValues(new Uint8Array(16)), o => o.toString(16).padStart(2, '0')).join('');
  form.append(champ);
});
document.addEventListener('submit', e => {
  const form = e.target;
  if (e.defaultPrevented || form.method !== 'post') return;
  if (form.dataset.envoye) { e.preventDefault(); return; }
  form.dataset.envoye = '1';
  // après la lecture du bouton cliqué par le navigateur, sinon sa valeur serait perdue
  setTimeout(() => form.querySelectorAll('button').forEach(b => { b.disabled = true; }), 0);
});
window.addEventListener('pageshow', e => { if (e.persisted) location.reload(); });
