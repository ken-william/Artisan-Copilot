/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        canvas: '#FFFFFF',
        rail: '#F8F9FA',
        railActive: '#EAECEF',
        well: '#F8F9FA',
        surface: '#FFFFFF',
        sidebar: '#1F1F1F',
        ink: '#1F1F1F',
        muted: '#5F6368',
        hairline: '#E6E8EC',
        brand: {
          DEFAULT: '#F26100',
          hover: '#D95500',
          soft: '#FFF5EE',
        },
      },
      fontFamily: {
        editorial: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
        heading: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'monospace'],
      },
    },
  },
  plugins: [],
}
