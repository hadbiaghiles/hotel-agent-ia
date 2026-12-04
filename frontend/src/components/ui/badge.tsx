import * as React from "react";
import { cn } from "@/lib/utils";

export function Badge({ className, variant = "default", ...props }: React.HTMLAttributes<HTMLSpanElement> & { variant?: "default" | "success" | "warning" | "danger" | "info" | "outline" }) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium",
        variant === "default" && "bg-violet-500/15 text-violet-300 ring-1 ring-violet-500/30",
        variant === "success" && "bg-emerald-500/15 text-emerald-300 ring-1 ring-emerald-500/30",
        variant === "warning" && "bg-amber-500/15 text-amber-300 ring-1 ring-amber-500/30",
        variant === "danger" && "bg-rose-500/15 text-rose-300 ring-1 ring-rose-500/30",
        variant === "info" && "bg-sky-500/15 text-sky-300 ring-1 ring-sky-500/30",
        variant === "outline" && "bg-white/5 text-slate-300 ring-1 ring-white/15",
        className
      )}
      {...props}
    />
  );
}
