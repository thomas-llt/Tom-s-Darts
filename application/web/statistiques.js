// Statistiques des joueurs : classement, puis fiche de chacun.
let stats = null;
async function chargerStats() {
  try { stats = await (await fetch("/api/statistiques")).json(); } catch { message("L’ordinateur ne répond pas."); return; }
  if (feuille?.nom === "stats") dessinerFeuille();
}
const virgule = n => String(n).replace(".", ",");
const compte = (n, mot) => `${n} ${mot}${n > 1 ? "s" : ""}`;
const part = (a, b) => b ? Math.round(100 * a / b) + " %" : "–";
const jour = d => new Date(d).toLocaleDateString("fr-FR", { day: "numeric", month: "short" });

function feuilleStats(id) {
  const j = id && E.joueurs.find(p => p.id === id);
  if (!stats) return titre("Statistiques") + '<p class="doux">Un instant…</p>';
  return j ? ficheStats(j, stats[id]) : classement();
}

function classement() {
  const taux = s => s.aPlusieurs ? s.victoires / s.aPlusieurs : 0;
  const l = E.joueurs.filter(p => stats[p.id]).map(p => ({ p, s: stats[p.id] }))
    .sort((a, b) => b.s.victoires - a.s.victoires || taux(b.s) - taux(a.s) || (b.s.x01.moyenne || 0) - (a.s.x01.moyenne || 0));
  if (!l.length) return titre("Statistiques") + '<p>Rien pour l’instant. Chaque partie terminée comptera ici, à partir de maintenant.</p>';
  return titre("Statistiques") + `<div class="cl-tete doux"><span>Victoires</span><span>Moyenne<br>301 / 501</span></div>`
    + l.map(({ p, s }) => `<button class="cl" data-a="stats" data-id="${p.id}">${rond(p)}<span class="n">${esc(p.nom)}<small>${s.aPlusieurs ? `${compte(s.aPlusieurs, "partie")} à plusieurs` : s.parties ? `${compte(s.parties, "partie")} en solo` : "Entraînement"}</small></span><b class="chiffres">${s.victoires}</b><b class="chiffres">${s.x01.moyenne == null ? "–" : virgule(s.x01.moyenne)}</b></button>`).join("")
    + '<p class="doux note">Touche un joueur pour voir ses records et ses progrès. Une partie abandonnée ne compte pas.</p>'
    + (E.partie ? "" : `<button class="danger large" data-a="effacer-stats">${confirmer ? "Oui, tout remettre à zéro" : "Remettre les statistiques à zéro"}</button>`);
}

const tuile = (v, nom) => `<div><b class="chiffres">${v}</b><span>${nom}</span></div>`;
const rang = (nom, v, plus = "") => `<div class="reglage"><span>${nom}${plus && `<small class="doux">${plus}</small>`}</span><b class="chiffres">${v}</b></div>`;

function ficheStats(j, s) {
  const tete = `<header><button class="retour" data-a="stats">Classement</button><button data-a="fermer">Fermer</button></header><div class="fiche-tete">${rond(j)}<h1 class="chiffres">${esc(j.nom)}</h1></div>`;
  if (!s) return tete + "<p>Aucune partie terminée pour l’instant.</p>";
  const x = s.x01, z = s.zones;
  const favoris = Object.entries(z).filter(([n]) => n !== "0").sort((a, b) => b[1] - a[1]).slice(0, 3);
  const duels = Object.entries(s.duels).map(([id, d]) => ({ p: E.joueurs.find(q => q.id === id), d })).filter(q => q.p).sort((a, b) => b.d.parties - a.d.parties);
  const rapides = Object.entries(x.rapides).sort((a, b) => a[0] - b[0]);
  return tete
    + `<div class="tuiles">${tuile(s.victoires, s.victoires > 1 ? "victoires" : "victoire")}${tuile(part(s.victoires, s.aPlusieurs), "de parties gagnées")}${tuile(s.parties, s.parties > 1 ? "parties" : "partie")}</div>`
    + (s.tournois.joues ? rang("Tournois gagnés", s.tournois.gagnes, `sur ${compte(s.tournois.joues, "tournoi")}`) : "")
    + (x.parties ? `<h2>301 / 501 : moyenne par volée</h2><div class="moyenne"><b class="chiffres">${virgule(x.moyenne)}</b><span class="doux">Meilleure partie : ${virgule(x.record)}</span></div>${courbe(s.courbe)}
      <h2>Records</h2>${rang("Meilleure volée", x.meilleure)}${rang("Plus grosse fin de partie", x.fin || "–")}${rapides.map(([d, n]) => rang(`${d} le plus rapide`, compte(n, "fléchette"))).join("")}
      <h2>Grosses volées</h2><div class="tuiles quatre">${[["60", "60 à 99"], ["100", "100 à 139"], ["140", "140 à 179"], ["180", "180"]].map(([p, nom]) => tuile(x.paliers[p], nom)).join("")}</div>
      ${x.essais ? `<h2>Finir sur un double</h2>${rang("Réussite", part(x.doubles, x.essais), `${x.doubles} sur ${compte(x.essais, "tentative")}`)}` : ""}` : "")
    + (duels.length ? `<h2>Face-à-face</h2>${duels.map(({ p, d }) => `<div class="reglage duel"><span>${rond(p)}<span>${esc(p.nom)}<small class="doux">${compte(d.parties, "partie")} ensemble</small></span></span><b class="chiffres" aria-label="${d.moi} à ${d.lui}">${d.moi} – ${d.lui}</b></div>`).join("")}` : "")
    + `<h2>Par jeu</h2>${fixe.jeux.filter(g => s.jeux[g.id]).map(g => ligneJeu(g, s.jeux[g.id])).join("")}`
    + `<h2>Zones touchées</h2>${favoris.length ? rang("Numéros les plus touchés", favoris.map(([n]) => n === "25" ? "Bull" : n).join(", ")) : ""}${rang("Triples", part(s.triples, s.flechettes))}${rang("Doubles", part(s.doublesTouches, s.flechettes))}${rang("Ratés", part(z["0"] || 0, s.flechettes))}${rang("Fléchettes lancées", s.flechettes.toLocaleString("fr-FR"))}`;
}

function ligneJeu(g, d) {
  if (g.id === "entrainement") return rang(esc(g.nom), virgule(Math.round(d.points * 30 / d.flechettes) / 10), `${compte(d.parties, "séance")}, moyenne par volée`);
  const r = d.records, mieux = g.id === "horloge" ? (r.min ? [`fini en ${compte(r.min, "fléchette")}`] : [])
    : Object.entries(r).map(([k, v]) => `record ${v}${g.id === "moitie" ? ` en partant de ${k}` : ` en ${k} tours`}`);
  return rang(esc(g.nom), d.aPlusieurs ? compte(d.victoires, "victoire") : "Solo", [compte(d.parties, "partie"), ...mieux].join(", "));
}

// ---------- Courbe des dernières parties
const LARGE = 340, HAUT = 150, BORD = { g: 30, d: 12, h: 12, b: 24 };
function courbe(l) {
  if (l.length < 2) return '<p class="doux">La courbe de tes progrès apparaîtra dès la deuxième partie.</p>';
  const vs = l.map(c => c.v), pas = [5, 10, 20, 40, 60].find(p => Math.ceil(Math.max(...vs) / p) - Math.floor(Math.min(...vs) / p) <= 3) || 60;
  const bas = Math.floor(Math.min(...vs) / pas) * pas, haut = Math.max(bas + pas, Math.ceil(Math.max(...vs) / pas) * pas);
  const X = i => +(BORD.g + i * (LARGE - BORD.g - BORD.d) / (l.length - 1)).toFixed(1), Y = v => +(HAUT - BORD.b - (v - bas) * (HAUT - BORD.h - BORD.b) / (haut - bas)).toFixed(1);
  let grille = "";
  for (let v = bas; v <= haut; v += pas) grille += `<path d="M${BORD.g} ${Y(v)}H${LARGE - BORD.d}"/><text x="${BORD.g - 7}" y="${Y(v) + 4}" text-anchor="end">${v}</text>`;
  const fin = l.length - 1, dire = c => `${jour(c.date)} : ${virgule(c.v)}`;
  return `<div class="courbe"><p class="lu doux" data-repos="${l.length === 20 ? "Tes 20 dernières parties" : `Tes ${l.length} parties`}, touche la courbe pour lire">${l.length === 20 ? "Tes 20 dernières parties" : `Tes ${l.length} parties`}, touche la courbe pour lire</p>
    <svg viewBox="0 0 ${LARGE} ${HAUT}" role="img" aria-label="Moyenne par partie. ${l.map(dire).join(", ")}"><g class="grille-c">${grille}<text x="${BORD.g}" y="${HAUT - 5}">${jour(l[0].date)}</text>${jour(l[0].date) === jour(l[fin].date) ? "" : `<text x="${LARGE - BORD.d}" y="${HAUT - 5}" text-anchor="end">${jour(l[fin].date)}</text>`}</g>
    <path class="trace" d="M${l.map((c, i) => `${X(i)} ${Y(c.v)}`).join("L")}"/><path class="fil" d="M0 ${BORD.h}V${HAUT - BORD.b}"/>
    ${l.map((c, i) => `<circle cx="${X(i)}" cy="${Y(c.v)}" r="4" class="${i === fin ? "fin" : ""}" data-dire="${dire(c)}"/>`).join("")}</svg></div>`;
}
function lireCourbe(ev) {
  const svg = ev.target.closest?.(".courbe svg");
  document.querySelectorAll(".courbe").forEach(c => {
    if (c.contains(svg)) return;
    c.querySelector(".lu").textContent = c.querySelector(".lu").dataset.repos;
    c.querySelectorAll(".lue").forEach(p => p.classList.remove("lue"));
  });
  if (!svg) return;
  const r = svg.getBoundingClientRect(), x = (ev.clientX - r.left) * LARGE / r.width, points = [...svg.querySelectorAll("circle")];
  const p = points.reduce((a, b) => Math.abs(b.getAttribute("cx") - x) < Math.abs(a.getAttribute("cx") - x) ? b : a);
  points.forEach(q => q.classList.toggle("lue", q === p));
  const fil = svg.querySelector(".fil");
  fil.setAttribute("transform", `translate(${p.getAttribute("cx")})`); fil.classList.add("lue");
  svg.parentNode.querySelector(".lu").textContent = p.dataset.dire;
}
["pointerdown", "pointermove"].forEach(t => document.addEventListener(t, lireCourbe));
