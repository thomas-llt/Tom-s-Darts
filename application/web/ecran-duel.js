// Grand écran à deux joueurs : un panneau de chaque côté de la cible.
const NOM_MULTIPLE = ["", "Simple ", "Double ", "Triple "];
const nomTouche = f => f.code === "0" ? "Raté !" : f.code === "50" ? "Plein centre !" : f.code === "25" ? "Bull !"
  : `${NOM_MULTIPLE[f.m]}${f.code.slice(1)}${f.m > 1 ? " !" : ""}`;

// Chacun garde son côté d'une revanche à l'autre, même si c'est l'autre qui commence.
function cotes(e) {
  const rang = j => { const k = e.salon.presents.indexOf(j.id); return k >= 0 ? k : 100 + e.joueurs.findIndex(x => x.id === j.id); };
  return [0, 1].sort((a, b) => rang(e.partie.joueurs[a]) - rang(e.partie.joueurs[b]));
}

function camp(p, i) {
  const j = p.joueurs[i], actif = i === p.courant, fini = p.statut === "fini", gagne = p.gagnants.includes(i);
  const score = String(j.principal), taille = score.length > 4 ? "tres-long" : score.length > 3 ? "long" : "";
  const volee = !actif ? "" : [0, 1, 2].map(k => p.flechettes[k]).map(f => f
    ? `<div class="chiffres m${f.m} ${f.ignoree ? "ignoree" : ""}">${f.code === "0" ? "Raté" : f.code}</div>` : '<div class="vide"></div>').join("")
    + (p.avecPoints ? `<div class="total chiffres">${p.total}</div>` : "");
  const milieu = j.progres === null ? "" : `<div class="barre"><i style="width:${(j.progres * 100).toFixed(1)}%"></i></div>`;
  const stats = p.extra.cases ? [] : p.avecMoyenne
    ? [["Moyenne", j.lancees ? fr(j.moyenne) : "–"], ["Meilleure volée", j.meilleure || "–"], ["Triples", j.triples]]
    : [["Fléchettes", j.lancees], ["Doubles", j.doubles], ["Triples", j.triples]];
  return `<div class="nom chiffres ${[...j.nom].length > 8 ? "long" : ""}"><i class="rond chiffres">${initiale(j)}</i><span>${esc(j.nom)}</span>${gains(j)}</div>
    <div class="score chiffres ${taille}">${esc(score)}</div>
    <p class="sous">${fini && gagne ? `<strong>${p.gagnants.length > 1 ? "Égalité" : "Victoire !"}</strong>` : esc(p.extra.cases ? p.unite : j.detail || p.unite)}</p>
    ${milieu}<div class="lancers ${p.avecPoints ? "" : "trois-cases"}">${volee}</div>
    ${stats.length ? `<dl>${stats.map(([n, v]) => `<div><dt>${n}</dt><dd class="chiffres">${v}</dd></div>`).join("")}</dl>` : ""}`;
}

// Cricket : les numéros au centre, les marques de chacun de part et d'autre.
function marquesCricket(p, [g, d]) {
  const cote = i => `style="--c:${p.joueurs[i].couleur}" class="${i === p.courant && p.statut !== "fini" ? "joue" : ""}"`;
  const marque = (i, k) => { const t = p.extra.touches[i][k]; return `<td ${cote(i)}>${t ? `<svg viewBox="0 0 24 24">${MARQUES[t]}</svg>` : ""}</td>`; };
  const tete = i => `<th ${cote(i)}><i class="rond chiffres">${initiale(p.joueurs[i])}</i></th>`;
  return `<table><tr>${tete(g)}<th></th>${tete(d)}</tr>${p.extra.cases.map((c, k) =>
    `<tr class="${p.extra.touches.every(t => t[k] === 3) ? "morte" : ""}">${marque(g, k)}<td class="chiffres">${c === 25 ? "Bull" : c}</td>${marque(d, k)}</tr>`).join("")}</table>`;
}

function annonce(p) {
  const chemin = p.extra.chemin || [], derniere = p.flechettes.at(-1);
  if (p.statut === "fini") return `<span class="bulle vert">${p.gagnants.length > 1 ? E.tournoi?.departage ? "Égalité, il faut se départager !" : "Égalité !" : `Victoire de ${esc(p.joueurs[p.gagnants[0]].nom)} !`}</span>`;
  if (p.depasse) return '<span class="bulle rouge">Dépassé, volée annulée</span>';
  if (p.statut === "retrait") return '<span class="bulle">Retire tes fléchettes</span>';
  if (chemin.length) return `<span class="doux">Pour finir</span>${chemin.map(c => `<b>${c}</b>`).join("")}`;
  if (p.consigne) return `<span class="bulle">${esc(p.consigne)}</span>`;
  return derniere ? `<span class="bulle">${nomTouche(derniere)}</span>` : "";
}

function afficherDuel(e) {
  const p = e.partie, duel = !!p && p.joueurs.length === 2 && e.config.duel;
  document.body.classList.toggle("duel", duel);
  const cricket = duel && !!p.extra.cases;
  document.body.classList.toggle("cricket-duel", cricket);
  $("#droite").hidden = duel;
  $("#marques").hidden = !cricket;
  for (const s of ["#haut", "#camp-0", "#camp-1", "#bas"]) $(s).hidden = !duel;
  if (!duel) return;
  poser($("#haut"), `<span class="chiffres">${esc(p.nom)}</span><span class="doux">${tourDuMatch(e)}tour ${p.tour}${p.toursMax ? "/" + p.toursMax : ""}</span>`);
  const ordre = cotes(e);
  if (cricket) poser($("#marques"), marquesCricket(p, ordre));
  ordre.forEach((i, k) => {
    const c = $("#camp-" + k), fini = p.statut === "fini";
    c.style.setProperty("--c", p.joueurs[i].couleur);
    c.className = "camp" + (fini ? p.gagnants.includes(i) ? " gagnant" : "" : i === p.courant ? " joue" : "");
    poser(c, camp(p, i));
  });
  poser($("#bas"), `<div class="info">${annonce(p)}</div>${ensuite(e)}`);
}
