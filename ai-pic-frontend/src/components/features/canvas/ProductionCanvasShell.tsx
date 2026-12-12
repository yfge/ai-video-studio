import { OperatorShell } from "@/components/shared";
import { ProductionCanvasBackLink } from "./ProductionCanvasBackLink";
import { ProductionCanvasContent } from "./ProductionCanvasBoard";

export function ProductionCanvasShell({
  blank = false,
  initialRunId,
}: {
  blank?: boolean;
  initialRunId?: string | null;
}) {
  return (
    <OperatorShell
      title="创作画布"
      compactNavigation
      showGlobalSearch={false}
      rightSlot={<ProductionCanvasBackLink />}
    >
      <ProductionCanvasContent
        blank={blank}
        initialRunId={initialRunId}
        initialView="execution"
        storageKey={blank ? null : undefined}
      />
    </OperatorShell>
  );
}
