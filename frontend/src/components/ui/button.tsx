import * as React from "react";
import { cn } from "@/lib/utils";

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "default" | "outline" | "ghost" | "secondary";
  size?: "sm" | "md" | "lg" | "icon";
}

const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant = "default", size = "md", ...props }, ref) => (
    <button
      ref={ref}
      className={cn(
        "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-xl text-sm font-medium transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#A8853F] disabled:pointer-events-none disabled:opacity-50 active:scale-[.98]",
        variant === "default" && "bg-[#A8853F] text-white shadow-lg shadow-[#A8853F]/25 hover:bg-[#8C6D2F]",
        variant === "outline" && "border border-[#E9E0CF] bg-white hover:bg-[#F6EEDC] text-[#2B2620]",
        variant === "ghost" && "hover:bg-[#F6EEDC] text-[#2B2620]",
        variant === "secondary" && "bg-[#F6EEDC] text-[#2B2620] hover:bg-[#EFE6CF]",
        size === "sm" && "h-8 px-3 text-xs",
        size === "md" && "h-10 px-4",
        size === "lg" && "h-12 px-6 text-base",
        size === "icon" && "h-10 w-10",
        className
      )}
      {...props}
    />
  )
);
Button.displayName = "Button";
export { Button };
