/** @type {import("next").NextConfig} */
const nextConfig = {
  // Keep the production compiler scoped to the app. Tests run separately in CI.
  typescript: { tsconfigPath: "tsconfig.build.json" },
};

export default nextConfig;
