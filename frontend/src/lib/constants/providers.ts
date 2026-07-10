import { Provider } from "@/types/comparison";

/**
 * providers — Constantes y mapeos de proveedores de telecomunicaciones.
 */

export const PROVIDERS = [
  { value: Provider.CLARO_FIJO, label: "Claro Fijo" },
  { value: Provider.CW, label: "CW" },
  { value: Provider.MOVISTAR_FIJO, label: "Movistar Fijo" },
  { value: Provider.UFINET, label: "Ufinet" },
] as const;
