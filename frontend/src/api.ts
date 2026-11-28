/**
 * Base URL of the backend. Production builds must set VITE_API_BASE_URL (vite.config.ts fails
 * a Vercel build without it); the localhost default is for `npm run dev` only. `||`, not `??`:
 * an empty value must not turn requests into relative paths on the frontend's own host.
 */
export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000').replace(
  /\/+$/,
  '',
)
