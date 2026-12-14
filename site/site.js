(() => {
  const root = document.documentElement;
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const navH = () => $("#nav").offsetHeight;
  const handheld = /iPhone|iPad|iPod|Android/i.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);

  if (handheld) {
    $$("a.btn[data-download]").forEach((a) => {
      a.href = "app/";
      a.removeAttribute("data-download");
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
    const put = (el, e) => {
      const r = el.getBoundingClientRect();
      el.style.setProperty("--mx", `${e.clientX - r.left}px`);
      el.style.setProperty("--my", `${e.clientY - r.top}px`);
    };
    $$(".lit, .window").forEach((el) => {
      el.addEventListener("pointermove", (e) => put(el, e), { passive: true });
      el.addEventListener("pointerenter", (e) => put(el, e), { passive: true });
    });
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
      pill.style.setProperty("--x", `${on.offsetLeft}px`);
      pill.style.setProperty("--w", `${on.offsetWidth}px`);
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
    const update = () => {
      bar.classList.toggle("scrolled", scrollY > 8);
      const line = navH() + innerHeight * 0.3;
      let found = null;
      for (const s of sections) {
        const r = s.getBoundingClientRect();
        if (r.top <= line && r.bottom > line) found = s;
      }
      const next = found ? links[sections.indexOf(found)] : null;
      if (next !== active) {
        active = next;
        place();
      }
    };
    addEventListener("scroll", update, { passive: true });
    addEventListener("resize", place);
    update();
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
      el.style.setProperty("--rd", `${Math.min(batch, 5) * 0.08}s`);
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
    const apply = () => {
      win.style.setProperty("--rx", `${s.value.rx.toFixed(3)}deg`);
      win.style.setProperty("--ry", `${s.value.ry.toFixed(3)}deg`);
      win.style.setProperty("--s", s.value.sc.toFixed(4));
    };
    const aim = () => {
      const r = stage.getBoundingClientRect();
      const p = clamp((innerHeight - r.top) / (innerHeight * 0.75), 0, 1);
      const e = 1 - Math.pow(1 - p, 2);
      s.target.sc = 0.95 + 0.05 * e;
      const fit = (root.clientWidth - 12) / stage.offsetWidth;
      const cap = (Math.asin(clamp((fit / s.target.sc - 1) / (stage.offsetHeight * 0.0014), 0, 1)) * 180) / Math.PI;
      s.target.rx = Math.min(12 * (1 - e), cap);
      s.target.ry = pointer * 2.2 * (1 - e * 0.5);
    };
    if (calm.matches) {
      s.value = { rx: 0, ry: 0, sc: 1 };
      apply();
      return;
    }
    const run = loop((dt) => {
      const moving = damp(s, dt, 0.16);
      apply();
      return moving;
    });
    aim();
    s.value = { ...s.target };
    apply();
    addEventListener(
      "scroll",
      () => {
        aim();
        run();
      },
      { passive: true }
    );
    addEventListener("resize", () => {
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

  const lite = Boolean(navigator.connection && navigator.connection.saveData);

  function load(video) {
    if (video.dataset.loaded) return;
    video.dataset.loaded = "1";
    video.preload = "auto";
    video.load();
  }

  function play(video, blocked) {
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

    const progress = loop(() => {
      const v = videos[index];
      const bar = $(".tab-progress i", tabs[index]);
      const p = v.duration ? clamp(v.currentTime / v.duration, 0, 1) : 0;
      bar.style.setProperty("--p", p.toFixed(4));
      return inView && !v.paused;
    });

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

    videos.forEach((v) => {
      v.addEventListener("ended", () => {
        if (!held) advance();
      });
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
      box.classList.remove("run");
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
    ["wheel", "touchstart", "keydown", "pointerdown"].forEach((t) => addEventListener(t, stop, { passive: true }));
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
      };
      root.style.scrollBehavior = "auto";
      const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
      const step = (now) => {
        if (!live) return;
        const t = clamp((now - t0) / ms, 0, 1);
        scrollTo(0, from + dist * ease(t));
        if (t < 1) raf = requestAnimationFrame(step);
        else {
          cancel = null;
          land();
        }
      };
      raf = requestAnimationFrame(step);
    });
  }

  function faq() {
    $$(".q").forEach((d) => {
      const s = $("summary", d);
      const a = $(".a", d);
      let anim = null;
      s.addEventListener("click", (e) => {
        if (calm.matches || !a.animate) return;
        e.preventDefault();
        const opening = !d.open || d.classList.contains("closing");
        const from = d.open ? a.getBoundingClientRect().height : 0;
        if (anim) anim.cancel();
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
          anim.onfinish = () => (anim = null);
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
            anim = null;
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

  $$("video").forEach((v) => (v.controls = false));
  lights();
  nav();
  reveals();
  hero();
  heroVideo();
  tour();
  contents();
  press();
  anchors();
  faq();
  toasts();
})();
