const $ = s => document.querySelector(s);
// Sans écran de partie à côté, la tablette peut jouer les sons elle-même.
let sonIci = localStorage.getItem("sonIci") === "1", dernierEffet = null;
// Chacun choisit sur son appareil : toucher la cible, ou marquer avec le tableau.
let auTableau = localStorage.getItem("saisie") === "tableau", multi = 1;
let glisse = null;      // le joueur que l'on est en train de déplacer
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

// ---------- Dessins au trait
const TRAITS = {
  jouer: '<path d="M7 4.5v15l12-7.5z" fill="currentColor"/>',
  livre: '<path d="M12 6.5C10 5 7 4.6 3.5 5v13.5c3.5-.4 6.5 0 8.5 1.5 2-1.5 5-1.9 8.5-1.5V5C17 4.6 14 5 12 6.5zM12 6.5V20"/>',
  prise: '<path d="M5 9h14M5 15h14"/>', hasard: '<path d="M3 7h3.5c5 0 5.5 10 10.5 10h4M3 17h3.5c1.7 0 2.9-1.2 3.8-2.7M13 9.7c.9-1.5 2.1-2.7 4-2.7h4M18 4l3 3-3 3M18 14l3 3-3 3"/>',
  plus: '<path d="M12 5v14M5 12h14"/>', moins: '<path d="M5 12h14"/>',
  grille: '<rect x="4" y="4" width="6.5" height="6.5" rx="1.5"/><rect x="13.5" y="4" width="6.5" height="6.5" rx="1.5"/><rect x="4" y="13.5" width="6.5" height="6.5" rx="1.5"/><rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1.5"/>',
  cible: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.3" fill="currentColor"/>',
  joueurs: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c0-4 2.7-6.5 6.5-6.5s6.5 2.5 6.5 6.5M15.5 4.8a3.5 3.5 0 0 1 0 6.4M18 14.2c2.2.9 3.5 3 3.5 5.8"/>',
  reglages: '<path d="M4 7h9M17 7h3M4 17h3M11 17h9"/><circle cx="15" cy="7" r="2.2"/><circle cx="9" cy="17" r="2.2"/>',
  tours: '<path d="M4 11a8 8 0 0 1 14-4l2 2M20 4v5h-5M20 13a8 8 0 0 1-14 4l-2-2M4 20v-5h5"/>',
  coeur: '<path d="M12 20S4 15 4 9.5A4.3 4.3 0 0 1 12 7.5a4.3 4.3 0 0 1 8 2C20 15 12 20 12 20z"/>',
  trophee: '<path d="M7 4h10v6a5 5 0 0 1-10 0zM7 6H3.5c0 3.5 1.5 5 4 5.2M17 6h3.5c0 3.5-1.5 5-4 5.2M12 15v4M8 20h8"/>',
  // Un signe par jeu
  cricket: '<circle cx="12" cy="12" r="9"/><path d="M7 17 17 7M7 7l10 10"/>',
  horloge: '<circle cx="12" cy="12" r="9"/><path d="M12 6.5V12l4 2.5"/>',
  killer: '<circle cx="12" cy="12" r="6.5"/><path d="M12 2v6M12 16v6M2 12h6M16 12h6"/>',
  shanghai: '<path d="M4 9c2-3.5 14-3.5 16 0M6.5 9v11M17.5 9v11M3 13.5h18"/>',
  moitie: '<circle cx="12" cy="12" r="9"/><path d="M12 3a9 9 0 0 1 0 18z" fill="currentColor"/>',
  plushaut: '<path d="M5 20v-6M12 20V9M19 20V4"/>',
  entrainement: '<path d="M4 20 15 9M13 5l6 6M15 9l5-5M9 20H4v-5"/>',
};
const trait = n => `<svg class="trait" viewBox="0 0 24 24" aria-hidden="true">${TRAITS[n]}</svg>`;
const signe = (id, o) => id === "x01" ? `<span class="chiffres">${o.depart}</span>` : trait(id);
const rond = (p, extra = "") => `<span class="rond chiffres" style="--c:${p.couleur}">${esc([...p.nom][0].toUpperCase())}${extra}</span>`;

// ---------- Choix du jeu
const jeuDe = id => fixe.jeux.find(j => j.id === id);
const jeuActuel = () => jeuDe(E.partie ? E.partie.jeu : E.salon.jeu);
const valeur = v => `data-v='${esc(JSON.stringify(v))}'`;
const segments = (vals, actuel, attr) => `<div class="segments">${vals.map(v => `<button ${attr} ${valeur(v.v)} class="${v.v === actuel ? "choisi" : ""}" aria-pressed="${v.v === actuel}">${esc(v.nom)}</button>`).join("")}</div>`;
let onglet = "jouer", accueilVu = sessionStorage.getItem("accueilVu") === "1";

function reglagesJeu(j, o) {
  const attr = r => `data-a="option" data-jeu="${j.id}" data-cle="${r.cle}"`;
  const hauts = j.options.filter(r => !r.oui && !r.pas), lignes = j.options.filter(r => r.oui || r.pas);
  const ligne = r => {
    if (r.oui) {
      const oui = o[r.cle] === r.oui.v, autre = r.valeurs.find(v => v.v !== r.oui.v).v;
      return `<div class="ligne">${trait("cible")}<span id="o-${j.id}-${r.cle}">${esc(r.oui.nom)}</span><button class="bascule" role="switch" aria-checked="${oui}" aria-labelledby="o-${j.id}-${r.cle}" ${attr(r)} ${valeur(oui ? autre : r.oui.v)}></button></div>`;
    }
    const i = r.valeurs.findIndex(v => v.v === o[r.cle]), pas = (k, nom, mot) => {
      const v = r.valeurs[i + k];
      return `<button class="pas" aria-label="${mot} : ${esc(r.nom)}" ${v ? `${attr(r)} ${valeur(v.v)}` : "disabled"}>${trait(nom)}</button>`;
    };
    return `<div class="ligne">${trait(r.cle === "vies" ? "coeur" : "tours")}<span>${esc(r.nom)}</span>${pas(-1, "moins", "Moins")}<b class="chiffres">${esc(r.valeurs[i].nom)}</b>${pas(1, "plus", "Plus")}</div>`;
  };
  return hauts.map(r => segments(r.valeurs, o[r.cle], attr(r))).join("")
    + (lignes.length ? `<div class="lignes">${lignes.map(ligne).join("")}</div>` : "")
    + (j.options.length ? "" : `<p class="libre">Rien à régler. Lance autant de volées que tu veux.</p>`);
}

function salon() {
  const s = E.salon, j = jeuActuel(), man = $("#manege");
  if (!man.children.length) man.innerHTML = fixe.jeux.map(x => `<article class="carte" data-id="${x.id}" aria-label="${esc(x.nom)}"><div class="haut"><span class="signe"></span><div><h2 class="chiffres"></h2><p>${esc(x.resume)}</p></div><button class="icone" data-a="regles" data-id="${x.id}" aria-label="Règles : ${esc(x.nom)}">${trait("livre")}</button></div><div class="corps"></div></article>`).join("");
  fixe.jeux.forEach((x, i) => {
    const c = man.children[i], o = s.toutes[x.id];
    poser(c.querySelector(".signe"), signe(x.id, o));
    poser(c.querySelector("h2"), esc(x.nom));
    c.querySelector("h2").classList.toggle("long", /\S{11}/.test(x.nom));      // « Entraînement » d'un seul tenant
    poser(c.querySelector(".corps"), reglagesJeu(x, o));
    c.classList.toggle("choisi", x.id === s.jeu);
  });
  poser($("#points"), fixe.jeux.map(x => `<i class="${x.id === s.jeu ? "ici" : ""}"></i>`).join(""));
  centrer(s.jeu);
  const presents = s.presents.map(i => E.joueurs.find(p => p.id === i)).filter(Boolean);
  const absents = E.joueurs.filter(p => !s.presents.includes(p.id));
  poser($("#equipe"), presents.map((p, i) => `<button class="tete-joueur" data-a="joueur" data-id="${p.id}">${rond(p)}${presents.length > 1 ? `<i aria-label="Joue en ${i + 1}">${i + 1}</i>` : ""}<span class="n">${esc(p.nom)}</span></button>`).join("")
    + (presents.length < 8 ? `<button class="tete-joueur ajouter" data-a="inviter"><span class="rond">${trait("plus")}</span><span class="n">Ajouter</span></button>` : ""));
  poser($("#melanger"), trait("hasard") + "Au hasard");
  $("#melanger").hidden = $("#aide-ordre").hidden = presents.length < 2;
  if (!glisse) poser($("#liste"), [...presents, ...absents].map((p, i) => {
    const la = i < presents.length;
    return `<div class="rangee ${la ? "la" : ""}" data-id="${p.id}">${la && presents.length > 1 ? `<span class="prise" aria-hidden="true">${trait("prise")}</span>` : ""}${rond(p)}<button class="qui" data-a="joueur" data-id="${p.id}">${esc(p.nom)}<small>${la ? presents.length < 2 ? "Joue la prochaine partie" : i ? `Joue en ${i + 1}<sup>e</sup>` : "Commence" : "Ne joue pas"}</small></button><button class="bascule" role="switch" aria-checked="${la}" aria-label="${esc(p.nom)} joue" data-a="presence" data-id="${p.id}"></button></div>`;
  }).join("") || '<p class="doux">Ajoute les prénoms de ceux qui jouent.</p>');
  const b = $("[data-a=demarrer]"), pret = presents.length >= j.min;
  b.disabled = !pret;
  poser(b, `<span>${pret ? trait("jouer") + "Lancer la partie" : j.min > 1 ? `Il faut ${j.min} joueurs` : "Ajoute un joueur"}</span>`);
  poser($("#reglages-page"), reglages());
  pageTournoi();
  $("#point-maj").hidden = !E.maj;
}

// Le manège : la carte arrêtée au milieu devient le jeu choisi, sur tous les écrans.
let doigt = false, repos, vise = null;
const milieu = c => c.offsetLeft + c.offsetWidth / 2 - $("#manege").clientWidth / 2;
function auCentre() {
  const m = $("#manege");
  return [...m.children].reduce((a, c) => Math.abs(milieu(c) - m.scrollLeft) < Math.abs(milieu(a) - m.scrollLeft) ? c : a);
}
function centrer(id, doux = true) {
  const m = $("#manege"), c = m.querySelector(`[data-id="${id}"]`);
  if (!m.clientWidth || doigt || repos || vise === id || auCentre() === c && Math.abs(milieu(c) - m.scrollLeft) < 2) return;
  const loin = !m._place; m._place = true;
  m.scrollTo({ left: milieu(c), behavior: loin || !doux ? "instant" : "smooth" });
}
$("#manege").addEventListener("touchstart", () => doigt = true, { passive: true });
["touchend", "touchcancel"].forEach(t => $("#manege").addEventListener(t, () => doigt = false, { passive: true }));
$("#manege").addEventListener("scroll", () => {
  clearTimeout(repos);
  repos = setTimeout(function arret() {
    if (doigt) { repos = setTimeout(arret, 120); return; }
    repos = null;
    const id = auCentre().dataset.id;
    if (!E.partie && id !== E.salon.jeu) { vise = id; envoyer("jeu", { jeu: id }).then(() => vise = null); }
  }, 140);
}, { passive: true });
addEventListener("resize", () => { if (E && !E.partie) { $("#manege")._place = false; centrer(E.salon.jeu, false); } });

// ---------- Partie
function partie() {
  const p = E.partie, j = p.joueurs[p.courant], fini = p.statut === "fini";
  const nom = fini ? p.gagnants.map(i => p.joueurs[i].nom).join(" et ") : j.nom;
  poser($("#tete"), `${rond({ nom, couleur: fini ? "var(--vert)" : j.couleur })}<div class="nom"><strong class="chiffres">${esc(nom)}</strong><small>${fini ? (p.gagnants.length > 1 ? "Égalité !" : "Victoire !") : `${enMatch() ? esc(E.tournoi.matchs[E.tournoi.enCours].tour) + ", " : ""}${esc(p.nom)}, tour ${p.tour}${p.toursMax ? " sur " + p.toursMax : ""}`}</small></div>${fini ? "" : `<div class="score chiffres">${esc(j.principal)}</div>`}<button class="icone" data-a="menu" aria-label="Menu">${trait("reglages")}</button>`);
  poser($("#lancers"), [0, 1, 2].map(i => {
    const f = p.flechettes[i];
    return f ? `<button class="chiffres m${f.m}" data-a="corriger" data-i="${i}">${f.code === "0" ? "Raté" : f.code}<small>${f.ignoree ? "non comptée" : "Corriger"}</small></button>` : `<button class="vide" disabled aria-label="Fléchette ${i + 1} à lancer"></button>`;
  }).join(""));
  const ch = p.extra.chemin || [];
  poser($("#info"), fini ? (p.avecMoyenne && p.gagnants.length === 1 ? `Moyenne ${String(p.joueurs[p.gagnants[0]].moyenne).replace(".", ",")} par volée, meilleure volée ${p.joueurs[p.gagnants[0]].meilleure}` : "") : p.depasse ? '<span class="rouge">Dépassé, la volée est annulée.</span>'
    : p.statut === "retrait" ? `Retire les fléchettes.${p.avecPoints ? ` Volée : ${p.total}` : ""}`
    : ch.length ? `<span class="doux">Pour finir</span>${ch.map(c => `<b>${c}</b>`).join("")}`
    : p.consigne ? esc(p.consigne) : `<span class="doux">${auTableau ? "Appui long : glisse ↑ double, ↓ triple" : "Touche la cible là où la fléchette est plantée."}</span>`);
  const suivant = p.joueurs.length > 1 ? "Joueur suivant" : "Volée suivante";
  poser($("#actions"), fini && enMatch() ? `<button class="lancer" data-a="suite"><span>${trait(E.tournoi.departage ? "jouer" : "trophee")}${E.tournoi.departage ? "Départager" : "Suite du tournoi"}</span></button><button class="entier" data-a="annuler">Annuler le dernier</button>`
    : fini ? `<button class="lancer" data-a="revanche"><span>${trait("jouer")}Revanche</span></button><button data-a="annuler">Annuler le dernier</button><button data-a="quitter">Changer de jeu</button>`
    : `${auTableau ? "" : `<button data-a="rate" ${p.statut !== "jeu" ? "disabled" : ""}>Raté</button>`}<button data-a="annuler" ${p.annulable ? "" : "disabled"}>Annuler</button><button class="lancer ${p.statut === "retrait" ? "" : "calme"}" data-a="suivant"><span>${suivant}</span></button>`);
  poser($("#scores"), p.joueurs.map((x, i) => `<div class="sc ${i === p.courant ? "actif" : ""}" style="--c:${x.couleur}">${rond(x)}<span class="n">${esc(x.nom)}</span>${x.victoires ? `<span class="gains" aria-label="Parties gagnées : ${x.victoires}">${trait("trophee")}${x.victoires}</span>` : ""}<span class="doux">${esc(x.detail)}</span><span class="chiffres">${esc(x.principal)}</span></div>`).join(""));
  $("#cible").hidden = auTableau; $("#tableau").hidden = !auTableau;
  poser($("#saisie"), [["tableau", "grille", "Tableau"], ["cible", "cible", "Cible"]].map(([v, t, nom]) => `<button data-a="saisie" data-v="${v}" class="${auTableau === (v === "tableau") ? "choisi" : ""}" aria-pressed="${auTableau === (v === "tableau")}">${trait(t)}${nom}</button>`).join(""));
  $("#actions").classList.toggle("court", auTableau && !fini);
  if (auTableau) poser($("#tableau"), tableau('data-a="case"', "rate", p.cibles, p.statut === "jeu"));
  $("#cible").classList.toggle("inactif", p.statut !== "jeu");
  cible.placer(p.flechettes); cible.viser(p.cibles); cible.led(E.led, E.config.halo);
}

// ---------- Ordre de passage : on tire la poignée, ou on reste appuyé sur le joueur
$("#liste").addEventListener("pointerdown", ev => {
  const r = ev.target.closest(".rangee.la"), rangees = [...document.querySelectorAll("#liste .la")];
  if (glisse || !r || rangees.length < 2 || ev.button || ev.target.closest(".bascule")) return;
  const poignee = ev.target.closest(".prise"), de = rangees.indexOf(r), pas = r.offsetHeight;
  if (!poignee && ev.pointerType === "mouse") return;
  const boite = $(".defile");
  let a = de, y0 = ev.clientY + boite.scrollTop, y = ev.clientY, pris = false, boucle;
  const placer = () => {
    const dy = Math.max(-de * pas, Math.min((rangees.length - 1 - de) * pas, y + boite.scrollTop - y0));
    a = de + Math.round(dy / pas);
    rangees.forEach((x, i) => x.style.transform = x === r ? `translateY(${dy}px)` : i > de && i <= a ? `translateY(${-pas}px)` : i < de && i >= a ? `translateY(${pas}px)` : "");
  };
  const defiler = () => {      // près d'un bord, la liste avance toute seule
    const v = y < 90 ? -7 : y > innerHeight - 150 ? 7 : 0;
    if (v) { boite.scrollTop += v; placer(); }
    boucle = requestAnimationFrame(defiler);
  };
  const prendre = () => { pris = true; glisse = r; r.classList.add("prise-en-main"); $("#liste").classList.add("bouge"); defiler(); };
  const bouge = e => {
    if (e.pointerId !== ev.pointerId) return;
    if (!pris && Math.abs(e.clientY - ev.clientY) > 10) return fin();
    y = e.clientY;
    if (pris) placer();
  };
  const retenir = e => { if (pris && e.cancelable) e.preventDefault(); };
  const fin = e => {
    if (e && e.pointerId !== ev.pointerId) return;
    clearTimeout(minuterie); cancelAnimationFrame(boucle);
    removeEventListener("pointermove", bouge); removeEventListener("pointerup", fin); removeEventListener("pointercancel", fin);
    document.removeEventListener("touchmove", retenir);
    if (!pris) return;
    const ids = rangees.map(x => x.dataset.id);
    if (e?.type === "pointerup") ids.splice(a, 0, ...ids.splice(de, 1)); else a = de;
    glisse = null;
    $("#liste").classList.remove("bouge"); $("#liste")._html = null;
    if (a !== de) { E.salon.presents = ids; envoyer("ordre", { ids }); }
    addEventListener("click", x => { x.stopPropagation(); }, { capture: true, once: true, signal: AbortSignal.timeout(60) });
    salon();
  };
  const minuterie = poignee ? prendre() : setTimeout(prendre, 260);
  addEventListener("pointermove", bouge); addEventListener("pointerup", fin); addEventListener("pointercancel", fin);
  document.addEventListener("touchmove", retenir, { passive: false });
});

// ---------- Hauteur de l'application
// Ouvert depuis l'écran d'accueil, l'iPhone annonce une fenêtre trop courte de la hauteur de sa
// barre d'état. Et quand le clavier sort, il recouvre la page : on se limite à la partie visible.
let clavier = false;
function mesurer() {
  const racine = document.documentElement, vue = window.visualViewport;
  const seul = navigator.standalone || matchMedia("(display-mode:standalone)").matches;
  const ecran = (matchMedia("(orientation:portrait)").matches ? Math.max : Math.min)(screen.width, screen.height);
  const manque = ecran - racine.clientHeight, haut = racine.clientHeight + (seul && manque > 0 && manque <= 70 ? manque : 0);
  const champ = document.activeElement?.matches("input:not([type=range],[type=color])");
  const avant = clavier;
  clavier = !!(champ && vue && haut - vue.height > 130);
  racine.classList.toggle("clavier", clavier);
  racine.style.setProperty("--haut", (clavier ? vue.height : haut) + "px");
  racine.style.setProperty("--decale", (clavier ? Math.max(0, vue.offsetTop) : 0) + "px");
  if (clavier && !avant) document.activeElement.scrollIntoView({ block: "center" });
  if (!clavier && (scrollX || scrollY)) scrollTo(0, 0);      // la page reste calée en haut
}
mesurer();
["resize", "pageshow", "orientationchange", "focusin", "focusout", "scroll"].forEach(t => addEventListener(t, () => { mesurer(); setTimeout(mesurer, 400); }));
["resize", "scroll"].forEach(t => window.visualViewport?.addEventListener(t, mesurer));
document.addEventListener("visibilitychange", () => setTimeout(mesurer, 100));

// ---------- Tableau des points
function tableau(attr, rate, cibles, actif) {
  const vise = (n, m) => cibles.some(c => c[0] === n && c[1] === m) ? "visee" : "";
  const coup = (n, m, nom) => `<button class="chiffres m${m} ${vise(n, m)}" ${attr} data-n="${n}" data-m="${m}" aria-label="${["", "Simple", "Double", "Triple"][m]} ${n}" ${actif ? "" : "disabled"}>${nom}</button>`;
  return `<div class="segments multi">${["Simple", "Double", "Triple"].map((nom, i) => `<button data-a="multi" data-m="${i + 1}" class="${multi === i + 1 ? "choisi" : ""} ${multi !== i + 1 && cibles.length && cibles.every(c => c[1] === i + 1 && c[0] !== 25) ? "visee" : ""}" aria-pressed="${multi === i + 1}">${nom}</button>`).join("")}</div>
    <div class="cases">${Array.from({ length: 20 }, (_, i) => coup(i + 1, multi, i + 1)).join("")}</div>
    <div class="cases bulls">${coup(25, 1, "25")}${coup(25, 2, "50")}<button data-a="${rate}" ${actif ? "" : "disabled"}>Raté</button></div>`;
}

// Rester appuyé sur un numéro, puis glisser : vers le haut un double, vers le bas un triple.
// Un glissé rapide, lui, fait défiler la page.
const APPUI = 160, CRAN = 20;
document.addEventListener("touchstart", ev => {
  const b = ev.target.closest(".cases [data-n]");
  if (!b || b.disabled || ev.touches.length > 1) return;
  const n = +b.dataset.n, depart = +b.dataset.m, action = b.dataset.a, r = b.getBoundingClientRect(), d = ev.touches[0];
  const bulle = $("#glisse"), modes = [...b.closest("#tableau,.tableau").querySelectorAll(".multi button")];
  let choix = 0, tenu = false;
  const montrer = m => {
    if (m === choix) return;
    choix = m;
    const c = (k, nom, code) => `<span class="m${k} ${m === k ? "la" : ""}"><small>${nom}</small>${code}</span>`;
    bulle.innerHTML = n === 25 ? c(2, "Bulle", 50) + `<i></i>` : c(2, "Double", n) + `<i></i>` + c(3, "Triple", n);
    if (n !== 25) modes.forEach(x => x.classList.toggle("choisi", +x.dataset.m === m));
  };
  const fin = () => {
    clearTimeout(minuterie);
    bulle.hidden = true;
    modes.forEach(x => x.classList.toggle("choisi", +x.dataset.m === multi));
    b.removeEventListener("touchmove", bouge); b.removeEventListener("touchend", leve); b.removeEventListener("touchcancel", fin);
  };
  const bouge = e => {
    const t = e.touches[0], dx = t.clientX - d.clientX, dy = t.clientY - d.clientY;
    if (e.touches.length > 1 || !tenu && Math.hypot(dx, dy) > 10) return fin();
    if (!tenu) return;
    e.preventDefault();                                   // la page ne défile plus
    if (Math.abs(dx) > 70 && Math.abs(dx) > Math.abs(dy)) montrer(-1);      // parti sur le côté : on renonce
    else montrer(dy < -CRAN ? 2 : dy > CRAN && n !== 25 ? 3 : depart);
  };
  const leve = e => {
    const m = choix, oui = tenu;
    fin();
    if (!oui) return;                                     // appui court : le clic habituel suit
    e.preventDefault();
    if (m > 0) ACTIONS[action]({ dataset: { n, m } });
  };
  const minuterie = setTimeout(() => {
    tenu = true;
    bulle.style.cssText = `left:${r.left + r.width / 2}px;top:${r.top + r.height / 2}px;--h:${r.height}px;--w:${Math.max(r.width + 16, 84)}px`;
    montrer(depart);
    bulle.hidden = false;
  }, APPUI);
  // Sur le bouton lui-même : il reçoit la suite du geste même si le tableau est redessiné entre-temps.
  b.addEventListener("touchmove", bouge, { passive: false });
  b.addEventListener("touchend", leve, { passive: false });
  b.addEventListener("touchcancel", fin);
}, { passive: true });
document.addEventListener("touchmove", () => {}, { passive: false });      // sans quoi iOS ne laisse pas retenir la page
document.addEventListener("contextmenu", ev => { if (ev.target.closest(".cases")) ev.preventDefault(); });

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

function reglages() {
  const c = E.config;
  return (E.maj && !E.partie ? `<h2>Mise à jour</h2><p>${esc(E.maj.nom)} ${E.maj.etat === "encours" ? "s’installe, la page revient toute seule." : E.maj.etat === "echec" ? ": l’installation a échoué." : "est disponible."}</p>${E.maj.notes ? `<p class="doux notes">${esc(E.maj.notes)}</p>` : ""}${E.maj.etat === "encours" ? "" : `<button class="principal" data-a="maj">${E.maj.etat === "echec" ? "Réessayer" : "Mettre à jour"}</button>`}` : "") + `<h2>Son</h2>${bascule("sons", "Bruitages")}${bascule("voix", "Commentateur (voix de synthèse)")}${E.config.voix ? bascule("humour", "Petites phrases du commentateur") : ""}${E.voix ? `<p class="doux">${esc(E.voix)}</p>` : ""}${curseur("volume", "Volume")}<div class="reglage"><span id="l-ici">Jouer aussi les sons sur cet appareil</span><button class="bascule" role="switch" aria-labelledby="l-ici" aria-checked="${sonIci}" data-a="son-ici"></button></div><div class="reglage"><span>Vérifier le son</span><button data-a="tester-son">Écouter</button></div>
    <h2>Joueur suivant automatique</h2>${segments([{ v: 0, nom: "Non" }, { v: 3, nom: "3 s" }, { v: 5, nom: "5 s" }, { v: 10, nom: "10 s" }], c.passage, 'data-a="passage"')}
    <h2>Bandeau LED, simulé à l’écran</h2>${bascule("halo", "Afficher le halo")}${curseur("luminosite", "Luminosité")}${Object.entries(fixe.situations).map(([k, n]) => `<div class="reglage"><label for="led-${k}">${esc(n)}</label><span style="display:flex;gap:10px;align-items:center"><input type="color" id="led-${k}" value="${c.leds[k]}" data-cle="${k}"><button data-a="tester-led" data-id="${k}">Tester</button></span></div>`).join("")}
    <h2>Caméras</h2><p class="doux">Pas encore branchées. Les fléchettes se placent au doigt sur la cible.</p><h2>Affichage</h2>${bascule("duel", "Grand écran en face-à-face, à deux joueurs")}${bascule("animations", "Animations des triples et de la victoire")}<p class="doux">Cet appareil peut aussi servir d’écran de partie.</p><a class="bouton" href="/ecran">Afficher l’écran de partie ici</a><p class="doux" style="margin-top:20px;text-align:center">Tom’s Darts, version ${esc(fixe.version)}</p>`;
}

function dessinerFeuille() {
  if (!feuille) return;
  const f = $("#feuille");
  $("#voile").hidden = false;
  if (feuille.nom === "menu") poser(f, titre("Menu") + `<div class="pile"><button data-a="regles">Règles du jeu</button><button data-a="reglages">Réglages</button><button data-a="stats">Statistiques</button>${E.partie.joueurs.some(j => j.victoires) ? `<button data-a="victoires-zero">Remettre les victoires à zéro</button>` : ""}<button class="danger" data-a="abandon">${confirmer ? "Oui, abandonner cette partie" : enMatch() ? "Quitter ce match, à rejouer" : "Quitter la partie"}</button></div>`);
  if (feuille.nom === "regles") poser(f, titre("Règles : " + jeuDe(feuille.x).nom) + `<ol class="regles">${jeuDe(feuille.x).regles.map(r => `<li><strong class="chiffres">${esc(r.titre)}</strong>${esc(r.texte)}</li>`).join("")}</ol>`);
  if (feuille.nom === "joueur") {
    f._quoi = null;
    const j = E.joueurs.find(p => p.id === feuille.x);
    if (!j) return fermer();
    if (f._html !== "joueur" + j.id + confirmer) {
      const la = !E.partie && E.salon.presents.includes(j.id);
      f.innerHTML = titre(j.nom) + `<form class="pile" id="renommer"><button type="button" data-a="stats" data-id="${j.id}">Ses statistiques</button>${la ? `${E.salon.presents[0] === j.id ? "" : `<button type="button" data-a="commence" data-id="${j.id}">Faire commencer</button>`}<button type="button" data-a="presence" data-id="${j.id}">Ne joue pas cette fois</button>` : ""}<label class="doux">Prénom</label><input name="nom" maxlength="14" aria-label="Prénom" value="${esc(j.nom)}"><label class="doux">Si le commentateur le dit mal, écris-le comme il s’entend</label><input name="dit" maxlength="24" autocomplete="off" autocapitalize="words" placeholder="Exemple : Toma pour Thomas" aria-label="Prononciation" value="${esc(j.dit || "")}"><button type="button" data-a="ecouter">Écouter le prénom</button><p class="doux" id="etat-voix" hidden></p><button class="principal">Enregistrer</button><button type="button" class="danger" data-a="supprimer">${confirmer ? "Oui, supprimer ce joueur" : "Supprimer ce joueur"}</button></form>`;
      f._html = "joueur" + j.id + confirmer;
    }
    $("#etat-voix").textContent = E.voix || ""; $("#etat-voix").hidden = !E.voix;
  }
  if (feuille.nom === "stats") poser(f, feuilleStats(feuille.x));
  if (feuille.nom === "reglages") poser(f, titre("Réglages") + reglages());
  if (feuille.nom === "jeux") poser(f, titre("Tous les jeux") + `<div class="grille">${fixe.jeux.filter(x => feuille.x !== "tournoi" || !fixe.sansTournoi.includes(x.id)).map(x => `<button data-a="jeu" data-id="${x.id}" class="${x.id === E.salon.jeu ? "choisi" : ""}"><span class="signe">${signe(x.id, E.salon.toutes[x.id])}</span><strong class="chiffres">${esc(x.nom)}</strong><small>${esc(x.resume)}</small></button>`).join("")}</div>`);
  if (feuille.nom === "forfait") { if (E.tournoi && !E.tournoi.fini && !E.partie && E.tournoi.prochain === feuille.x) poser(f, feuilleForfait()); else return fermer(); }
  if (feuille.nom === "inviter") {
    if (f._quoi !== "inviter") { f._html = null; f._quoi = "inviter"; f.innerHTML = titre("Qui joue ?") + `<div id="absents"></div><form class="ajout" id="ajout-feuille"><input name="nom" maxlength="14" placeholder="Nouveau prénom" aria-label="Prénom du joueur" autocomplete="off" enterkeyhint="done"><button>Ajouter</button></form>`; }
    const absents = E.joueurs.filter(p => !E.salon.presents.includes(p.id));
    poser($("#absents"), absents.length ? `<div class="equipe">${absents.map(p => `<button class="tete-joueur" data-a="presence" data-id="${p.id}">${rond(p)}<span class="n">${esc(p.nom)}</span></button>`).join("")}</div>` : "");
    if (feuille.x === "tournoi") poser($("#absents"), "");
  } else f._quoi = null;
  if (feuille.nom === "corriger" && auTableau) {
    const f0 = E.partie?.volee === correction.volee && E.partie.flechettes[correction.i];
    if (!f0) { fermer(); return; }
    f._quoi = null;
    poser(f, titre(`Fléchette ${correction.i + 1} : ${f0.code === "0" ? "raté" : f0.code}`) + `<p>Touche la case où elle est vraiment plantée.</p><div class="tableau">${tableau('data-a="recase"', "rerate", [], true)}</div>`);
    return;
  }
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
  jeu: b => { fermer(); envoyer("jeu", { jeu: b.dataset.id }); },
  jeux: () => ouvrir("jeux"),
  melanger: () => envoyer("melanger"),
  inviter: () => { ouvrir("inviter"); if (!E.joueurs.some(p => !E.salon.presents.includes(p.id))) $("#ajout-feuille input").focus(); },
  ...ACTIONS_TOURNOI,
  entrer: () => { accueilVu = true; sessionStorage.setItem("accueilVu", "1"); pages(); salon(); },
  onglet: b => { onglet = b.dataset.id; pages(); if (onglet === "jouer") salon(); $(".defile").scrollTop = 0; },
  option: b => envoyer("option", { jeu: b.dataset.jeu, cle: b.dataset.cle, valeur: JSON.parse(b.dataset.v) }),
  presence: b => { if (feuille) fermer(); envoyer("presence", { id: b.dataset.id }); },
  commence: b => { fermer(); envoyer("commence", { id: b.dataset.id }); },
  ecouter: async () => {       // enregistre d’abord, pour entendre ce qui est écrit
    const c = $("#renommer").elements, id = feuille.x;
    if (await envoyer("renommer_joueur", { id, nom: c.nom.value, dit: c.dit.value })) envoyer("ecouter_prenom", { id });
  },
  joueur: b => ouvrir("joueur", b.dataset.id),
  demarrer: () => envoyer("demarrer").then(() => $("#partie").scrollTop = 0),
  regles: b => { ouvrir("regles", b.dataset.id || jeuActuel().id); if (!E.partie && b.dataset.id !== E.salon.jeu && b.dataset.id) envoyer("jeu", { jeu: b.dataset.id }); envoyer("regles", { ouvert: true }); },
  reglages: () => ouvrir("reglages"),
  menu: () => ouvrir("menu"),
  stats: b => { ouvrir("stats", b.dataset.id); $("#feuille").scrollTop = 0; chargerStats(); },
  "effacer-stats": async () => { if (!confirmer) { confirmer = true; return dessinerFeuille(); } confirmer = false; if (await envoyer("effacer_statistiques")) chargerStats(); },
  fermer,
  abandon: () => { if (!confirmer) { confirmer = true; return dessinerFeuille(); } fermer(); envoyer("quitter"); },
  supprimer: () => { if (!confirmer) { confirmer = true; return dessinerFeuille(); } const id = feuille.x; fermer(); envoyer("supprimer_joueur", { id }); },
  saisie: b => { auTableau = b.dataset.v === "tableau"; multi = 1; localStorage.setItem("saisie", auTableau ? "tableau" : "cible"); partie(); },
  multi: b => { multi = +b.dataset.m; partie(); dessinerFeuille(); },
  // On revient à « Simple » après chaque fléchette, comme sur une vraie marque.
  case: b => { const d = { n: +b.dataset.n, m: +b.dataset.m }; multi = 1; partie(); envoyer("flechette", d); },
  recase: async b => { const { i, volee } = correction, d = { n: +b.dataset.n, m: +b.dataset.m }; multi = 1; if (await envoyer("corriger", { rang: i, volee, ...d })) fermer(); partie(); },
  rerate: async () => { const { i, volee } = correction; multi = 1; if (await envoyer("corriger", { rang: i, volee, x: 0, y: 200, hors: true })) fermer(); partie(); },
  rate: () => { multi = 1; partie(); return envoyer("flechette", { hors: true }); },
  annuler: () => envoyer("annuler"),
  suivant: () => envoyer("suivant", { volee: E.partie.volee }),
  revanche: () => envoyer("revanche"),
  quitter: () => envoyer("quitter"),
  "victoires-zero": () => { fermer(); envoyer("victoires_zero"); },
  corriger: b => { multi = 1; partie(); const i = +b.dataset.i, f = E.partie.flechettes[i]; correction = { i, volee: E.partie.volee, pos: { x: f.x, y: f.y } }; ouvrir("corriger"); },
  valider: async () => { const { i, volee, pos } = correction; if (await envoyer("corriger", { rang: i, volee, ...pos, hors: horsCible(pos) })) fermer(); },
  bascule: b => envoyer("config", { cle: b.dataset.cle, valeur: !E.config[b.dataset.cle] }),
  passage: b => envoyer("config", { cle: "passage", valeur: JSON.parse(b.dataset.v) }),
  "son-ici": () => { sonIci = !sonIci; localStorage.setItem("sonIci", sonIci ? "1" : "0"); if (sonIci) Sons.debloquer(); E.partie ? dessinerFeuille() : salon(); },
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
  if (ev.target.classList.contains("ajout")) {
    if (await envoyer("ajouter_joueur", { nom: champ.value, tournoi: feuille?.x === "tournoi" })) { champ.value = ""; if (feuille) fermer(); }
  }
  else if (await envoyer("renommer_joueur", { id: feuille.x, nom: champ.value, dit: ev.target.elements.dit.value })) fermer();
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

function pages() {
  const jeu = !!E.partie, accueil = !jeu && !accueilVu;
  $("#accueil").hidden = !accueil;
  $("#partie").hidden = !jeu;
  $("#salon").hidden = jeu || accueil;
  document.querySelectorAll("[data-page]").forEach(p => p.hidden = p.dataset.page !== onglet);
  document.querySelectorAll("#onglets button").forEach(b => b.setAttribute("aria-current", b.dataset.id === onglet ? "page" : "false"));
  $("#version").textContent = "Version " + fixe.version;
}

function recevoir(e) {
  E = e;
  const nouveaux = dernierEffet === null ? [] : e.effets.filter(x => x.n > dernierEffet);
  dernierEffet = Math.max(dernierEffet ?? 0, ...e.effets.map(x => x.n));
  if (sonIci && nouveaux.length) Sons.jouer(nouveaux, e.config);
  if (e.partie) { onglet = enMatch() ? "tournoi" : "jouer"; accueilVu = true; }
  pages();
  e.partie ? partie() : salon();
  if (feuille && (feuille.nom === "menu") !== !!e.partie && ["menu", "jeux", "inviter"].includes(feuille.nom)) fermer();
  dessinerFeuille();
  if (feuille?.nom === "stats") chargerStats();
}
(async () => {
  while (!fixe) try { fixe = await (await fetch("/api/fixe")).json(); } catch { $("#hors-ligne").hidden = false; await new Promise(r => setTimeout(r, 1500)); }
  ecouter(recevoir, ok => $("#hors-ligne").hidden = ok, "telecommande");
  adresseFixe();
})();
