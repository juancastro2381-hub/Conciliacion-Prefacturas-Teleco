/**
 * messages — Mensajes y notificaciones estructurados por dominios funcionales.
 */

export const MESSAGES = {
  errors: {
    comparison: {
      fetch_list: "Error al cargar el listado de comparaciones.",
      fetch_detail: "Error al cargar los detalles de la comparación.",
      create_fail: "No se pudo crear la comparación.",
      delete_fail: "Ocurrió un error al intentar eliminar la comparación.",
    },
    common: {
      title: "Ocurrió un error",
      generic: "Ha ocurrido un error inesperado. Inténtelo de nuevo.",
    },
  },
  validation: {
    required: "Este campo es obligatorio.",
    minLength: (min: number) => `Debe tener al menos ${min} caracteres.`,
    invalidPeriod:
      "El período debe corresponder a meses calendario consecutivos (Día 1) y no puede ser futuro.",
    futurePeriod: "No se permiten períodos futuros.",
    invalidDay: "La fecha del período debe corresponder al día 1 del mes.",
    nonConsecutive:
      "El mes anterior debe corresponder exactamente al mes inmediatamente previo al mes actual.",
  },
  comparison: {
    new: "Nueva Comparación",
    success: {
      create: "Comparación creada exitosamente.",
      delete: "La comparación ha sido eliminada.",
    },
    confirmDelete: {
      title: "¿Está seguro de eliminar esta comparación?",
      desc: "Esta acción marcará el registro como eliminado. No se perderán los archivos asociados pero no aparecerá en el histórico.",
    },
    empty: {
      title: "No hay comparaciones",
      description: "Crea una nueva comparación para comenzar a analizar prefacturas.",
    },
  },
  common: {
    confirm: "Confirmar",
    cancel: "Cancelar",
    retry: "Reintentar",
    loading: "Cargando...",
  },
} as const;
