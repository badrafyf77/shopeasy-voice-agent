"use client";

import type { WorkProgress, WorkStage } from "@/lib/call-state";

const labels: Record<string, { working: string; lang: string } & Record<WorkStage, string>> = {
  darija: {
    lang: "ary",
    working: "سارة كتشوف الطلب ديالك",
    checking: "كنراجع التفاصيل…",
    order: "كنشوف الكوموند ديالك…",
    return_or_refund: "كنراجع تفاصيل الترجيع والتعويض…",
    policy: "كنشوف الشروط…",
    product: "كنراجع معلومات البرودوي…",
    refund: "كنراجع تفاصيل التعويض…",
    delayed: "باقي كنشوف، خذات شوية ديال الوقت…",
  },
  fr: {
    lang: "fr",
    working: "Sara traite votre demande",
    checking: "Vérification des détails…",
    order: "Vérification de votre commande…",
    return_or_refund: "Vérification du retour ou du remboursement…",
    policy: "Vérification des conditions…",
    product: "Vérification des informations produit…",
    refund: "Vérification du remboursement…",
    delayed: "La vérification prend un peu plus de temps…",
  },
  en: {
    lang: "en",
    working: "Sara is working",
    checking: "Checking the details…",
    order: "Checking your order…",
    return_or_refund: "Checking return and refund details…",
    policy: "Checking the policy…",
    product: "Checking product details…",
    refund: "Checking the refund details…",
    delayed: "Still checking. This is taking a little longer…",
  },
  msa: {
    lang: "ar",
    working: "سارة تراجع طلبك",
    checking: "جارٍ التحقق من التفاصيل…",
    order: "جارٍ التحقق من طلبك…",
    return_or_refund: "جارٍ التحقق من الإرجاع أو الاسترداد…",
    policy: "جارٍ التحقق من الشروط…",
    product: "جارٍ التحقق من معلومات المنتج…",
    refund: "جارٍ التحقق من تفاصيل الاسترداد…",
    delayed: "يستغرق التحقق وقتًا أطول قليلًا…",
  },
};

export function WorkingIndicator({ progress }: { progress: WorkProgress }) {
  const copy = labels[progress.language] ?? labels.en;
  const { lang } = copy;
  return (
    <div
      data-testid="sara-working"
      role="status"
      aria-atomic="true"
      dir={lang === "ary" || lang === "ar" ? "rtl" : "ltr"}
      lang={lang}
      className="flex w-full max-w-lg items-center gap-4 rounded-2xl border border-primary/20 bg-card px-5 py-4 shadow-sm"
    >
      <span aria-hidden="true" className="flex shrink-0 gap-1.5">
        <span className="size-2.5 rounded-full bg-primary motion-safe:animate-pulse" />
        <span className="size-2.5 rounded-full bg-primary motion-safe:animate-pulse [animation-delay:150ms]" />
        <span className="size-2.5 rounded-full bg-primary motion-safe:animate-pulse [animation-delay:300ms]" />
      </span>
      <div className="min-w-0 space-y-1 [overflow-wrap:anywhere]">
        <p className="text-lg font-semibold text-primary sm:text-xl">
          <bdi>{progress.topic || copy.working}</bdi>
        </p>
        <p className="text-base text-foreground/80">{copy[progress.stage] ?? copy.checking}</p>
      </div>
    </div>
  );
}
