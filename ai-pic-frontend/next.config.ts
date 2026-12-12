import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Keep the production compiler scoped to the app. Tests run separately in CI.
  typescript: { tsconfigPath: "tsconfig.build.json" },
};

export default nextConfig;
