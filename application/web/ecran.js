const $ = s => document.querySelector(s);
const cible = creerCible($("#cible"));
let E, fixe, dernierEffet = null, connecte = true;

const MARQUES = ["", '<path d="M5 19 19 5"/>', '<path d="M5 19 19 5M5 5l14 14"/>', '<path d="M7 17 17 7M7 7l10 10"/><circle cx="12" cy="12" r="10"/>'];
const initiale = j => esc([...j.nom][0].toUpperCase());
const fr = n => String(n).replace(".", ",");
const nomOption = (o, v) => o.valeurs.find(x => x.v === v)?.nom;

function accueil(e) {
  const j = fixe.jeux.find(x => x.id === e.salon.jeu);
  const titre = j.id === "x01" ? e.salon.options.depart : j.nom;
  const opts = j.options.filter(o => !(j.id === "x01" && o.cle === "depart"));
  const qui = e.salon.presents.map(i => e.joueurs.find(p => p.id === i)).filter(Boolean);
  const [a, ...autres] = e.adresses;
  return `<p class="doux">Choix du jeu</p><h1 class="chiffres ${String(titre).length > 12 ? "long" : ""}">${esc(titre)}</h1><p class="resume">${esc(j.resume)}</p>
    <div class="opts">${opts.map(o => `<span><span class="doux">${esc(o.nom)} :</span> <strong>${esc(nomOption(o, e.salon.options[o.cle]))}</strong></span>`).join("")}</div>
    <div class="qui ${qui.length > 4 ? "serre" : ""}">${qui.map(p => `<span style="--c:${p.couleur}"><i class="rond chiffres">${initiale(p)}</i>${esc(p.nom)}</span>`).join("") || '<span class="doux">Aucun joueur pour l’instant</span>'}</div>
    <div class="qr">${a ? `<img src="/qr.svg?${encodeURIComponent(a)}" alt="Code à scanner"><div><strong>Scanne pour prendre la main</strong><p>${esc(a.replace("http://", ""))}</p><p>ou ${esc(fixe.nomLocal)}</p><p class="doux">Téléphone ou tablette sur le même wifi${autres.length ? `. Sinon, essaie ${autres.slice(0, 2).map(x => esc(x.replace("http://", ""))).join(" ou ")}` : ""}</p></div>` : `<div><strong>Pas de réseau</strong><p class="doux">Connecte cet ordinateur au wifi pour utiliser le téléphone.</p></div>`}</div>`;
}

// Parties gagnées à la suite entre ces joueurs : rien tant qu’on n’a pas gagné.
const gains = j => j.victoires ? `<span class="gains" title="Parties gagnées">${COUPE}${j.victoires}</span>` : "";
const ligne = (j, actif, detail) => `<div class="j ${actif ? "actif" : ""}" style="--c:${j.couleur}"><i class="rond chiffres">${initiale(j)}</i><div class="t"><span class="n">${esc(j.nom)}</span>${gains(j)}<span class="doux">${esc(detail)}</span></div><span class="chiffres">${esc(j.principal)}</span></div>`;

function tableau(p) {
  if (p.extra.cases) return `<table class="cricket" style="--r:${p.joueurs.length > 4 ? 4.5 : 6.2}"><tr><th></th>${p.extra.cases.map(c => `<th>${c === 25 ? "Bull" : c}</th>`).join("")}<th></th></tr>${p.joueurs.map((j, i) => `<tr class="${i === p.courant ? "actif" : ""}" style="--c:${j.couleur}"><td><div><span>${esc(j.nom)}</span>${gains(j)}</div></td>${p.extra.touches[i].map(t => `<td>${t ? `<svg viewBox="0 0 24 24">${MARQUES[t]}</svg>` : ""}</td>`).join("")}<td class="chiffres">${esc(j.principal)}</td></tr>`).join("")}</table>`;
  return `<div class="joueurs ${p.joueurs.length > 3 ? "deux" : ""}">${p.joueurs.map((j, i) => ligne(j, i === p.courant, j.detail || (p.avecMoyenne && j.lancees ? `moy. ${fr(j.moyenne)}` : ""))).join("")}</div>`;
}

function partie(p) {
  const j = p.joueurs[p.courant];
  const cases = [0, 1, 2].map(i => p.flechettes[i]).map(f => f
    ? `<div class="chiffres m${f.m} ${f.ignoree ? "ignoree" : ""}">${f.code === "0" ? "Raté" : f.code}</div>` : `<div class="vide"></div>`).join("");
  const chemin = p.extra.chemin || [];
  const info = p.depasse ? `<span class="depasse">Dépassé, la volée est annulée</span>`
    : p.statut === "retrait" ? `<span>Retire tes fléchettes</span>`
    : chemin.length ? `<span class="doux">Pour finir</span>${chemin.map(c => `<b>${c}</b>`).join("")}`
    : p.consigne ? `<span>${esc(p.consigne)}</span>` : "";
  const nb = p.joueurs.length, grand = nb > (p.extra.cases ? 2 : 6) ? "moyen" : "";
  const cacher = p.extra.cases && nb > 4 ? "hidden" : "";   // le tableau prend toute la place
  return `<div class="ligne"><div class="nom chiffres" style="--c:${j.couleur}"><i class="rond chiffres">${initiale(j)}</i>${esc(j.nom)}</div><span class="doux" style="white-space:nowrap">${tourDuMatch(E)}${esc(p.nom)} · tour ${p.tour}${p.toursMax ? "/" + p.toursMax : ""}</span></div>
    <div class="geant chiffres ${grand}" ${cacher}>${esc(j.principal)}</div><p class="doux" ${cacher}>${esc(p.unite)}</p>
    <div class="info">${info}</div>
    <div class="lancers">${cases}<div class="total chiffres">${p.avecPoints ? `${p.total}<small>pts</small>` : `${p.flechettes.length}<small>sur 3</small>`}</div></div>${tableau(p)}${ensuite(E)}`;
}

function victoire(p) {
  const g = p.gagnants.map(i => p.joueurs[i]), seul = g.length === 1 && g[0];
  const st = [];
  if (seul && p.avecMoyenne) st.push(`Moyenne ${fr(seul.moyenne)} par volée`, `meilleure volée ${seul.meilleure}`);
  if (seul) st.push(`${seul.lancees} fléchettes`);
  return `<p class="gagne">${seul ? "Victoire !" : E.tournoi?.departage ? "Égalité, il faut se départager !" : "Égalité !"}</p><h1 class="chiffres">${g.map(j => esc(j.nom)).join(" et ")}</h1><p class="stats">${st.map(x => `<span>${x}</span>`).join("")}</p>
    <div class="joueurs ${p.joueurs.length > 3 ? "deux" : ""}">${p.joueurs.map((j, i) => ligne(j, p.gagnants.includes(i), j.detail)).join("")}</div>${ensuite(E)}`;
}

function afficher(e) {
  const p = e.partie, d = $("#droite"), t = !p && e.tournoi;
  E = e;
  document.querySelector("main").hidden = !!t; $("#tournoi").hidden = !t;
  if (t) poser($("#tournoi"), ecranTournoi(t));
  document.body.classList.toggle("lueur", !p);
  d.className = !p ? "accueil" : p.statut === "fini" ? "victoire" : "";
  poser(d, !p ? accueil(e) : p.statut === "fini" ? victoire(p) : partie(p));
  afficherDuel(e);
  cible.placer(p ? p.flechettes : []);
  cible.viser(p ? p.cibles : []);
  cible.led(e.led, e.config.halo);
  $("#marque").hidden = $("#version").hidden = !!p; $("#version").textContent = (t && e.adresses.length ? `Télécommande : ${fixe.nomLocal} · ` : "") + "Version " + fixe.version;
  $("#maj").hidden = !!p || !e.maj;
  if (e.maj) poser($("#maj"), e.maj.etat === "encours" ? `<strong>Mise à jour en cours, l’écran revient tout seul…</strong>` : `<strong>${esc(e.maj.nom)} ${e.maj.etat === "echec" ? ": échec, réessaie plus tard" : "est disponible"}</strong><button id="installer">${e.maj.etat === "echec" ? "Réessayer" : "Mettre à jour"}</button>`);
  const r = $("#regles");
  r.hidden = !e.regles;
  if (e.regles) {
    const j = fixe.jeux.find(x => x.id === (p ? p.jeu : e.salon.jeu));
    poser(r, `<h1 class="chiffres">Règles : ${esc(j.nom)}</h1><ol>${j.regles.map(x => `<li><h2>${esc(x.titre)}</h2>${esc(x.texte)}</li>`).join("")}</ol>`);
  }
  const nouveaux = dernierEffet === null ? [] : e.effets.filter(x => x.n > dernierEffet);
  dernierEffet = Math.max(dernierEffet ?? 0, ...e.effets.map(x => x.n));
  if (nouveaux.length) Sons.jouer(nouveaux, e.config);
  Animations.suivre(nouveaux, e);
  alerte();
}

function alerte() {
  const t = !connecte ? "Tom’s Darts est arrêté. Relance-le avec son icône." : Sons.bloque() ? "Touche l’écran pour activer le son" : "";
  $("#alerte").hidden = !t; $("#alerte").textContent = t;
}
addEventListener("pointerdown", () => Sons.debloquer().then(alerte));

document.addEventListener("click", ev => {
  if (ev.target.id === "installer") fetch("/api/action", { method: "POST", headers: { "Content-Type": "application/json" }, body: '{"action":"mettre_a_jour"}' });
});

// ---------- Plein écran : bouton, double-clic ou touche F
const bouton = $("#plein");
let repos;
const basculer = () => (document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen()).catch(() => {});
function bouger() {
  document.body.classList.remove("calme");
  clearTimeout(repos);
  repos = setTimeout(() => document.body.classList.add("calme"), 2500);
}
function etatPlein() {
  const oui = !!document.fullscreenElement;
  document.body.classList.toggle("plein", oui);
  bouton.lastElementChild.textContent = oui ? "Quitter le plein écran" : "Plein écran";
  bouger();
}
if (document.fullscreenEnabled) {      // l'iPhone ne le permet pas
  bouton.hidden = false;
  bouton.addEventListener("click", () => { basculer(); bouton.blur(); });
  addEventListener("dblclick", ev => { if (!bouton.contains(ev.target)) basculer(); });
  addEventListener("keydown", ev => { if (ev.key.toLowerCase() === "f" && !ev.repeat) basculer(); });
  document.addEventListener("fullscreenchange", etatPlein);
  addEventListener("pointermove", bouger);
  etatPlein();
}

(async () => {
  while (!fixe) try { fixe = await (await fetch("/api/fixe")).json(); } catch { await new Promise(r => setTimeout(r, 1500)); }
  ecouter(afficher, ok => { connecte = ok; alerte(); }, "ecran");
})();
