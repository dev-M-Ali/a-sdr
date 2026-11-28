/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Public URL of the backend. Not a secret: never put a secret in a VITE_* variable (D-017). */
  readonly VITE_API_BASE_URL?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}

/** Git commit of this build (Vercel's VERCEL_GIT_COMMIT_SHA, or "dev"), for the smoke test. */
declare const __APP_COMMIT__: string
