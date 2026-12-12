import { redirect } from "next/navigation";

// Settings had no backing API. Keep bookmarks usable.
export default function AdminSettingsPage() {
  redirect("/admin/users");
}
