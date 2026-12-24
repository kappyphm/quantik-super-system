"use client";

import { useEffect } from "react";
import { PageErrorView } from "@/components/page-problem";

export default function PageError({ error, retry }: { error: unknown; retry: () => void }) {
  useEffect(() => {
    console.error(error);
  }, [error]);
  return <PageErrorView onRetry={retry} />;
}
