// Animations du grand écran : gros plan sur un triple, puis fête de la victoire.
// Les images viennent de outils/images_animations.py ; étincelles et confettis sont dessinés ici.
const Animations = (() => {
  const IMPACT = [.4322, .6682];             // où se plante la fléchette dans les images de triple
  const DUREE = { triple: 2100, victoire: 7000 }, FONDU = 300;
  const calme = matchMedia("(prefers-reduced-motion:reduce)");
  const image = n => `animations/${n}.webp`;
  const borne = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const doux = x => 1 - (1 - borne(x)) ** 3;
  const hasard = (a, b) => a + Math.random() * (b - a);

  const boite = document.createElement("div");
  boite.id = "fete"; boite.hidden = true;
  document.body.append(boite);
  let boucle, genre = null, jeton = 0, reserve;

  // Tout est chargé d'avance : le gros plan doit partir en même temps que le son.
  function preparer() {
    if (reserve) return;
    reserve = ["flechette", "victoire", ...ORDRE.map(n => "triple-" + n)].map(n => Object.assign(new Image(), { src: image(n) }));
  }

  function arreter() {
    jeton++; genre = null;
    cancelAnimationFrame(boucle);
    boite.hidden = true; boite.replaceChildren();
  }

  // L'image remplit l'écran ; sur une tablette debout, on garde le point important dans le cadre.
  function cadrer(plan, x) {
    const L = innerWidth, H = innerHeight, l = Math.max(L, H * 16 / 9), h = l * 9 / 16;
    const gauche = borne(L * .45 - x * l, L - l, 0), haut = (H - h) / 2;
    Object.assign(plan.style, { width: l + "px", height: h + "px", left: gauche + "px", top: haut + "px" });
    return { l, h, gauche, haut };
  }

  async function lancer(quoi, html, x, dessiner) {
    arreter();
    const moi = jeton;
    boite.className = quoi; boite.innerHTML = html;
    // Une image absente ou illisible : l'écran de partie reste tel quel.
    try { await Promise.all([...boite.querySelectorAll("img")].map(i => i.decode())); } catch { if (moi === jeton) arreter(); return; }
    if (moi !== jeton) return;
    genre = quoi; boite.hidden = false; boite.style.opacity = 1;
    const cadre = cadrer(boite.querySelector(".plan"), x), toile = boite.querySelector("canvas"), c = toile.getContext("2d");
    toile.width = innerWidth; toile.height = innerHeight;
    const pas = dessiner(cadre, c), debut = performance.now();
    let avant = debut;
    const tourner = t => {
      const age = Math.max(0, t - debut);
      if (age > DUREE[quoi]) return arreter();
      boite.style.opacity = borne((DUREE[quoi] - age) / FONDU);
      c.clearRect(0, 0, toile.width, toile.height);
      pas(age, Math.min(50, Math.max(0, t - avant)) / 1000);
      avant = t;
      boucle = requestAnimationFrame(tourner);
    };
    tourner(debut);
  }

  function triple(n) {
    lancer("triple", `<div class="plan"><img src="${image("triple-" + n)}" alt=""><img class="vol" src="${image("flechette")}" alt=""></div><canvas></canvas><p class="titre chiffres">Triple ${n} !</p>`, IMPACT[0], (k, c) => {
      const plan = boite.querySelector(".plan"), vol = boite.querySelector(".vol"), titre = boite.querySelector(".titre");
      const x = k.gauche + IMPACT[0] * k.l, y = k.haut + IMPACT[1] * k.h, u = k.h / 100, CHOC = 150;
      plan.style.transformOrigin = vol.style.transformOrigin = `${IMPACT[0] * 100}% ${IMPACT[1] * 100}%`;
      let grains = null;
      return (age, dt) => {
        if (calme.matches) return;
        const v = borne(age / CHOC), apres = age - CHOC;
        vol.style.transform = `translate(${(1 - v) * 62}%,${(v - 1) * 72}%) scale(${1 + (1 - v) * .8})`;
        const secousse = apres > 0 ? Math.exp(-apres / 70) * Math.sin(apres / 11) * u * 1.1 : 0;
        plan.style.transform = `translate(${secousse}px,${-secousse * .6}px) scale(${1 + .2 * (1 - doux(age / 420)) + age / 45000})`;
        const e = borne((apres - 60) / 260);
        titre.style.opacity = borne(e * 2);
        titre.style.transform = `scale(${.45 + .55 * doux(e) + .12 * Math.sin(Math.PI * e)})`;
        if (apres < 0) return;
        grains ??= Array.from({ length: 260 }, () => {
          const a = hasard(0, 2 * Math.PI), f = hasard(8, 95) * (Math.random() < .25 ? 1.5 : 1);
          return { x, y, vx: Math.cos(a) * f * u, vy: (Math.sin(a) * f - 16) * u, vie: hasard(.4, 1.9), age: 0, r: hasard(.16, .55) * u };
        });
        c.globalCompositeOperation = "lighter";
        const force = 1.45 * Math.exp(-apres / 1500) * (.88 + .12 * Math.sin(apres / 37)), R = u * (27 + 14 * Math.exp(-apres / 130));
        const lueur = c.createRadialGradient(x, y, 0, x, y, R);
        lueur.addColorStop(0, `rgba(255,250,225,${Math.min(1, force)})`); lueur.addColorStop(.2, `rgba(255,214,110,${Math.min(.9, .7 * force)})`);
        lueur.addColorStop(.45, `rgba(255,130,30,${.28 * force})`); lueur.addColorStop(1, "rgba(255,60,10,0)");
        c.fillStyle = lueur; c.fillRect(x - R, y - R, 2 * R, 2 * R);
        c.lineCap = "round";
        for (const g of grains) {
          g.age += dt;
          const reste = 1 - g.age / g.vie;
          if (reste <= 0) continue;
          const frein = Math.exp(-2.6 * dt);
          g.vx *= frein; g.vy = g.vy * frein + 62 * u * dt;
          g.x += g.vx * dt; g.y += g.vy * dt;
          c.strokeStyle = `hsla(${22 + 26 * reste},100%,${52 + 40 * reste ** 2}%,${Math.min(1, reste * 1.6)})`;
          c.lineWidth = g.r * (.5 + reste);
          c.beginPath(); c.moveTo(g.x, g.y); c.lineTo(g.x - g.vx * .035, g.y - g.vy * .035 - .5); c.stroke();
        }
      };
    });
  }

  // Les gros triples toujours. Les petits seulement pour encourager un joueur qui marque peu :
  // moins de 30 points par volée avant ce lancer, après au moins deux volées.
  function merite(n, p) {
    if (n >= 15) return true;
    const j = p.joueurs[p.courant], avant = j.lancees - 1;
    return p.avecMoyenne && avant >= 6 && (j.moyenne * j.lancees - 9 * n) / avant < 30;
  }

  function sousTitre(p) {
    const g = p.gagnants.map(i => p.joueurs[i]), f = p.flechettes.at(-1), mots = [];
    if (g.length > 1) mots.push(g.map(j => j.nom).join(" et "));
    else {
      if (p.jeu === "x01" && f) mots.push(f.code === "50" ? "Fini plein centre !" : f.code === "25" ? "Fini au bull !" : `Fini au ${["", "simple", "double", "triple"][f.m]} ${f.code.slice(1)} !`);
      if (p.joueurs.length === 2) mots.push(`${g[0].nom} bat ${p.joueurs.find(j => j !== g[0]).nom}`);
    }
    return [...mots, p.nom].map(esc).join(" · ");
  }

  function victoire(p) {
    const seul = p.gagnants.length === 1, texte = seul ? `Victoire de ${p.joueurs[p.gagnants[0]].nom} !` : "Égalité !";
    lancer("victoire", `<div class="scene"><div class="plan"><img src="${image("victoire")}" alt=""></div><div class="ombre"></div><p class="titre chiffres" style="--n:${Math.max(12, texte.length)}">${esc(texte)}</p><p class="sous-titre">${sousTitre(p)}</p></div><canvas></canvas><div class="bandes"><i></i><i></i><i></i></div>`, .3, (k, c) => {
      const scene = boite.querySelector(".scene"), bandes = boite.querySelector(".bandes"), plan = boite.querySelector(".plan");
      const titre = boite.querySelector(".titre"), sous = boite.querySelector(".sous-titre");
      const L = innerWidth, H = innerHeight, u = H / 100, biais = H * .42, large = L * .62, course = L + biais + 3 * large;
      Object.assign(bandes.style, { width: 3 * large + biais + "px", left: -3 * large - biais + "px" });
      plan.style.transformOrigin = "30% 65%";
      const teintes = ["#f6f4f2", "#f2b632", "#e3203f", ...p.gagnants.map(i => p.joueurs[i].couleur)];
      const papiers = Array.from({ length: 320 }, (_, i) => ({ x: hasard(0, L), y: hasard(-1.25 * H, -.02 * H), v: hasard(20, 44) * u, d: hasard(1, 4) * u,
        r: hasard(0, 6), w: hasard(3, 9), a: hasard(1.1, 2.4) * u, b: hasard(.8, 1.4) * u, t: teintes[i % teintes.length] }));
      return (age, dt) => {
        if (calme.matches) { bandes.hidden = true; return; }
        // Les bandes passent en biais ; l'image apparaît derrière la dernière.
        const q = borne(age / 950), X = (q * q * (3 - 2 * q)) * course, bord = X - 3 * large;
        bandes.style.transform = `translateX(${X}px)`;
        bandes.hidden = q >= 1;
        scene.style.clipPath = q >= 1 ? "none" : `polygon(0 0,${bord}px 0,${bord - biais}px 100%,0 100%)`;
        plan.style.transform = `scale(${1.18 - .14 * doux((age - 400) / 2200) + age / 160000})`;
        const e = doux((age - 780) / 620);
        titre.style.opacity = borne((age - 780) / 120);
        titre.style.transform = `translateY(${-(1 - e) * 72 * u}px) scale(${1 + .55 * (1 - e)})`;
        sous.style.opacity = borne((age - 1600) / 300);
        if (age < 700) return;
        for (const g of papiers) {
          g.y += g.v * dt; g.r += g.w * dt; g.x += Math.sin(g.r * .4) * g.d * dt * 2;
          if (g.y > H + 20 && age < 4200) g.y = -20;
          if (g.y < -20 || g.y > H + 20) continue;
          c.save(); c.translate(g.x, g.y); c.rotate(g.r * .5); c.scale(1, Math.cos(g.r));
          c.fillStyle = g.t; c.fillRect(-g.a / 2, -g.b / 2, g.a, g.b); c.restore();
        }
      };
    });
  }

  addEventListener("resize", arreter);
  boite.addEventListener("pointerdown", arreter);

  return {
    /** Appelé à chaque changement, avec les effets tout juste arrivés. */
    suivre(nouveaux, e) {
      if (!e.config.animations) return arreter();
      preparer();
      const p = e.partie, sons = nouveaux.map(x => x.son).filter(s => s && s !== "choix");
      if (!p || (genre === "victoire" && p.statut !== "fini")) arreter();
      if (!p || !sons.length) return;
      const f = p.flechettes.at(-1);
      if (sons.includes("victoire") && p.statut === "fini" && p.gagnants.length) victoire(p);
      else if (sons.includes("triple") && f?.m === 3 && !f.ignoree && !p.depasse && merite(+f.code.slice(1), p)) triple(f.code.slice(1));
      else arreter();
    },
  };
})();
