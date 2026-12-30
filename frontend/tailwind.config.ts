import { heroui } from "@heroui/react";
import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
    "./node_modules/@heroui/react/node_modules/@heroui/theme/dist/**/*.{js,ts,jsx,tsx}",
  ],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        canvas: "#f4f4f1",
        mist: "#f8f8f6",
        panel: "#ffffff",
        soft: "#f0f0ec",
        strong: "#e7e7e2",
        line: {
          DEFAULT: "#e4e4df",
          strong: "#cdcdc6",
        },
        ink: {
          DEFAULT: "#181816",
          2: "#3c3c37",
          muted: "#73736c",
          subtle: "#a0a099",
        },
        selected: {
          DEFAULT: "#62625b",
          dark: "#30302b",
          focus: "#7a7a72",
        },
      },
      fontFamily: {
        sans: [
          "Segoe UI Variable",
          "Segoe UI",
          "PingFang SC",
          "Microsoft YaHei",
          "sans-serif",
        ],
        mono: [
          "Cascadia Mono",
          "SFMono-Regular",
          "Consolas",
          "Liberation Mono",
          "monospace",
        ],
      },
      boxShadow: {
        soft: "0 8px 26px rgba(24, 24, 22, 0.06)",
        lift: "0 18px 50px rgba(24, 24, 22, 0.08)",
      },
      keyframes: {
        "caret-blink": {
          "0%, 100%": { opacity: "1" },
          "50%": { opacity: "0.15" },
        },
      },
      animation: {
        "caret-blink": "caret-blink 1s steps(1, end) infinite",
      },
    },
  },
  plugins: [
    heroui({
      themes: {
        light: {
          colors: {
            background: "#f8f8f6",
            foreground: "#181816",
            focus: "#7a7a72",
            divider: "#e4e4df",
            primary: {
              DEFAULT: "#181816",
              foreground: "#ffffff",
            },
          },
          layout: {
            radius: {
              small: "10px",
              medium: "14px",
              large: "20px",
            },
          },
        },
      },
    // HeroUI 2.8 内置 theme 的类型声明按 Tailwind 4 生成，但运行时插件与 Tailwind 3 兼容；
    // 这里仅做类型断言，避免升级 Tailwind 4 才能通过类型检查。
    }) as never,
  ],
};

export default config;
