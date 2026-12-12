import type { Metadata } from "next";
import "./globals.css";
import { AlertModalProvider } from "@/components/shared/modals";
import { ToastProvider } from "@/components/shared/notifications";

export const metadata: Metadata = {
  title: "虚拟 IP 工作室",
  description: "管理虚拟角色、制作视频和跟踪生成任务",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="zh-CN">
      <body className="antialiased">
        <AlertModalProvider>
          <ToastProvider>{children}</ToastProvider>
        </AlertModalProvider>
      </body>
    </html>
  );
}
