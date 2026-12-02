/* Interfaz de la partida. El servidor decide; aquí solo se dibuja, se envía la ficha
   y se reconcilia con el estado que responde. */
(function () {
  "use strict";

  var cfg = window.PUZZLE;
  var audio = window.PuzzleAudio;
  var payload = JSON.parse(document.getElementById("game-state").textContent);
  var state = payload.game;
  var score = payload.score;

  var boardEl = document.getElementById("board");
  var timeEl = document.getElementById("time");
  var movesEl = document.getElementById("moves");
  var barEl = document.getElementById("timebar");
  var fillEl = document.getElementById("timebar-fill");
  var announceEl = document.getElementById("announce");
  var toastEl = document.getElementById("toast");
  var tiles = {};
  var deadline = 0;
  var queue = Promise.resolve();
  var swiped = false;
  var checking = false;
  var resultShown = false;
  var lastTickSecond = null;
  var locked = false;

  var stateUrl = cfg.stateUrl.replace("0", state.id);
  var moveUrl = cfg.moveUrl.replace("0", state.id);
  var abandonUrl = cfg.abandonUrl.replace("0", state.id);
  var limit = cfg.timeLimit;

  function size() { return state.size; }
  function adjacent(i, j) {
    var n = size();
    return Math.abs(Math.floor(i / n) - Math.floor(j / n)) + Math.abs((i % n) - (j % n)) === 1;
  }
  function isSolved(board) {
    for (var i = 0; i < board.length - 1; i++) { if (board[i] !== i + 1) return false; }
    return board[board.length - 1] === 0;
  }
  function inProgress() { return state.status === "active"; }
  function fmt(sec) {
    sec = Math.max(0, Math.ceil(sec));
    var m = Math.floor(sec / 60), s = sec % 60;
    return m + ":" + (s < 10 ? "0" : "") + s;
  }
  function toast(msg) {
    toastEl.textContent = msg;
    toastEl.hidden = false;
    clearTimeout(toast.t);
    toast.t = setTimeout(function () { toastEl.hidden = true; }, 2500);
  }
  function say(msg) { announceEl.textContent = msg; }

  function build() {
    boardEl.style.setProperty("--n", size());
    boardEl.innerHTML = "";
    for (var v = 1; v < size() * size(); v++) {
      var b = document.createElement("button");
      b.type = "button";
      b.className = "tile";
      b.dataset.value = v;
      b.setAttribute("aria-label", "Ficha " + v);
      var face = document.createElement("span");
      face.className = "face";
      face.textContent = v;
      b.appendChild(face);
      boardEl.appendChild(b);
      tiles[v] = b;
    }
  }

  function layout() {
    var n = size(), blank = state.board.indexOf(0);
    state.board.forEach(function (v, idx) {
      if (!v) return;
      var el = tiles[v];
      el.style.setProperty("--r", Math.floor(idx / n));
      el.style.setProperty("--c", idx % n);
      el.classList.toggle("ok", state.highlight && v === idx + 1);
    });
  }

  function hud() {
    movesEl.textContent = state.moves_used + " / " + state.move_limit;
  }

  function setDeadline(remaining) {
    deadline = performance.now() + remaining * 1000;
  }

  function tickClock() {
    var remaining = inProgress() ? Math.max(0, (deadline - performance.now()) / 1000) : 0;
    timeEl.textContent = fmt(remaining);
    var ratio = Math.max(0, Math.min(1, remaining / limit));
    fillEl.style.width = (ratio * 100) + "%";
    barEl.setAttribute("aria-valuenow", Math.ceil(remaining));
    var level = ratio <= 0.1 ? "critical" : ratio <= 0.25 ? "low" : "";
    ["low", "critical"].forEach(function (c) {
      timeEl.classList.toggle(c, level === c);
      fillEl.classList.toggle(c, level === c);
    });
    if (inProgress() && level === "critical") {
      var sec = Math.ceil(remaining);
      if (sec !== lastTickSecond && sec <= 15 && sec > 0) { lastTickSecond = sec; audio.tick(); }
    }
    if (inProgress() && remaining <= 0 && !checking) confirmTimeout();
  }

  function confirmTimeout() {
    checking = true;
    fetch(stateUrl, { credentials: "same-origin" })
      .then(function (r) { return r.json(); })
      .then(function (d) { if (d.game) applyState(d); })
      .catch(function () {})
      .then(function () { setTimeout(function () { checking = false; }, 700); });
  }

  function applyState(data) {
    var wasRunning = inProgress();
    locked = false;
    state = data.game;
    score = data.score;
    setDeadline(state.remaining_seconds || 0);
    layout();
    hud();
    tickClock();
    if (!inProgress()) {
      boardEl.classList.add("finished");
      if (wasRunning || !resultShown) showResult();
    }
  }

  var REASONS = {
    timeout: "Se acabó el tiempo.",
    move_limit: "Llegaste al límite de movimientos.",
    abandoned: "Abandonaste la partida."
  };

  function showResult() {
    if (resultShown) return;
    resultShown = true;
    var won = state.status === "won";
    var dialog = document.querySelector(".dialog");
    dialog.classList.add(won ? "win" : "lose");
    document.getElementById("result-title").textContent = won ? "¡Resuelto!" : "Partida perdida";
    document.getElementById("result-text").textContent = won
      ? "Ordenaste todas las fichas."
      : (REASONS[state.loss_reason] || "La partida terminó.");
    var rows = [["Movimientos", state.moves_used + " / " + state.move_limit]];
    if (won && score) {
      rows.push(["Puntaje", score.points + " (×" + score.multiplier + ")"]);
      rows.push(["Tiempo restante", fmt(score.seconds_remaining)]);
    }
    var dl = document.getElementById("result-stats");
    dl.innerHTML = "";
    rows.forEach(function (r) {
      var div = document.createElement("div");
      var dt = document.createElement("dt");
      dt.textContent = r[0];
      var dd = document.createElement("dd");
      dd.textContent = r[1];
      div.appendChild(dt);
      div.appendChild(dd);
      dl.appendChild(div);
    });
    if (won) { boardEl.classList.add("won"); audio.win(); }
    else if (state.loss_reason !== "abandoned") { audio.lose(); }
    audio.stopMusic();
    say(won ? "Rompecabezas resuelto." : "Partida perdida.");
    setTimeout(function () {
      document.getElementById("result").hidden = false;
      document.getElementById("again").focus();
    }, won ? 650 : 250);
  }

  function post(url, body) {
    return fetch(url, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRFToken": cfg.csrf },
      body: JSON.stringify(body || {})
    }).then(function (r) {
      return r.json().then(function (data) { return { status: r.status, data: data }; });
    });
  }

  function tryMove(value) {
    if (!inProgress() || resultShown || locked) return;
    var idx = state.board.indexOf(value), blank = state.board.indexOf(0);
    if (idx < 0) return;
    if (!adjacent(idx, blank)) {
      audio.bad();
      var el = tiles[value];
      el.classList.remove("shake");
      void el.offsetWidth;
      el.classList.add("shake");
      return;
    }
    state.board[blank] = value;
    state.board[idx] = 0;
    state.moves_used += 1;
    layout();
    hud();
    audio.move();
    if (isSolved(state.board)) locked = true;
    queue = queue.then(function () { return sendMove(value); });
  }

  function sendMove(value) {
    return post(moveUrl, { tile: value, seq: state.moves_used }).then(function (res) {
      if (res.data && res.data.game) applyState(res.data);
      else if (res.status === 401) {
        toast("Tu sesión expiró. Vuelve a entrar.");
        setTimeout(function () { window.location.reload(); }, 1200);
      } else if (res.status === 409) {
        toast("La partida ya terminó.");
      }
    }).catch(function () {
      toast("Sin conexión con el servidor. Reintentando…");
      return resync();
    });
  }

  function resync() {
    return fetch(stateUrl, { credentials: "same-origin" })
      .then(function (r) { return r.json(); })
      .then(function (d) { if (d.game) applyState(d); })
      .catch(function () { setTimeout(resync, 2000); });
  }

  var DIRS = { left: [0, 1], right: [0, -1], up: [1, 0], down: [-1, 0] };
  function moveByDirection(dir) {
    if (!inProgress()) return;
    var n = size(), blank = state.board.indexOf(0), r = Math.floor(blank / n), c = blank % n;
    var d = DIRS[dir], rr = r + d[0], cc = c + d[1];
    if (rr < 0 || rr >= n || cc < 0 || cc >= n) { audio.bad(); return; }
    tryMove(state.board[rr * n + cc]);
  }

  boardEl.addEventListener("click", function (e) {
    if (swiped) { swiped = false; return; }
    var t = e.target.closest(".tile");
    if (t) tryMove(parseInt(t.dataset.value, 10));
  });

  var startX = 0, startY = 0, tracking = false;
  boardEl.addEventListener("pointerdown", function (e) {
    swiped = false; tracking = true; startX = e.clientX; startY = e.clientY;
  });
  boardEl.addEventListener("pointerup", function (e) {
    if (!tracking) return;
    tracking = false;
    var dx = e.clientX - startX, dy = e.clientY - startY;
    if (Math.max(Math.abs(dx), Math.abs(dy)) < 24) return;
    swiped = true;
    if (Math.abs(dx) > Math.abs(dy)) moveByDirection(dx < 0 ? "left" : "right");
    else moveByDirection(dy < 0 ? "up" : "down");
  });
  boardEl.addEventListener("pointercancel", function () { tracking = false; });

  var KEYS = {
    ArrowLeft: "left", ArrowRight: "right", ArrowUp: "up", ArrowDown: "down",
    a: "left", d: "right", w: "up", s: "down", A: "left", D: "right", W: "up", S: "down"
  };
  document.addEventListener("keydown", function (e) {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    var dir = KEYS[e.key];
    if (!dir) return;
    e.preventDefault();
    moveByDirection(dir);
  });

  var sfxBtn = document.getElementById("sfx-toggle");
  var musicBtn = document.getElementById("music-toggle");
  var muteBtn = document.getElementById("mute-toggle");
  var musicRange = document.getElementById("volume-music");
  var effectsRange = document.getElementById("volume-effects");

  function syncAudioControls() {
    sfxBtn.setAttribute("aria-pressed", String(audio.prefs.sfx));
    musicBtn.setAttribute("aria-pressed", String(audio.prefs.music));
    muteBtn.setAttribute("aria-pressed", String(audio.prefs.muted));
    muteBtn.textContent = audio.prefs.muted ? "Activar sonido" : "Silenciar";
    musicRange.value = audio.prefs.musicVolume;
    effectsRange.value = audio.prefs.effectsVolume;
  }

  sfxBtn.addEventListener("click", function () {
    audio.setSfx(sfxBtn.getAttribute("aria-pressed") !== "true");
    syncAudioControls();
  });
  musicBtn.addEventListener("click", function () {
    audio.setMusic(musicBtn.getAttribute("aria-pressed") !== "true");
    syncAudioControls();
  });
  muteBtn.addEventListener("click", function () {
    audio.setMuted(muteBtn.getAttribute("aria-pressed") !== "true");
    syncAudioControls();
  });
  musicRange.addEventListener("input", function () { audio.setVolume("music", musicRange.value); });
  effectsRange.addEventListener("input", function () { audio.setVolume("effects", effectsRange.value); });

  document.addEventListener("pointerdown", function once() {
    document.removeEventListener("pointerdown", once);
    if (inProgress()) audio.resumeIfNeeded();
  });

  document.getElementById("abandon").addEventListener("click", function () {
    if (!inProgress()) return;
    if (!window.confirm("¿Abandonar la partida? Contará como perdida.")) return;
    queue = queue.then(function () {
      return post(abandonUrl, {}).then(function (res) {
        if (res.data && res.data.game) applyState(res.data);
      });
    });
  });

  build();
  applyState(payload);
  syncAudioControls();
  if (inProgress()) say("Partida iniciada. Tablero de " + size() + " por " + size() + ".");
  setInterval(tickClock, 200);
  document.addEventListener("visibilitychange", function () {
    if (!document.hidden && inProgress()) resync();
  });
})();
