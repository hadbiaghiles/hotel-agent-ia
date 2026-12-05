import * as React from "react";
import { cn } from "@/lib/utils";

export function Badge({ className, variant = "default", ...props }: React.HTMLAttributes<HTMLSpanElement> & { variant?: "default" | "success" | "warning" | "danger" | "info" | "outline" }) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium",
        variant === "default" && "bg-[#F6EEDC] text-[#8C6D2F] ring-1 ring-[#A8853F]/40",
        variant === "success" && "bg-emerald-600/10 text-emerald-700 ring-1 ring-emerald-600/30",
        variant === "warning" && "bg-amber-600/10 text-amber-700 ring-1 ring-amber-600/30",
        variant === "danger" && "bg-red-600/10 text-red-700 ring-1 ring-red-600/30",
        variant === "info" && "bg-[#F6EEDC] text-[#8C6D2F] ring-1 ring-[#A8853F]/40",
        variant === "outline" && "bg-white text-[#6B6156] ring-1 ring-[#E9E0CF]",
        className
      )}
      {...props}
    />
  );
}
