import Link from "next/link";
import { operatorButtonClass } from "@/components/shared";

export function ProductionCanvasBackLink() {
  return (
    <>
      <Link
        href="/canvas"
        className={operatorButtonClass("secondary", "whitespace-nowrap")}
      >
        ← 历史画布
      </Link>
    </>
  );
}
