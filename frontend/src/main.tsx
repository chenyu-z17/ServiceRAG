import React from "react";
import ReactDOM from "react-dom/client";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { HeroUIProvider } from "@heroui/react";
import { BrowserRouter, useNavigate } from "react-router-dom";
import { App } from "@/App";
import { configureHttp } from "@/api/http";
import { clearProtectedImageCache } from "@/api/images";
import { ToastHost } from "@/components/ui/ToastHost";
import { useAuthStore } from "@/stores/authStore";
import { useChatStore } from "@/stores/chatStore";
import "@/index.css";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: false,
      refetchOnWindowFocus: false,
      staleTime: 15_000,
    },
    mutations: {
      retry: false,
    },
  },
});

/**
 * 全局 401 处理：清理本地会话与查询缓存，并携带当前路径跳转登录页。
 * 公开接口（登录、注册、激活）与修改密码接口不会走到这里。
 */
function handleUnauthorized() {
  const authState = useAuthStore.getState();
  const hadSession = Boolean(authState.accessToken || authState.user);
  authState.clearSession();
  clearProtectedImageCache();
  queryClient.clear();
  useChatStore.getState().clearAll();

  const { pathname, search } = window.location;
  if (hadSession && !pathname.startsWith("/login")) {
    const from = `${pathname}${search}`;
    window.location.assign(`/login?expired=1&from=${encodeURIComponent(from)}`);
  }
}

// 注入 token 读取与 401 处理，避免 http 层直接依赖状态库
configureHttp({
  getToken: () => useAuthStore.getState().accessToken,
  onUnauthorized: handleUnauthorized,
});

/** 挂载 HeroUI Provider 与全局 Toast 容器；navigate 用于 HeroUI 内部链接跳转。 */
function AppProviders({ children }: { children: React.ReactNode }) {
  const navigate = useNavigate();
  return (
    <HeroUIProvider navigate={(path) => navigate(path)}>
      {children}
      <ToastHost />
    </HeroUIProvider>
  );
}

const rootElement = document.getElementById("root");
if (!rootElement) {
  throw new Error("找不到 #root 挂载节点");
}

ReactDOM.createRoot(rootElement).render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <AppProviders>
          <App />
        </AppProviders>
      </BrowserRouter>
    </QueryClientProvider>
  </React.StrictMode>,
);
