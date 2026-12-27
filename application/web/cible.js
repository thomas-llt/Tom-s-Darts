// Dessin de la cible. Repère : millimètres depuis le centre, y vers le haut.
const ORDRE = [20,1,18,4,13,6,10,15,2,17,3,19,7,16,8,11,14,9,12,5];
const NS = "http://www.w3.org/2000/svg";
const esc = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);

function caseA(x, y) {
  const r = Math.hypot(x, y);
  if (r <= 6.35) return "50";
  if (r <= 15.9) return "25";
  if (r > 170) return "Hors cible";
  const n = ORDRE[Math.floor(((Math.atan2(x, y) * 180 / Math.PI + 369) % 360) / 18)];
  return (r >= 99 && r <= 107 ? "T" : r >= 162 ? "D" : "S") + n;
}

const pt = (r, deg) => { const a = deg * Math.PI / 180; return `${(r * Math.sin(a)).toFixed(3)} ${(-r * Math.cos(a)).toFixed(3)}`; };
const anneau = (r1, r2, a) => `M${pt(r1, a - 9)}L${pt(r2, a - 9)}A${r2} ${r2} 0 0 1 ${pt(r2, a + 9)}L${pt(r1, a + 9)}A${r1} ${r1} 0 0 0 ${pt(r1, a - 9)}Z`;

function dessinCible() {
  let s = `<circle r="225" fill="#0c0d0d"/>`;
  ORDRE.forEach((n, i) => {
    const a = i * 18, pair = i % 2 === 0;
    const fond = pair ? "#191a1a" : "#efe3c2", vif = pair ? "#c8372d" : "#1f8a55";
    const c = (m, r1, r2, f) => `<path class="case" data-c="${n}-${m}" fill="${f}" d="${anneau(r1, r2, a)}"/>`;
    s += c(1, 15.9, 99, fond) + c(3, 99, 107, vif) + c(1, 107, 162, fond) + c(2, 162, 170, vif);
    s += `<text x="${(196 * Math.sin(a * Math.PI / 180)).toFixed(1)}" y="${(-196 * Math.cos(a * Math.PI / 180)).toFixed(1)}" text-anchor="middle" dominant-baseline="central" class="chiffres" font-size="31" fill="#f6f4f2">${n}</text>`;
  });
  s += `<circle class="case" data-c="25-1" r="15.9" fill="#1f8a55"/><circle class="case" data-c="25-2" r="6.35" fill="#c8372d"/>`;
  let fils = [6.35, 15.9, 99, 107, 162, 170].map(r => `<circle r="${r}"/>`).join("");
  ORDRE.forEach((_, i) => fils += `<path d="M${pt(15.9, i * 18 + 9)}L${pt(170, i * 18 + 9)}"/>`);
  return s + `<g fill="none" stroke="#b9bcb8" stroke-width=".9" pointer-events="none">${fils}</g>`;
}

// Crée une cible dans `hote` et renvoie de quoi la mettre à jour.
function creerCible(hote) {
  hote.classList.add("boite-cible");
  hote.innerHTML = `<div class="halo"></div><svg viewBox="-226 -226 452 452" role="img" aria-label="Cible"><g id="dessin-cible">${dessinCible()}</g><g class="pointes"></g></svg>`;
  const halo = hote.firstChild, svg = hote.lastChild, pointes = svg.querySelector(".pointes");
  let cleVisee = "", clePointes = "", cleHalo = "";
  return {
    svg,
    viser(cibles) {
      const cle = JSON.stringify(cibles);
      if (cle === cleVisee) return;
      cleVisee = cle;
      const v = new Set(cibles.map(c => c.join("-")));
      svg.querySelectorAll(".case").forEach(e => e.classList.toggle("visee", v.has(e.dataset.c)));
    },
    placer(fl) {
      const cle = JSON.stringify(fl.map(f => [f.x, f.y, f.ignoree]));
      if (cle === clePointes) return;
      clePointes = cle;
      const garde = new Map([...pointes.children].map(e => [e.dataset.cle, e]));
      const suite = fl.map((f, i) => {
        // Une fléchette hors cible reste visible, posée au bord.
        const r = Math.hypot(f.x, f.y), k = r > 214 ? 214 / r : 1;
        const cle = `${i}|${f.x}|${f.y}|${f.ignoree}`;
        if (garde.has(cle)) return garde.get(cle);
        const g = document.createElementNS(NS, "g");
        g.dataset.cle = cle;
        g.setAttribute("transform", `translate(${f.x * k} ${-f.y * k})`);
        if (f.ignoree) g.setAttribute("opacity", ".45");
        g.innerHTML = `<g class="pointe"><circle r="10.5" fill="#121215"/><circle r="9" fill="#f2b632"/><text text-anchor="middle" dominant-baseline="central" class="chiffres" font-size="14" fill="#121215">${i + 1}</text></g>`;
        return g;
      });
      pointes.replaceChildren(...suite);
    },
    led(e, visible = true) {
      const cle = JSON.stringify([e, visible]);
      if (cle === cleHalo) return;
      cleHalo = cle;
      halo.className = "halo";
      void halo.offsetWidth;                 // relance l'animation si deux doubles se suivent
      halo.classList.add(e.effet);
      halo.style.setProperty("--l", visible ? e.luminosite / 100 : 0);
      const creux = e.couleur + (e.effet === "comete" ? "70" : "00");   // le triple reste lumineux partout
      halo.style.background = e.effet === "tourne" || e.effet === "comete"
        ? `conic-gradient(${creux}, ${e.couleur} 35%, ${creux} 50%, ${e.couleur} 85%, ${creux})` : e.couleur;
    },
  };
}

// Reçoit l'état en continu et se reconnecte tout seul.
function ecouter(recevoir, connexion, qui) {
  let flux, relance, version;
  const ouvrir = () => {
    clearTimeout(relance);
    if (flux) flux.close();
    flux = new EventSource("/api/flux?" + qui);
    flux.onmessage = e => { 
      const etat = JSON.parse(e.data);
      if (version && version !== etat.app) return location.reload();   // l'application vient d'être mise à jour
      version = etat.app;
      connexion(true); recevoir(etat);
    };
    flux.onerror = () => { connexion(false); clearTimeout(relance); relance = setTimeout(ouvrir, 2000); };
  };
  ouvrir();
  document.addEventListener("visibilitychange", () => { if (!document.hidden) ouvrir(); });
}

// Safari ignore « user-scalable=no » : on refuse aussi son geste de pincement.
["gesturestart", "gesturechange"].forEach(g => document.addEventListener(g, e => e.preventDefault(), { passive: false }));

function poser(el, html) { if (el._html !== html) { el._html = html; el.innerHTML = html; } }
