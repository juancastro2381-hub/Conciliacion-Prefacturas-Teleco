"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Trash2, AlertTriangle, RefreshCw } from "lucide-react";
import { getComparisonColumns } from "./comparison-columns";
import { ComparisonFilters } from "./ComparisonFilters";
import { useComparisonTableState } from "@/lib/hooks/useComparisonTableState";
import { useComparisonTable } from "@/lib/hooks/useComparisonTable";
import { useDeleteComparison } from "@/lib/hooks/useComparisons";
import { notify } from "@/lib/services/notify";
import { DataTable } from "@/components/table/DataTable";
import { DataTableEmptyState } from "@/components/table/DataTableEmptyState";
import { MESSAGES } from "@/lib/constants/messages";
import { ROUTES } from "@/lib/constants/routes";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";

export function ComparisonTable() {
  const router = useRouter();

  // 1. Manage pagination & filtering URL state via useComparisonTableState hook
  const {
    pageIndex,
    pageSize,
    providerFilter,
    statusFilter,
    searchFilter,
    searchInput,
    isFiltered,
    setSearchInput,
    setPage,
    setPageSize,
    setProvider,
    setStatus,
    resetFilters,
  } = useComparisonTableState();

  // 2. Fetch, filter, and paginate data via useComparisonTable hook
  const {
    items,
    rawItems,
    totalItems,
    pageCount,
    isLoading,
    isError,
    refetch,
  } = useComparisonTable({
    pageIndex,
    pageSize,
    providerFilter,
    statusFilter,
    searchFilter,
  });

  // Soft delete mutation
  const deleteMutation = useDeleteComparison();
  const [deleteId, setDeleteId] = useState<string | null>(null);

  // Soft delete confirm execution
  const confirmDelete = () => {
    if (!deleteId) return;

    deleteMutation.mutate(deleteId, {
      onSuccess: () => {
        notify.comparison.deleted();
        setDeleteId(null);
      },
      onError: () => {
        notify.comparison.deleteFailed();
      },
    });
  };

  if (isError) {
    return (
      <div className="flex flex-col items-center justify-center p-8 min-h-[300px] border border-border/60 rounded-lg bg-card text-center select-none animate-in fade-in duration-300">
        <AlertTriangle className="h-10 w-10 text-destructive mb-4" />
        <h3 className="text-lg font-semibold text-foreground mb-1">
          {MESSAGES.errors.common.title}
        </h3>
        <p className="text-sm text-muted-foreground max-w-sm mx-auto mb-5">
          {MESSAGES.errors.comparison.fetch_list}
        </p>
        <Button onClick={() => refetch()} className="gap-2">
          <RefreshCw className="h-4 w-4" />
          {MESSAGES.common.retry}
        </Button>
      </div>
    );
  }

  const isEmptyDb = rawItems.length === 0;

  if (!isLoading && isEmptyDb) {
    return (
      <DataTableEmptyState
        title={MESSAGES.comparison.empty.title}
        description={MESSAGES.comparison.empty.description}
        actionLabel={MESSAGES.comparison.new}
        onAction={() => router.push(ROUTES.COMPARISONS.NEW)}
      />
    );
  }

  const columns = getComparisonColumns((id) => setDeleteId(id));

  const customEmptyState = (
    <div className="flex flex-col items-center justify-center p-12 text-muted-foreground text-center select-none">
      <p className="text-base font-medium">No se encontraron comparaciones</p>
      <p className="text-sm text-muted-foreground/80 mt-1">
        Pruebe modificando los filtros de búsqueda o restableciéndolos.
      </p>
    </div>
  );

  return (
    <>
      {/* 1. Comparison Filters (rendered as children of the table card) */}
      <ComparisonFilters
        searchInput={searchInput}
        onSearchChange={setSearchInput}
        currentProvider={providerFilter}
        onProviderChange={setProvider}
        currentStatus={statusFilter}
        onStatusChange={setStatus}
        isFiltered={isFiltered}
        onReset={resetFilters}
      />

      <DataTable
        columns={columns}
        data={items}
        isLoading={isLoading}
        pageIndex={pageIndex}
        pageSize={pageSize}
        pageCount={pageCount}
        totalItems={totalItems}
        onPageChange={setPage}
        onPageSizeChange={setPageSize}
        emptyState={customEmptyState}
        onRowClick={(row) => router.push(ROUTES.COMPARISONS.DETAIL(row.id))}
      />

      {/* 3. Soft Delete Confirmation Dialog */}
      <Dialog open={deleteId !== null} onOpenChange={(open) => !open && setDeleteId(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{MESSAGES.comparison.confirmDelete.title}</DialogTitle>
            <DialogDescription>
              {MESSAGES.comparison.confirmDelete.desc}
            </DialogDescription>
          </DialogHeader>
          <DialogFooter className="mt-4 gap-2">
            <Button
              variant="outline"
              onClick={() => setDeleteId(null)}
              disabled={deleteMutation.isPending}
            >
              {MESSAGES.common.cancel}
            </Button>
            <Button
              variant="destructive"
              onClick={confirmDelete}
              disabled={deleteMutation.isPending}
              className="gap-2"
            >
              {deleteMutation.isPending ? (
                <RefreshCw className="h-4 w-4 animate-spin" />
              ) : (
                <Trash2 className="h-4 w-4" />
              )}
              {MESSAGES.common.confirm}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
