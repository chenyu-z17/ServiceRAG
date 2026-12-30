import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { AuthData, UserInfo } from "@/api/types";

interface AuthState {
  accessToken: string | null;
  user: UserInfo | null;
  setSession: (auth: AuthData) => void;
  setUser: (user: UserInfo) => void;
  clearSession: () => void;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      accessToken: null,
      user: null,
      setSession: (auth) => set({ accessToken: auth.access_token, user: auth.user }),
      setUser: (user) => set({ user }),
      clearSession: () => set({ accessToken: null, user: null }),
    }),
    {
      name: "servicerag-auth",
      partialize: (state) => ({ accessToken: state.accessToken, user: state.user }),
    },
  ),
);
