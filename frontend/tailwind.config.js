/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        bg: '#070A12',
        panel: '#0D1324',
        panel2: '#121A30',
        border: '#223055',
        accent: '#7C3AED',
        accent2: '#EF4444',
        cyan: '#22D3EE',
      },
      boxShadow: {
        glow: '0 0 0 1px rgba(124,58,237,0.25), 0 10px 30px rgba(0,0,0,0.35)',
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'Segoe UI', 'Arial', 'sans-serif'],
      },
    },
  },
  plugins: [],
}
