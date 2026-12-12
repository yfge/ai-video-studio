import Link from "next/link";
import type { ReactNode } from "react";
import { OperatorPanel } from "./OperatorPrimitives";
import { StudioMark } from "./StudioSidebar";

export function OperatorAuthFrame({
  title,
  subtitle,
  switchLabel,
  switchHref,
  switchText,
  children,
}: {
  title: string;
  subtitle?: string;
  switchLabel?: string;
  switchHref?: string;
  switchText?: string;
  children: ReactNode;
}) {
  return (
    <main className="grid min-h-dvh place-items-center bg-background px-4 py-10">
      <div className="w-full max-w-[420px]">
        <div className="mb-7 flex items-center justify-center gap-3 text-xl font-bold">
          <StudioMark />
          虚拟 IP 工作室
        </div>
        <OperatorPanel className="p-6 shadow-sm sm:p-8">
          <h1 className="text-xl font-semibold">{title}</h1>
          {subtitle && (
            <p className="mt-1 text-sm text-slate-500">{subtitle}</p>
          )}
          <div className="mt-6 [&_input]:h-10 [&_input]:text-sm [&_button]:min-h-10 [&_button]:text-sm">
            {children}
          </div>
          {switchHref && switchText && (
            <p className="mt-6 border-t border-gray-100 pt-5 text-center text-sm text-slate-500">
              {switchLabel}{" "}
              <Link
                href={switchHref}
                className="font-medium text-blue-700 hover:text-blue-800"
              >
                {switchText}
              </Link>
            </p>
          )}
        </OperatorPanel>
      </div>
    </main>
  );
}
