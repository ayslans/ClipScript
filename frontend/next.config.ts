import type { NextConfig } from "next"

const nextConfig: NextConfig = {
  output: "standalone",
  // O navegador fala só com esta origem; a API fica fora do alcance de outros sites.
  rewrites: async () => [
    {
      source: "/api/:path*",
      destination: `${process.env.API_URL ?? "http://127.0.0.1:8000"}/api/:path*`,
    },
  ],
  turbopack: {
    rules: {
      "*.css": { loaders: ["@tailwindcss/turbopack"], as: "*.css" },
    },
  },
}

export default nextConfig
