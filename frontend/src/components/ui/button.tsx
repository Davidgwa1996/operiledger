import { forwardRef, type ButtonHTMLAttributes } from "react";
import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import { clsx } from "clsx";
import { twMerge } from "tailwind-merge";

// shadcn/ui's composable Button retains native focus and link semantics via asChild.
const buttonVariants = cva("ui-button", {
  variants: {
    variant: { default: "button-link", outline: "secondary", ghost: "text-button" },
    size: { default: "", icon: "icon-button" },
  },
  defaultVariants: { variant: "default", size: "default" },
});

type Props = ButtonHTMLAttributes<HTMLButtonElement> & VariantProps<typeof buttonVariants> & {asChild?:boolean};
export const Button=forwardRef<HTMLButtonElement, Props>(function Button(
  {asChild=false,variant,size,className,...props},ref,
) {
  const Component=asChild ? Slot:"button";
  return <Component ref={ref} className={twMerge(clsx(buttonVariants({variant,size}),className))} {...props}/>;
});
