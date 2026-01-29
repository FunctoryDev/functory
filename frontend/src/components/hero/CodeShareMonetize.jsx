// src/components/hero/CodeShareMonetize.jsx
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
 * CodeShareMonetize — version monochrome
 * Effets:
 *  - Entrée en douceur par échelle (stagger par mot)
 *  - Au hover: le mot sous la souris grandit légèrement, les autres se tassent un poil
 *  - Aucun gradient/couleur/underline: texte 100% noir, animation = taille uniquement
 */
export default function CodeShareMonetize({
  className = "text-5xl sm:text-6xl md:text-7xl",
  weightClass = "font-extrabold",
  restScale = 0.985,     // échelle des mots non survolés quand le bloc est hover
  hoverScale = 1.065,    // échelle du mot survolé
  enterFrom = 0.92,      // échelle de départ à l’apparition
  staggerMs = 90,        // décalage d’entrée entre mots
}) {
  const reduced = usePrefersReducedMotion();
  const [mounted, setMounted] = React.useState(false);
  React.useEffect(() => setMounted(true), []);

  return (
    <h1
      role="heading"
      aria-level={1}
      className={[
        "csmSz relative inline-block select-none leading-[1.05] tracking-tight text-black",
        weightClass,
        className,
      ].join(" ")}
      data-mounted={mounted ? "y" : "n"}
      style={{
        "--rest": String(restScale),
        "--hover": String(hoverScale),
        "--enterFrom": String(enterFrom),
        "--stagger": `${staggerMs}ms`,
      }}
    >
      <span className="sr-only">Code. Share. Monetize.</span>

      <span className="csmSz-line">
        <span className="csmSz-word" style={{ "--i": 0 }}>Code.</span>
      </span>
      <span className="csmSz-line">
        <span className="csmSz-word" style={{ "--i": 1 }}>Share.</span>
      </span>
      <span className="csmSz-line">
        <span className="csmSz-word" style={{ "--i": 2 }}>Monetize.</span>
      </span>

      <style>{`
        .csmSz { will-change: transform; }
        /* Mots côte à côte, avec un léger espacement */
        .csmSz-line {
          display: inline-block;
          margin-right: 0.25em;
        }
        .csmSz-line:last-of-type { margin-right: 0; }

        .csmSz-word {
          display: inline-block;
          transform: scale(var(--s, 1));
          transition: transform 140ms ease;
          transform-origin: center bottom;
        }

        /* Apparition (stagger par mot) */
        .csmSz[data-mounted="y"] .csmSz-word {
          animation: csmSz-enter 560ms cubic-bezier(.2,.8,.2,1);
          animation-delay: calc(var(--i) * var(--stagger, 90ms));
        }

        @keyframes csmSz-enter {
          0%   { transform: scale(var(--enterFrom, 0.92)); opacity: 0; }
          100% { transform: scale(1); opacity: 1; }
        }

        /* Interaction: taille uniquement */
        .csmSz:hover .csmSz-word { --s: var(--rest, 0.985); }
        .csmSz:hover .csmSz-word:hover { --s: var(--hover, 1.065); }

        /* Focus clavier lisible sans animations superflues */
        .csmSz:focus-visible .csmSz-word {
          outline: 2px dashed rgba(0,0,0,0.25);
          outline-offset: 8px;
        }

        /* Réduction des animations si nécessaire */
        @media (prefers-reduced-motion: reduce) {
          .csmSz, .csmSz * { animation: none !important; transition: none !important; }
          .csmSz-word { transform: none !important; }
        }
      `}</style>
    </h1>
  );
}
