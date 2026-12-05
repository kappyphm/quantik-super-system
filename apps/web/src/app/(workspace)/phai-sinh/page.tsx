import type { Metadata } from "next";
import { DerivativesDesk } from "@/components/derivatives/desk";

export const metadata: Metadata = { title: "Phòng phái sinh" };
export default function Page() { return <DerivativesDesk />; }
