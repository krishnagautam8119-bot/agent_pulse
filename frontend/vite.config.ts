import { defineConfig } from 'vite'
export default defineConfig(({ mode }) => ({
  // The offline Qt regression harness embeds a single script in a file URL.
  build:
    mode === 'offline'
      ? {
          rollupOptions: { output: { inlineDynamicImports: true } },
          outDir: '../.runtime/offline',
          emptyOutDir: true,
        }
      : {
          rollupOptions: {
            output: {
              // Keep font URLs independent of vendor filenames and their token-like suffixes.
              assetFileNames: (asset) =>
                asset.names.some((name) => name.endsWith('.woff2'))
                  ? 'assets/font-[hash][extname]'
                  : 'assets/[name]-[hash][extname]',
            },
          },
        },
  server: {
    proxy: {
      '/api': 'http://127.0.0.1:8000',
      '/docs': 'http://127.0.0.1:8000',
      '/openapi.json': 'http://127.0.0.1:8000',
      '/ws': { target: 'ws://127.0.0.1:8000', ws: true },
    },
  },
}))
