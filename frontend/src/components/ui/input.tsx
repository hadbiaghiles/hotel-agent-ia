import * as React from "react";
import { cn } from "@/lib/utils";

const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(
  ({ className, type, ...props }, ref) => (
    <input
      type={type}
      ref={ref}
      className={cn(
        "flex h-10 w-full rounded-xl border border-[#E9E0CF] bg-white px-3 py-2 text-sm text-[#2B2620] placeholder:text-[#A89B87] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#A8853F] disabled:opacity-50",
        className
      )}
      {...props}
    />
  )
);
Input.displayName = "Input";
export { Input };
