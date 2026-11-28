/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// A Vercel build without the backend URL would ship an app that pings localhost forever.
if (process.env.VERCEL && !process.env.VITE_API_BASE_URL) {
  throw new Error('VITE_API_BASE_URL must be set in Vercel (the Render backend URL).')
}

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  define: {
    // The build's commit, so the smoke test can prove the live app matches the repo.
    __APP_COMMIT__: JSON.stringify(process.env.VERCEL_GIT_COMMIT_SHA ?? 'dev'),
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test-setup.ts'],
  },
})
