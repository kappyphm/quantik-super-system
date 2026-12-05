import { Suspense } from "react";
import { Shell } from "@/components/shell";
import { SampleFlag } from "@/components/preferences";
import { sampleMode } from "@/lib/sample-mode";

async function SampleScope() {
  return <SampleFlag value={await sampleMode()}/>;
}
export default function WorkspaceLayout({ children }: { children: React.ReactNode }) {
  return <Suspense fallback={null}><Shell>{children}<Suspense fallback={null}><SampleScope/></Suspense></Shell></Suspense>;
}
