import type { ReactNode } from "react";
import { OperatorSectionHeader } from "./OperatorPrimitives";

export function OperatorModalFrame({
  title,
  subtitle,
  children,
  footer,
}: {
  title: string;
  subtitle?: string;
  children: ReactNode;
  footer?: ReactNode;
}) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-gray-950/35 p-4">
      <div
        role="dialog"
        aria-label={title}
        aria-modal="true"
        className="flex max-h-[92dvh] w-full max-w-lg flex-col overflow-hidden rounded-xl border border-gray-200 bg-white shadow-lg"
      >
        <OperatorSectionHeader title={title} subtitle={subtitle} />
        <div className="min-h-0 overflow-y-auto p-4">{children}</div>
        {footer ? (
          <div className="flex shrink-0 flex-wrap justify-end gap-2 border-t border-gray-200 bg-gray-50 px-4 py-3">
            {footer}
          </div>
        ) : null}
      </div>
    </div>
  );
}
