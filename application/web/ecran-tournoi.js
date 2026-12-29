// Grand écran entre deux matchs : tableau ou classement, et le prochain match en grand.
const PLURIEL = { "Demi-finale": "Demi-finales", "Quart de finale": "Quarts de finale", "Huitième de finale": "Huitièmes de finale" };
const pastille = j => `<i class="rond chiffres" style="--c:${j.couleur}">${initiale(j)}</i>`;
const COUPE = '<svg class="coupe" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 4h10v6a5 5 0 0 1-10 0zM7 6H3.5c0 3.5 1.5 5 4 5.2M17 6h3.5c0 3.5-1.5 5-4 5.2M12 15v4M8 20h8"/></svg>';

function ecranTournoi(t) {
  const jeu = t.jeu === "x01" ? t.options.depart : fixe.jeux.find(x => x.id === t.jeu).nom;
  const m = t.matchs[t.prochain], qui = i => `<span class="qui-t">${pastille(t.joueurs[i])}<b class="chiffres">${esc(t.joueurs[i].nom)}</b></span>`;
  const bandeau = t.fini
    ? `<div class="bandeau sacre">${COUPE}<div class="face-t">${qui(t.champion)}</div><p>remporte le tournoi !</p></div>`
    : `<div class="bandeau"><p>Prochain match<small>${esc(m.tour)}</small></p><div class="face-t ${m.joueurs.length > 2 ? "trois" : ""}">${m.joueurs.map(qui).join('<span class="contre">contre</span>')}</div></div>`;
  return `<header><h1 class="chiffres">Tournoi</h1><p class="doux">${esc(jeu)} · ${esc(t.nomFormule)} · ${t.joueurs.length} joueurs</p></header>
    ${t.formule === "elimination" ? arbre(t) : championnat(t)}${bandeau}`;
}

function caseMatch(t, m, k) {
  if (m.exempt) return `<div class="m-t exempt"><div>${pastille(t.joueurs[m.joueurs[0]])}<span>${esc(t.joueurs[m.joueurs[0]].nom)}</span></div></div>`;
  return `<div class="m-t ${k === t.prochain ? "ici" : ""}">${m.joueurs.map(i => i === null ? '<div class="inconnu"></div>'
    : `<div class="${m.gagnants.length ? m.gagnants.includes(i) ? "gagne-t" : "perd" : ""}">${pastille(t.joueurs[i])}<span>${esc(t.joueurs[i].nom)}</span></div>`).join("")}</div>`;
}

function arbre(t) {
  const tours = [...new Set(t.matchs.map(m => m.tour))];
  return `<div class="arbre n${tours.length}">${tours.map(nom => {
    const l = t.matchs.map((m, k) => ({ m, k })).filter(x => x.m.tour === nom);
    return `<section><h2>${esc(l.length > 1 ? PLURIEL[nom] || nom : nom)}</h2><div class="colonne-t">${l.map(x => `<div class="place-t">${caseMatch(t, x.m, x.k)}</div>`).join("")}</div></section>`;
  }).join("")}</div>`;
}

function championnat(t) {
  const nuls = t.classement.some(c => c.nuls), faits = t.matchs.map((m, k) => ({ m, k })).filter(x => x.m.gagnants.length);
  const suite = t.matchs.map((m, k) => ({ m, k })).filter(x => !x.m.gagnants.length);
  const bloc = (nom, l) => l.length ? `<h2>${nom}</h2><div class="liste-t">${l.map(x => caseMatch(t, x.m, x.k)).join("")}</div>` : "";
  const aVenir = suite.slice(1, faits.length ? 5 : 7), reste = suite.length - 1 - aVenir.length;
  return `<div class="poule"><table><tr><th></th><th></th><th>Joués</th><th>Gagnés</th>${nuls ? "<th>Nuls</th>" : ""}<th>Points</th></tr>${t.classement.map(c => `<tr class="${c.rang === 1 && faits.length ? "tete-t" : ""}"><td class="chiffres">${c.rang}</td><td><div>${pastille(t.joueurs[c.joueur])}<span>${esc(t.joueurs[c.joueur].nom)}</span></div></td><td>${c.gagnes + c.nuls + c.perdus}</td><td>${c.gagnes}</td>${nuls ? `<td>${c.nuls}</td>` : ""}<td class="chiffres">${c.points}</td></tr>`).join("")}</table>
    <div>${bloc(`Ensuite${reste > 0 ? `<small>et ${reste} autre${reste > 1 ? "s" : ""}</small>` : ""}`, aVenir)}${bloc("Derniers résultats", faits.slice(t.fini ? -6 : -3).reverse())}</div></div>`;
}

// Pendant un match
const tourDuMatch = e => e.tournoi && e.tournoi.enCours !== null ? `${esc(e.tournoi.matchs[e.tournoi.enCours].tour)} · ` : "";
function ensuite(e) {
  const t = e.tournoi;
  if (!t || t.enCours === null || !t.ensuite) return "";
  return `<p class="ensuite"><span class="doux">Ensuite :</span> ${t.ensuite.map(i => i === null ? "le gagnant" : `<strong>${esc(t.joueurs[i].nom)}</strong>`).join(" contre ")}</p>`;
}
