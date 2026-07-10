import { redirect } from "next/navigation";

/**
 * Página raíz — Redirige automáticamente a /comparisons.
 */
export default function HomePage() {
  redirect("/comparisons");
}
