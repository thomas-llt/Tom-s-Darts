// Page Tournoi : préparation, puis tableau ou classement et prochain match.
const enMatch = () => E.partie && E.tournoi && E.tournoi.enCours !== null;
const AIDE_FORMULE = {
  elimination: "Le perdant est éliminé, le gagnant continue jusqu’à la finale.",
  championnat: "Chacun rencontre tous les autres. Le premier du classement gagne.",
};
const PLURIEL = { "Demi-finale": "Demi-finales", "Quart de finale": "Quarts de finale", "Huitième de finale": "Huitièmes de finale" };
const participant = i => E.tournoi.joueurs[i];
const titreJeu = (id, o) => id === "x01" ? String(o.depart) : jeuDe(id).nom;

function pageTournoi() {
  const t = E.tournoi, b = $("#lancer-tournoi");
  poser($("#tournoi"), t ? suiviTournoi(t) : preparation());
  if (t) {
    b.disabled = false; b.dataset.a = t.fini ? "tournoi-fermer" : "tournoi-match";
    poser(b, `<span>${trait(t.fini ? "trophee" : "jouer")}${t.fini ? "Nouveau tournoi" : "Lancer le match"}</span>`);
    return;
  }
  const i = E.salon.tournoi, n = i.joueurs.length;
  const non = fixe.sansTournoi.includes(E.salon.jeu) ? "Choisis un autre jeu" : n < i.min ? `Il faut ${i.min} joueurs` : n > i.max ? `${i.max} joueurs au maximum` : "";
  b.disabled = !!non; b.dataset.a = "tournoi-creer";
  poser(b, `<span>${non || trait("hasard") + "Tirer au sort"}</span>`);
}

function preparation() {
  const i = E.salon.tournoi, n = i.joueurs.length, j = jeuDe(E.salon.jeu), o = E.salon.toutes[j.id];
  const nb = i.formule === "elimination" ? n - 1 : n * (n - 1) / 2;
  return `<h1 class="chiffres">Tournoi</h1>
    <div class="segments">${Object.entries(fixe.formules).map(([v, nom]) => `<button data-a="tournoi-formule" data-id="${v}" class="${v === i.formule ? "choisi" : ""}" aria-pressed="${v === i.formule}">${esc(nom)}</button>`).join("")}</div>
    <p class="doux aide-t">${AIDE_FORMULE[i.formule]}</p>
    <h2>Qui participe ?${n ? ` <span class="doux">${n} joueur${n > 1 ? "s" : ""}</span>` : ""}</h2>
    <div class="equipe inscrits">${E.joueurs.map(p => { const la = i.joueurs.includes(p.id); return `<button class="tete-joueur ${la ? "" : "absent"}" data-a="tournoi-inscrire" data-id="${p.id}" aria-pressed="${la}">${rond(p)}${la ? '<i aria-hidden="true">✓</i>' : ""}<span class="n">${esc(p.nom)}</span></button>`; }).join("")}<button class="tete-joueur ajouter" data-a="tournoi-nouveau"><span class="rond">${trait("plus")}</span><span class="n">Ajouter</span></button></div>
    ${n >= i.min && n <= i.max ? `<p class="doux aide-t">${nb} matchs, l’un après l’autre.${i.formule === "championnat" && n > 5 ? " C’est long : l’élimination directe n’en demanderait que " + (n - 1) + "." : ""}</p>` : ""}
    <h2>À quel jeu ?</h2>
    <article class="carte choisi carte-t"><div class="haut"><span class="signe">${signe(j.id, o)}</span><div><h2 class="chiffres">${esc(j.nom)}</h2><p>Le jeu de chaque match</p></div><button class="pilule" data-a="tournoi-jeux">Changer</button></div>${fixe.sansTournoi.includes(j.id) ? '<p class="libre">Ce jeu n’a pas de gagnant. Choisis-en un autre pour le tournoi.</p>' : `<div class="corps">${reglagesJeu(j, o)}</div>`}</article>`;
}

function suiviTournoi(t) {
  const m = t.matchs[t.prochain], sous = `${esc(t.nomFormule)}, ${esc(titreJeu(t.jeu, t.options))}`;
  const tete = `<h1 class="chiffres">Tournoi</h1><p class="doux sous-t">${sous}</p>`;
  const gros = i => `<div class="duelliste">${rond(participant(i))}<strong class="chiffres">${esc(participant(i).nom)}</strong></div>`;
  const carte = t.fini
    ? `<article class="carte choisi carte-t affiche"><p>${trait("trophee")}Vainqueur du tournoi</p>${gros(t.champion)}</article>`
    : `<article class="carte choisi carte-t affiche"><p>Prochain match, ${esc(m.tour.toLowerCase())}</p><div class="face">${m.joueurs.map(gros).join('<span class="contre">contre</span>')}</div></article>`;
  const boutons = t.fini ? "" : `<div class="pile-t">${t.entame ? "" : `<button data-a="tournoi-retirer">${trait("hasard")}Refaire le tirage</button>`}${m.joueurs.length === 2 ? `<button data-a="forfait">Un joueur est absent</button>` : ""}<button class="danger" data-a="tournoi-arreter">${arret ? "Oui, arrêter ce tournoi" : "Arrêter le tournoi"}</button></div>`;
  return tete + carte + (t.formule === "championnat" ? classementTournoi(t) : t.fini ? podium(t) : "") + tours(t) + boutons;
}

const classementTournoi = t => `<h2>Classement</h2><div class="cl-tete doux"><span>Points</span></div>${t.classement.map(c => `<div class="cl"><b class="chiffres place">${c.rang}</b>${rond(participant(c.joueur))}<span class="n">${esc(participant(c.joueur).nom)}<small>${c.gagnes + c.nuls + c.perdus ? [[c.gagnes, "gagné"], [c.nuls, "nul"], [c.perdus, "perdu"]].filter(([n, k]) => n || k !== "nul").map(([n, k]) => compte(n, k)).join(", ") : "Pas encore joué"}</small></span><b class="chiffres">${c.points}</b></div>`).join("")}<p class="doux note">Match gagné : 2 points, égalité : 1 point.</p>`;
const podium = t => `<h2>Classement</h2>${t.classement.slice(0, 4).map(c => `<div class="cl"><b class="chiffres place">${c.rang}</b>${rond(participant(c.joueur))}<span class="n">${esc(participant(c.joueur).nom)}</span></div>`).join("")}`;

function tours(t) {
  const noms = [...new Set(t.matchs.map(m => m.tour))];
  return noms.map(nom => {
    const l = t.matchs.map((m, k) => ({ m, k })).filter(x => x.m.tour === nom);
    return `<h2>${esc(l.length > 1 ? PLURIEL[nom] || nom : nom)}</h2><div class="rencontres">${l.map(({ m, k }) => rencontre(t, m, k)).join("")}</div>`;
  }).join("");
}

function rencontre(t, m, k) {
  if (m.exempt) return `<div class="rencontre exempt"><span class="cote-m">${rond(participant(m.joueurs[0]))}<span>${esc(participant(m.joueurs[0]).nom)}</span></span><small>passe au tour suivant</small></div>`;
  const cote = i => i === null ? '<span class="cote-m inconnu">À venir</span>'
    : `<span class="cote-m ${m.gagnants.length ? m.gagnants.includes(i) ? "gagne" : "perd" : ""}">${rond(participant(i))}<span>${esc(participant(i).nom)}</span></span>`;
  const note = m.forfait ? "forfait" : m.gagnants.length > 1 ? "égalité" : "";
  return `<div class="rencontre ${k === t.prochain ? "ici" : ""}">${m.joueurs.map(cote).join("")}${note ? `<small>${note}</small>` : ""}</div>`;
}

const feuilleForfait = () => titre("Qui est absent ?") + `<p class="doux">Son adversaire gagne ce match sans jouer.</p><div class="pile" style="margin-top:14px">${E.tournoi.matchs[feuille.x].joueurs.map(i => `<button data-a="forfait-de" data-id="${i}">${confirmer === "f" + i ? `Oui, ${esc(participant(i).nom)} perd ce match` : esc(participant(i).nom)}</button>`).join("")}</div>`;

let arret = false;      // « Arrêter le tournoi » demande une confirmation
const enHaut = () => $(".defile").scrollTop = 0;
const ACTIONS_TOURNOI = {
  "tournoi-formule": b => envoyer("tournoi_formule", { formule: b.dataset.id }),
  "tournoi-inscrire": b => envoyer("tournoi_inscrire", { id: b.dataset.id }),
  "tournoi-jeux": () => ouvrir("jeux", "tournoi"),
  "tournoi-nouveau": () => { ouvrir("inviter", "tournoi"); $("#ajout-feuille input").focus(); },
  "tournoi-creer": () => envoyer("tournoi_creer").then(enHaut),
  "tournoi-retirer": () => envoyer("tournoi_retirer"),
  "tournoi-match": () => envoyer("tournoi_match").then(() => $("#partie").scrollTop = 0),
  "tournoi-fermer": () => envoyer("tournoi_fermer").then(enHaut),
  "tournoi-arreter": () => {
    if (arret) { arret = false; envoyer("tournoi_fermer").then(enHaut); return; }
    arret = true; pageTournoi();
    setTimeout(() => { arret = false; if (!E.partie) pageTournoi(); }, 4000);
  },
  suite: () => envoyer("tournoi_suite").then(enHaut),
  forfait: () => ouvrir("forfait", E.tournoi.prochain),
  "forfait-de": b => {
    const i = +b.dataset.id, match = feuille.x;
    if (confirmer !== "f" + i) { confirmer = "f" + i; return dessinerFeuille(); }
    fermer(); envoyer("tournoi_forfait", { match, absent: i });
  },
};
