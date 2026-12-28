// Sons fabriqués à la volée et annonces vocales : aucun fichier, aucun internet.
const Sons = (() => {
  let ctx, sortie, volume = .7;
  const pret = () => {
    if (!ctx) {
      ctx = new (window.AudioContext || window.webkitAudioContext)();
      sortie = ctx.createGain(); sortie.connect(ctx.destination);
    }
    sortie.gain.value = volume;
    return ctx;
  };
  const note = (f, t, duree, type = "sine", v = .3, f2) => {
    const o = ctx.createOscillator(), g = ctx.createGain(), d = ctx.currentTime + t;
    o.type = type; o.frequency.setValueAtTime(f, d);
    if (f2) o.frequency.exponentialRampToValueAtTime(f2, d + duree);
    g.gain.setValueAtTime(0, d); g.gain.linearRampToValueAtTime(v, d + .008);
    g.gain.exponentialRampToValueAtTime(.001, d + duree);
    o.connect(g).connect(sortie); o.start(d); o.stop(d + duree + .02);
  };
  const choc = (coupe, v) => {
    const n = ctx.sampleRate * .09, b = ctx.createBuffer(1, n, ctx.sampleRate), a = b.getChannelData(0);
    for (let i = 0; i < n; i++) a[i] = (Math.random() * 2 - 1) * (1 - i / n) ** 3;
    const s = ctx.createBufferSource(), f = ctx.createBiquadFilter(), g = ctx.createGain();
    s.buffer = b; f.type = "lowpass"; f.frequency.value = coupe; g.gain.value = v;
    s.connect(f).connect(g).connect(sortie); s.start();
  };
  const plante = () => { choc(1500, .9); note(170, 0, .12, "sine", .5, 70); };
  const SONS = {
    simple: plante,
    double() { plante(); note(660, .05, .22, "triangle"); },
    triple() { plante(); note(660, .05, .16, "triangle"); note(990, .14, .3, "triangle"); },
    bull() { plante(); note(880, .05, .7, "sine", .35); note(1320, .05, .6, "sine", .18); note(1760, .12, .6, "sine", .12); },
    rate() { choc(500, .8); note(150, 0, .22, "sine", .35, 60); },
    volee() {},
    depasse() { note(330, 0, .22, "sawtooth", .16); note(247, .2, .22, "sawtooth", .16); note(165, .4, .5, "sawtooth", .16); },
    suivant() { note(523, 0, .1, "triangle", .2); note(784, .1, .16, "triangle", .2); },
    debut() { [392, 523, 659].forEach((f, i) => note(f, i * .12, .25, "triangle")); },
    victoire() { [523, 659, 784, 1047, 784, 1047].forEach((f, i) => { note(f, i * .14, i === 5 ? 1 : .22, "triangle"); note(f / 2, i * .14, .25, "square", .06); }); },
    choix() { note(740, 0, .07, "triangle", .18); },
    annule() { note(440, 0, .12, "triangle", .2, 260); },
  };
  let voix;
  const chercherVoix = () => {
    const l = (window.speechSynthesis?.getVoices() || []).filter(v => /^fr/i.test(v.lang));
    voix = l.find(v => v.localService && /FR/.test(v.lang)) || l.find(v => v.localService) || l[0];
  };
  if (window.speechSynthesis) { chercherVoix(); speechSynthesis.onvoiceschanged = chercherVoix; }
  // Voix de l'ordinateur : en secours, tant que celle du commentateur n'est pas prête.
  const ordinateur = (dire, quand, couper) => {
    if (!dire || !window.speechSynthesis) return;
    const u = new SpeechSynthesisUtterance(dire);
    u.lang = "fr-FR"; u.volume = volume; if (voix) u.voice = voix;
    if (couper) speechSynthesis.cancel();
    setTimeout(() => speechSynthesis.speak(u), Math.max(0, quand - performance.now()));
  };
  // Le commentateur : des extraits mis bout à bout, avec le micro et la résonance d'une salle.
  const memoire = new Map();
  let salle, libre = 0, enCours = [], tour = 0;
  const charger = u => {
    if (!memoire.has(u)) memoire.set(u, fetch(u).then(r => { if (!r.ok) throw 0; return r.arrayBuffer(); }).then(b => new Promise((oui, non) => ctx.decodeAudioData(b, oui, non))).catch(e => { memoire.delete(u); throw e; }));
    return memoire.get(u);
  };
  const micro = () => {
    if (salle) return salle;
    const n = ctx.sampleRate * .6, b = ctx.createBuffer(2, n, ctx.sampleRate);
    for (const k of [0, 1]) { const a = b.getChannelData(k); for (let i = 0; i < n; i++) a[i] = (Math.random() * 2 - 1) * Math.exp(-i / ctx.sampleRate / .14); }
    const presence = ctx.createBiquadFilter(), presse = ctx.createDynamicsCompressor(), echo = ctx.createConvolver(), dose = ctx.createGain(), gain = ctx.createGain();
    presence.type = "peaking"; presence.frequency.value = 3000; presence.gain.value = 3;
    presse.threshold.value = -22; presse.ratio.value = 4; presse.attack.value = .005; presse.release.value = .09;
    echo.buffer = b; dose.gain.value = .22; gain.gain.value = 1.3;
    presence.connect(presse); presse.connect(gain).connect(sortie); presse.connect(echo).connect(dose).connect(sortie);
    return salle = presence;
  };
  const commenter = async (extraits, quand, couper, secours) => {
    if (!extraits.length) return secours();
    const moi = ++tour;
    let sons;
    try { sons = await Promise.all(extraits.map(charger)); } catch { return secours(); }
    // Une annonce arrivée entre-temps remplace celle qui attendait son tour.
    if (couper || moi !== tour) { if (moi !== tour) return; enCours.forEach(s => s.stop()); libre = 0; }
    let t = Math.max(ctx.currentTime + Math.max(0, quand - performance.now()) / 1000, libre);
    enCours = enCours.filter(s => !s.fini);
    for (const b of sons) {
      const s = ctx.createBufferSource();
      s.buffer = b; s.connect(micro()); s.start(t); s.onended = () => s.fini = true;
      enCours.push(s); t += b.duration + .12;
    }
    libre = t;
  };
  return {
    bloque: () => pret().state === "suspended",
    debloquer: () => pret().resume(),
    jouer(effets, c) {
      volume = c.volume / 100; pret();
      if (ctx.state === "suspended") ctx.resume();
      if (c.sons) effets.forEach(e => SONS[e.son]?.());
      if (!c.voix) return;
      const dire = effets.map(e => e.dire).filter(Boolean).join(". "), extraits = effets.flatMap(e => e.voix || []);
      const fort = effets.some(e => ["victoire", "depasse"].includes(e.son));
      const quand = performance.now() + (c.sons ? fort ? 900 : 250 : 0);
      commenter(extraits, quand, fort, () => ordinateur(dire, quand, effets.some(e => e.son === "victoire")));
    },
  };
})();
