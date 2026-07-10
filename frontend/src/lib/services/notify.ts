import { toast } from "sonner";
import { MESSAGES } from "@/lib/constants/messages";

/**
 * notify — Servicio centralizado de notificaciones Toast para la aplicación.
 */
export const notify = {
  success: (message: string) => {
    toast.success(message);
  },
  error: (message: string) => {
    toast.error(message);
  },
  info: (message: string) => {
    toast.info(message);
  },
  warning: (message: string) => {
    toast.warning(message);
  },
  comparison: {
    created: () => {
      toast.success(MESSAGES.comparison.success.create);
    },
    deleted: () => {
      toast.success(MESSAGES.comparison.success.delete);
    },
    deleteFailed: () => {
      toast.error(MESSAGES.errors.comparison.delete_fail);
    },
    createFailed: () => {
      toast.error(MESSAGES.errors.comparison.create_fail);
    },
  },
};
