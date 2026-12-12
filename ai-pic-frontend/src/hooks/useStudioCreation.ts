"use client";

import { useEffect } from "react";

// Consume a cross-page creation shortcut once. Closing the form or reloading
// must not trigger a second creation flow.
export function useStudioCreation(
  kind: "role" | "video",
  open: (roleId: string) => void,
) {
  useEffect(() => {
    const url = new URL(window.location.href);
    if (url.searchParams.get("create") !== kind) return;
    const id = url.searchParams.get("role") || "";
    url.searchParams.delete("create");
    url.searchParams.delete("role");
    window.history.replaceState(
      window.history.state,
      "",
      url.pathname + url.search + url.hash,
    );
    open(id);
  }, [kind, open]);
}
