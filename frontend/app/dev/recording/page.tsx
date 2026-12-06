import type { Metadata } from "next";

import { RecordingScreen } from "@/components/dev/recording-screen";

export const metadata: Metadata = { title: "Dev recording · ShopEasy support" };

export default function RecordingPage() {
  return <RecordingScreen />;
}
