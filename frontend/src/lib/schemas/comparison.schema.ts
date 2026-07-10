import * as z from "zod";
import { Provider } from "@/types/comparison";
import { MESSAGES } from "@/lib/constants/messages";

/**
 * comparisonSchema — Esquema de validación Zod reutilizable para creación y edición de comparaciones.
 */
export const comparisonSchema = z
  .object({
    name: z
      .string()
      .min(1, { message: MESSAGES.validation.required })
      .min(3, { message: MESSAGES.validation.minLength(3) }),
    provider: z.nativeEnum(Provider, {
      message: MESSAGES.validation.required,
    }),
    month_previous: z
      .string()
      .min(1, { message: MESSAGES.validation.required }),
    month_current: z
      .string()
      .min(1, { message: MESSAGES.validation.required }),
  })
  .refine((data) => data.month_previous < data.month_current, {
    message: MESSAGES.validation.invalidPeriod,
    path: ["month_current"],
  });

export type ComparisonFormValues = z.infer<typeof comparisonSchema>;
