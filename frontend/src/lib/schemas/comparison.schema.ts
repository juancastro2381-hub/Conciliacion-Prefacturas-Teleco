import * as z from "zod";
import { Provider } from "@/types/comparison";
import { MESSAGES } from "@/lib/constants/messages";
import {
  isConsecutivePeriod,
  isFuturePeriodIso,
  isValidFirstOfMonthIso,
} from "../periodGovernance";

/**
 * comparisonSchema — Esquema de validación Zod unificado para creación de comparaciones.
 * Alineado estrictamente con backend/src/domain/services/period_governance.py.
 */
export const comparisonSchema = z
  .object({
    name: z
      .string()
      .trim()
      .min(1, { message: MESSAGES.validation.required })
      .min(3, { message: MESSAGES.validation.minLength(3) })
      .max(150, { message: "El nombre no puede exceder 150 caracteres." }),
    provider: z.nativeEnum(Provider, {
      message: MESSAGES.validation.required,
    }),
    month_previous: z
      .string()
      .min(1, { message: MESSAGES.validation.required })
      .refine((v) => isValidFirstOfMonthIso(v), {
        message: MESSAGES.validation.invalidDay,
      }),
    month_current: z
      .string()
      .min(1, { message: MESSAGES.validation.required })
      .refine((v) => isValidFirstOfMonthIso(v), {
        message: MESSAGES.validation.invalidDay,
      })
      .refine((v) => !isFuturePeriodIso(v), {
        message: MESSAGES.validation.futurePeriod,
      }),
  })
  .refine(
    (data) => isConsecutivePeriod(data.month_previous, data.month_current),
    {
      message: MESSAGES.validation.nonConsecutive,
      path: ["month_current"],
    }
  );

export type ComparisonFormValues = z.infer<typeof comparisonSchema>;
