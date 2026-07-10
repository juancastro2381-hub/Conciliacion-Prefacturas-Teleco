import { Skeleton } from "@/components/ui/skeleton";
import { Card, CardContent, CardFooter, CardHeader } from "@/components/ui/card";

export function ComparisonCardSkeleton() {
  return (
    <Card className="w-full border border-border/60">
      <CardHeader className="flex flex-row items-center justify-between pb-2 space-y-0">
        <Skeleton className="h-5 w-[150px]" />
        <Skeleton className="h-6 w-[80px]" />
      </CardHeader>
      <CardContent className="space-y-4">
        {/* Metric info */}
        <div className="space-y-2">
          <Skeleton className="h-8 w-[120px]" />
          <Skeleton className="h-4 w-[200px]" />
        </div>
        
        {/* Additional info */}
        <div className="flex gap-4 pt-2">
          <Skeleton className="h-4 w-[80px]" />
          <Skeleton className="h-4 w-[80px]" />
        </div>
      </CardContent>
      <CardFooter className="flex justify-end gap-2 border-t border-border/50 pt-4">
        <Skeleton className="h-8 w-[80px]" />
        <Skeleton className="h-8 w-[100px]" />
      </CardFooter>
    </Card>
  );
}
