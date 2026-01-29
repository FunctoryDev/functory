// src/components/ShinyButton.jsx
// Optimized for Safari - reduced GPU usage
import React, { forwardRef, useRef, useImperativeHandle } from "react";

function cx(...xs) { return xs.filter(Boolean).join(" "); }

/**
 * ShinyButton - Optimized for Safari
 * Simple, performant button with subtle hover effects
 */

const SIZE = {
  md:  { wrapper: "h-11 px-4", spinner: "w-4 h-4" },
  lg:  { wrapper: "h-12 px-6", spinner: "w-5 h-5" },
};

const RADIUS = {
  rounded: { outer: "rounded-xl",   inner: "rounded-[10px]" },
  pill:    { outer: "rounded-full", inner: "rounded-full"  },
};

const ShinyButton = forwardRef(function ShinyButton(
  {
    as = "button",
    href,
    children,
    className,
    loading = false,
    disabled = false,
    fullWidth = true,
    size = "lg",
    radius = "pill",
    textStyle = "normal",
    type,
    ...props
  },
  ref
) {
  const localRef = useRef(null);
  useImperativeHandle(ref, () => localRef.current);

  const Tag = as === "a" ? "a" : "button";
  const S = SIZE[size] || SIZE.lg;
  const R = RADIUS[radius] || RADIUS.pill;

  const computedType = as === "a" ? undefined : (type ?? "submit");

  return (
    <Tag
      ref={localRef}
      href={as === "a" ? href : undefined}
      type={computedType}
      disabled={as !== "a" ? disabled : undefined}
      aria-busy={loading || undefined}
      className={cx(
        "group relative inline-flex select-none items-center justify-center overflow-hidden",
        S.wrapper,
        R.outer,
        "cursor-pointer disabled:cursor-not-allowed",
        "font-semibold text-white focus:outline-none focus:ring-4 focus:ring-slate-200",
        "disabled:opacity-60 disabled:pointer-events-none",
        // Simple CSS transitions - no will-change for Safari
        "transition-all duration-200 ease-out",
        "hover:-translate-y-0.5 hover:shadow-lg active:translate-y-0 active:scale-[0.98]",
        "shadow-md",
        fullWidth ? "w-full" : "",
        textStyle === "small" ? "text-sm font-medium" :
        textStyle === "normal" ? "text-base font-medium" :
        textStyle === "bold" ? "text-base font-bold" :
        textStyle === "big" ? "text-lg font-semibold" :
        textStyle === "xl" ? "text-xl font-semibold" :
        "text-base font-medium",
        className
      )}
      {...props}
    >
      {/* Border */}
      <span className={cx("absolute inset-0 p-[2px] bg-white", R.outer)} aria-hidden="true" />

      {/* Background - gradient for depth */}
      <span className={cx("absolute inset-[2px] bg-gradient-to-b from-slate-800 to-slate-900 group-hover:from-slate-700 group-hover:to-slate-800 transition-colors duration-200", R.inner)} aria-hidden="true" />

      {/* Simple hover glow - static, no mouse tracking */}
      <span
        className={cx(
          "pointer-events-none absolute inset-0 opacity-0 group-hover:opacity-100 transition-opacity duration-200",
          R.outer
        )}
        style={{
          background: "radial-gradient(circle at 50% 50%, rgba(148,163,184,0.25), transparent 60%)",
        }}
        aria-hidden="true"
      />

      {/* Content */}
      <span className="relative z-10 inline-flex items-center gap-2">
        {loading ? <Spinner className={S.spinner} /> : null}
        <span>{loading ? "Working…" : children}</span>
      </span>
    </Tag>
  );
});

export default ShinyButton;

export function Spinner({ className = "w-4 h-4" }) {
  return (
    <svg className={cx("animate-spin", className)} viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/>
      <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 0 1 8-8v4A4 4 0 0 0 8 12H4z"/>
    </svg>
  );
}

export const ShinyWaitlistButton = (props) => (
  <ShinyButton size="md" radius="rounded" {...props} />
);
