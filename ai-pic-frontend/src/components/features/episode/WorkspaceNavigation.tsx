import type { TabKey } from "@/hooks/episode/useEpisodeWorkspaceController";

const tabs: Record<TabKey, string> = {
  overview: "概要",
  script: "剧本",
  characters: "选角",
  storyboard: "分镜",
  timeline: "时间轴",
};

export function WorkspaceNavigation({
  active,
  select,
  back,
}: {
  active: TabKey;
  select: (key: TabKey) => void;
  back: () => void;
}) {
  return (
    <nav
      aria-label="视频编辑"
      className="flex items-center whitespace-nowrap sm:gap-1 text-xs font-medium"
    >
      <button
        type="button"
        onClick={back}
        className="mr-1 rounded-md px-1 sm:px-2 py-1.5 text-gray-600 hover:bg-gray-100"
      >
        ← 返回
      </button>
      {(Object.keys(tabs) as TabKey[]).map((key) => (
        <button
          key={key}
          type="button"
          aria-current={active === key ? "page" : undefined}
          className={
            "rounded-md px-1 sm:px-2.5 py-1.5 " +
            (active === key
              ? "bg-blue-100 text-blue-800"
              : "text-gray-600 hover:bg-gray-100")
          }
          onClick={() => select(key)}
        >
          {tabs[key]}
        </button>
      ))}
    </nav>
  );
}
