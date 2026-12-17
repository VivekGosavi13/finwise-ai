const rgb = (v) => `rgb(var(${v}) / <alpha-value>)`
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        bg: rgb('--bg'), surface: rgb('--surface'), surface2: rgb('--surface2'), line: rgb('--line'),
        accent: rgb('--accent'), 'accent-fg': rgb('--accent-fg'), ok: rgb('--ok'), bad: rgb('--bad'),
        ink: rgb('--ink'), mute: rgb('--mute'), warn: rgb('--warn'),
      },
      fontFamily: { sans: ['Inter', 'ui-sans-serif', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'Helvetica Neue', 'Arial', 'sans-serif'] },
      keyframes: { fadeUp: { from: { opacity: 0, transform: 'translateY(6px)' }, to: { opacity: 1, transform: 'none' } } },
      animation: { 'fade-up': 'fadeUp .25s ease-out' },
    },
  },
  plugins: [],
}
