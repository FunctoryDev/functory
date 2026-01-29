// src/components/hero/HeroSubtext.jsx
import * as React from "react";

function usePrefersReducedMotion() {
  const [reduced, setReduced] = React.useState(false);
  React.useEffect(() => {
    const mq = window.matchMedia?.("(prefers-reduced-motion: reduce)");
    const handler = () => setReduced(!!mq?.matches);
    handler();
    mq?.addEventListener?.("change", handler);
    return () => mq?.removeEventListener?.("change", handler);
  }, []);
  return reduced;
}

/**
 * HeroSubtext — fast, black, classy + curved link animation
 * - Apparition rapide
 * - Soulignement uniquement sur "code" et "monetizable/mon tizable product"
 * - Hover sur "monetizable product" => "self-deployed UI and API"
 * - Courbe animée au-dessus du texte, de "code" -> "monetizable product" (+ flèche)
 */
export default function HeroSubtext({
  primary = "Functory instantly turns your code into a monetizable product.",
  secondary = "Share your code and get passive income.",
  align = "center", // "center" | "left"
  className = "",
  primaryClass = "text-base sm:text-lg md:text-xl text-black/70",
  secondaryClass = "text-sm sm:text-base text-black/60",
}) {
  const reduced = usePrefersReducedMotion();

  // montage
  const [mounted, setMounted] = React.useState(false);
  React.useEffect(() => setMounted(true), []);

  // refs & states de mesure / tracé
  const wrapRef = React.useRef(null);
  const codeRef = React.useRef(null);
  const mpRef = React.useRef(null);
  const pathRef = React.useRef(null);
  const [d, setD] = React.useState("");
  const [len, setLen] = React.useState(0);
  const [vw, setVw] = React.useState(0);
  const [vh, setVh] = React.useState(0);
  const [tick, setTick] = React.useState(0); // force re-mesure (resize, etc.)

  // Découpage du primary pour styler "code" et "monetizable product" (tolère "montizable")
  const renderedPrimary = React.useMemo(() => {
    const lower = primary.toLowerCase();
    const key1 = "code";
    const candidates2 = ["monetizable product", "montizable product"]; // robuste à la typo
    const i1 = lower.indexOf(key1);
    let i2 = -1;
    let k2 = "";
    for (const c of candidates2) {
      const j = lower.indexOf(c);
      if (j !== -1) {
        i2 = j; k2 = c;
        break;
      }
    }
    if (i1 === -1 || i2 === -1 || i2 <= i1) {
      // fallback: rendu simple si le texte diffère
      return <span>{primary}</span>;
    }

    const pre  = primary.slice(0, i1);
    const w1   = primary.slice(i1, i1 + key1.length);
    const mid  = primary.slice(i1 + key1.length, i2);
    const w2   = primary.slice(i2, i2 + k2.length);
    const post = primary.slice(i2 + k2.length); // garde ponctuation finale

    // On isole le 1er caractère de "post" (souvent ".") pour pouvoir le masquer au hover.
    let postNode = post;
    if (post && /[.,;:!?]/.test(post[0])) {
      postNode = (
        <span className="hs-post">
          <span className="hs-dot" aria-hidden="true">{post[0]}</span>
          {post.slice(1)}
        </span>
      );
    } else if (post) {
      postNode = <span className="hs-post">{post}</span>;
    } else {
      postNode = <span className="hs-post" />;
    }

    return (
      <>
        {pre}
        <span ref={codeRef} className="hs-key hs-code">{w1}</span>
        {mid}
        <span ref={mpRef} className="hs-key hs-mp" aria-live="polite">
          <span className="hs-mp-front">{w2}</span>
          <span className="hs-mp-back">self-deployed UI and API</span>
        </span>
        {postNode}
      </>
    );
  }, [primary]);

  const isCenter = align !== "left";

  // Mesure + construction de la courbe (au-dessus du texte)
  React.useLayoutEffect(() => {
    if (!mounted) return;
    const wrap = wrapRef.current, a = codeRef.current, b = mpRef.current;
    if (!wrap || !a || !b) return;

    const wrapRect = wrap.getBoundingClientRect();
    const ar = a.getBoundingClientRect();
    const br = b.getBoundingClientRect();

    // dimensions pour viewBox
    const W = Math.max(1, Math.round(wrapRect.width));
    const H = Math.max(1, Math.round(wrapRect.height));
    if (W !== vw) setVw(W);
    if (H !== vh) setVh(H);

    // points de départ/arrivée (centres horizontaux, au-dessus des mots)
    const startX = ar.left - wrapRect.left + ar.width / 2;
    const endX   = br.left - wrapRect.left + br.width / 2;
    const baselineY = Math.min(ar.top, br.top) - wrapRect.top; // haut des deux mots
    const y = Math.max(0, baselineY) - 10; // 10px au-dessus

    // courbure propre, hauteur en fonction de l'écart
    const dx = Math.abs(endX - startX);
    const lift = Math.max(48, Math.min(160, dx * 0.22));
    const c1x = startX + (endX - startX) * 0.25;
    const c2x = startX + (endX - startX) * 0.75;
    const cY  = Math.max(0, y - lift);

    const path = `M ${startX},${y} C ${c1x},${cY} ${c2x},${cY} ${endX},${y}`;
    setD(path);

    // Longueur pour l'animation de tracé
    requestAnimationFrame(() => {
      const p = pathRef.current;
      if (p) setLen(p.getTotalLength?.() || 0);
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mounted, primary, secondary, tick]);

  // Recalculs sur resize (ResizeObserver + window.resize)
  React.useEffect(() => {
    if (!mounted) return;

    const onResize = () => requestAnimationFrame(() => setTick((t) => t + 1));

    let ro;
    if (window.ResizeObserver) {
      ro = new ResizeObserver(() => onResize());
      if (wrapRef.current) ro.observe(wrapRef.current);
    } else {
      // fallback: on tick une fois au montage
      onResize();
    }
    window.addEventListener("resize", onResize);

    return () => {
      ro?.disconnect?.();
      window.removeEventListener("resize", onResize);
    };
  }, [mounted]);

  return (
    <div
      ref={wrapRef}
      className={[
        "hs2-root",
        isCenter ? "text-center items-center" : "text-left items-start",
        "relative flex flex-col gap-2",
        className,
      ].join(" ")}
      data-mounted={mounted ? "y" : "n"}
    >
      {/* SVG overlay: passe au-dessus du texte */}
      {d && vw > 0 && vh > 0 && (
        <svg
          className="hs2-svg pointer-events-none absolute left-0 top-0 w-full h-full"
          viewBox={`0 0 ${vw} ${vh}`}
          preserveAspectRatio="none"
          aria-hidden="true"
        >
          <defs>
            <marker
              id="hs2-arrow"
              viewBox="0 0 10 10"
              refX="8.5"
              refY="5"
              markerWidth="6"
              markerHeight="6"
              orient="auto-start-reverse"
            >
              <path d="M 0 0 L 10 5 L 0 10 z" fill="rgba(0,0,0,0.65)" />
            </marker>
          </defs>
          <path
            ref={pathRef}
            d={d}
            className={`hs2-path ${reduced ? "" : "hs2-path-anim"}`}
            style={
              reduced
                ? undefined
                : { strokeDasharray: len || 0, strokeDashoffset: len || 0 }
            }
            markerEnd="url(#hs2-arrow)"
          />
        </svg>
      )}

      {/* Ligne principale */}
      <p
        className={[
          "hs2-primary",
          primaryClass,
          isCenter ? "mx-auto max-w-3xl" : "max-w-3xl",
        ].join(" ")}
        aria-label={primary}
      >
        {renderedPrimary}
      </p>

      {/* Seconde ligne (pas de ligne décorative entre les deux) */}
      <p className={["hs2-secondary", secondaryClass, isCenter ? "mx-auto" : ""].join(" ")}>
        <span className="font-medium">{secondary}</span>
      </p>

      {/* Styles scoppés */}
      <style>{`
        /* Apparition rapide */
        .hs2-root[data-mounted="y"] .hs2-primary {
          animation: hs2-in 200ms cubic-bezier(.2,.8,.2,1) both;
        }
        .hs2-root[data-mounted="y"] .hs2-secondary {
          animation: hs2-in 180ms cubic-bezier(.2,.8,.2,1) both;
          animation-delay: 40ms;
        }
        @keyframes hs2-in {
          0%   { opacity: 0; transform: translateY(3px) scale(0.995); }
          100% { opacity: 1; transform: translateY(0) scale(1); }
        }

        /* SVG path (au-dessus du texte, ultra clean) */
        .hs2-svg { z-index: 2; }
        .hs2-path {
          fill: none;
          stroke: rgba(0,0,0,0.65);
          stroke-width: 1.5;
          stroke-linecap: round;
          stroke-linejoin: round;
          filter: drop-shadow(0 0 0 rgba(0,0,0,0)); /* clean */
        }
        .hs2-path-anim { animation: hs2-draw 640ms cubic-bezier(.2,.8,.2,1) forwards; }
        @keyframes hs2-draw { to { stroke-dashoffset: 0; } }

        /* Mots clés soulignés uniquement */
        .hs-key {
          position: relative;
          display: inline-block;
          color: #0a0a0a; /* noir plein */
          z-index: 1;     /* sous la courbe (z=2), au-dessus du fond */
        }
        .hs-key::after {
          content: "";
          position: absolute;
          left: 0; right: 0; bottom: -0.08em;
          height: 1px;
          background: rgba(0,0,0,0.35);
          transform-origin: left center;
          transform: scaleX(0);
          opacity: 0;
        }
        .hs2-root[data-mounted="y"] .hs-code::after {
          animation: hs2-underline 190ms ease-out both;
          animation-delay: 40ms;
        }
        .hs2-root[data-mounted="y"] .hs-mp::after {
          animation: hs2-underline 190ms ease-out both;
          animation-delay: 80ms;
        }
        @keyframes hs2-underline {
          0% { transform: scaleX(0); opacity: 0; }
          100% { transform: scaleX(1); opacity: 1; }
        }

        /* Swap au hover de "monetizable product" -> "self-deployed UI and API" */
        .hs-mp { position: relative; cursor: default; z-index: 3; } /* au-dessus de tout */
        .hs-mp-front, .hs-mp-back {
          display: inline-block;
          transition: opacity 130ms ease, transform 130ms ease;
        }
        .hs-mp-back {
          position: absolute;
          left: 0; top: 0;
          opacity: 0;
          transform: translateY(2px);
          white-space: nowrap;

          /* Fond blanc qui n'empiète pas : */
          background: #fff;
          padding: 0 .08em;         /* léger padding */
          border-radius: .15em;     /* arrondi discret */
          box-shadow: 0 0 0 .06em #fff; /* fin liseré blanc */
          z-index: 4;               /* au-dessus du texte d'origine */
        }
        .hs-mp:hover .hs-mp-front { opacity: 0; transform: translateY(-2px); }
        .hs-mp:hover .hs-mp-back  { opacity: 1; transform: translateY(0); }

        /* Post (ponctuation) : ne plus utiliser de cache qui déborde */
        .hs-post { position: relative; display: inline-block; margin-left: 0.02em; }
        /* On cache seulement la 1ère ponctuation (sans overlay) */
        .hs-mp:hover ~ .hs-post .hs-dot { opacity: 0; }

        /* Reduced motion: pas d'anim; courbe affichée directement */
        @media (prefers-reduced-motion: reduce) {
          .hs2-root, .hs2-root * { animation: none !important; transition: none !important; }
          .hs2-path { stroke-dasharray: none !important; stroke-dashoffset: 0 !important; }
          .hs-code::after, .hs-mp::after { transform: scaleX(1) !important; opacity: 1 !important; }
          .hs-mp-back { display: none !important; }
        }
      `}</style>
    </div>
  );
}
