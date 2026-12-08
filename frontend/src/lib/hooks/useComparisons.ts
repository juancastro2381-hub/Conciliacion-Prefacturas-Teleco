"use client";

/**
 * useComparisons — Hooks TanStack Query para comparaciones.
 * Fase 1: Solo estructura con query keys. Lógica completa en Fase 2.
 */

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ComparisonService } from "@/lib/services/comparison.service";
import { comparisonKeys } from "@/lib/constants/queryKeys";
import { CreateComparisonRequest } from "@/types/comparison";

// ============================================================
// Hooks
// ============================================================

export function useComparisons(page = 1, size = 20, includeResults = true) {
  return useQuery({
    queryKey: comparisonKeys.list({ page, size, includeResults }),
    queryFn: () => ComparisonService.getComparisons(page, size, includeResults),
  });
}

export function useDashboardSummary() {
  return useQuery({
    queryKey: comparisonKeys.stats(),
    queryFn: () => ComparisonService.getDashboardSummary(),
  });
}

export function useComparison(id: string) {
  return useQuery({
    queryKey: comparisonKeys.detail(id),
    queryFn: () => ComparisonService.getComparisonById(id),
    enabled: Boolean(id),
  });
}

export function useCreateComparison() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (data: CreateComparisonRequest) => ComparisonService.createComparison(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: comparisonKeys.all() });
    },
  });
}

export function useDeleteComparison() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => ComparisonService.deleteComparison(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: comparisonKeys.all() });
    },
  });
}
