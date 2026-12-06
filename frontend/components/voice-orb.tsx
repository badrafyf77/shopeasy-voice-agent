"use client";

import { useEffect, useRef } from "react";

import { cn } from "@/lib/utils";

export type OrbMode = "idle" | "connecting" | "listening" | "thinking" | "speaking";

const LABEL: Record<OrbMode, string> = {
  idle: "Ready",
  connecting: "Connecting…",
  listening: "Listening",
  thinking: "Checking…",
  speaking: "Sara is speaking",
};

/** The call's voice orb: teal while listening (grows with your voice), saffron while Sara speaks. */
export function VoiceOrb({ mode, levels }: { mode: OrbMode; levels: () => { mic: number; sara: number } }) {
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
    <div className="flex flex-col items-center gap-4">
      <div
        ref={orb}
        role="img"
        aria-label={LABEL[mode]}
        data-mode={mode}
        className={cn(
          "relative size-40 rounded-full transition-colors duration-500 [--level:0]",
          "scale-[calc(1+var(--level)*0.35)]",
          mode === "speaking"
            ? "bg-[radial-gradient(circle_at_35%_30%,var(--color-saffron),oklch(0.65_0.16_55))] shadow-[0_0_60px_-10px_var(--color-saffron)]"
            : "bg-[radial-gradient(circle_at_35%_30%,oklch(0.78_0.1_185),var(--color-primary))] shadow-[0_0_60px_-15px_var(--color-primary)]",
          mode === "idle" && "opacity-60 grayscale-[0.4]",
        )}
      >
        {(mode === "thinking" || mode === "connecting") && (
          <span className="absolute inset-[-10px] animate-spin rounded-full border-4 border-transparent border-t-saffron [animation-duration:1.4s]" />
        )}
        {mode === "listening" && (
          <span className="absolute inset-0 animate-ping rounded-full bg-primary/20 [animation-duration:2.4s]" />
        )}
      </div>
      <p className="text-sm font-medium text-muted-foreground" aria-live="polite">
        {LABEL[mode]}
      </p>
    </div>
  );
}
