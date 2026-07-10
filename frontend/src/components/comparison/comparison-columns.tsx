import { ColumnDef } from "@tanstack/react-table";
import { MoreHorizontal, Eye, Edit2, Copy, Trash2 } from "lucide-react";
import Link from "next/link";
import { Comparison, Provider, ComparisonStatus } from "@/types/comparison";
import { PROVIDER_LABELS } from "@/types/comparison";
import { STATUS_STYLING } from "@/lib/constants/status";
import { ROUTES } from "@/lib/constants/routes";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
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
  onDelete: (id: string) => void,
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
          className="font-medium text-foreground hover:underline hover:text-primary transition-colors focus-visible:ring-1 focus-visible:ring-ring rounded"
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
        <span className="font-semibold text-muted-foreground">
          {PROVIDER_LABELS[provider] ?? provider}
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
      return <span className="font-mono">{dateStr.substring(0, 7)}</span>;
    },
  },
  {
    accessorKey: "month_current",
    header: ({ column }) => (
      <DataTableColumnHeader column={column} title="Mes Actual" />
    ),
    cell: ({ row }) => {
      const dateStr = row.original.month_current;
      return <span className="font-mono">{dateStr.substring(0, 7)}</span>;
    },
  },
  {
    accessorKey: "status",
    header: ({ column }) => (
      <DataTableColumnHeader column={column} title="Estado" />
    ),
    cell: ({ row }) => {
      const status = row.original.status;
      const styling = STATUS_STYLING[status];
      return (
        <Badge variant="outline" className={styling.badgeClass}>
          {styling.label}
        </Badge>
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
        <span className="text-muted-foreground">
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
          <DropdownMenuContent align="end" className="w-40 select-none">
            {permissions.canView && (
              <DropdownMenuItem
                render={
                  <Link
                    href={ROUTES.COMPARISONS.DETAIL(item.id)}
                    className="flex items-center gap-2 cursor-pointer"
                  />
                }
              >
                <Eye className="h-3.5 w-3.5 text-muted-foreground/75" />
                <span>Ver detalle</span>
              </DropdownMenuItem>
            )}
            {permissions.canEdit && (
              <DropdownMenuItem className="flex items-center gap-2">
                <Edit2 className="h-3.5 w-3.5 text-muted-foreground/45" />
                <span>Editar</span>
              </DropdownMenuItem>
            )}
            {permissions.canDuplicate && (
              <DropdownMenuItem className="flex items-center gap-2">
                <Copy className="h-3.5 w-3.5 text-muted-foreground/45" />
                <span>Duplicar</span>
              </DropdownMenuItem>
            )}
            {permissions.canDelete && (
              <>
                <DropdownMenuSeparator />
                <DropdownMenuItem
                  variant="destructive"
                  className="flex items-center gap-2 cursor-pointer"
                  onClick={() => onDelete(item.id)}
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  <span>Eliminar</span>
                </DropdownMenuItem>
              </>
            )}
          </DropdownMenuContent>
        </DropdownMenu>
      );
    },
  },
];
