(() => {
  const prefersReduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const isMobile = () => window.matchMedia && window.matchMedia('(max-width: 820px)').matches;

  // --- Connect every CTA button directly to the real Streamlit button handler ---
  function triggerOpenConsole() {
    try {
      const pDoc = window.parent && window.parent.document;
      if (pDoc) {
        const buttons = pDoc.querySelectorAll('button');
        for (const btn of buttons) {
          const txt = (btn.innerText || btn.textContent || '').trim();
          if (txt === 'Open Investigation Console') {
            btn.click();
            return;
          }
        }
      }
    } catch (_err) {}
    try {
      const targetUrl = new URL(window.parent.location.href);
      targetUrl.searchParams.set('view', 'console');
      window.parent.location.href = targetUrl.toString();
    } catch (_err2) {
      window.location.search = '?view=console';
    }
  }

  document.querySelectorAll('[data-open-console="true"]').forEach((el) => {
    el.addEventListener('click', (e) => {
      e.preventDefault();
      triggerOpenConsole();
    });
  });

  // --- Mobile Navigation Toggle ---
  const navbar = document.getElementById('navbar');
  const mobileBtn = document.getElementById('mobileMenuBtn');
  const mobileMenu = document.getElementById('mobileMenu');
  if (mobileBtn && mobileMenu) {
    mobileBtn.addEventListener('click', () => {
      const open = mobileMenu.classList.toggle('open');
      mobileBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
  }

  // --- Reliable Smooth Anchor Navigation (accounts for sticky header on desktop & mobile) ---
  document.querySelectorAll('a[href^="#"]').forEach((link) => {
    link.addEventListener('click', (e) => {
      const href = link.getAttribute('href');
      if (!href || href === '#') return;
      const target = document.querySelector(href);
      if (!target) return;
      e.preventDefault();

      if (mobileMenu && mobileMenu.classList.contains('open')) {
        mobileMenu.classList.remove('open');
        if (mobileBtn) mobileBtn.setAttribute('aria-expanded', 'false');
      }

      const navH = navbar ? navbar.getBoundingClientRect().height : 70;
      const currentY = window.scrollY || window.pageYOffset || 0;
      const targetY = target.getBoundingClientRect().top + currentY - navH - 8;
      window.scrollTo({
        top: Math.max(0, targetY),
        behavior: prefersReduced ? 'auto' : 'smooth',
      });
    });
  });

  // --- Math Helpers ---
  const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
  const lerp = (a, b, t) => a + (b - a) * t;
  const smoothstep = (e0, e1, x) => {
    const t = clamp((x - e0) / (e1 - e0), 0, 1);
    return t * t * (3 - 2 * t);
  };

  // --- Scroll-Driven Orbital Feature Stage ("Why TraceGate") + Hero Parallax ---
  const heroFrame = document.getElementById('heroFrame');
  const storySection = document.getElementById('product');
  const storyViewport = document.getElementById('storyViewport');
  const storyStage = document.getElementById('storyStage');
  const slides = Array.from(document.querySelectorAll('.feat-slide')).map((el) => ({
    el,
    side: el.getAttribute('data-side') || 'left',
    orbitDir: el.getAttribute('data-orbit-dir') === 'ccw' ? -1 : 1,
    mediaEl: el.querySelector('.feat-media-layer'),
    kickerEl: el.querySelector('.feat-kicker'),
    bodyEl: el.querySelector('.feat-body'),
    orbitSvg: el.querySelector('.feat-orbit-guide'),
    orbitHalo: el.querySelector('.feat-orbit-halo'),
    orbitCircle: el.querySelector('.feat-orbit-circle'),
    orbitProg: el.querySelector('.feat-orbit-progress'),
    boxEl: el.querySelector('.feat-img-box'),
    kickerW: 265,
    kickerH: 20,
    bodyW: 480,
    bodyH: 210,
  }));

  // Three strictly sequential non-overlapping bands across overall scroll progress p in [0, 1].
  // Inside each band, local progress u in [0, 1] runs:
  //   enter:      [0.00, 0.16]  ONLY the numbered subheading enters from off-screen edge onto the outer circular guide
  //   orbit:      [0.16, 0.56]  ONLY the numbered subheading performs EXACTLY ONE 360° revolution (2π) back to entry side
  //   settle:     [0.56, 0.70]  subheading settles horizontally into its entry-side column; image expands opposite
  //   imgExpand:  [0.58, 0.76]  same circular image continuously expands into a 4:3 rectangle on the opposite side
  //   bodyReveal: [0.70, 0.82]  heading + paragraph + metadata appear straight beneath settled subheading (zero rotation)
  //   hold:       [0.82, 0.91]  calm readable two-column layout (S3 holds cleanly through 1.00)
  //   exit:       [0.91, 1.00]  S1 & S2 exit smoothly before next section starts
  const STORY_PHASES = {
    enterEnd: 0.16,
    orbitStart: 0.16,
    orbitEnd: 0.56,
    settleEnd: 0.70,
    imgExpandStart: 0.58,
    imgExpandEnd: 0.76,
    bodyRevealStart: 0.70,
    bodyRevealEnd: 0.82,
    exitStart: 0.91,
  };

  const WINDOWS = [
    { start: 0.00, end: 0.33, enterDir: -1, startAngle: Math.PI, orbitDir:  1, exitTo: -1   },
    { start: 0.33, end: 0.66, enterDir:  1, startAngle: 0,       orbitDir: -1, exitTo:  1   },
    { start: 0.66, end: 1.00, enterDir: -1, startAngle: Math.PI, orbitDir:  1, exitTo: null },
  ];

  const safetyRows = Array.from(document.querySelectorAll('.safety-row'));

  let stageMetrics = { w: 1220, h: 640, left: 110, right: 1330, vw: 1440 };

  function measureStage() {
    if (!storyStage) return;
    const rect = storyStage.getBoundingClientRect();
    stageMetrics.w = storyStage.clientWidth || rect.width || 1220;
    stageMetrics.h = storyStage.clientHeight || rect.height || 640;
    stageMetrics.left = rect.left;
    stageMetrics.right = rect.right;
    stageMetrics.vw = window.innerWidth || 1440;
    slides.forEach((s) => {
      if (s.kickerEl) {
        s.kickerW = s.kickerEl.offsetWidth || 265;
        s.kickerH = s.kickerEl.offsetHeight || 20;
      }
      if (s.bodyEl) {
        s.bodyW = s.bodyEl.offsetWidth || 480;
        s.bodyH = s.bodyEl.offsetHeight || 210;
      }
    });
  }

  measureStage();

  function kickerOrbitPos(centerX, centerY, orbR, theta, kw, kh) {
    // Keeps the label upright and outside the Marigold orbital guide with clean breathing space
    const c = Math.cos(theta);
    const s = Math.sin(theta);
    const trackR = orbR + 14;
    const ax = centerX + c * trackR;
    const ay = centerY + s * trackR;
    const ux = clamp(c * 2.2, -1, 1);
    const uy = clamp(s * 2.2, -1, 1);
    return {
      x: ax + (ux - 1) * 0.5 * kw,
      y: ay + (uy - 1) * 0.5 * kh,
    };
  }

  function renderStoryAtProgress(p) {
    const W = stageMetrics.w;
    const H = stageMetrics.h;
    const centerX = W * 0.5;
    const centerY = H * 0.5;
    const D = clamp(Math.min(240, H * 0.40, W * 0.24), 140, 240);
    const orbR = D * 0.5 + 32;
    const rectW = Math.min(520, Math.round(W * 0.45));
    const rectH = Math.min(H - 36, Math.round(rectW * 0.72));

    slides.forEach((s, idx) => {
      const win = WINDOWS[idx];
      const isLast = idx === slides.length - 1;
      const inRange = (p >= win.start && p < win.end) || (isLast && p >= win.end);
      s.el.classList.toggle('is-active', inRange);

      if (!inRange) {
        s.el.style.opacity = '0';
        s.el.style.transform = '';
        if (s.orbitSvg) s.orbitSvg.style.opacity = '0';
        if (s.bodyEl) {
          s.bodyEl.style.visibility = 'hidden';
          s.bodyEl.style.opacity = '0';
        }
        return;
      }

      const u = clamp((p - win.start) / Math.max(0.001, win.end - win.start), 0, 1);

      // Gentle fade-in of centered circular image for S2/S3; S1 starts visible
      const imgFadeIn = idx === 0 ? 1 : smoothstep(0.0, 0.08, u);
      const slideExitT = win.exitTo !== null ? smoothstep(STORY_PHASES.exitStart, 1.0, u) : 0;
      const slideTxPx = win.exitTo !== null ? win.exitTo * slideExitT * (W * 0.45 + 120) : 0;
      const slideOpacity = imgFadeIn * (1 - slideExitT);

      s.el.style.opacity = slideOpacity.toFixed(3);
      s.el.style.transform = slideTxPx === 0 ? '' : `translate3d(${slideTxPx.toFixed(1)}px, 0, 0)`;

      // Continuous morph of the single image element: circle (0) -> 4:3 rectangle (1), never rotated
      const morph = smoothstep(STORY_PHASES.imgExpandStart, STORY_PHASES.imgExpandEnd, u);
      const targetImgCX = s.side === 'left' ? rectW * 0.5 : W - rectW * 0.5;
      const curW = lerp(D, rectW, morph);
      const curH = lerp(D, rectH, morph);
      const curImgCX = lerp(centerX, targetImgCX, morph);
      const curImgCY = centerY;
      const curR = lerp(curW * 0.5, 14, morph);

      if (s.boxEl) {
        s.boxEl.style.width = `${curW.toFixed(1)}px`;
        s.boxEl.style.height = `${curH.toFixed(1)}px`;
        s.boxEl.style.borderRadius = `${curR.toFixed(1)}px`;
        s.boxEl.style.transform = `translate3d(${(curImgCX - curW * 0.5).toFixed(1)}px, ${(curImgCY - curH * 0.5).toFixed(1)}px, 0)`;
      }

      // Subtle outer circular guide + synchronized Marigold orbit progress arc
      const orbT = clamp((u - STORY_PHASES.orbitStart) / Math.max(0.001, STORY_PHASES.orbitEnd - STORY_PHASES.orbitStart), 0, 1);
      if (s.orbitSvg && s.orbitCircle) {
        if (s.orbitHalo) {
          s.orbitHalo.setAttribute('cx', centerX.toFixed(1));
          s.orbitHalo.setAttribute('cy', centerY.toFixed(1));
          s.orbitHalo.setAttribute('r', (orbR + 26).toFixed(1));
        }
        s.orbitCircle.setAttribute('cx', centerX.toFixed(1));
        s.orbitCircle.setAttribute('cy', centerY.toFixed(1));
        s.orbitCircle.setAttribute('r', orbR.toFixed(1));
        if (s.orbitProg) {
          const circ = 2 * Math.PI * orbR;
          const startDeg = win.startAngle === Math.PI ? 180 : 0;
          const scaleY = win.orbitDir < 0 ? -1 : 1;
          s.orbitProg.setAttribute('cx', centerX.toFixed(1));
          s.orbitProg.setAttribute('cy', centerY.toFixed(1));
          s.orbitProg.setAttribute('r', orbR.toFixed(1));
          s.orbitProg.setAttribute('transform', `translate(${centerX.toFixed(1)},${centerY.toFixed(1)}) scale(1,${scaleY}) rotate(${startDeg}) translate(${(-centerX).toFixed(1)},${(-centerY).toFixed(1)})`);
          s.orbitProg.style.strokeDasharray = circ.toFixed(1);
          s.orbitProg.style.strokeDashoffset = (circ * (1 - orbT)).toFixed(1);
        }
        const guideIn = idx === 0 ? 0.92 : smoothstep(0.02, 0.14, u);
        const guideOut = 1 - smoothstep(STORY_PHASES.orbitEnd, STORY_PHASES.imgExpandStart + 0.05, u);
        s.orbitSvg.style.opacity = (guideIn * guideOut).toFixed(3);
      }

      const kw = s.kickerW || 265;
      const kh = s.kickerH || 20;
      const bw = s.bodyW || 480;
      const bh = s.bodyH || 210;
      const kickerGap = 12;
      const totalTextH = kh + kickerGap + bh;

      // Final column sits opposite the expanded image (S1/S3: Image LEFT / Content RIGHT; S2: Content LEFT / Image RIGHT)
      const colLeftX = s.side === 'left' ? W - bw : 0;
      const kickerFinalX = colLeftX;
      const kickerFinalY = Math.max(8, centerY - totalTextH * 0.5);
      const bodyFinalX = colLeftX;
      const bodyFinalY = kickerFinalY + kh + kickerGap;

      // Only the numbered subheading travels along the orbital path (always upright, zero spinning)
      const entryPt = kickerOrbitPos(centerX, centerY, orbR, win.startAngle, kw, kh);
      let kx = entryPt.x;
      let ky = entryPt.y;

      if (u <= STORY_PHASES.enterEnd) {
        // Stage 1: Curved entrance from off-screen entry edge onto the outer circular guide
        const t = smoothstep(0.0, STORY_PHASES.enterEnd, u);
        const offEdgeX = win.enterDir < 0
          ? -stageMetrics.left - kw - 48
          : W + (stageMetrics.vw - stageMetrics.right) + 48;
        const p0x = offEdgeX;
        const p0y = centerY + 34;
        const p1x = lerp(offEdgeX, entryPt.x, 0.65);
        const p1y = centerY + 46;
        const omt = 1 - t;
        kx = omt * omt * p0x + 2 * omt * t * p1x + t * t * entryPt.x;
        ky = omt * omt * p0y + 2 * omt * t * p1y + t * t * entryPt.y;
      } else if (u <= STORY_PHASES.orbitEnd) {
        // Stage 2: EXACTLY ONE full revolution (2π) around the outer circular guide
        const theta = win.startAngle + win.orbitDir * orbT * Math.PI * 2;
        const pt = kickerOrbitPos(centerX, centerY, orbR, theta, kw, kh);
        kx = pt.x;
        ky = pt.y;
      } else if (u <= STORY_PHASES.settleEnd) {
        // Stage 3: Smoothly glide over the outer top arc to the opposite-side final subheading position
        const t = smoothstep(STORY_PHASES.orbitEnd, STORY_PHASES.settleEnd, u);
        const midX = centerX - kw * 0.5;
        const midY = Math.max(8, centerY - orbR - kh - 12);
        const omt = 1 - t;
        kx = omt * omt * entryPt.x + 2 * omt * t * midX + t * t * kickerFinalX;
        ky = omt * omt * entryPt.y + 2 * omt * t * midY + t * t * kickerFinalY;
      } else {
        kx = kickerFinalX;
        ky = kickerFinalY;
      }

      if (s.kickerEl) {
        s.kickerEl.style.opacity = '1';
        s.kickerEl.style.transform = `translate3d(${kx.toFixed(1)}px, ${ky.toFixed(1)}px, 0)`;
      }

      // Stage 4: Paragraph card never orbits or rotates; reveals cleanly underneath after subheading settles
      if (s.bodyEl) {
        if (u < STORY_PHASES.bodyRevealStart) {
          s.bodyEl.style.visibility = 'hidden';
          s.bodyEl.style.opacity = '0';
          s.bodyEl.style.transform = `translate3d(${bodyFinalX.toFixed(1)}px, ${(bodyFinalY + 14).toFixed(1)}px, 0)`;
        } else {
          const bt = smoothstep(STORY_PHASES.bodyRevealStart, STORY_PHASES.bodyRevealEnd, u);
          const ty = lerp(14, 0, bt);
          s.bodyEl.style.visibility = 'visible';
          s.bodyEl.style.opacity = bt.toFixed(3);
          s.bodyEl.style.transform = `translate3d(${bodyFinalX.toFixed(1)}px, ${(bodyFinalY + ty).toFixed(1)}px, 0)`;
        }
      }
    });
  }

  function renderStoryMobile() {
    const vh = window.innerHeight || 844;
    slides.forEach((s, idx) => {
      const win = WINDOWS[idx];
      const targetEl = s.mediaEl || s.el;
      const rect = targetEl.getBoundingClientRect();
      const mp = clamp((vh * 0.90 - rect.top) / (vh * 0.55), 0, 1);
      const e = smoothstep(0.0, 1.0, mp);
      if (s.boxEl) {
        const maxW = s.mediaEl ? (s.mediaEl.clientWidth || 340) : 340;
        const maxH = s.mediaEl ? (s.mediaEl.clientHeight || Math.round(maxW * 0.75)) : Math.round(maxW * 0.75);
        const circleD = Math.min(210, maxH);
        const curW = lerp(circleD, maxW, e);
        const curH = lerp(circleD, maxH, e);
        const curR = lerp(circleD * 0.5, 14, e);
        s.boxEl.style.width = `${curW.toFixed(1)}px`;
        s.boxEl.style.height = `${curH.toFixed(1)}px`;
        s.boxEl.style.borderRadius = `${curR.toFixed(1)}px`;
        s.boxEl.style.transform = `scale(${lerp(0.92, 1.0, e).toFixed(3)})`;
      }
      if (s.kickerEl) {
        const kx = win.enterDir * (1 - e) * 24;
        s.kickerEl.style.opacity = lerp(0.35, 1, e).toFixed(3);
        s.kickerEl.style.transform = `translate3d(${kx.toFixed(1)}px, 0, 0)`;
      }
      if (s.bodyEl) {
        const be = smoothstep(0.35, 1.0, mp);
        const ty = lerp(12, 0, be);
        s.bodyEl.style.visibility = 'visible';
        s.bodyEl.style.opacity = lerp(0.15, 1, be).toFixed(3);
        s.bodyEl.style.transform = `translate3d(0, ${ty.toFixed(1)}px, 0)`;
      }
    });
  }

  function updateSafetyScroll() {
    if (!safetyRows.length) return;
    const vh = window.innerHeight || 900;
    if (prefersReduced) {
      safetyRows.forEach((row) => row.classList.add('in-view'));
      return;
    }

    // Sequential box reveal: alternates left/right entry and stays readable while scrolling
    safetyRows.forEach((row) => {
      const r = row.getBoundingClientRect();
      if (r.top <= vh * 0.82) {
        row.classList.add('in-view');
      } else if (r.top > vh * 0.94) {
        row.classList.remove('in-view');
      }
    });
  }

  // --- 12-Stage Sequential Zigzag Hand-Drawn Black-Pen Workflow Diagram ---
  // Strict chronological sequence across normalized scroll progress w in [0, 1]:
  //   Stage 1 (idx=0): outline-0 -> content-0
  //   Stages 2..12 (idx=1..11): conn-(i-1) -> node-i -> num-i -> outline-i -> content-i
  // Initial state (w = 0): ZERO boxes, ZERO nodes, ZERO numbers, ZERO connectors visible.
  const wfSection = document.getElementById('workflow');
  const wfWrap = document.getElementById('workflowZigzag');
  const wfOverlay = document.getElementById('wfDrawingOverlay');
  const wfRows = Array.from(document.querySelectorAll('.wf-zz-row'));
  let wfSteps = [];

  function buildNodeScribblePath(cx, cy, radius, endX, endY, seed) {
    // Organic 2.45-loop irregular circular scribble with short pen tail joining Box i's border
    const pts = [];
    const totalTurns = 2.45;
    const count = 28;
    const entryAngle = Math.atan2(endY - cy, endX - cx) + Math.PI;
    for (let k = 0; k <= count; k++) {
      const u = k / count;
      const theta = entryAngle + u * totalTurns * Math.PI * 2;
      const rMod = radius * (1.0 - u * 0.08) + Math.sin(theta * 2.5 + seed * 1.7) * 1.85;
      const rx = rMod + Math.cos(theta * 3.1 + seed) * 1.1;
      const ry = rMod * 0.94 + Math.sin(theta * 2.9 + seed * 1.9) * 1.2;
      pts.push({
        x: cx + Math.cos(theta) * rx,
        y: cy + Math.sin(theta) * ry,
      });
    }
    let d = `M ${pts[0].x.toFixed(1)},${pts[0].y.toFixed(1)}`;
    for (let k = 0; k < pts.length - 1; k++) {
      const p0 = pts[k];
      const p1 = pts[k + 1];
      const mx = (p0.x + p1.x) * 0.5;
      const my = (p0.y + p1.y) * 0.5;
      d += ` Q ${p0.x.toFixed(1)},${p0.y.toFixed(1)} ${mx.toFixed(1)},${my.toFixed(1)}`;
    }
    const last = pts[pts.length - 1];
    const ctrlX = (last.x + endX) * 0.5 + Math.sin(seed * 2.3) * 3.5;
    const ctrlY = (last.y + endY) * 0.5 - 3.5;
    d += ` Q ${ctrlX.toFixed(1)},${ctrlY.toFixed(1)} ${endX.toFixed(1)},${endY.toFixed(1)}`;
    return d;
  }

  function buildIrregularCardPath(box, seed) {
    // Hand-drawn irregular rectangle starting cleanly at (joinX, joinY)
    const j = (k) => Math.sin(seed * 3.7 + k * 2.3) * 1.45;
    const L = box.L;
    const T = box.T;
    const R = box.R;
    const B = box.B;
    const r = 12;
    const midX = (L + R) * 0.5;
    const midY = (T + B) * 0.5;

    if (box.side === 'right') {
      // Starts on left border (where Node scribble tail arrives), traces up -> top -> right -> bottom -> back to joinY
      const jy = clamp(box.joinY, T + r + 8, B - r - 8);
      return [
        `M ${(L + j(0) * 0.4).toFixed(1)},${jy.toFixed(1)}`,
        `Q ${(L + j(1)).toFixed(1)},${(T + (jy - T) * 0.5).toFixed(1)} ${(L + j(2) * 0.5).toFixed(1)},${(T + r).toFixed(1)}`,
        `Q ${(L - 0.9).toFixed(1)},${(T - 0.8).toFixed(1)} ${(L + r).toFixed(1)},${(T + j(3) * 0.5).toFixed(1)}`,
        `Q ${(midX - 14).toFixed(1)},${(T + j(4)).toFixed(1)} ${(R - r).toFixed(1)},${(T + j(5) * 0.5).toFixed(1)}`,
        `Q ${(R + 1.1).toFixed(1)},${(T - 0.7).toFixed(1)} ${(R + j(6) * 0.5).toFixed(1)},${(T + r).toFixed(1)}`,
        `Q ${(R + j(7)).toFixed(1)},${midY.toFixed(1)} ${(R + j(8) * 0.5).toFixed(1)},${(B - r).toFixed(1)}`,
        `Q ${(R + 0.9).toFixed(1)},${(B + 0.9).toFixed(1)} ${(R - r).toFixed(1)},${(B + j(9) * 0.5).toFixed(1)}`,
        `Q ${(midX + 16).toFixed(1)},${(B + j(10)).toFixed(1)} ${(L + r).toFixed(1)},${(B + j(11) * 0.5).toFixed(1)}`,
        `Q ${(L - 0.9).toFixed(1)},${(B + 0.9).toFixed(1)} ${(L + j(12) * 0.5).toFixed(1)},${(B - r).toFixed(1)}`,
        `Q ${(L + j(13)).toFixed(1)},${(B - (B - jy) * 0.45).toFixed(1)} ${(L + 0.4).toFixed(1)},${(jy + 1.5).toFixed(1)}`,
      ].join(' ');
    }

    if (box.idx > 0 && box.side === 'left') {
      // Starts on right border (where Node scribble tail arrives), traces down -> bottom -> left -> top -> back to joinY
      const jy = clamp(box.joinY, T + r + 8, B - r - 8);
      return [
        `M ${(R + j(0) * 0.4).toFixed(1)},${jy.toFixed(1)}`,
        `Q ${(R + j(1)).toFixed(1)},${(B - (B - jy) * 0.45).toFixed(1)} ${(R + j(2) * 0.5).toFixed(1)},${(B - r).toFixed(1)}`,
        `Q ${(R + 0.9).toFixed(1)},${(B + 0.9).toFixed(1)} ${(R - r).toFixed(1)},${(B + j(3) * 0.5).toFixed(1)}`,
        `Q ${(midX + 16).toFixed(1)},${(B + j(4)).toFixed(1)} ${(L + r).toFixed(1)},${(B + j(5) * 0.5).toFixed(1)}`,
        `Q ${(L - 0.9).toFixed(1)},${(B + 0.8).toFixed(1)} ${(L + j(6) * 0.5).toFixed(1)},${(B - r).toFixed(1)}`,
        `Q ${(L + j(7)).toFixed(1)},${midY.toFixed(1)} ${(L + j(8) * 0.5).toFixed(1)},${(T + r).toFixed(1)}`,
        `Q ${(L - 0.8).toFixed(1)},${(T - 0.8).toFixed(1)} ${(L + r).toFixed(1)},${(T + j(9) * 0.5).toFixed(1)}`,
        `Q ${(midX - 16).toFixed(1)},${(T + j(10)).toFixed(1)} ${(R - r).toFixed(1)},${(T + j(11) * 0.5).toFixed(1)}`,
        `Q ${(R + 1.1).toFixed(1)},${(T - 0.7).toFixed(1)} ${(R + j(12) * 0.5).toFixed(1)},${(T + r).toFixed(1)}`,
        `Q ${(R + j(13)).toFixed(1)},${(T + (jy - T) * 0.5).toFixed(1)} ${(R - 0.4).toFixed(1)},${(jy - 1.5).toFixed(1)}`,
      ].join(' ');
    }

    // Box 1 (idx=0): starts near top-left and traces clockwise around the full rectangle
    return [
      `M ${(L + r).toFixed(1)},${(T + j(1) * 0.4).toFixed(1)}`,
      `Q ${(midX - 14).toFixed(1)},${(T + j(2)).toFixed(1)} ${(R - r).toFixed(1)},${(T + j(3) * 0.5).toFixed(1)}`,
      `Q ${(R + 1.1).toFixed(1)},${(T - 0.7).toFixed(1)} ${(R + j(4) * 0.5).toFixed(1)},${(T + r).toFixed(1)}`,
      `Q ${(R + j(5)).toFixed(1)},${midY.toFixed(1)} ${(R + j(6) * 0.5).toFixed(1)},${(B - r).toFixed(1)}`,
      `Q ${(R + 0.9).toFixed(1)},${(B + 0.9).toFixed(1)} ${(R - r).toFixed(1)},${(B + j(7) * 0.5).toFixed(1)}`,
      `Q ${(midX + 16).toFixed(1)},${(B + j(8)).toFixed(1)} ${(L + r).toFixed(1)},${(B + j(9) * 0.5).toFixed(1)}`,
      `Q ${(L - 0.9).toFixed(1)},${(B + 0.8).toFixed(1)} ${(L + j(10) * 0.5).toFixed(1)},${(B - r).toFixed(1)}`,
      `Q ${(L + j(11)).toFixed(1)},${midY.toFixed(1)} ${(L + j(12) * 0.5).toFixed(1)},${(T + r).toFixed(1)}`,
      `Q ${(L - 0.7).toFixed(1)},${(T - 0.8).toFixed(1)} ${(L + r + 1.5).toFixed(1)},${(T + 0.5).toFixed(1)}`,
    ].join(' ');
  }

  function buildWfConnectorPath(curr, next, idx, narrow) {
    const wob = (idx % 2 === 0 ? 1 : -1) * 14;
    if (narrow) {
      // Mobile: organic S-curve dropping cleanly through vertical gap into the upper-side junction node
      const sx = curr.side === 'left' ? curr.R - 36 : curr.L + 36;
      const sy = curr.B;
      const tx = next.nodeX;
      const ty = next.nodeY - next.nodeR;
      const midY = (sy + ty) * 0.5;
      const ctrl1X = sx + (curr.side === 'left' ? 18 : -18);
      const ctrl2X = tx + (next.side === 'right' ? -18 : 18);
      return [
        `M ${sx.toFixed(1)},${sy.toFixed(1)}`,
        `C ${ctrl1X.toFixed(1)},${(sy + 14).toFixed(1)} ${((sx + tx) * 0.5 + wob * 0.6).toFixed(1)},${(midY - 6).toFixed(1)} ${((sx + tx) * 0.5).toFixed(1)},${midY.toFixed(1)}`,
        `C ${((sx + tx) * 0.5 - wob * 0.6).toFixed(1)},${(midY + 6).toFixed(1)} ${ctrl2X.toFixed(1)},${(ty - 10).toFixed(1)} ${tx.toFixed(1)},${ty.toFixed(1)}`,
      ].join(' ');
    }

    if (curr.side === 'left' && next.side === 'right') {
      // Left Box -> sweeps right & down organically through central corridor -> Right Node left edge
      const sx = curr.R;
      const sy = curr.T + Math.min(curr.H - 22, curr.H * 0.66);
      const tx = next.nodeX - next.nodeR;
      const ty = next.nodeY;
      const midX = (sx + tx) * 0.5;
      const midY = (sy + ty) * 0.5;
      return [
        `M ${sx.toFixed(1)},${sy.toFixed(1)}`,
        `C ${(sx + (tx - sx) * 0.42).toFixed(1)},${(sy - 14 + wob * 0.5).toFixed(1)} ${(midX + 6).toFixed(1)},${(midY - 12).toFixed(1)} ${midX.toFixed(1)},${(midY + 4).toFixed(1)}`,
        `C ${(midX - 8).toFixed(1)},${(midY + 22).toFixed(1)} ${(tx - (tx - sx) * 0.34).toFixed(1)},${(ty + 18).toFixed(1)} ${tx.toFixed(1)},${ty.toFixed(1)}`,
      ].join(' ');
    }

    // Right Box -> sweeps left & down organically through central corridor -> Left Node right edge
    const sx = curr.L;
    const sy = curr.T + Math.min(curr.H - 22, curr.H * 0.66);
    const tx = next.nodeX + next.nodeR;
    const ty = next.nodeY;
    const midX = (sx + tx) * 0.5;
    const midY = (sy + ty) * 0.5;
    return [
      `M ${sx.toFixed(1)},${sy.toFixed(1)}`,
      `C ${(sx - (sx - tx) * 0.42).toFixed(1)},${(sy - 14 - wob * 0.5).toFixed(1)} ${(midX - 6).toFixed(1)},${(midY - 12).toFixed(1)} ${midX.toFixed(1)},${(midY + 4).toFixed(1)}`,
      `C ${(midX + 8).toFixed(1)},${(midY + 22).toFixed(1)} ${(tx + (sx - tx) * 0.34).toFixed(1)},${(ty + 18).toFixed(1)} ${tx.toFixed(1)},${ty.toFixed(1)}`,
    ].join(' ');
  }

  function measureWorkflowDiagram() {
    if (!wfSection || !wfWrap || !wfOverlay || wfRows.length !== 12) return;
    const svgNS = 'http://www.w3.org/2000/svg';
    const narrow = (window.innerWidth || 1440) <= 820;

    // Build exact 57-step sequence once:
    //   Stage 0: outline-0 -> content-0
    //   Stages 1..11: conn-(i-1) -> node-i -> num-i -> outline-i -> content-i
    if (!wfSteps.length) {
      wfOverlay.textContent = '';
      const rawSteps = [];
      const pushPath = (type, idx, cls, weight) => {
        const el = document.createElementNS(svgNS, 'path');
        el.setAttribute('class', `wf-pen-path ${cls}`);
        el.setAttribute('data-wf-step', `${type}-${idx}`);
        wfOverlay.appendChild(el);
        rawSteps.push({ kind: 'path', type, idx, weight, el, len: 0, startW: 0, endW: 1 });
      };
      const pushReveal = (type, idx, el, side, weight) => {
        rawSteps.push({ kind: type, type, idx, side, weight, el, startW: 0, endW: 1 });
      };

      const card0 = wfRows[0].querySelector('.wf-card');
      pushPath('outline', 0, 'wf-pen-outline', 1.35);
      pushReveal('content', 0, card0, 'left', 0.65);

      for (let i = 1; i < wfRows.length; i++) {
        const side = i % 2 === 0 ? 'left' : 'right';
        const card = wfRows[i].querySelector('.wf-card');
        const numEl = wfRows[i].querySelector('.wf-node-num');
        pushPath('conn', i - 1, 'wf-pen-conn', 1.15);
        pushPath('node', i, 'wf-pen-node', 0.85);
        pushReveal('num', i, numEl, side, 0.25);
        pushPath('outline', i, 'wf-pen-outline', 1.35);
        pushReveal('content', i, card, side, 0.65);
      }

      const totalWeight = rawSteps.reduce((acc, s) => acc + s.weight, 0);
      let cursor = 0;
      rawSteps.forEach((s) => {
        s.startW = cursor / totalWeight;
        cursor += s.weight;
        s.endW = cursor / totalWeight;
      });
      wfSteps = rawSteps;
    }

    const wrapRect = wfWrap.getBoundingClientRect();
    const boxes = wfRows.map((row, idx) => {
      const card = row.querySelector('.wf-card');
      const nodeEl = row.querySelector('.wf-zz-node');
      const cr = card.getBoundingClientRect();
      const side = idx % 2 === 0 ? 'left' : 'right';
      const L = cr.left - wrapRect.left;
      const T = cr.top - wrapRect.top;
      const R = cr.right - wrapRect.left;
      const B = cr.bottom - wrapRect.top;
      let nodeX = side === 'right' ? L - 42 : R + 42;
      let nodeY = T + 44;
      let nodeR = 19;
      if (nodeEl) {
        const nr = nodeEl.getBoundingClientRect();
        nodeX = (nr.left - wrapRect.left) + nr.width * 0.5;
        nodeY = (nr.top - wrapRect.top) + nr.height * 0.5;
        nodeR = Math.min(nr.width, nr.height) * 0.42;
      }
      let joinX = side === 'right' ? L : R;
      let joinY = clamp(nodeY, T + 20, B - 20);
      if (narrow && idx > 0) {
        joinX = clamp(nodeX, L + 22, R - 22);
        joinY = T;
      }
      return { idx, side, L, T, R, B, W: cr.width, H: cr.height, nodeX, nodeY, nodeR, joinX, joinY };
    });

    wfSteps.forEach((step) => {
      if (step.kind === 'path') {
        let d = '';
        if (step.type === 'outline') {
          d = buildIrregularCardPath(boxes[step.idx], step.idx + 1);
        } else if (step.type === 'node') {
          const b = boxes[step.idx];
          d = buildNodeScribblePath(b.nodeX, b.nodeY, b.nodeR, b.joinX, b.joinY, step.idx + 1);
        } else if (step.type === 'conn') {
          d = buildWfConnectorPath(boxes[step.idx], boxes[step.idx + 1], step.idx, narrow);
        }
        step.el.setAttribute('d', d);
        const len = step.el.getTotalLength ? step.el.getTotalLength() : 0;
        step.len = len;
        step.el.style.strokeDasharray = len ? `${len.toFixed(1)}` : '';
        if (prefersReduced) {
          step.el.style.strokeDashoffset = '0';
          step.el.style.visibility = 'visible';
        } else {
          step.el.style.strokeDashoffset = len.toFixed(1);
          step.el.style.visibility = 'hidden';
        }
      } else if (step.kind === 'content' && step.el) {
        if (prefersReduced) {
          step.el.style.visibility = 'visible';
          step.el.style.opacity = '1';
          step.el.style.clipPath = 'none';
          step.el.classList.add('is-revealed');
        } else {
          step.el.style.visibility = 'hidden';
          step.el.style.opacity = '0';
          step.el.style.clipPath = step.side === 'right' ? 'inset(0 0 0 100%)' : 'inset(0 100% 0 0)';
          step.el.classList.remove('is-revealed');
        }
      } else if (step.kind === 'num' && step.el) {
        if (prefersReduced) {
          step.el.style.visibility = 'visible';
          step.el.style.opacity = '1';
        } else {
          step.el.style.visibility = 'hidden';
          step.el.style.opacity = '0';
        }
      }
    });
  }

  function updateWorkflowDrawing() {
    if (!wfSection || !wfWrap || !wfSteps.length) return;
    if (prefersReduced) {
      wfSteps.forEach((s) => {
        if (s.kind === 'path') {
          s.el.style.strokeDashoffset = '0';
          s.el.style.visibility = 'visible';
        } else if (s.kind === 'content' && s.el) {
          s.el.style.visibility = 'visible';
          s.el.style.opacity = '1';
          s.el.style.clipPath = 'none';
          s.el.classList.add('is-revealed');
        } else if (s.kind === 'num' && s.el) {
          s.el.style.visibility = 'visible';
          s.el.style.opacity = '1';
        }
      });
      return;
    }

    const rect = wfWrap.getBoundingClientRect();
    const vh = window.innerHeight || 900;
    // Anchor landing keeps wfWrap.top ~285-350px (> startTrigger), so initial Workflow view is completely blank.
    // As the user scrolls down, the drawing tracks the middle of the viewport all the way through Box 12.
    const startTrigger = Math.min(265, vh * 0.30);
    const endTrigger = vh * 0.68;
    const totalSpan = Math.max(1, (rect.height + startTrigger) - endTrigger);
    const traveled = Math.max(0, (startTrigger - rect.top) - 2);
    const w = clamp(traveled / Math.max(1, totalSpan - 2), 0, 1);

    wfSteps.forEach((step) => {
      const local = clamp((w - step.startW) / Math.max(0.0001, step.endW - step.startW), 0, 1);
      if (step.kind === 'path') {
        if (local <= 0.001) {
          step.el.style.strokeDashoffset = step.len.toFixed(1);
          step.el.style.visibility = 'hidden';
        } else {
          const off = local >= 0.999 ? 0 : step.len * (1 - local);
          step.el.style.strokeDashoffset = off.toFixed(1);
          step.el.style.visibility = 'visible';
        }
      } else if (step.kind === 'content' && step.el) {
        if (local <= 0.001) {
          step.el.style.visibility = 'hidden';
          step.el.style.opacity = '0';
          step.el.style.clipPath = step.side === 'right' ? 'inset(0 0 0 100%)' : 'inset(0 100% 0 0)';
          step.el.classList.remove('is-revealed');
        } else {
          const pct = (1 - local) * 100;
          step.el.style.visibility = 'visible';
          step.el.style.opacity = '1';
          step.el.style.clipPath = step.side === 'right'
            ? `inset(0 0 0 ${pct.toFixed(1)}%)`
            : `inset(0 ${pct.toFixed(1)}% 0 0)`;
          step.el.classList.toggle('is-revealed', local > 0.05);
        }
      } else if (step.kind === 'num' && step.el) {
        if (local <= 0.05) {
          step.el.style.visibility = 'hidden';
          step.el.style.opacity = '0';
        } else {
          step.el.style.visibility = 'visible';
          step.el.style.opacity = '1';
        }
      }
    });
  }

  measureWorkflowDiagram();

  let ticking = false;
  function updateScrollEffects() {
    ticking = false;
    const y = window.scrollY || window.pageYOffset || 0;
    if (navbar) {
      navbar.classList.toggle('scrolled', y > 18);
    }
    updateSafetyScroll();
    updateWorkflowDrawing();
    if (prefersReduced) {
      slides.forEach((s) => {
        s.el.style.opacity = '';
        s.el.style.transform = '';
        if (s.boxEl) { s.boxEl.style.cssText = ''; }
        if (s.orbitSvg) { s.orbitSvg.style.opacity = ''; }
        if (s.kickerEl) { s.kickerEl.style.cssText = ''; }
        if (s.bodyEl) { s.bodyEl.style.cssText = ''; }
      });
      return;
    }
    if (isMobile()) {
      slides.forEach((s) => {
        s.el.style.opacity = '';
        s.el.style.transform = '';
        if (s.orbitSvg) { s.orbitSvg.style.opacity = '0'; }
      });
      renderStoryMobile();
      return;
    }
    if (heroFrame && y < 900) {
      const px = Math.min(26, y * 0.042);
      heroFrame.style.setProperty('--hero-parallax', `${px.toFixed(1)}px`);
    }
    if (storySection && storyViewport) {
      const rect = storySection.getBoundingClientRect();
      const navH = navbar ? navbar.getBoundingClientRect().height : 70;
      const totalTravel = Math.max(1, storySection.offsetHeight - storyViewport.offsetHeight);
      const traveled = navH - rect.top;
      const p = clamp(traveled / totalTravel, 0, 1);
      renderStoryAtProgress(p);
    }
  }

  function onScroll() {
    if (!ticking) {
      ticking = true;
      window.requestAnimationFrame(updateScrollEffects);
    }
  }
  function onResize() {
    measureStage();
    measureWorkflowDiagram();
    updateScrollEffects();
  }
  window.addEventListener('scroll', onScroll, { passive: true });
  window.addEventListener('resize', onResize, { passive: true });
  window.addEventListener('load', () => { measureStage(); measureWorkflowDiagram(); updateScrollEffects(); }, { once: true });
  updateScrollEffects();

  // --- IntersectionObserver Reveals & Metric Count-Up ---
  const observers = [];

  const metricCards = document.querySelectorAll('.metric-card');
  const metricObserver = new IntersectionObserver((entries, obs) => {
    entries.forEach((entry) => {
      if (!entry.isIntersecting) return;
      const card = entry.target;
      card.classList.add('visible');
      const valEl = card.querySelector('[data-count-target]');
      if (valEl && !valEl.dataset.counted) {
        valEl.dataset.counted = '1';
        const target = parseInt(valEl.getAttribute('data-count-target') || '0', 10);
        if (prefersReduced || target === 0) {
          valEl.textContent = String(target);
        } else {
          const start = performance.now();
          const dur = 820;
          const step = (now) => {
            const t = Math.min(1, (now - start) / dur);
            const eased = 1 - Math.pow(1 - t, 3);
            valEl.textContent = String(Math.round(target * eased));
            if (t < 1) requestAnimationFrame(step);
            else valEl.textContent = String(target);
          };
          requestAnimationFrame(step);
        }
      }
      obs.unobserve(card);
    });
  }, { threshold: 0.25 });
  metricCards.forEach((c) => metricObserver.observe(c));
  observers.push(metricObserver);

  window.addEventListener('pagehide', () => {
    window.removeEventListener('scroll', onScroll);
    window.removeEventListener('resize', onResize);
    if (onFunnelResize) window.removeEventListener('resize', onFunnelResize);
    if (funnelRaf) cancelAnimationFrame(funnelRaf);
    if (safetyStack && onSafetyPointerMove) {
      safetyStack.removeEventListener('pointermove', onSafetyPointerMove);
      safetyStack.removeEventListener('pointerleave', onSafetyPointerLeave);
    }
    observers.forEach((o) => o.disconnect());
  }, { once: true });

  // --- Safety Rows Cursor-Reactive Spotlight (hover desktop only, respects reduced motion) ---
  const safetyStack = document.getElementById('safetyStack');
  let onSafetyPointerMove = null;
  let onSafetyPointerLeave = null;
  if (safetyStack && !prefersReduced && window.matchMedia && window.matchMedia('(hover: hover)').matches) {
    let spotRaf = 0;
    let lastEvent = null;
    let activeCard = null;
    const clearLit = () => {
      if (activeCard) {
        activeCard.classList.remove('is-lit');
        activeCard = null;
      }
    };
    onSafetyPointerMove = (e) => {
      lastEvent = e;
      if (spotRaf) return;
      spotRaf = requestAnimationFrame(() => {
        spotRaf = 0;
        const ev = lastEvent;
        if (!ev) return;
        const card = ev.target && ev.target.closest ? ev.target.closest('.safety-copy') : null;
        if (!card) {
          clearLit();
          return;
        }
        if (activeCard && activeCard !== card) activeCard.classList.remove('is-lit');
        activeCard = card;
        const rect = card.getBoundingClientRect();
        card.style.setProperty('--mx', `${(ev.clientX - rect.left).toFixed(1)}px`);
        card.style.setProperty('--my', `${(ev.clientY - rect.top).toFixed(1)}px`);
        card.classList.add('is-lit');
      });
    };
    onSafetyPointerLeave = () => clearLit();
    safetyStack.addEventListener('pointermove', onSafetyPointerMove, { passive: true });
    safetyStack.addEventListener('pointerleave', onSafetyPointerLeave, { passive: true });
  }

  // --- Deterministic Signal-Sorting Galton Funnel (contained spline-physics, gate color transition, stacked piles) ---
  const funnelCanvas = document.getElementById('signalFunnelCanvas');
  let funnelRaf = 0;
  let onFunnelResize = null;
  if (funnelCanvas && funnelCanvas.getContext) {
    const ctx = funnelCanvas.getContext('2d');
    const RAW_RGB = [233, 238, 242]; // Ice Silver raw incoming bundle (#E9EEF2)
    const OUTCOMES = [
      { hex: '#F2B544', rgb: [242, 181, 68],  weight: 0.42 }, // confirmed_incident
      { hex: '#E9EEF2', rgb: [233, 238, 242], weight: 0.70 }, // likely_false_alarm
      { hex: '#B9A3C4', rgb: [185, 163, 196], weight: 1.00 }, // needs_human_review
    ];

    let cw = 460;
    let ch = 310;
    let geom = {};
    let pegRows = [];
    let allPegs = [];
    let binSlots = [[], [], []];
    let binStacks = [0, 0, 0];
    let binFlash = [0, 0, 0];
    let binFade = [1, 1, 1];
    let binResetting = [false, false, false];
    let gatePulse = 0;
    let gatePulseRgb = RAW_RGB;
    let particles = [];
    let ripples = [];
    let spawnTimer = 0;
    let lastTs = 0;
    let seed = 1337;

    const rand = () => {
      seed = (seed * 1664525 + 1013904223) >>> 0;
      return seed / 4294967296;
    };

    const mixRgb = (a, b, t) => {
      const k = clamp(t, 0, 1);
      const r = Math.round(a[0] + (b[0] - a[0]) * k);
      const g = Math.round(a[1] + (b[1] - a[1]) * k);
      const bl = Math.round(a[2] + (b[2] - a[2]) * k);
      return [r, g, bl];
    };
    const rgbaStr = (rgb, a) => `rgba(${rgb[0]},${rgb[1]},${rgb[2]},${a.toFixed(3)})`;

    function buildFunnelLayout() {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const rect = funnelCanvas.getBoundingClientRect();
      cw = Math.max(250, Math.round(rect.width || 460));
      ch = Math.max(230, Math.round(rect.height || 310));
      funnelCanvas.width = Math.round(cw * dpr);
      funnelCanvas.height = Math.round(ch * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

      const padX = Math.max(14, Math.round(cw * 0.045));
      const left = padX;
      const right = cw - padX;
      const innerW = right - left;
      const midX = cw * 0.5;
      const binW = innerW / 3;
      const binTop = ch - 52;
      const binBot = ch - 9;

      const rowCounts = [3, 4, 5, 6, 7, 8];
      const maxCols = rowCounts[rowCounts.length - 1];
      const colStep = Math.min(50, (innerW - 32) / (maxCols - 1));
      const pegTopY = ch * 0.295;
      const pegBotY = ch * 0.70;
      const rowStep = (pegBotY - pegTopY) / (rowCounts.length - 1);
      const throatHalf = Math.max(15, Math.min(26, colStep * 0.54));
      const topHalf = Math.min(92, innerW * 0.23);
      const gateY = ch * 0.232;

      geom = { left, right, innerW, midX, binW, binTop, binBot, colStep, pegTopY, pegBotY, rowStep, throatHalf, topHalf, gateY };

      pegRows = [];
      allPegs = [];
      for (let r = 0; r < rowCounts.length; r++) {
        const cols = rowCounts[r];
        const rowW = (cols - 1) * colStep;
        const startX = midX - rowW * 0.5;
        const row = [];
        for (let c = 0; c < cols; c++) {
          const pg = { x: startX + c * colStep, y: pegTopY + r * rowStep, r, c, glow: 0, rgb: RAW_RGB };
          row.push(pg);
          allPegs.push(pg);
        }
        pegRows.push(row);
      }

      // Precompute clean staggered hex-packed landing slots inside each of the 3 trays
      binSlots = [[], [], []];
      const dotSpacing = cw < 320 ? 9.5 : 11;
      const rowH = cw < 320 ? 8.2 : 9.2;
      for (let bi = 0; bi < 3; bi++) {
        const bLeft = left + bi * binW + 10;
        const bRight = left + (bi + 1) * binW - 10;
        const availW = Math.max(36, bRight - bLeft);
        const perRow = Math.max(3, Math.floor(availW / dotSpacing) + 1);
        const slots = [];
        for (let row = 0; row < 3; row++) {
          const count = row % 2 === 1 ? Math.max(2, perRow - 1) : perRow;
          const span = (count - 1) * dotSpacing;
          const sx = (bLeft + bRight - span) * 0.5;
          const sy = binBot - 7 - row * rowH;
          for (let col = 0; col < count; col++) {
            slots.push({ x: sx + col * dotSpacing, y: sy });
          }
        }
        binSlots[bi] = slots;
      }
    }

    function buildSignalPath(bucket, slotIdx) {
      const { midX, left, binW, throatHalf, gateY } = geom;
      const binCX = left + (bucket + 0.5) * binW;
      const slots = binSlots[bucket];
      const target = slots[slotIdx % Math.max(1, slots.length)] || { x: binCX, y: geom.binBot - 8 };

      // Choose entry peg aligned smoothly beneath the hopper throat
      const startOffset = (rand() - 0.5) * (throatHalf * 1.15);
      const startX = midX + startOffset;
      const startY = 8;

      const throatX = clamp(midX + startOffset * 0.42, midX - throatHalf + 5, midX + throatHalf - 5);
      let pegIdx = throatX < midX - 6 ? 0 : (throatX > midX + 6 ? 2 : 1);

      const segs = [
        // 1. Hopper funnel slide into narrow neck
        { x0: startX, y0: startY, x1: throatX, y1: gateY - 6, dur: 0.40, arc: 0, kind: 'drop', peg: null },
        // 2. Pass through deterministic classification gate onto Row 0 peg crown
        { x0: throatX, y0: gateY - 6, x1: pegRows[0][pegIdx].x, y1: pegRows[0][pegIdx].y - 5.2, dur: 0.25, arc: 0, kind: 'gate', peg: pegRows[0][pegIdx] },
      ];

      // 3. Constrained Galton peg-to-peg parabolic hops strictly inside the lattice
      for (let r = 0; r < pegRows.length - 1; r++) {
        const curPeg = pegRows[r][pegIdx];
        const leftChild = pegRows[r + 1][pegIdx];
        const rightChild = pegRows[r + 1][pegIdx + 1];
        const dLeft = Math.abs(leftChild.x - target.x);
        const dRight = Math.abs(rightChild.x - target.x);
        // Strongly guide toward target bin while permitting natural alternating bounces when close
        let nextIdx;
        if (Math.abs(dLeft - dRight) < geom.colStep * 0.35) {
          nextIdx = rand() < 0.5 ? pegIdx : pegIdx + 1;
        } else {
          nextIdx = dLeft < dRight ? pegIdx : pegIdx + 1;
        }
        const nextPeg = pegRows[r + 1][nextIdx];
        segs.push({
          x0: curPeg.x,
          y0: curPeg.y - 5.2,
          x1: nextPeg.x,
          y1: nextPeg.y - 5.2,
          dur: 0.24 + rand() * 0.04,
          arc: 9.5 + rand() * 3.5,
          kind: 'hop',
          peg: nextPeg,
        });
        pegIdx = nextIdx;
      }

      // 4. Clean gravity curve from bottom peg into exact stacked tray slot
      const lastPeg = pegRows[pegRows.length - 1][pegIdx];
      segs.push({
        x0: lastPeg.x,
        y0: lastPeg.y - 5.2,
        x1: target.x,
        y1: target.y,
        dur: 0.38,
        arc: 6.5,
        kind: 'land',
        peg: null,
      });

      return { segs, target };
    }

    function spawnSignal() {
      const rv = rand();
      const bucket = rv < OUTCOMES[0].weight ? 0 : (rv < OUTCOMES[1].weight ? 1 : 2);
      const maxSlots = Math.max(6, binSlots[bucket].length);
      if (binResetting[bucket]) {
        // Pick an alternate non-resetting bucket so intake keeps flowing smoothly
        const alt = [0, 1, 2].find((b) => !binResetting[b]);
        if (alt === undefined) return;
        const path = buildSignalPath(alt, binStacks[alt] % maxSlots);
        particles.push({
          bucket: alt,
          rgb: OUTCOMES[alt].rgb,
          segs: path.segs,
          segIdx: 0,
          t: 0,
          colorMix: 0,
          x: path.segs[0].x0,
          y: path.segs[0].y0,
          trail: [],
        });
        return;
      }
      const slotIdx = Math.min(binStacks[bucket], maxSlots - 1);
      const path = buildSignalPath(bucket, slotIdx);
      particles.push({
        bucket,
        rgb: OUTCOMES[bucket].rgb,
        segs: path.segs,
        segIdx: 0,
        t: 0,
        colorMix: 0,
        x: path.segs[0].x0,
        y: path.segs[0].y0,
        trail: [],
      });
    }

    function seedInitialStacks() {
      const initCounts = [9, 6, 7];
      for (let bi = 0; bi < 3; bi++) {
        const maxSlots = Math.max(6, binSlots[bi].length);
        binStacks[bi] = Math.min(initCounts[bi], maxSlots - 3);
        binFade[bi] = 1;
        binResetting[bi] = false;
        binFlash[bi] = 0;
      }
    }

    function drawBackgroundChassis() {
      const { left, right, midX, binW, binTop, binBot, throatHalf, topHalf, gateY } = geom;
      ctx.save();

      // Subtle glass-hopper fill silhouette
      ctx.beginPath();
      ctx.moveTo(midX - topHalf, 8);
      ctx.quadraticCurveTo(midX - topHalf * 0.78, ch * 0.145, midX - throatHalf, ch * 0.175);
      ctx.lineTo(midX - throatHalf, ch * 0.22);
      ctx.lineTo(midX + throatHalf, ch * 0.22);
      ctx.lineTo(midX + throatHalf, ch * 0.175);
      ctx.quadraticCurveTo(midX + topHalf * 0.78, ch * 0.145, midX + topHalf, 8);
      const hopperFill = ctx.createLinearGradient(0, 8, 0, gateY);
      hopperFill.addColorStop(0, 'rgba(233, 238, 242, 0.015)');
      hopperFill.addColorStop(1, 'rgba(242, 181, 68, 0.055)');
      ctx.fillStyle = hopperFill;
      ctx.fill();

      // Crisp hopper walls
      ctx.strokeStyle = 'rgba(233, 238, 242, 0.28)';
      ctx.lineWidth = 1.25;
      ctx.beginPath();
      ctx.moveTo(midX - topHalf, 8);
      ctx.quadraticCurveTo(midX - topHalf * 0.78, ch * 0.145, midX - throatHalf, ch * 0.175);
      ctx.lineTo(midX - throatHalf, ch * 0.22);
      ctx.moveTo(midX + topHalf, 8);
      ctx.quadraticCurveTo(midX + topHalf * 0.78, ch * 0.145, midX + throatHalf, ch * 0.175);
      ctx.lineTo(midX + throatHalf, ch * 0.22);
      ctx.stroke();

      // Outer vertical containment guides connecting pegboard span to the 3 collection trays
      ctx.strokeStyle = 'rgba(233, 238, 242, 0.075)';
      ctx.lineWidth = 1;
      ctx.setLineDash([3, 6]);
      for (let i = 0; i <= 3; i++) {
        const lx = left + i * binW;
        ctx.beginPath();
        ctx.moveTo(lx, gateY + 6);
        ctx.lineTo(lx, binTop);
        ctx.stroke();
      }
      ctx.setLineDash([]);

      // Deterministic Classification Gate hairline beneath hopper throat
      ctx.save();
      ctx.strokeStyle = gatePulse > 0.04
        ? rgbaStr(gatePulseRgb, 0.28 + gatePulse * 0.58)
        : 'rgba(242, 181, 68, 0.26)';
      ctx.lineWidth = gatePulse > 0.04 ? 1.5 : 1;
      ctx.setLineDash([4, 4]);
      ctx.beginPath();
      ctx.moveTo(midX - throatHalf - 16, gateY);
      ctx.lineTo(midX + throatHalf + 16, gateY);
      ctx.stroke();
      ctx.setLineDash([]);
      // Terminal gate beacons
      [midX - throatHalf - 16, midX + throatHalf + 16].forEach((gx) => {
        ctx.beginPath();
        ctx.arc(gx, gateY, 2.2, 0, Math.PI * 2);
        ctx.fillStyle = gatePulse > 0.04
          ? rgbaStr(gatePulseRgb, 0.45 + gatePulse * 0.55)
          : 'rgba(242, 181, 68, 0.45)';
        ctx.fill();
      });
      ctx.restore();

      // Ambient bottom glow pools inside each outcome tray
      for (let bi = 0; bi < 3; bi++) {
        const bx = left + bi * binW;
        const glowAmt = 0.07 + binFlash[bi] * 0.16;
        const grad = ctx.createLinearGradient(0, binBot, 0, binTop - 10);
        grad.addColorStop(0, rgbaStr(OUTCOMES[bi].rgb, glowAmt));
        grad.addColorStop(1, rgbaStr(OUTCOMES[bi].rgb, 0));
        ctx.fillStyle = grad;
        ctx.fillRect(bx + 1, binTop - 10, binW - 2, binBot - binTop + 10);
      }

      // Crisp 3-bucket collection trays
      ctx.strokeStyle = 'rgba(233, 238, 242, 0.24)';
      ctx.lineWidth = 1.25;
      ctx.beginPath();
      ctx.moveTo(left, binTop);
      ctx.lineTo(left, binBot);
      ctx.lineTo(right, binBot);
      ctx.lineTo(right, binTop);
      for (let i = 1; i < 3; i++) {
        const dx = left + i * binW;
        ctx.moveTo(dx, binTop);
        ctx.lineTo(dx, binBot);
      }
      ctx.stroke();

      // Accent top lips at the floor of each tray
      for (let bi = 0; bi < 3; bi++) {
        const bx = left + bi * binW + 10;
        const bw = binW - 20;
        ctx.strokeStyle = rgbaStr(OUTCOMES[bi].rgb, 0.35 + binFlash[bi] * 0.5);
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        ctx.moveTo(bx, binBot);
        ctx.lineTo(bx + bw, binBot);
        ctx.stroke();
      }

      // Stacked hex-packed dots in each tray
      const dotR = cw < 320 ? 2.75 : 3.2;
      for (let bi = 0; bi < 3; bi++) {
        const slots = binSlots[bi];
        const count = Math.min(binStacks[bi], slots.length);
        const alpha = 0.9 * binFade[bi];
        if (alpha <= 0.01) continue;
        ctx.fillStyle = rgbaStr(OUTCOMES[bi].rgb, alpha);
        for (let i = 0; i < count; i++) {
          const s = slots[i];
          ctx.beginPath();
          ctx.arc(s.x, s.y, dotR, 0, Math.PI * 2);
          ctx.fill();
        }
      }

      // Pegboard nodes with soft impact halo
      allPegs.forEach((pg) => {
        if (pg.glow > 0.03) {
          const halo = ctx.createRadialGradient(pg.x, pg.y, 1, pg.x, pg.y, 10 + pg.glow * 6);
          halo.addColorStop(0, rgbaStr(pg.rgb, pg.glow * 0.55));
          halo.addColorStop(1, rgbaStr(pg.rgb, 0));
          ctx.fillStyle = halo;
          ctx.beginPath();
          ctx.arc(pg.x, pg.y, 10 + pg.glow * 6, 0, Math.PI * 2);
          ctx.fill();
        }
        ctx.beginPath();
        ctx.arc(pg.x, pg.y, 2.35, 0, Math.PI * 2);
        ctx.fillStyle = pg.glow > 0.03
          ? rgbaStr(mixRgb([180, 174, 190], pg.rgb, pg.glow), 0.45 + pg.glow * 0.55)
          : 'rgba(233, 238, 242, 0.28)';
        ctx.fill();
      });

      ctx.restore();
    }

    function drawRipplesAndParticles() {
      // Impact ripples at pegs & gate
      ripples.forEach((rp) => {
        ctx.beginPath();
        ctx.arc(rp.x, rp.y, rp.r, 0, Math.PI * 2);
        ctx.strokeStyle = rgbaStr(rp.rgb, rp.life * 0.65);
        ctx.lineWidth = 1.1;
        ctx.stroke();
      });

      // Smooth velocity trails + luminous dot cores
      const dotR = cw < 320 ? 2.9 : 3.35;
      particles.forEach((pt) => {
        const col = mixRgb(RAW_RGB, pt.rgb, pt.colorMix);
        if (pt.trail.length > 1) {
          for (let i = 1; i < pt.trail.length; i++) {
            const frac = i / pt.trail.length;
            ctx.beginPath();
            ctx.moveTo(pt.trail[i - 1].x, pt.trail[i - 1].y);
            ctx.lineTo(pt.trail[i].x, pt.trail[i].y);
            ctx.strokeStyle = rgbaStr(col, frac * 0.34);
            ctx.lineWidth = dotR * frac * 1.15;
            ctx.lineCap = 'round';
            ctx.stroke();
          }
        }
        // Soft outer bloom around traveling signal
        const bloom = ctx.createRadialGradient(pt.x, pt.y, 0.5, pt.x, pt.y, dotR * 2.5);
        bloom.addColorStop(0, rgbaStr(col, 0.38));
        bloom.addColorStop(1, rgbaStr(col, 0));
        ctx.fillStyle = bloom;
        ctx.beginPath();
        ctx.arc(pt.x, pt.y, dotR * 2.5, 0, Math.PI * 2);
        ctx.fill();

        // Crisp core sphere
        ctx.beginPath();
        ctx.arc(pt.x, pt.y, dotR, 0, Math.PI * 2);
        ctx.fillStyle = rgbaStr(col, 0.96);
        ctx.fill();
      });
    }

    function drawStaticReducedScene() {
      ctx.clearRect(0, 0, cw, ch);
      drawBackgroundChassis();
      const { midX, left, binW, pegTopY } = geom;
      const samples = [
        { x: midX - 5, y: 24, col: RAW_RGB },
        { x: midX + 6, y: 46, col: RAW_RGB },
        { x: pegRows[1][1].x, y: pegRows[1][1].y - 6, col: OUTCOMES[0].rgb },
        { x: pegRows[2][3].x, y: pegRows[2][3].y - 6, col: OUTCOMES[1].rgb },
        { x: pegRows[4][1].x, y: pegRows[4][1].y - 6, col: OUTCOMES[0].rgb },
        { x: left + 1.5 * binW, y: pegTopY + geom.rowStep * 4.7, col: OUTCOMES[1].rgb },
        { x: pegRows[4][5].x, y: pegRows[4][5].y - 6, col: OUTCOMES[2].rgb },
      ];
      samples.forEach((d) => {
        ctx.beginPath();
        ctx.arc(d.x, d.y, 3.2, 0, Math.PI * 2);
        ctx.fillStyle = rgbaStr(d.col, 0.92);
        ctx.fill();
      });
    }

    function stepAndRender(ts) {
      if (!lastTs) lastTs = ts;
      const dt = Math.min(0.05, Math.max(0.004, (ts - lastTs) / 1000));
      lastTs = ts;

      // Decay ambient glows
      gatePulse = Math.max(0, gatePulse - dt * 2.2);
      allPegs.forEach((pg) => {
        if (pg.glow > 0) pg.glow = Math.max(0, pg.glow - dt * 2.6);
      });
      for (let bi = 0; bi < 3; bi++) {
        if (binFlash[bi] > 0) binFlash[bi] = Math.max(0, binFlash[bi] - dt * 2.4);
        if (binResetting[bi]) {
          binFade[bi] = Math.max(0, binFade[bi] - dt * 1.9);
          if (binFade[bi] <= 0) {
            binStacks[bi] = Math.min(4, Math.max(3, Math.floor(binSlots[bi].length * 0.25)));
            binResetting[bi] = false;
            binFade[bi] = 1;
          }
        }
      }

      // Steady calm intake cadence (no chaotic bursts)
      spawnTimer += dt;
      if (spawnTimer >= 0.42 && particles.length < 9) {
        spawnTimer = 0;
        spawnSignal();
      }

      // Advance impact ripples
      for (let i = ripples.length - 1; i >= 0; i--) {
        const rp = ripples[i];
        rp.life -= dt * 2.4;
        rp.r += dt * 28;
        if (rp.life <= 0) ripples.splice(i, 1);
      }

      // Advance each signal along its exact peg-constrained parabolic hops
      for (let i = particles.length - 1; i >= 0; i--) {
        const pt = particles[i];
        const seg = pt.segs[pt.segIdx];
        pt.t += dt / seg.dur;

        const u = clamp(pt.t, 0, 1);
        let easeU = u;
        if (seg.kind === 'drop') easeU = u * u * (2 - u);
        else if (seg.kind === 'land') easeU = u * u;

        const nx = lerp(seg.x0, seg.x1, easeU);
        const ny = lerp(seg.y0, seg.y1, easeU) - 4 * seg.arc * u * (1 - u);
        pt.x = nx;
        pt.y = ny;

        if (seg.kind === 'gate') {
          pt.colorMix = Math.max(pt.colorMix, smoothstep(0.05, 0.72, u));
        } else if (pt.segIdx >= 2) {
          pt.colorMix = 1;
        }

        pt.trail.push({ x: nx, y: ny });
        if (pt.trail.length > 6) pt.trail.shift();

        if (pt.t >= 1) {
          if (seg.kind === 'drop') {
            gatePulse = 1;
            gatePulseRgb = pt.rgb;
            ripples.push({ x: seg.x1, y: geom.gateY, r: 3, life: 0.9, rgb: pt.rgb });
          }
          if (seg.peg) {
            seg.peg.glow = 1;
            seg.peg.rgb = pt.rgb;
            if (seg.kind === 'hop') {
              ripples.push({ x: seg.peg.x, y: seg.peg.y, r: 3, life: 0.75, rgb: pt.rgb });
            }
          }
          pt.segIdx += 1;
          pt.t = 0;
          if (pt.segIdx >= pt.segs.length) {
            // Land neatly in its assigned bin stack
            const bi = pt.bucket;
            const maxSlots = binSlots[bi].length;
            binFlash[bi] = 1;
            if (!binResetting[bi]) {
              binStacks[bi] = Math.min(maxSlots, binStacks[bi] + 1);
              if (binStacks[bi] >= maxSlots) binResetting[bi] = true;
            }
            particles.splice(i, 1);
          }
        }
      }

      ctx.clearRect(0, 0, cw, ch);
      drawBackgroundChassis();
      drawRipplesAndParticles();
    }

    buildFunnelLayout();
    seedInitialStacks();

    if (!prefersReduced) {
      // Pre-warm ~2.6s of simulated frames so the very first visible paint is richly mid-flight
      for (let w = 1; w <= 56; w++) {
        stepAndRender(w * 48);
      }
      lastTs = 0;

      let funnelVisible = false;
      const tickFunnel = (ts) => {
        if (!funnelVisible) {
          funnelRaf = 0;
          lastTs = 0;
          return;
        }
        stepAndRender(ts);
        funnelRaf = requestAnimationFrame(tickFunnel);
      };
      const funnelObs = new IntersectionObserver((entries) => {
        funnelVisible = entries.some((e) => e.isIntersecting);
        if (funnelVisible && !funnelRaf) {
          lastTs = 0;
          funnelRaf = requestAnimationFrame(tickFunnel);
        } else if (!funnelVisible && funnelRaf) {
          cancelAnimationFrame(funnelRaf);
          funnelRaf = 0;
        }
      }, { threshold: 0.05 });
      funnelObs.observe(funnelCanvas);
      observers.push(funnelObs);
      onFunnelResize = () => {
        buildFunnelLayout();
        seedInitialStacks();
        particles = [];
        ripples = [];
        for (let w = 1; w <= 42; w++) stepAndRender(w * 48);
        lastTs = 0;
      };
      window.addEventListener('resize', onFunnelResize, { passive: true });
    } else {
      drawStaticReducedScene();
    }
  }
})();
