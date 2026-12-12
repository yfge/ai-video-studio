export function operatorShellHeaderClass(compactNavigation: boolean) {
  const heightClass = compactNavigation ? "h-8 min-[760px]:h-10" : "h-14";
  const paddingClass = compactNavigation ? "px-3 sm:px-4" : "px-4 sm:px-5";
  const alignmentClass = compactNavigation
    ? "justify-end min-[760px]:justify-between"
    : "justify-between";
  return [
    "sticky top-0 z-30 flex items-center border-b border-gray-200 bg-white/95 backdrop-blur",
    alignmentClass,
    heightClass,
    paddingClass,
  ].join(" ");
}

export function operatorShellMainClass(compactNavigation: boolean) {
  return compactNavigation ? "px-4 py-2 sm:px-5 sm:py-3" : "px-4 py-4 sm:px-5";
}

export function operatorShellActionsClass(compactNavigation: boolean) {
  return compactNavigation
    ? "flex items-center gap-1.5 min-[760px]:gap-2"
    : "flex items-center gap-3";
}
