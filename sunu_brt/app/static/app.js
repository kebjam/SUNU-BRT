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
