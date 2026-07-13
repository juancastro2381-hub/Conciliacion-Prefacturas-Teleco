import React from "react";
import { X } from "lucide-react";
import { cn } from "@/lib/utils";

interface EnterprisePanelProps {
  title: string;
  children: React.ReactNode;
  isOpen: boolean;
  onClose?: () => void;
  className?: string;
}

export function EnterprisePanel({
  title,
  children,
  isOpen,
  onClose,
  className
}: EnterprisePanelProps) {
  if (!isOpen) return null;

  return (
    <div
      className={cn(
        "w-80 border border-border/70 bg-card rounded-xl p-5 shadow-xs flex flex-col h-full animate-in slide-in-from-right duration-250 select-none",
        className
      )}
    >
      <div className="flex justify-between items-center pb-3 border-b border-border/40 mb-4">
        <h3 className="text-h3 font-bold text-foreground">{title}</h3>
        {onClose && (
          <button
            onClick={onClose}
            className="hover:bg-muted p-1.5 rounded-lg text-muted-foreground hover:text-foreground transition-colors"
          >
            <X className="h-4 w-4" />
          </button>
        )}
      </div>
      <div className="flex-1 overflow-y-auto space-y-4 text-body">
        {children}
      </div>
    </div>
  );
}
