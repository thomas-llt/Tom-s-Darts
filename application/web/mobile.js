const $ = s => document.querySelector(s);
// Sans écran de partie à côté, la tablette peut jouer les sons elle-même.
let sonIci = localStorage.getItem("sonIci") === "1", dernierEffet = null;
let E, fixe, feuille = null, correction = null, confirmer = false;
const cible = creerCible($("#cible"));

async function envoyer(action, d = {}) {
  try {
    const r = await fetch("/api/action", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ action, ...d }) });
    const j = await r.json();
    if (!r.ok) message(j.erreur);
    return r.ok;
  } catch { message("L’ordinateur ne répond pas."); return false; }
}
let minuteur;
function message(t) {
  $("#message").textContent = t; $("#message").hidden = false;
  clearTimeout(minuteur); minuteur = setTimeout(() => $("#message").hidden = true, 3500);
}

// ---------- Choix du jeu
const jeuActuel = () => fixe.jeux.find(j => j.id === (E.partie ? E.partie.jeu : E.salon.jeu));
const segments = (vals, actuel, attr) => `<div class="segments">${vals.map(v => `<button ${attr} data-v='${esc(JSON.stringify(v.v))}' class="${v.v === actuel ? "choisi" : ""}" aria-pressed="${v.v === actuel}">${esc(v.nom)}</button>`).join("")}</div>`;

function salon() {
  const s = E.salon, j = jeuActuel();
  poser($("#jeux"), fixe.jeux.map(x => `<button data-a="jeu" data-id="${x.id}" class="${x.id === s.jeu ? "choisi" : ""}" aria-pressed="${x.id === s.jeu}"><strong>${esc(x.nom)}</strong>${esc(x.resume)}</button>`).join(""));
  poser($("#options"), `<header><h1 class="chiffres">${esc(j.nom)}</h1><button class="lien" data-a="regles">Voir les règles</button></header>` +
    j.options.map(o => `<div class="opt"><p>${esc(o.nom)}</p>${segments(o.valeurs, s.options[o.cle], `data-a="option" data-cle="${o.cle}"`)}</div>`).join(""));
  const presents = s.presents.map(i => E.joueurs.find(p => p.id === i)).filter(Boolean);
  const absents = E.joueurs.filter(p => !s.presents.includes(p.id));
  poser($("#liste"), [...presents, ...absents].map((p, i) => {
    const la = i < presents.length;
    return `<div class="rangee ${la ? "present" : ""}" style="--c:${p.couleur}"><button class="qui ${la ? "" : "absent"}" data-a="presence" data-id="${p.id}" aria-pressed="${la}"><i class="coche">${la ? "✓" : ""}</i><span>${esc(p.nom)}</span></button>${la && i === 0 ? '<span class="commence">Commence</span>' : la ? `<button class="lien" data-a="commence" data-id="${p.id}">Faire commencer</button>` : ""}<button class="lien" data-a="joueur" data-id="${p.id}">Modifier</button></div>`;
  }).join("") || '<p class="doux">Ajoute les prénoms de ceux qui jouent.</p>');
  const b = $("[data-a=demarrer]");
  b.disabled = presents.length < j.min;
  b.textContent = presents.length >= j.min ? "Commencer" : j.min > 1 ? `Il faut ${j.min} joueurs` : "Ajoute un joueur";
}

// ---------- Partie
function partie() {
  const p = E.partie, j = p.joueurs[p.courant], fini = p.statut === "fini";
  const nom = fini ? p.gagnants.map(i => p.joueurs[i].nom).join(" et ") : j.nom;
  poser($("#tete"), `<div class="nom chiffres" style="--c:${fini ? "var(--vert)" : j.couleur}"><i class="pastille"></i><span>${esc(nom)}</span></div>${fini ? "" : `<div class="score chiffres">${esc(j.principal)}</div>`}<button data-a="menu">Menu</button>`);
  poser($("#lancers"), [0, 1, 2].map(i => {
    const f = p.flechettes[i];
    return f ? `<button class="chiffres m${f.m}" data-a="corriger" data-i="${i}">${f.code === "0" ? "Raté" : f.code}<small>${f.ignoree ? "non comptée" : "Corriger"}</small></button>` : `<button class="vide" disabled aria-label="Fléchette ${i + 1} à lancer"></button>`;
  }).join(""));
  const ch = p.extra.chemin || [];
  poser($("#info"), fini ? `<strong>${p.gagnants.length > 1 ? "Égalité !" : "Victoire !"}</strong>` : p.depasse ? '<span class="rouge">Dépassé, la volée est annulée.</span>'
    : p.statut === "retrait" ? `Retire les fléchettes.${p.avecPoints ? ` Volée : ${p.total}` : ""}`
    : ch.length ? `<span class="doux">Pour finir</span>${ch.map(c => `<b>${c}</b>`).join("")}`
    : p.consigne ? esc(p.consigne) : '<span class="doux">Touche la cible là où la fléchette est plantée.</span>');
  const suivant = p.joueurs.length > 1 ? "Joueur suivant" : "Volée suivante";
  poser($("#actions"), fini ? `<button class="principal" data-a="revanche">Revanche</button><button data-a="annuler">Annuler le dernier</button><button data-a="quitter">Changer de jeu</button>`
    : `<button data-a="rate" ${p.statut !== "jeu" ? "disabled" : ""}>Raté</button><button data-a="annuler" ${p.annulable ? "" : "disabled"}>Annuler</button><button class="${p.statut === "retrait" ? "principal" : ""}" style="grid-column:1/-1" data-a="suivant">${suivant}</button>`);
  poser($("#scores"), p.joueurs.map((x, i) => `<div class="sc ${i === p.courant ? "actif" : ""}" style="--c:${x.couleur}"><i class="pastille"></i>${esc(x.nom)}<span class="doux">${esc(x.detail)}</span><span class="chiffres">${esc(x.principal)}</span></div>`).join(""));
  $("#cible").classList.toggle("inactif", p.statut !== "jeu");
  cible.placer(p.flechettes); cible.viser(p.cibles); cible.led(E.led, E.config.halo);
}

// ---------- Viser au doigt, avec une loupe
function auDoigt(svg, actif, bouger, lacher) {
  let id = null, pos;
  const loupe = $("#loupe");
  const lire = ev => {
    const r = svg.getBoundingClientRect(), k = 452 / r.width;
    pos = { x: +((ev.clientX - r.left) * k - 226).toFixed(1), y: +(226 - (ev.clientY - r.top) * k).toFixed(1) };
    loupe.hidden = false;
    loupe.style.left = Math.max(80, Math.min(innerWidth - 80, ev.clientX + (ev.clientY < 190 ? (ev.clientX < innerWidth / 2 ? 120 : -120) : 0))) + "px";
    loupe.style.top = (ev.clientY < 190 ? Math.max(80, ev.clientY) : ev.clientY - 115) + "px";
    loupe.firstChild.setAttribute("viewBox", `${pos.x - 28} ${-pos.y - 28} 56 56`);
    loupe.querySelector("#mire").setAttribute("transform", `translate(${pos.x} ${-pos.y})`);
    loupe.lastChild.textContent = caseA(pos.x, pos.y);
    bouger?.(pos);
  };
  const fin = ev => { if (ev.pointerId !== id) return false; id = null; loupe.hidden = true; return true; };
  svg.addEventListener("pointerdown", ev => { if (id !== null || !actif()) return; id = ev.pointerId; svg.setPointerCapture(id); lire(ev); });
  svg.addEventListener("pointermove", ev => { if (ev.pointerId === id) lire(ev); });
  svg.addEventListener("pointerup", ev => { if (fin(ev)) lacher?.(pos); });
  svg.addEventListener("pointercancel", fin);
}
const horsCible = p => Math.hypot(p.x, p.y) > 170;
auDoigt(cible.svg, () => {
  if (E.partie?.statut === "jeu") return true;
  if (E.partie?.statut === "retrait") message("Retire les fléchettes, puis passe à la suite.");
  return false;
}, null, p => envoyer("flechette", { ...p, hors: horsCible(p) }));

// ---------- Feuilles
function ouvrir(nom, x) { feuille = { nom, x }; confirmer = false; dessinerFeuille(); }
function fermer() { if (feuille?.nom === "regles" || E.regles) envoyer("regles", { ouvert: false }); feuille = correction = null; $("#voile").hidden = true; }
const titre = t => `<header><h1 class="chiffres">${esc(t)}</h1><button data-a="fermer">Fermer</button></header>`;
const bascule = (cle, nom) => `<div class="reglage"><span id="l-${cle}">${nom}</span><button class="bascule" role="switch" aria-labelledby="l-${cle}" aria-checked="${E.config[cle]}" data-a="bascule" data-cle="${cle}"></button></div>`;
const curseur = (cle, nom) => `<label class="reglage">${nom}<input type="range" min="0" max="100" step="5" value="${E.config[cle]}" data-cle="${cle}"></label>`;

function dessinerFeuille() {
  if (!feuille) return;
  const f = $("#feuille"), c = E.config;
  $("#voile").hidden = false;
  if (feuille.nom === "menu") poser(f, titre("Menu") + `<div class="pile"><button data-a="regles">Règles du jeu</button><button data-a="reglages">Réglages</button><button class="danger" data-a="abandon">${confirmer ? "Oui, abandonner cette partie" : "Quitter la partie"}</button></div>`);
  if (feuille.nom === "regles") poser(f, titre("Règles : " + jeuActuel().nom) + `<ol>${jeuActuel().regles.map(r => `<li><strong>${esc(r.titre)}.</strong> ${esc(r.texte)}</li>`).join("")}</ol>`);
  if (feuille.nom === "joueur") {
    const j = E.joueurs.find(p => p.id === feuille.x);
    if (!j) return fermer();
    if (f._html !== "joueur" + j.id + confirmer) {
      f.innerHTML = titre("Modifier") + `<form class="pile" id="renommer"><input name="nom" maxlength="14" aria-label="Prénom" value="${esc(j.nom)}"><button class="principal">Enregistrer</button><button type="button" class="danger" data-a="supprimer">${confirmer ? "Oui, supprimer ce joueur" : "Supprimer"}</button></form>`;
      f._html = "joueur" + j.id + confirmer;
    }
  }
  if (feuille.nom === "reglages") poser(f, titre("Réglages") + (E.maj && !E.partie ? `<h2>Mise à jour</h2><p>${esc(E.maj.nom)} ${E.maj.etat === "encours" ? "s’installe, la page revient toute seule." : E.maj.etat === "echec" ? ": l’installation a échoué." : "est disponible."}</p>${E.maj.notes ? `<p class="doux notes">${esc(E.maj.notes)}</p>` : ""}${E.maj.etat === "encours" ? "" : `<button class="principal" data-a="maj">${E.maj.etat === "echec" ? "Réessayer" : "Mettre à jour"}</button>`}` : "") + `<h2>Son</h2>${bascule("sons", "Bruitages")}${bascule("voix", "Annonces à voix haute")}${curseur("volume", "Volume")}<div class="reglage"><span id="l-ici">Jouer aussi les sons sur cet appareil</span><button class="bascule" role="switch" aria-labelledby="l-ici" aria-checked="${sonIci}" data-a="son-ici"></button></div><div class="reglage"><span>Vérifier le son</span><button data-a="tester-son">Écouter</button></div>
    <h2>Joueur suivant automatique</h2>${segments([{ v: 0, nom: "Non" }, { v: 3, nom: "3 s" }, { v: 5, nom: "5 s" }, { v: 10, nom: "10 s" }], c.passage, 'data-a="passage"')}
    <h2>Bandeau LED, simulé à l’écran</h2>${bascule("halo", "Afficher le halo")}${curseur("luminosite", "Luminosité")}${Object.entries(fixe.situations).map(([k, n]) => `<div class="reglage"><label for="led-${k}">${esc(n)}</label><span style="display:flex;gap:10px;align-items:center"><input type="color" id="led-${k}" value="${c.leds[k]}" data-cle="${k}"><button data-a="tester-led" data-id="${k}">Tester</button></span></div>`).join("")}
    <h2>Caméras</h2><p class="doux">Pas encore branchées. Les fléchettes se placent au doigt sur la cible.</p><h2>Affichage</h2><p class="doux">Cet appareil peut aussi servir d’écran de partie.</p><a class="bouton" href="/ecran">Afficher l’écran de partie ici</a><p class="doux" style="margin-top:20px;text-align:center">Tom’s Darts, version ${esc(fixe.version)}</p>`);
  if (feuille.nom === "corriger") {
    const p = E.partie, fl = p?.volee === correction.volee && p.flechettes[correction.i];
    if (!fl) { fermer(); return; }
    if (correction.vue) return;
    f._html = null;
    f.innerHTML = titre(`Fléchette ${correction.i + 1}`) + `<p>Glisse le doigt jusqu’à la vraie position de la pointe.</p><div id="corr"></div><div class="pile"><button class="principal" data-a="valider"></button></div>`;
    const v = correction.vue = creerCible($("#corr"));
    v.svg.querySelector("#dessin-cible").removeAttribute("id");
    const montrer = () => {
      v.placer(p.flechettes.map((x, i) => i === correction.i ? { ...x, ...correction.pos } : { ...x, ignoree: true }));
      $("[data-a=valider]").textContent = "Valider : " + caseA(correction.pos.x, correction.pos.y);
    };
    montrer();
    auDoigt(v.svg, () => true, q => { correction.pos = q; montrer(); });
  }
}

const ACTIONS = {
  jeu: b => envoyer("jeu", { jeu: b.dataset.id }),
  option: b => envoyer("option", { cle: b.dataset.cle, valeur: JSON.parse(b.dataset.v) }),
  presence: b => envoyer("presence", { id: b.dataset.id }),
  commence: b => envoyer("commence", { id: b.dataset.id }),
  joueur: b => ouvrir("joueur", b.dataset.id),
  demarrer: () => envoyer("demarrer").then(() => scrollTo(0, 0)),
  regles: () => { ouvrir("regles"); envoyer("regles", { ouvert: true }); },
  reglages: () => ouvrir("reglages"),
  menu: () => ouvrir("menu"),
  fermer,
  abandon: () => { if (!confirmer) { confirmer = true; return dessinerFeuille(); } fermer(); envoyer("quitter"); },
  supprimer: () => { if (!confirmer) { confirmer = true; return dessinerFeuille(); } const id = feuille.x; fermer(); envoyer("supprimer_joueur", { id }); },
  rate: () => envoyer("flechette", { hors: true }),
  annuler: () => envoyer("annuler"),
  suivant: () => envoyer("suivant", { volee: E.partie.volee }),
  revanche: () => envoyer("revanche"),
  quitter: () => envoyer("quitter"),
  corriger: b => { const i = +b.dataset.i, f = E.partie.flechettes[i]; correction = { i, volee: E.partie.volee, pos: { x: f.x, y: f.y } }; ouvrir("corriger"); },
  valider: async () => { const { i, volee, pos } = correction; if (await envoyer("corriger", { rang: i, volee, ...pos, hors: horsCible(pos) })) fermer(); },
  bascule: b => envoyer("config", { cle: b.dataset.cle, valeur: !E.config[b.dataset.cle] }),
  passage: b => envoyer("config", { cle: "passage", valeur: JSON.parse(b.dataset.v) }),
  "son-ici": () => { sonIci = !sonIci; localStorage.setItem("sonIci", sonIci ? "1" : "0"); if (sonIci) Sons.debloquer(); dessinerFeuille(); },
  maj: () => envoyer("mettre_a_jour"),
  "tester-son": () => envoyer("tester_son"),
  "tester-led": b => envoyer("tester_led", { situation: b.dataset.id }),
};
document.addEventListener("click", ev => {
  if (sonIci) Sons.debloquer();
  if (ev.target.id === "voile") return fermer();
  const b = ev.target.closest("[data-a]");
  if (b && !b.disabled) ACTIONS[b.dataset.a](b);
});
document.addEventListener("change", ev => {
  const t = ev.target;
  if (t.type === "range") envoyer("config", { cle: t.dataset.cle, valeur: +t.value });
  if (t.type === "color") envoyer("config", { cle: t.dataset.cle, valeur: t.value });
});
document.addEventListener("submit", async ev => {
  ev.preventDefault();
  const champ = ev.target.elements.nom;
  if (ev.target.id === "ajout") { if (await envoyer("ajouter_joueur", { nom: champ.value })) champ.value = ""; }
  else if (await envoyer("renommer_joueur", { id: feuille.x, nom: champ.value })) fermer();
});

// L’adresse IP peut changer : si le nom fixe répond, on y passe avant que l’icône soit ajoutée.
async function adresseFixe() {
  if (navigator.standalone || !/^\d+\.\d+\.\d+\.\d+$/.test(location.hostname) || location.hostname.startsWith("127.")) return;
  try {
    const { nom } = await (await fetch("/api/bonjour")).json();
    const r = await fetch(nom + "/api/bonjour", { signal: AbortSignal.timeout(6000) });
    if ((await r.json()).application === "flechettes") location.replace(nom + "/");
  } catch { /* le nom ne répond pas sur ce réseau : l’adresse IP reste valable */ }
}

function recevoir(e) {
  E = e;
  const nouveaux = dernierEffet === null ? [] : e.effets.filter(x => x.n > dernierEffet);
  dernierEffet = Math.max(dernierEffet ?? 0, ...e.effets.map(x => x.n));
  if (sonIci && nouveaux.length) Sons.jouer(nouveaux, e.config);
  $("#salon").hidden = !!e.partie; $("#partie").hidden = !e.partie;
  e.partie ? partie() : salon();
  if (feuille?.nom === "menu" && !e.partie) fermer();
  dessinerFeuille();
}
(async () => {
  while (!fixe) try { fixe = await (await fetch("/api/fixe")).json(); } catch { $("#hors-ligne").hidden = false; await new Promise(r => setTimeout(r, 1500)); }
  ecouter(recevoir, ok => $("#hors-ligne").hidden = ok, "telecommande");
  adresseFixe();
})();
