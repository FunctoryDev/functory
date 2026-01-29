import * as React from "react";
import { motion, useScroll, useTransform, useReducedMotion } from "framer-motion";

/* ---------- Helpers ---------- */
function useIsMobile() {
  const [m, setM] = React.useState(false);
  React.useEffect(() => {
    const mq = window.matchMedia("(max-width: 767px)");
    const cb = () => setM(mq.matches);
    cb();
    mq.addEventListener?.("change", cb);
    return () => mq.removeEventListener?.("change", cb);
  }, []);
  return m;
}

/* ---------- Section ---------- */
export default function TogetherBand() {
  const sectionRef = React.useRef(null);
  const prefersReduced = useReducedMotion();
  const isMobile = useIsMobile();
  const [isHovered, setIsHovered] = React.useState(false);

  const { scrollYProgress } = useScroll({
    target: sectionRef,
    offset: ["start end", "end start"],
  });

  const animOn = !isMobile && !prefersReduced;

  // ❗️Toujours appeler les hooks, sans condition
  const scale = useTransform(scrollYProgress, [0, 0.5, 1], [0.65, 1.30, 0.65]);
  const radius = useTransform(scrollYProgress, [0, 0.5, 1], [20, 12, 20]);
  const shadowMv = useTransform(
    scrollYProgress,
    [0, 0.5, 1],
    [
      "0 0 0 1px rgba(0,0,0,0.04), 0 4px 12px rgba(0,0,0,0.06)",
      "0 0 0 1px rgba(0,0,0,0.05), 0 16px 48px rgba(0,0,0,0.12)",
      "0 0 0 1px rgba(0,0,0,0.04), 0 4px 12px rgba(0,0,0,0.06)",
    ]
  );

  // Valeurs statiques quand l'anim est off
  const staticShadow = "0 0 0 1px rgba(0,0,0,0.04), 0 4px 12px rgba(0,0,0,0.06)";

  // Style final : quand animOn=false, on n’utilise PAS les MotionValue
  const cardStyle = animOn
    ? {
        scale,                       // MotionValue
        borderRadius: radius,        // MotionValue
        boxShadow: shadowMv,         // MotionValue<string>
        willChange: "transform, border-radius, box-shadow",
      }
    : {
        transform: "scale(0.65)",    // valeur CSS statique
        borderRadius: 20,
        boxShadow: staticShadow,
      };

  return (
    <>
      {!isMobile && (
        <section ref={sectionRef} className="relative isolate overflow-visible my-0">
          <div className="relative left-1/2 right-1/2 -ml-[50vw] -mr-[50vw] w-[100vw]">
            <motion.div
              className="relative left-1/2 -translate-x-1/2 w-[min(90vw,1100px)] border border-black/5 bg-white transform-gpu"
              style={cardStyle}
            >
              {/* Content */}
              <div className="px-8 md:px-14 py-8 md:py-14">
                {/* Quote with animated text */}
                <figure className="text-center">
                  <blockquote 
                    className="text-balance text-3xl md:text-5xl font-semibold tracking-tight text-black select-none cursor-default"
                    onMouseEnter={() => setIsHovered(true)}
                    onMouseLeave={() => setIsHovered(false)}
                  >
                    <span className="inline-flex items-center justify-center">
                      "Human{" "}
                      
                      {/* Container for the morphing text with dynamic spacing */}
                      <span className="relative inline-block transition-all duration-500 ease-out" 
                        style={{ 
                          minWidth: isHovered ? "320px" : "80px",
                          marginLeft: "0.2em",
                          marginRight: "0.2em",
                          textAlign: "left"
                        }}>
                        {/* "code" - visible by default, fades out on hover */}
                        <motion.span
                          className="inline-block"
                          animate={{
                            opacity: isHovered ? 0 : 1,
                            scale: isHovered ? 0.9 : 1,
                            filter: isHovered ? "blur(4px)" : "blur(0px)",
                          }}
                          transition={{
                            duration: 0.4,
                            ease: "easeInOut",
                          }}
                        >
                          code
                        </motion.span>
                        
                        {/* "emergent code" - hidden by default, appears on hover */}
                        <motion.span
                          className="absolute left-0 top-0 whitespace-nowrap"
                          initial={{ opacity: 0 }}
                          animate={{
                            opacity: isHovered ? 1 : 0,
                            x: isHovered ? 0 : -20,
                            scale: isHovered ? 1 : 0.9,
                            filter: isHovered ? "blur(0px)" : "blur(4px)",
                          }}
                          transition={{
                            duration: 0.5,
                            ease: "easeOut",
                            delay: isHovered ? 0.1 : 0,
                          }}
                        >
                          <span className="bg-gradient-to-r from-black to-black/90 bg-clip-text text-transparent">
                            emergent code
                          </span>
                        </motion.span>
                      </span>
                      
                      <span>beats LLM"</span>
                    </span>
                  </blockquote>
                  
                  {/* Figcaption with subtle animation */}
                  <motion.figcaption 
                    className="mt-4 text-sm md:text-base text-black/60"
                    animate={{
                      opacity: isHovered ? 0.8 : 0.6,
                    }}
                    transition={{ duration: 0.3 }}
                  >
                    Crafted, executed, and owned by real developers.
                  </motion.figcaption>
                </figure>

                {/* Features Grid */}
                <ul className="mt-10 grid grid-cols-1 sm:grid-cols-2 gap-y-4 sm:gap-y-2 sm:gap-x-8 text-center">
                  <li className="flex flex-col items-center text-center px-4 py-2 sm:px-6 sm:py-3 select-none transition-all sm:mt-0">
                    <span className="text-base md:text-lg font-medium tracking-tight text-black/85 leading-snug">
                      Smart at every step
                    </span>
                    <div className="mt-2 h-[1px] w-10 bg-gradient-to-r from-transparent via-black/15 to-transparent" />
                  </li>
                  <li className="flex flex-col items-center text-center px-4 py-2 sm:px-6 sm:py-3 select-none transition-all -mt-2 sm:mt-0">
                    <span className="text-base md:text-lg font-medium tracking-tight text-black/85 leading-snug">
                      Each function is safe
                    </span>
                    <div className="mt-2 h-[1px] w-10 bg-gradient-to-r from-transparent via-black/15 to-transparent" />
                  </li>
                  <li className="flex flex-col items-center text-center px-4 py-2 sm:px-6 sm:py-3 select-none transition-all">
                    <span className="text-base md:text-lg font-medium tracking-tight text-black/85 leading-snug">
                      Ready to execute instantly
                    </span>
                    <div className="mt-2 h-[1px] w-10 bg-gradient-to-r from-transparent via-black/15 to-transparent" />
                  </li>
                  <li className="flex flex-col items-center text-center px-4 py-2 sm:px-6 sm:py-3 select-none transition-all">
                    <span className="text-base md:text-lg font-medium tracking-tight text-black/85 leading-snug">
                      Reproductible
                    </span>
                    <div className="mt-2 h-[1px] w-10 bg-gradient-to-r from-transparent via-black/15 to-transparent" />
                  </li>
                  <li className="flex flex-col items-center text-center px-4 py-2 sm:px-6 sm:py-3 select-none transition-all sm:col-span-2 text-lg font-semibold text-black mt-6">
                    Power back to developers. Not companies.
                  </li>
                </ul>
              </div>
            </motion.div>
          </div>
        </section>
      )}
    </>
  );
}