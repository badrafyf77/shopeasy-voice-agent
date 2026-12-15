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
      dir={lang === "ary" || lang === "ar" ? "rtl" : "ltr"}
      lang={lang}
      className="flex w-fit max-w-full items-center gap-3 rounded-2xl bg-card px-4 py-2.5 text-sm shadow-sm"
    >
      <span aria-hidden="true" className="flex gap-1">
        <span className="size-1.5 rounded-full bg-primary motion-safe:animate-pulse" />
        <span className="size-1.5 rounded-full bg-primary motion-safe:animate-pulse [animation-delay:150ms]" />
        <span className="size-1.5 rounded-full bg-primary motion-safe:animate-pulse [animation-delay:300ms]" />
      </span>
      <div>
        <p className="font-medium text-primary">{copy.working}</p>
        <p className="text-muted-foreground">{copy[progress.stage] ?? copy.checking}</p>
      </div>
    </div>
  );
}
