import { Skeleton } from "@/components/ui/skeleton";
import { Card, CardContent } from "@/components/ui/card";

export function ComparisonDetailSkeleton() {
  return (
    <div className="space-y-6 max-w-6xl mx-auto select-none">
      {/* Header Skeleton */}
      <div className="space-y-3 pb-5 border-b border-border/40">
        <Skeleton className="h-4 w-28" />
        <div className="flex items-center gap-3">
          <Skeleton className="h-8 w-64" />
          <Skeleton className="h-6 w-24 rounded-full" />
        </div>
        <Skeleton className="h-3 w-40" />
      </div>

      {/* Grid Layout Skeleton */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Main Column */}
        <div className="lg:col-span-2 space-y-6">
          {/* Timeline Skeleton */}
          <Card className="border border-border/40">
            <CardContent className="p-6 space-y-6">
              <Skeleton className="h-5 w-40" />
              <div className="space-y-2">
                <Skeleton className="h-2 w-full" />
              </div>
              <div className="space-y-4 pt-2 pl-3">
                {[1, 2, 3].map((i) => (
                  <div key={i} className="flex gap-4">
                    <Skeleton className="h-6 w-6 rounded-full shrink-0" />
                    <div className="flex-1 space-y-2">
                      <Skeleton className="h-4 w-32" />
                      <Skeleton className="h-3 w-48" />
                    </div>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>

          {/* Results Preview Skeleton */}
          <Card className="border border-border/40">
            <CardContent className="p-6 space-y-4">
              <Skeleton className="h-5 w-48" />
              <Skeleton className="h-3 w-full" />
              <Skeleton className="h-3 w-2/3" />
            </CardContent>
          </Card>
        </div>

        {/* Sidebar Column */}
        <div className="space-y-6">
          {/* Metadata Card Skeleton */}
          <Card className="border border-border/40">
            <CardContent className="p-6 space-y-4">
              <Skeleton className="h-5 w-32" />
              <div className="space-y-3 pt-2">
                {[1, 2, 3, 4].map((i) => (
                  <div key={i} className="flex justify-between">
                    <Skeleton className="h-4 w-20" />
                    <Skeleton className="h-4 w-24" />
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>

          {/* Files Card Skeleton */}
          <Card className="border border-border/40">
            <CardContent className="p-6 space-y-4">
              <Skeleton className="h-5 w-36" />
              <div className="space-y-3 pt-2">
                {[1, 2].map((i) => (
                  <div key={i} className="flex gap-3 p-2 border border-dashed rounded-lg">
                    <Skeleton className="h-8 w-8 rounded shrink-0" />
                    <div className="flex-1 space-y-2">
                      <Skeleton className="h-4 w-32" />
                      <Skeleton className="h-3 w-24" />
                    </div>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
