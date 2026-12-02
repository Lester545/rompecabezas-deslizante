/* Efectos y música generados con Web Audio: sin archivos externos.
   El audio solo comienza después de un gesto del usuario. */
(function () {
  "use strict";

  var cfg = window.PUZZLE || {};
  var prefs = { sfx: true, music: false, muted: false, musicVolume: 60, effectsVolume: 80 };
  if (cfg.audio) {
    prefs.musicVolume = cfg.audio.volumen_musica;
    prefs.effectsVolume = cfg.audio.volumen_efectos;
    prefs.muted = cfg.audio.silenciado;
  }

  var ctx = null, master = null, musicGain = null, sfxGain = null;
  var musicTimer = null, step = 0, saveTimer = null;

  function ensure() {
    if (!ctx) {
      var AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return null;
      ctx = new AC();
      master = ctx.createGain();
      musicGain = ctx.createGain();
      sfxGain = ctx.createGain();
      musicGain.connect(master);
      sfxGain.connect(master);
      master.connect(ctx.destination);
      applyGains();
    }
    if (ctx.state === "suspended") ctx.resume();
    return ctx;
  }

  function applyGains() {
    if (!master) return;
    master.gain.value = prefs.muted ? 0 : 1;
    musicGain.gain.value = prefs.musicVolume / 100 * 0.5;
    sfxGain.gain.value = prefs.effectsVolume / 100 * 0.8;
  }

  function save() {
    if (!cfg.audioUrl || typeof cfg.csrf !== "string") return;
    clearTimeout(saveTimer);
    saveTimer = setTimeout(function () {
      fetch(cfg.audioUrl, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-CSRFToken": cfg.csrf },
        body: JSON.stringify({
          volumen_musica: prefs.musicVolume,
          volumen_efectos: prefs.effectsVolume,
          silenciado: prefs.muted
        })
      }).catch(function () {});
    }, 250);
  }

  function tone(freq, when, dur, opts) {
    var c = ensure();
    if (!c) return;
    opts = opts || {};
    var osc = c.createOscillator(), g = c.createGain();
    osc.type = opts.type || "sine";
    osc.frequency.setValueAtTime(freq, when);
    if (opts.slideTo) osc.frequency.exponentialRampToValueAtTime(opts.slideTo, when + dur);
    var peak = opts.gain || 0.15;
    g.gain.setValueAtTime(0.0001, when);
    g.gain.exponentialRampToValueAtTime(peak, when + 0.01);
    g.gain.exponentialRampToValueAtTime(0.0001, when + dur);
    osc.connect(g);
    g.connect(opts.music ? musicGain : sfxGain);
    osc.start(when);
    osc.stop(when + dur + 0.02);
  }

  function now() {
    var c = ensure();
    return c ? c.currentTime : 0;
  }

  var NOTES = [261.63, 293.66, 329.63, 392.0, 440.0, 523.25];
  var PATTERN = [0, 2, 4, 2, 5, 4, 2, 1];

  function musicStep() {
    var c = ensure();
    if (!c) return;
    var t = c.currentTime + 0.02;
    tone(NOTES[PATTERN[step % PATTERN.length]], t, 0.42, { type: "triangle", gain: 0.09, music: true });
    if (step % 4 === 0) tone(NOTES[0] / 2, t, 0.9, { type: "sine", gain: 0.10, music: true });
    step++;
  }

  window.PuzzleAudio = {
    prefs: prefs,
    move: function () { if (prefs.sfx && !prefs.muted) tone(520, now(), 0.07, { type: "square", gain: 0.12, slideTo: 380 }); },
    bad: function () { if (prefs.sfx && !prefs.muted) tone(150, now(), 0.14, { type: "sawtooth", gain: 0.14 }); },
    correct: function () { if (prefs.sfx && !prefs.muted) tone(720, now(), 0.10, { type: "sine", gain: 0.12 }); },
    tick: function () { if (prefs.sfx && !prefs.muted) tone(880, now(), 0.05, { type: "sine", gain: 0.10 }); },
    win: function () {
      if (!prefs.sfx || prefs.muted) return;
      var t = now();
      [523.25, 659.25, 783.99, 1046.5].forEach(function (f, i) {
        tone(f, t + i * 0.12, 0.3, { type: "triangle", gain: 0.2 });
      });
    },
    lose: function () {
      if (!prefs.sfx || prefs.muted) return;
      var t = now();
      tone(330, t, 0.25, { type: "sawtooth", gain: 0.16, slideTo: 250 });
      tone(247, t + 0.25, 0.45, { type: "sawtooth", gain: 0.16, slideTo: 160 });
    },
    setSfx: function (on) { prefs.sfx = !!on; if (on) this.move(); },
    setMusic: function (on) {
      prefs.music = !!on;
      if (musicTimer) { clearInterval(musicTimer); musicTimer = null; }
      if (prefs.music && ensure()) { musicStep(); musicTimer = setInterval(musicStep, 320); }
    },
    setVolume: function (which, value) {
      value = Math.max(0, Math.min(100, Number(value) || 0));
      if (which === "music") prefs.musicVolume = value;
      if (which === "effects") prefs.effectsVolume = value;
      applyGains();
      save();
    },
    setMuted: function (on) { prefs.muted = !!on; applyGains(); save(); },
    stopMusic: function () { if (musicTimer) { clearInterval(musicTimer); musicTimer = null; } },
    resumeIfNeeded: function () { if (prefs.music && !musicTimer) this.setMusic(true); }
  };
})();
