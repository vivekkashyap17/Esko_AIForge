/** Design tokens from DESIGN.md §2 (hex values live in src/utils/theme.js). Tailwind only. */
import { ACCENT, BADGE_COLORS as C } from './src/utils/theme.js'

/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Inter Variable"', 'Inter', 'system-ui', '-apple-system', '"Segoe UI"', 'Roboto', 'sans-serif'],
      },
      fontSize: {
        body: ['14px', '20px'],
        table: ['13px', '18px'],
        h1: ['20px', { lineHeight: '28px', fontWeight: '600' }],
        h2: ['16px', { lineHeight: '24px', fontWeight: '600' }],
      },
      colors: {
        brand: { DEFAULT: ACCENT, dark: '#1B5E20', light: C.edited.bg },
        req: C.email,
        inf: C.inferred,
        ans: C.user_answer,
        spec: C.spec,
        need: C.needs_input,
        bad: C.not_found,
      },
      borderRadius: { card: '8px' },
      keyframes: {
        flash: { '0%, 50%': { backgroundColor: '#FFF59D' }, '100%': { backgroundColor: 'transparent' } },
        slidein: { '0%': { transform: 'translateX(100%)' }, '100%': { transform: 'translateX(0)' } },
        fadein: { '0%': { opacity: '0' }, '100%': { opacity: '1' } },
      },
      animation: {
        flash: 'flash 1s ease-out',
        slidein: 'slidein 180ms ease-out',
        fadein: 'fadein 150ms ease-out',
      },
    },
  },
  plugins: [],
}
