import type { Config } from "tailwindcss";

export default {
  darkMode: ["class"],
  content: ["./pages/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./app/**/*.{ts,tsx}", "./src/**/*.{ts,tsx}"],
  prefix: "",
  theme: {
    container: {
      center: true,
      padding: "18px",
      screens: { "2xl": "1180px" },
    },
    extend: {
      colors: {
        border: "hsl(var(--border))",
        input: "hsl(var(--input))",
        ring: "hsl(var(--ring))",
        background: "hsl(var(--background))",
        foreground: "hsl(var(--foreground))",
        primary: { DEFAULT: "hsl(var(--primary))", foreground: "hsl(var(--primary-foreground))" },
        secondary: { DEFAULT: "hsl(var(--secondary))", foreground: "hsl(var(--secondary-foreground))" },
        destructive: { DEFAULT: "hsl(var(--destructive))", foreground: "hsl(var(--destructive-foreground))", soft: "hsl(var(--destructive-soft))", "soft-foreground": "hsl(var(--destructive-soft-foreground))" },
        muted: { DEFAULT: "hsl(var(--muted))", foreground: "hsl(var(--muted-foreground))" },
        accent: { DEFAULT: "hsl(var(--accent))", foreground: "hsl(var(--accent-foreground))" },
        popover: { DEFAULT: "hsl(var(--popover))", foreground: "hsl(var(--popover-foreground))" },
        card: { DEFAULT: "hsl(var(--card))", foreground: "hsl(var(--card-foreground))" },
        success: { DEFAULT: "hsl(var(--success))", foreground: "hsl(var(--success-foreground))", soft: "hsl(var(--success-soft))", "soft-foreground": "hsl(var(--success-soft-foreground))" },
        warning: { DEFAULT: "hsl(var(--warning))", foreground: "hsl(var(--warning-foreground))", soft: "hsl(var(--warning-soft))", "soft-foreground": "hsl(var(--warning-soft-foreground))" },
        info: { DEFAULT: "hsl(var(--info))", foreground: "hsl(var(--info-foreground))", soft: "hsl(var(--info-soft))", "soft-foreground": "hsl(var(--info-soft-foreground))" },
        preparation: { DEFAULT: "hsl(var(--preparation))", foreground: "hsl(var(--preparation-foreground))", soft: "hsl(var(--preparation-soft))", "soft-foreground": "hsl(var(--preparation-soft-foreground))" },
        neutral: "hsl(var(--neutral))",
        surface: {
          DEFAULT: "hsl(var(--surface))",
          muted: "hsl(var(--surface-muted))",
        },
        sidebar: {
          bg: "hsl(var(--sidebar-bg))",
          fg: "hsl(var(--sidebar-fg))",
          hover: "hsl(var(--sidebar-hover))",
          active: "hsl(var(--sidebar-active))",
          muted: "hsl(var(--sidebar-muted))",
        },
        nexus: {
          blue: "hsl(var(--nexus-blue))",
          "blue-strong": "hsl(var(--nexus-blue-strong))",
          orange: "hsl(var(--nexus-orange))",
          "orange-strong": "hsl(var(--nexus-orange-strong))",
          petrol: "#1F3552",
          petrol2: "#16283E",
          ink: "#1B2A3D",
          line: "#E2E8F0",
          "blue-bg": "#E0EBF5",
        },
      },
      borderRadius: {
        lg: "var(--radius-lg)",
        md: "var(--radius-md)",
        sm: "var(--radius-sm)",
      },
      boxShadow: {
        card: "var(--shadow-card)",
        modal: "var(--shadow-modal)",
        topbar: "0 2px 10px rgba(22,40,62,.25)",
      },
      fontFamily: {
        sans: ["'IBM Plex Sans'", "'Segoe UI'", "Roboto", "sans-serif"],
        display: ["Archivo", "'Segoe UI'", "Roboto", "sans-serif"],
      },
      maxWidth: { page: "1180px" },
    },
  },
  plugins: [require("tailwindcss-animate")],
} satisfies Config;
