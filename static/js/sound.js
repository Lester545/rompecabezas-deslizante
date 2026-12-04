/* Efectos y sonidos de fin de partida por Web Audio; música de fondo desde un mp3.
   El audio se desbloquea con el primer gesto del usuario. */
(function () {
  "use strict";

  var cfg = window.PUZZLE || {};
  var prefs = { sfx: true, music: false, muted: false, musicVolume: 100, effectsVolume: 100 };
  if (cfg.audio) {
    prefs.musicVolume = cfg.audio.volumen_musica;
    prefs.effectsVolume = cfg.audio.volumen_efectos;
    prefs.muted = cfg.audio.silenciado;
  }

  var ctx = null, master = null, sfxGain = null, compressor = null;
  var music = null, saveTimer = null;
  var effectBuffers = { win: null, lose: null, invalid: null, slide: null };

  function ensureMusic() {
    if (!music && cfg.musicUrl) {
      music = new Audio(cfg.musicUrl);
      music.loop = true;
      music.preload = "auto";
    }
    applyVolumes();
    return music;
  }

  function loadEffectSound(key, url, attempts) {
    if (!ctx || !url || effectBuffers[key]) return;
    fetch(url)
      .then(function (r) { return r.arrayBuffer(); })
      .then(function (data) { return ctx.decodeAudioData(data); })
      .then(function (buffer) { effectBuffers[key] = buffer; })
      .catch(function () {
        if ((attempts || 0) < 3) setTimeout(function () { loadEffectSound(key, url, (attempts || 0) + 1); }, 500);
      });
  }

  function loadEffectSounds() {
    loadEffectSound("win", cfg.winUrl, 0);
    loadEffectSound("lose", cfg.loseUrl, 0);
    loadEffectSound("invalid", cfg.invalidUrl, 0);
    loadEffectSound("slide", cfg.slideUrl, 0);
  }

  function ensure() {
    if (!ctx) {
      var AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return null;
      ctx = new AC();
      master = ctx.createGain();
      sfxGain = ctx.createGain();
      compressor = ctx.createDynamicsCompressor();
      compressor.threshold.value = -12;
      compressor.knee.value = 12;
      compressor.ratio.value = 4;
      compressor.attack.value = 0.003;
      compressor.release.value = 0.2;
      sfxGain.connect(master);
      master.connect(compressor);
      compressor.connect(ctx.destination);
      applyVolumes();
      loadEffectSounds();
    }
    if (ctx.state === "suspended") ctx.resume().catch(function () {});
    return ctx;
  }

  function applyVolumes() {
    if (master) master.gain.value = 1.8;
    if (sfxGain) sfxGain.gain.value = prefs.effectsVolume / 100;
    if (music) music.volume = prefs.muted ? 0 : prefs.musicVolume / 100 * 0.55;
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
    var peak = opts.gain || 0.28;
    g.gain.setValueAtTime(0.0001, when);
    g.gain.exponentialRampToValueAtTime(peak, when + 0.01);
    g.gain.exponentialRampToValueAtTime(0.0001, when + dur);
    osc.connect(g);
    g.connect(sfxGain);
    osc.start(when);
    osc.stop(when + dur + 0.02);
  }

  function playEffect(key, attempts) {
    var c = ensure();
    if (!c) return;
    var buffer = effectBuffers[key];
    if (!buffer) {
      if ((attempts || 0) < 20) setTimeout(function () { playEffect(key, (attempts || 0) + 1); }, 100);
      return;
    }
    var source = c.createBufferSource();
    source.buffer = buffer;
    source.connect(sfxGain);
    source.start(0);
  }

  function now() {
    var c = ensure();
    return c ? c.currentTime : 0;
  }

  window.PuzzleAudio = {
    prefs: prefs,
    move: function () { if (prefs.sfx && !prefs.muted) playEffect("slide", 0); },
    bad: function () { if (prefs.sfx && !prefs.muted) playEffect("invalid", 0); },
    correct: function () { if (prefs.sfx && !prefs.muted) tone(720, now(), 0.10, { type: "sine", gain: 0.42 }); },
    tick: function () { if (prefs.sfx && !prefs.muted) tone(880, now(), 0.05, { type: "sine", gain: 0.34 }); },
    win: function () { if (prefs.sfx && !prefs.muted) playEffect("win", 0); },
    lose: function () { if (prefs.sfx && !prefs.muted) playEffect("lose", 0); },
    setSfx: function (on) { prefs.sfx = !!on; if (on) this.move(); },
    setMusic: function (on) {
      prefs.music = !!on;
      var m = ensureMusic();
      if (!m) return;
      if (prefs.music) { m.play().catch(function () {}); }
      else { m.pause(); }
    },
    setVolume: function (which, value) {
      value = Math.max(0, Math.min(100, Number(value) || 0));
      if (which === "music") prefs.musicVolume = value;
      if (which === "effects") prefs.effectsVolume = value;
      applyVolumes();
      save();
    },
    setMuted: function (on) { prefs.muted = !!on; applyVolumes(); save(); },
    stopMusic: function () { if (music) { music.pause(); music.currentTime = 0; } },
    resumeIfNeeded: function () { if (prefs.music && music && music.paused) music.play().catch(function () {}); }
  };

  ensure();
  document.addEventListener("pointerdown", function unlock() {
    ensure();
    document.removeEventListener("pointerdown", unlock);
  });
  document.addEventListener("keydown", function unlockKey() {
    ensure();
    document.removeEventListener("keydown", unlockKey);
  });
})();
