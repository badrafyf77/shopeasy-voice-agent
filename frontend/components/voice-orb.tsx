"use client";

import { useEffect, useRef } from "react";

import { cn } from "@/lib/utils";

export type OrbMode = "idle" | "connecting" | "listening" | "thinking" | "speaking";

/** The call's voice orb: teal while listening (grows with your voice), saffron while Sara speaks. Decoration:
 * the words beside it say the same. */
export function VoiceOrb({ mode, levels, small }: { mode: OrbMode; levels: () => { mic: number; sara: number }; small?: boolean }) {
  const orb = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let frame = 0;
    let smooth = 0;
    const tick = () => {
      const { mic, sara } = levels();
      const level = mode === "speaking" ? sara : mode === "listening" ? mic : 0;
      smooth = smooth * 0.8 + level * 0.2;
      orb.current?.style.setProperty("--level", smooth.toFixed(3));
      frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [mode, levels]);

  return (
    <div
      ref={orb}
      aria-hidden
      data-mode={mode}
      className={cn(
        "relative shrink-0 rounded-full transition-colors duration-500 [--level:0]",
        "scale-[calc(1+var(--level)*0.35)]",
        small ? "size-11" : "size-36",
        mode === "speaking"
          ? "bg-[radial-gradient(circle_at_35%_30%,var(--color-saffron),oklch(0.65_0.16_55))] shadow-[0_0_60px_-10px_var(--color-saffron)]"
          : "bg-[radial-gradient(circle_at_35%_30%,oklch(0.78_0.1_185),var(--color-primary))] shadow-[0_0_60px_-15px_var(--color-primary)]",
      )}
    >
      {(mode === "thinking" || mode === "connecting") && (
        <span
          className={cn(
            "absolute animate-spin rounded-full border-transparent border-t-saffron [animation-duration:1.4s]",
            small ? "-inset-1 border-2" : "-inset-2.5 border-4",
          )}
        />
      )}
      {mode === "listening" && (
        <span className="absolute inset-0 rounded-full bg-primary/20 [animation-duration:2.4s] motion-safe:animate-ping" />
      )}
    </div>
  );
}
