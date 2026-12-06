import type { Metadata } from "next";

import { CallScreen } from "@/components/call/call-screen";

export const metadata: Metadata = { title: "Call · ShopEasy support" };

export default function CallPage() {
  return <CallScreen />;
}
