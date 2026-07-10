import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Standalone output para Docker multi-stage build
  output: "standalone",

  // Configuración de variables de entorno públicas
  env: {
    NEXT_PUBLIC_API_URL:
      process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000",
  },
};

export default nextConfig;
