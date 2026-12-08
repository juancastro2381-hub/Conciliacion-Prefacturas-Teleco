import { ColumnDef } from "@tanstack/react-table";
import { MoreHorizontal, Eye, Edit2, Copy, Trash2, Lock } from "lucide-react";
import Link from "next/link";
import { Comparison, Provider, ComparisonStatus } from "@/types/comparison";
import { STATUS_STYLING } from "@/lib/constants/status";
import { ROUTES } from "@/lib/constants/routes";
import { Button } from "@/components/ui/button";
import { EnterpriseBadge } from "@/components/ui/enterprise/EnterpriseBadge";
import { getProviderLabel, formatMonthYear } from "@/lib/formatters";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
  DropdownMenuSeparator,
} from "@/components/ui/dropdown-menu";
import { DataTableColumnHeader } from "@/components/table/DataTableColumnHeader";

/**
 * Función generadora de definición de columnas para Comparación.
 * Permite inyectar callbacks para acciones como eliminación (Soft Delete).
 */
export interface ActionsPermissions {
  canView?: boolean;
  canEdit?: boolean;
  canDuplicate?: boolean;
  canDelete?: boolean;
}

export const getComparisonColumns = (
  onDelete: (item: Comparison) => void,
  permissions: ActionsPermissions = {
    canView: true,
    canEdit: false,
    canDuplicate: false,
    canDelete: true,
  }
): ColumnDef<Comparison>[] => [
  {
    accessorKey: "name",
    header: ({ column }) => (
      <DataTableColumnHeader column={column} title="Nombre" />
    ),
    cell: ({ row }) => {
      const id = row.original.id;
      const name = row.original.name;
      return (
        <Link
          href={ROUTES.COMPARISONS.DETAIL(id)}
          className="text-body font-bold text-foreground hover:underline hover:text-primary transition-colors focus-visible:ring-1 focus-visible:ring-ring rounded"
          aria-label={`Ver detalles de comparación ${name}`}
        >
          {name}
        </Link>
      );
    },
  },
  {
    accessorKey: "provider",
    header: ({ column }) => (
      <DataTableColumnHeader column={column} title="Proveedor" />
    ),
    cell: ({ row }) => {
      const provider = row.original.provider;
      return (
        <span className="text-body font-bold text-muted-foreground">
          {getProviderLabel(provider)}
        </span>
      );
    },
  },
  {
    accessorKey: "month_previous",
    header: ({ column }) => (
      <DataTableColumnHeader column={column} title="Mes Anterior" />
    ),
    cell: ({ row }) => {
      const dateStr = row.original.month_previous;
      return <span className="text-body-sm font-bold text-muted-foreground">{formatMonthYear(dateStr)}</span>;
    },
  },
  {
    accessorKey: "month_current",
    header: ({ column }) => (
      <DataTableColumnHeader column={column} title="Mes Actual" />
    ),
    cell: ({ row }) => {
      const dateStr = row.original.month_current;
      return <span className="text-body-sm font-bold text-muted-foreground">{formatMonthYear(dateStr)}</span>;
    },
  },
  {
    accessorKey: "status",
    header: ({ column }) => (
      <DataTableColumnHeader column={column} title="Estado" />
    ),
    cell: ({ row }) => {
      const status = row.original.status;
      return (
        <EnterpriseBadge status={status} />
      );
    },
  },
  {
    accessorKey: "created_at",
    header: ({ column }) => (
      <DataTableColumnHeader column={column} title="Creación" />
    ),
    cell: ({ row }) => {
      const date = new Date(row.original.created_at);
      return (
        <span className="text-body-sm text-muted-foreground font-semibold">
          {date.toLocaleDateString("es-ES", {
            year: "numeric",
            month: "short",
            day: "numeric",
          })}
        </span>
      );
    },
  },
  {
    id: "actions",
    cell: ({ row }) => {
      const item = row.original;
      return (
        <DropdownMenu>
          <DropdownMenuTrigger
            render={
              <Button
                variant="ghost"
                className="h-8 w-8 p-0 hover:bg-muted focus-visible:ring-1 focus-visible:ring-ring"
                aria-label="Abrir menú de acciones"
              />
            }
          >
            <MoreHorizontal className="h-4 w-4" />
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-40 select-none text-body-sm">
            {permissions.canView && (
              <DropdownMenuItem
                render={
                  <Link
                    href={ROUTES.COMPARISONS.DETAIL(item.id)}
                    className="flex items-center gap-2 cursor-pointer text-body-sm font-semibold text-foreground"
                  />
                }
              >
                <Eye className="h-3.5 w-3.5 text-muted-foreground/75" />
                <span>Ver detalle</span>
              </DropdownMenuItem>
            )}
            {permissions.canEdit && (
              <DropdownMenuItem className="flex items-center gap-2 text-body-sm font-semibold text-foreground">
                <Edit2 className="h-3.5 w-3.5 text-muted-foreground/45" />
                <span>Editar</span>
              </DropdownMenuItem>
            )}
            {permissions.canDuplicate && (
              <DropdownMenuItem className="flex items-center gap-2 text-body-sm font-semibold text-foreground">
                <Copy className="h-3.5 w-3.5 text-muted-foreground/45" />
                <span>Duplicar</span>
              </DropdownMenuItem>
            )}
            {permissions.canDelete && (
              <>
                <DropdownMenuSeparator />
                {item.status === ComparisonStatus.COMPLETADA ||
                item.status === ComparisonStatus.PROCESANDO ? (
                  <DropdownMenuItem
                    disabled
                    className="flex items-center gap-2 text-body-sm text-muted-foreground"
                  >
                    <Lock className="h-3.5 w-3.5" />
                    <span>Histórico inmutable</span>
                  </DropdownMenuItem>
                ) : (
                  <DropdownMenuItem
                    variant="destructive"
                    className="flex items-center gap-2 cursor-pointer text-body-sm font-bold"
                    onClick={() => onDelete(item)}
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    <span>Eliminar</span>
                  </DropdownMenuItem>
                )}
              </>
            )}
          </DropdownMenuContent>
        </DropdownMenu>
      );
    },
  },
];
