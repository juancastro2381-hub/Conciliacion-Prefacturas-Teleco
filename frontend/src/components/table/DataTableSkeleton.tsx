import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

interface DataTableSkeletonProps {
  columnCount?: number;
  rowCount?: number;
}

export function DataTableSkeleton({
  columnCount = 5,
  rowCount = 5,
}: DataTableSkeletonProps) {
  return (
    <div className="w-full space-y-3 select-none">
      {/* Search and filter toolbar skeleton */}
      <div className="flex items-center justify-between py-4">
        <div className="flex items-center space-x-2 flex-1">
          <Skeleton className="h-8 w-[250px]" />
          <Skeleton className="h-8 w-[150px] hidden sm:block" />
          <Skeleton className="h-8 w-[150px] hidden md:block" />
        </div>
        <Skeleton className="h-8 w-[140px]" />
      </div>

      {/* Table grid skeleton */}
      <div className="rounded-md border border-border/60 overflow-hidden">
        <Table>
          <TableHeader className="bg-muted/40">
            <TableRow>
              {Array.from({ length: columnCount }).map((_, i) => (
                <TableHead key={i}>
                  <Skeleton className="h-4 w-[100px]" />
                </TableHead>
              ))}
            </TableRow>
          </TableHeader>
          <TableBody>
            {Array.from({ length: rowCount }).map((_, i) => (
              <TableRow key={i}>
                {Array.from({ length: columnCount }).map((_, j) => (
                  <TableCell key={j}>
                    <Skeleton className="h-4 w-[85%]" />
                  </TableCell>
                ))}
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>

      {/* Pagination skeleton */}
      <div className="flex flex-col sm:flex-row items-center justify-between gap-4 py-3 px-2 border-t border-border/60">
        <Skeleton className="h-4 w-[200px]" />
        <div className="flex items-center space-x-6 sm:space-x-8">
          <div className="flex items-center space-x-2">
            <Skeleton className="h-4 w-[120px] hidden sm:block" />
            <Skeleton className="h-8 w-[70px]" />
          </div>
          <Skeleton className="h-4 w-[80px]" />
          <div className="flex items-center space-x-1">
            <Skeleton className="h-8 w-8" />
            <Skeleton className="h-8 w-8" />
            <Skeleton className="h-8 w-8" />
            <Skeleton className="h-8 w-8" />
          </div>
        </div>
      </div>
    </div>
  );
}
