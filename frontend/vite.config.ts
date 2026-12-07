import { defineConfig } from 'vitest/config'
import { loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig(({ mode }) => {
  const { OPERILEDGER_HTTP_PORT = '8000' } = loadEnv(mode, '..', 'OPERILEDGER_HTTP_PORT')
  return {
    plugins: [react(), tailwindcss()],
    test: { environment: 'jsdom', include: ['tests/**/*.test.{ts,tsx}'], setupFiles: ['./tests/setup.ts'], globals: true, testTimeout: 20000 },
    server: { proxy: { '/api': 'http://127.0.0.1:' + OPERILEDGER_HTTP_PORT } },
  }
})
