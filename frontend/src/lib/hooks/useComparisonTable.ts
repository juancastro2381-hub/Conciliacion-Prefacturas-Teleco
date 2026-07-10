"use client";

import { useComparisons } from "./useComparisons";
import { Comparison } from "@/types/comparison";

interface UseComparisonTableProps {
  pageIndex: number;
  pageSize: number;
  providerFilter: string;
  statusFilter: string;
  searchFilter: string;
}

/**
 * useComparisonTable — Hook de negocio para consultar, filtrar y paginar del lado
 * del cliente las comparaciones cargadas de la API.
 */
export function useComparisonTable({
  pageIndex,
  pageSize,
  providerFilter,
  statusFilter,
  searchFilter,
}: UseComparisonTableProps) {
  // Fetch up to 1000 items to support client-side filtering and sorting
  const { data, isLoading, isError, refetch } = useComparisons(1, 1000);

  const rawItems = data?.items ?? [];

  // Apply filters
  const filteredItems = rawItems.filter((item) => {
    const matchesSearch = searchFilter
      ? item.name.toLowerCase().includes(searchFilter.toLowerCase())
      : true;
    const matchesProvider =
      providerFilter && providerFilter !== "all"
        ? item.provider === providerFilter
        : true;
    const matchesStatus =
      statusFilter && statusFilter !== "all"
        ? item.status === statusFilter
        : true;
    return matchesSearch && matchesProvider && matchesStatus;
  });

  // Calculate pagination
  const totalItems = filteredItems.length;
  const pageCount = Math.ceil(totalItems / pageSize) || 1;
  const paginatedItems = filteredItems.slice(
    (pageIndex - 1) * pageSize,
    pageIndex * pageSize
  );

  return {
    items: paginatedItems,
    rawItems,
    totalItems,
    pageCount,
    isLoading,
    isError,
    refetch,
  };
}
