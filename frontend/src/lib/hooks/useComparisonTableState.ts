"use client";

import { useEffect, useState } from "react";
import { useRouter, usePathname, useSearchParams } from "next/navigation";
import { CONFIG } from "@/lib/config";

/**
 * useComparisonTableState — Hook personalizado para gestionar el estado de los filtros,
 * búsqueda y paginación de la tabla de comparaciones sincronizado con la URL.
 */
export function useComparisonTableState() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();

  // Read URL values
  const pageIndex = Number(searchParams.get("page") ?? "1");
  const pageSize = Number(searchParams.get("size") ?? String(CONFIG.pagination.defaultPageSize));
  const providerFilter = searchParams.get("provider") ?? "all";
  const statusFilter = searchParams.get("status") ?? "all";
  const searchFilter = searchParams.get("search") ?? "";

  // Local state for debounced search input
  const [searchInput, setSearchInput] = useState(searchFilter);

  // Synchronize local search input with URL search param changes
  useEffect(() => {
    setSearchInput(searchFilter);
  }, [searchFilter]);

  // General URL update helper
  const updateUrlParams = (paramsToUpdate: Record<string, string | null>) => {
    const nextParams = new URLSearchParams(searchParams.toString());

    Object.entries(paramsToUpdate).forEach(([key, value]) => {
      if (value === null || value === "all" || value === "") {
        nextParams.delete(key);
      } else {
        nextParams.set(key, value);
      }
    });

    // Reset pagination to page 1 upon filtering changes unless explicitly updating pagination
    if (!("page" in paramsToUpdate) && !("size" in paramsToUpdate)) {
      nextParams.set("page", "1");
    }

    router.push(`${pathname}?${nextParams.toString()}`);
  };

  // Debounced URL updates for search input
  useEffect(() => {
    const timer = setTimeout(() => {
      if (searchInput !== searchFilter) {
        updateUrlParams({ search: searchInput });
      }
    }, CONFIG.ui.searchDebounceTime);

    return () => clearTimeout(timer);
  }, [searchInput]);

  const setPage = (page: number) => {
    updateUrlParams({ page: String(page) });
  };

  const setPageSize = (size: number) => {
    updateUrlParams({ size: String(size), page: "1" });
  };

  const setProvider = (provider: string | null) => {
    updateUrlParams({ provider });
  };

  const setStatus = (status: string | null) => {
    updateUrlParams({ status });
  };

  const resetFilters = () => {
    setSearchInput("");
    router.push(pathname);
  };

  const isFiltered = searchFilter !== "" || providerFilter !== "all" || statusFilter !== "all";

  return {
    // States
    pageIndex,
    pageSize,
    providerFilter,
    statusFilter,
    searchFilter,
    searchInput,
    isFiltered,
    // Setters
    setSearchInput,
    setPage,
    setPageSize,
    setProvider,
    setStatus,
    resetFilters,
  };
}
