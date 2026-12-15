(() => {
  const root = document.documentElement;
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const navH = () => $("#nav").offsetHeight;
  const handheld = /iPhone|iPad|iPod|Android/i.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);

  if (handheld) {
    $$("[data-web]").forEach((a) => (a.hidden = true));
    $$("a.btn[data-download]:not([data-stay])").forEach((a) => {
      a.href = "app/";
      a.removeAttribute("data-download");
      a.classList.remove("btn-ink");
      const label = $("span", a);
      if (label) label.textContent = "Open Manicule";
      const mark = $(".win", a);
      if (mark) mark.style.display = "none";
    });
  }

  function damp(state, dt, tau) {
    const k = 1 - Math.exp(-dt / tau);
    let moving = false;
    for (const key of Object.keys(state.target)) {
      state.value[key] += (state.target[key] - state.value[key]) * k;
      if (Math.abs(state.target[key] - state.value[key]) > 0.0005) moving = true;
      else state.value[key] = state.target[key];
    }
    return moving;
  }

  function loop(step) {
    let id = 0;
    let last = 0;
    const tick = (now) => {
      const dt = last ? Math.min(0.1, (now - last) / 1000) : 1 / 60;
      last = now;
      if (step(dt, now)) id = requestAnimationFrame(tick);
      else {
        id = 0;
        last = 0;
      }
    };
    return () => {
      if (!id) id = requestAnimationFrame(tick);
    };
  }

  function lights() {
    $$(".lit, .window").forEach((el) => {
      let host = el.classList.contains("window") ? $(".sheen", el) : null;
      if (!host) {
        host = document.createElement("span");
        host.className = "beam";
        host.setAttribute("aria-hidden", "true");
        el.append(host);
      }
      const dot = document.createElement("i");
      host.append(dot);
      let x = 0;
      let y = 0;
      let id = 0;
      const draw = () => {
        id = 0;
        dot.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px)`;
      };
      const put = (e) => {
        const r = el.getBoundingClientRect();
        x = e.clientX - r.left;
        y = e.clientY - r.top;
        if (!id) id = requestAnimationFrame(draw);
      };
      el.addEventListener("pointermove", put, { passive: true });
      el.addEventListener("pointerenter", (e) => {
        put(e);
        cancelAnimationFrame(id);
        draw();
      }, { passive: true });
    });
  }

  function settle() {
    const once = new Set(["reveal", "rise", "settle", "stage-rise", "peek-up", "note-in", "row-in", "hl-in", "scrawl-in"]);
    const done = new Set();
    let wait = 0;
    const flush = () => {
      wait = 0;
      done.forEach((el) => el.classList.add("settled"));
      done.clear();
    };
    const later = window.requestIdleCallback ? (f) => requestIdleCallback(f, { timeout: 1500 }) : (f) => setTimeout(f, 400);
    document.addEventListener(
      "animationend",
      (e) => {
        if (e.pseudoElement) return;
        const el = e.target;
        if (once.has(e.animationName)) {
          done.add(el);
          if (!wait) wait = later(flush);
        } else if (e.animationName === "hand-in") el.classList.add("bob");
        else if (e.animationName === "feed" && el.matches(".fan img:last-child")) $("#press").classList.add("fed");
      },
      true
    );
  }

  function nav() {
    const bar = $("#nav");
    const links = $$(".links a");
    const pill = $(".links-bar");
    let active = null;
    let hovered = null;
    const place = () => {
      const on = hovered || active;
      links.forEach((a) => a.classList.toggle("on", a === active));
      if (!on) {
        pill.style.setProperty("--o", 0);
        return;
      }
      const x = on.offsetLeft;
      const w = on.offsetWidth;
      pill.style.setProperty("--x", `${x}px`);
      pill.style.setProperty("--w", `${w}px`);
      pill.style.setProperty("--o", hovered ? 1 : 0.75);
    };
    links.forEach((a) => {
      a.addEventListener("pointerenter", () => {
        hovered = a;
        place();
      });
      a.addEventListener("pointerleave", () => {
        hovered = null;
        place();
      });
    });
    const sections = links.map((a) => $(a.getAttribute("href"))).filter(Boolean);
    const inside = new Set();
    const pick = () => {
      let found = null;
      for (const s of sections) if (inside.has(s)) found = s;
      const next = found ? links[sections.indexOf(found)] : null;
      if (next !== active) {
        active = next;
        place();
      }
    };
    let io = null;
    const watch = () => {
      if (io) io.disconnect();
      inside.clear();
      const line = Math.round(navH() + innerHeight * 0.3);
      io = new IntersectionObserver(
        (entries) => {
          entries.forEach((e) => (e.isIntersecting ? inside.add(e.target) : inside.delete(e.target)));
          pick();
        },
        { rootMargin: `${-line}px 0px ${-(innerHeight - line - 1)}px 0px` }
      );
      sections.forEach((s) => io.observe(s));
    };
    const edge = document.createElement("div");
    edge.setAttribute("aria-hidden", "true");
    edge.style.cssText = "position:absolute;left:0;top:0;width:1px;height:9px;pointer-events:none;visibility:hidden";
    document.body.append(edge);
    bar.classList.toggle("scrolled", scrollY > 8);
    new IntersectionObserver((entries) => bar.classList.toggle("scrolled", !entries[entries.length - 1].isIntersecting)).observe(edge);
    let wait = 0;
    addEventListener("resize", () => {
      place();
      clearTimeout(wait);
      wait = setTimeout(watch, 150);
    });
    watch();
  }

  function reveals() {
    const items = $$(".reveal");
    if (!("IntersectionObserver" in window)) return;
    let batch = 0;
    let batchAt = 0;
    const show = (el) => {
      const now = performance.now();
      if (now - batchAt > 120) {
        batch = 0;
        batchAt = now;
      }
      el.style.setProperty("--rd", `${Math.min(batch, 4) * 0.06}s`);
      batch += 1;
      el.classList.remove("pending");
      el.classList.add("in");
    };
    const io = new IntersectionObserver(
      (entries) => {
        entries
          .filter((e) => e.isIntersecting)
          .sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top || a.boundingClientRect.left - b.boundingClientRect.left)
          .forEach((e) => {
            io.unobserve(e.target);
            show(e.target);
          });
      },
      { rootMargin: "0px 0px -6% 0px", threshold: 0 }
    );
    items.forEach((el) => {
      const r = el.getBoundingClientRect();
      if (r.top < innerHeight && r.bottom > 0) {
        el.classList.add("in", "seen");
        return;
      }
      if (!calm.matches) el.classList.add("pending");
      io.observe(el);
    });
    setTimeout(() => $(".mark-now") && $(".mark-now").classList.add("go"), calm.matches ? 0 : 650);
  }

  function hero() {
    const win = $("#heroWindow");
    if (!win) return;
    const stage = win.parentElement;
    const s = { value: { rx: 12, ry: 0, sc: 0.95 }, target: { rx: 12, ry: 0, sc: 0.95 } };
    let pointer = 0;
    let geo = null;
    let shown = "";
    const apply = () => {
      const next = `perspective(1600px) rotateX(${s.value.rx.toFixed(3)}deg) rotateY(${s.value.ry.toFixed(3)}deg) scale(${s.value.sc.toFixed(4)})`;
      if (next === shown) return;
      shown = next;
      win.style.transform = next;
    };
    const measure = () => {
      const r = stage.getBoundingClientRect();
      geo = { top: r.top + scrollY, w: stage.offsetWidth, h: stage.offsetHeight, cw: root.clientWidth };
    };
    const forget = () => (geo = null);
    const aim = () => {
      if (!geo) measure();
      const p = clamp((innerHeight - (geo.top - scrollY)) / (innerHeight * 0.75), 0, 1);
      const e = 1 - Math.pow(1 - p, 2);
      s.target.sc = 0.95 + 0.05 * e;
      const fit = (geo.cw - 12) / geo.w;
      const cap = (Math.asin(clamp((fit / s.target.sc - 1) / (geo.h * 0.0014), 0, 1)) * 180) / Math.PI;
      s.target.rx = Math.min(12 * (1 - e), cap);
      s.target.ry = pointer * 2.2 * (1 - e * 0.5);
    };
    stage.addEventListener("animationend", (e) => e.target === stage && forget());
    document.fonts && document.fonts.ready.then(forget);
    addEventListener("load", forget);
    if (calm.matches) {
      s.value = { rx: 0, ry: 0, sc: 1 };
      apply();
      return;
    }
    const run = loop((dt) => {
      aim();
      const moving = damp(s, dt, 0.16);
      apply();
      return moving;
    });
    aim();
    s.value = { ...s.target };
    apply();
    let listening = false;
    const follow = (on) => {
      if (on === listening) return;
      listening = on;
      if (on) addEventListener("scroll", run, { passive: true });
      else removeEventListener("scroll", run, { passive: true });
    };
    let first = true;
    new IntersectionObserver(
      (entries) => {
        follow(entries[entries.length - 1].isIntersecting);
        if (!first) run();
        first = false;
      },
      { rootMargin: "240px 0px" }
    ).observe(stage);
    addEventListener("resize", () => {
      forget();
      aim();
      run();
    });
    $(".hero").addEventListener(
      "pointermove",
      (e) => {
        if (e.pointerType !== "mouse") return;
        pointer = clamp((e.clientX / innerWidth) * 2 - 1, -1, 1);
        aim();
        run();
      },
      { passive: true }
    );
    $(".hero").addEventListener("pointerleave", () => {
      pointer = 0;
      aim();
      run();
    });
  }

  const link = navigator.connection;
  const lite = Boolean(link && (link.saveData || /(^|-)(2g|3g)$/.test(link.effectiveType || "")));
  const quick = link && link.effectiveType ? link.effectiveType === "4g" && !(link.downlink > 0 && link.downlink < 3) : !handheld;
  let sharp = !lite && quick;

  function grade(video) {
    const box = (video.closest(".screen, .tour-window") || video).getBoundingClientRect().width || innerWidth;
    const big = box * (devicePixelRatio || 1) > 1200 || (!handheld && innerWidth >= 1100);
    return sharp && big ? "hq" : "lite";
  }

  function source(video, kind) {
    if (video.dataset.grade === kind) return;
    video.dataset.grade = kind;
    let moved = false;
    $$("source", video).forEach((s) => {
      s.dataset.hq = s.dataset.hq || s.getAttribute("src");
      const want = kind === "hq" ? s.dataset.hq : s.dataset.lite;
      if (s.getAttribute("src") === want) return;
      s.setAttribute("src", want);
      moved = true;
    });
    if (!moved) return;
    if (video.dataset.loaded) video.load();
    else video.dataset.fresh = "1";
  }

  function ahead(video) {
    const t = video.currentTime;
    for (let i = 0; i < video.buffered.length; i++) {
      if (video.buffered.start(i) <= t + 0.1 && video.buffered.end(i) >= t) return video.buffered.end(i) - t;
    }
    return 0;
  }

  function grades() {
    $$("video").forEach((video) => {
      source(video, grade(video));
      let begun = false;
      let stalls = 0;
      video.addEventListener("playing", () => (begun = true));
      video.addEventListener("waiting", () => {
        if (!begun || video.dataset.grade !== "hq" || ahead(video) > 1 || ++stalls < 2) return;
        sharp = false;
        $$("video").forEach((v) => v !== video && v.paused && v.readyState < 3 && source(v, "lite"));
        video.dataset.soften = "1";
        if (video.loop) {
          video.dataset.looped = "1";
          video.loop = false;
        }
      });
      video.addEventListener("ended", () => {
        if (!video.dataset.soften) return;
        delete video.dataset.soften;
        source(video, "lite");
        if (!video.dataset.looped) return;
        video.loop = true;
        play(video);
      });
    });
  }

  function load(video) {
    if (video.dataset.loaded) return;
    video.dataset.loaded = "1";
    delete video.dataset.fresh;
    video.preload = "auto";
    video.load();
  }

  function play(video, blocked) {
    if (video.dataset.fresh) {
      delete video.dataset.fresh;
      video.load();
    }
    video.dataset.loaded = "1";
    const p = video.play();
    if (p && p.catch) p.catch((e) => blocked && e.name === "NotAllowedError" && blocked());
  }

  function control(button, name, toggle) {
    const set = (playing) => {
      button.dataset.state = playing ? "playing" : "paused";
      button.setAttribute("aria-label", `${playing ? "Pause" : "Play"} the ${name}`);
    };
    button.hidden = false;
    button.addEventListener("click", toggle);
    return set;
  }

  function heroVideo() {
    const video = $("#heroVideo");
    if (!video) return;
    let held = calm.matches || lite;
    let seen = false;
    const set = control($('.vctl[data-for="heroVideo"]'), "demo", () => {
      held = !video.paused;
      if (held) video.pause();
      else play(video);
    });
    set(!held);
    video.addEventListener("play", () => set(true));
    video.addEventListener("pause", () => set(!held && !seen));
    const start = () => {
      const io = new IntersectionObserver((entries) => {
        seen = entries[0].isIntersecting;
        if (held) return;
        if (seen) play(video, () => set(false));
        else video.pause();
      });
      io.observe(video);
    };
    if (document.readyState === "complete") setTimeout(start, 200);
    else addEventListener("load", () => setTimeout(start, 200));
  }

  function tour() {
    const tabs = $$("#tourTabs .tab");
    if (!tabs.length) return;
    const glow = $(".tabs-glow");
    const cap = $("#tourCap");
    const panels = tabs.map((t) => $(`#${t.getAttribute("aria-controls")}`));
    const videos = panels.map((p) => $("video", p));
    const wide = matchMedia("(max-width: 1080px)");
    let index = 0;
    let inView = false;
    let fallback = 0;
    let held = calm.matches || lite;

    const placeGlow = () => {
      const t = tabs[index];
      if (wide.matches) {
        glow.style.setProperty("--x", `${t.offsetLeft - 4}px`);
        glow.style.setProperty("--w", `${t.offsetWidth}px`);
        glow.style.setProperty("--y", "0px");
        glow.style.setProperty("--h", "");
      } else {
        glow.style.setProperty("--y", `${t.offsetTop}px`);
        glow.style.setProperty("--h", `${t.offsetHeight}px`);
        glow.style.setProperty("--x", "0px");
        glow.style.setProperty("--w", "");
      }
    };

    let meter = null;
    const progress = () => {
      const v = videos[index];
      const bar = $(".tab-progress i", tabs[index]);
      if (!bar.animate) return;
      if (!v.duration) {
        v.addEventListener("loadedmetadata", progress, { once: true });
        return;
      }
      if (!meter || meter.bar !== bar || meter.ms !== v.duration * 1000) {
        if (meter) meter.anim.cancel();
        const ms = v.duration * 1000;
        meter = { bar, ms, anim: bar.animate([{ transform: "scaleX(0)" }, { transform: "scaleX(1)" }], { duration: ms, fill: "both" }) };
      }
      const { anim } = meter;
      anim.currentTime = clamp(v.currentTime / v.duration, 0, 1) * meter.ms;
      anim.playbackRate = v.playbackRate || 1;
      if (inView && !v.paused && !v.seeking && v.readyState > 2) anim.play();
      else anim.pause();
    };
    const reset = () => {
      if (meter) meter.anim.cancel();
      meter = null;
    };

    const advance = () => select((index + 1) % tabs.length, false);

    const start = () => {
      const v = videos[index];
      clearTimeout(fallback);
      if (!inView || held) return;
      const next = videos[(index + 1) % videos.length];
      v.addEventListener("playing", () => load(next), { once: true });
      play(v);
      progress();
      fallback = setTimeout(() => {
        if (v.readyState < 2 && !held) advance();
      }, 9000);
    };

    const set = control($("#tourCtl"), "tour", () => {
      const v = videos[index];
      held = !v.paused;
      if (held) {
        clearTimeout(fallback);
        v.pause();
      } else {
        if (v.ended) v.currentTime = 0;
        start();
      }
      set(!held);
    });
    set(!held);

    const select = (i, user) => {
      if (i === index && !user) return;
      const old = panels[index];
      const oldVideo = videos[index];
      reset();
      tabs.forEach((t, k) => {
        const on = k === i;
        t.setAttribute("aria-selected", on);
        t.tabIndex = on ? 0 : -1;
        $(".tab-progress i", t).style.setProperty("--p", 0);
      });
      if (i !== index) {
        old.classList.add("leaving");
        old.hidden = true;
        setTimeout(() => old.classList.remove("leaving"), 700);
        oldVideo.pause();
        cap.textContent = $(".tab-text", tabs[i]).textContent;
        cap.classList.remove("swap");
        void cap.offsetWidth;
        cap.classList.add("swap");
      }
      index = i;
      panels[i].hidden = false;
      const v = videos[i];
      if (v.readyState > 0) v.currentTime = 0;
      placeGlow();
      if (user && !calm.matches) {
        held = false;
        set(true);
      }
      start();
    };

    tabs.forEach((t, k) => {
      t.addEventListener("click", () => select(k, true));
      t.addEventListener("keydown", (e) => {
        const keys = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 };
        let to = null;
        if (e.key in keys) to = (k + keys[e.key] + tabs.length) % tabs.length;
        if (e.key === "Home") to = 0;
        if (e.key === "End") to = tabs.length - 1;
        if (to === null) return;
        e.preventDefault();
        tabs[to].focus();
        select(to, true);
      });
    });

    videos.forEach((v, k) => {
      v.addEventListener("ended", () => {
        if (!held) advance();
      });
      const follow = () => k === index && meter && progress();
      ["playing", "pause", "waiting", "seeked", "ratechange"].forEach((t) => v.addEventListener(t, follow));
    });

    const io = new IntersectionObserver(
      (entries) => {
        inView = entries[0].isIntersecting;
        if (inView) start();
        else {
          clearTimeout(fallback);
          videos[index].pause();
        }
      },
      { rootMargin: "120px 0px", threshold: 0.15 }
    );
    io.observe($(".tour-window"));

    const near = new IntersectionObserver(
      (entries) => {
        if (!entries[0].isIntersecting) return;
        near.disconnect();
        videos.forEach((v) => {
          if (v.dataset.poster) v.poster = v.dataset.poster;
        });
      },
      { rootMargin: "800px 0px" }
    );
    near.observe($(".tour-window"));

    placeGlow();
    addEventListener("resize", placeGlow);
    wide.addEventListener("change", placeGlow);
    document.fonts && document.fonts.ready.then(placeGlow);
  }

  function contents() {
    const button = $("#tocBtn");
    const sheet = $("#toc");
    const scrim = $("#tocScrim");
    const bar = $("#nav");
    if (!button || !sheet) return;
    const wide = matchMedia("(min-width: 861px)");
    const set = (open) => {
      if (sheet.hidden === !open) return;
      sheet.hidden = !open;
      scrim.hidden = !open;
      button.setAttribute("aria-expanded", open);
      bar.classList.toggle("open", open);
    };
    button.addEventListener("click", (e) => {
      set(sheet.hidden);
      if (!sheet.hidden && e.detail === 0) $("a", sheet).focus();
    });
    scrim.addEventListener("click", () => set(false));
    sheet.addEventListener("click", (e) => {
      if (e.target.closest("a")) set(false);
    });
    addEventListener("keydown", (e) => {
      if (e.key !== "Escape" || sheet.hidden) return;
      set(false);
      button.focus();
    });
    sheet.addEventListener("focusout", (e) => {
      if (e.relatedTarget && !sheet.contains(e.relatedTarget) && e.relatedTarget !== button) set(false);
    });
    wide.addEventListener("change", () => set(false));
  }

  function press() {
    const box = $("#press");
    if (!box) return;
    const run = () => {
      box.classList.remove("run", "fed");
      void box.offsetWidth;
      box.classList.add("run");
    };
    const pages = $$(".fan img", box);
    const ready = () => Promise.all(pages.map((img) => (img.decode ? img.decode().catch(() => {}) : null)));
    const fetch = () => pages.forEach((img) => (img.loading = "eager"));
    $("#pressBtn").addEventListener("click", run);
    if (!("IntersectionObserver" in window)) {
      fetch();
      run();
      return;
    }
    const near = new IntersectionObserver(
      (entries) => {
        if (!entries[0].isIntersecting) return;
        near.disconnect();
        fetch();
      },
      { rootMargin: "900px 0px" }
    );
    near.observe(box);
    const io = new IntersectionObserver(
      (entries) => {
        if (!entries[0].isIntersecting) return;
        io.disconnect();
        fetch();
        ready().then(run);
      },
      { threshold: 0.45 }
    );
    io.observe(box);
  }

  function anchors() {
    let cancel = null;
    const stop = () => cancel && cancel();
    const breaks = ["wheel", "touchstart", "keydown", "pointerdown"];
    const watch = (on) => breaks.forEach((t) => (on ? addEventListener : removeEventListener)(t, stop, { passive: true }));
    document.addEventListener("click", (e) => {
      const a = e.target.closest('a[href^="#"]');
      if (!a || e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey) return;
      const id = a.getAttribute("href");
      const target = id === "#top" ? document.body : $(id);
      if (!target) return;
      e.preventDefault();
      const pad = id === "#top" ? 0 : parseFloat(getComputedStyle(target).paddingTop) || 0;
      const box = target.getBoundingClientRect();
      const centre = target.id === "terminal" ? Math.max(0, (innerHeight - navH() - box.height) / 2 - 16) : 0;
      const to = id === "#top" ? 0 : Math.max(0, box.top + scrollY + pad - navH() - (pad ? 40 : 16) - centre);
      const from = scrollY;
      const dist = to - from;
      history.pushState(null, "", id === "#top" ? location.pathname + location.search : id);
      const land = () => {
        const focus = id === "#top" ? $("#main") : target;
        if (!focus.hasAttribute("tabindex")) focus.setAttribute("tabindex", "-1");
        focus.focus({ preventScroll: true });
        if (target.id === "terminal") {
          target.classList.remove("flash");
          void target.offsetWidth;
          target.classList.add("flash");
        }
      };
      if (calm.matches || Math.abs(dist) < 2) {
        scrollTo(0, to);
        land();
        return;
      }
      stop();
      const ms = clamp(420 + Math.abs(dist) * 0.22, 520, 1300);
      const t0 = performance.now();
      let live = true;
      let raf = 0;
      cancel = () => {
        live = false;
        cancelAnimationFrame(raf);
        cancel = null;
        watch(false);
      };
      watch(true);
      root.style.scrollBehavior = "auto";
      const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
      const step = (now) => {
        if (!live) return;
        const t = clamp((now - t0) / ms, 0, 1);
        scrollTo(0, from + dist * ease(t));
        if (t < 1) raf = requestAnimationFrame(step);
        else {
          cancel = null;
          watch(false);
          land();
        }
      };
      raf = requestAnimationFrame(step);
    });
  }

  function faq() {
    const below = $$(".last, .foot");
    let moving = 0;
    const lift = (on) => {
      moving = Math.max(0, moving + (on ? 1 : -1));
      below.forEach((el) => (el.style.willChange = moving ? "transform" : ""));
    };
    $$(".q").forEach((d) => {
      const s = $("summary", d);
      const a = $(".a", d);
      let anim = null;
      const done = () => {
        anim = null;
        lift(false);
      };
      s.addEventListener("click", (e) => {
        if (calm.matches || !a.animate) return;
        e.preventDefault();
        const opening = !d.open || d.classList.contains("closing");
        const from = d.open ? a.getBoundingClientRect().height : 0;
        if (anim) {
          anim.cancel();
          lift(false);
        }
        lift(true);
        if (opening) {
          d.classList.remove("closing");
          d.open = true;
          const to = a.scrollHeight;
          anim = a.animate(
            [
              { height: `${from}px`, opacity: from ? 1 : 0 },
              { height: `${to}px`, opacity: 1 },
            ],
            { duration: 520, easing: "cubic-bezier(0.16, 1, 0.3, 1)" }
          );
          anim.onfinish = done;
        } else {
          d.classList.add("closing");
          anim = a.animate(
            [
              { height: `${from}px`, opacity: 1 },
              { height: "0px", opacity: 0 },
            ],
            { duration: 380, easing: "cubic-bezier(0.65, 0, 0.35, 1)" }
          );
          anim.onfinish = () => {
            d.open = false;
            d.classList.remove("closing");
            done();
          };
        }
      });
    });
  }

  function toasts() {
    const box = $("#toast");
    let timer = 0;
    const show = (text, link) => {
      $("span", box).textContent = text;
      $("a", box).hidden = !link;
      box.hidden = false;
      clearTimeout(timer);
      timer = setTimeout(() => (box.hidden = true), 6500);
    };
    $$("[data-download]").forEach((a) => a.addEventListener("click", () => show("Downloading Manicule-Setup.exe", true)));
    $("a", box).addEventListener("click", () => {
      clearTimeout(timer);
      timer = setTimeout(() => (box.hidden = true), 900);
    });
    $$(".copy").forEach((el) => {
      const copy = () => {
        const done = () => {
          el.classList.add("done");
          show("Copied. Paste it in Terminal.", false);
          setTimeout(() => el.classList.remove("done"), 1600);
        };
        if (navigator.clipboard) navigator.clipboard.writeText(el.dataset.copy).then(done, () => {});
      };
      el.addEventListener("click", copy);
      el.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          copy();
        }
      });
    });
  }

  function rest() {
    if (!("IntersectionObserver" in window)) return;
    const io = new IntersectionObserver(
      (entries) => entries.forEach((e) => e.target.classList.toggle("away", !e.isIntersecting)),
      { rootMargin: "80px 0px" }
    );
    $$(".hero h1, .smart-art, .last-in").forEach((el) => io.observe(el));
  }

  function live() {
    const root = $("#live");
    if (!root || !("IntersectionObserver" in window)) return;
    const watch = () => {
      const io = new IntersectionObserver(
        (entries) => {
          if (!entries.some((e) => e.isIntersecting)) return;
          io.disconnect();
          import("./live/live.js").then((m) => m.start(root)).catch(() => {});
        },
        { rootMargin: "360px 0px" }
      );
      io.observe(root);
    };
    if (document.readyState === "complete") watch();
    else addEventListener("load", watch, { once: true });
  }

  $$("video").forEach((v) => (v.controls = false));
  settle();
  lights();
  nav();
  reveals();
  hero();
  grades();
  heroVideo();
  tour();
  contents();
  press();
  anchors();
  faq();
  toasts();
  rest();
  live();
})();
