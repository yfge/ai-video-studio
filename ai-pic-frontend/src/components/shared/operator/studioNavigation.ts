import type { OperatorNavIconName } from "./OperatorShellNavIcon";
import type { Story, VirtualIP } from "@/utils/api/types";
import { projectHref } from "@/utils/singleVideoProject";

export type OperatorNavItem = {
  href: string;
  label: string;
  icon: OperatorNavIconName;
};

export const productionNavItems: OperatorNavItem[] = [
  { href: "/", label: "工作台", icon: "workspace" },
  { href: "/stories", label: "视频项目", icon: "stories" },
  { href: "/canvas", label: "创作画布", icon: "canvas" },
  { href: "/tasks", label: "任务队列", icon: "tasks" },
  { href: "/virtual-ip", label: "虚拟角色", icon: "ip" },
  { href: "/environments", label: "场景环境", icon: "environments" },
];

export const adminNavItems: OperatorNavItem[] = [
  { href: "/admin/users", label: "用户管理", icon: "users" },
  { href: "/admin/stats", label: "统计数据", icon: "stats" },
];

export function isActivePage(path: string, href: string) {
  if (href === "/stories" && /^\/(episodes|scripts)\//.test(path)) return true;
  return path === href || (href !== "/" && path.startsWith(href + "/"));
}

export function studioResults(
  query: string,
  roles: VirtualIP[],
  stories: Story[],
) {
  const term = query.trim().toLowerCase();
  const matches = (text: string) => text.toLowerCase().includes(term);
  const pages = productionNavItems
    .filter((item) => matches(item.label))
    .map((item) => ({ ...item, kind: "页面" }));
  if (!term) return pages;
  return [
    ...pages,
    ...roles
      .filter((ip) => matches([ip.name, ...(ip.tags || [])].join(" ")))
      .slice(0, 8)
      .map((ip) => ({
        href: "/virtual-ip/" + ip.business_id,
        label: ip.name,
        kind: "角色",
        icon: "ip" as const,
      })),
    ...stories
      .filter((story) => matches(story.title))
      .slice(0, 8)
      .map((story) => ({
        href: projectHref(story),
        label: story.title,
        kind: "项目",
        icon: "stories" as const,
      })),
  ];
}
