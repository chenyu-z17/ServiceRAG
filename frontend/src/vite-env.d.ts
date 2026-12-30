/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** API 基础地址；留空时请求当前源（开发环境通过 Vite 代理转发） */
  readonly VITE_API_BASE_URL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
