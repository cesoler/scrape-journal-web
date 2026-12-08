/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** "true" ativa o mock somente em desenvolvimento. Padrão: API real. */
  readonly VITE_USE_MOCK?: string
  /** URL base do back. Vazio = mesma origem (proxy do Vite em dev). */
  readonly VITE_API_BASE_URL?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
