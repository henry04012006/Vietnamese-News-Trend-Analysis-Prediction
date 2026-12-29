/** @type {import('tailwindcss').Config} */
globalThis.tailwind = globalThis.tailwind || {};
globalThis.tailwind.config = {
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        'surface': '#f8fafc',
        'surface-container-lowest': '#ffffff',
        'surface-container-low': '#f1f5f9',
        'on-surface': '#0f172a',
        'on-surface-body': '#1e293b',
        'on-surface-variant': '#64748b',
        'primary': '#9D1D1F',
        'on-primary': '#ffffff',
        'border': '#e2e8f0',
        'source-tuoitre': '#B30910',
        'source-vietnamnet': '#273889',
        'source-thanhnien': '#009FDB',
      },
      borderRadius: {
        'DEFAULT': '0.25rem',
        'lg': '0.5rem',
      },
      spacing: {
        'base': '8px',
        'container-max': '1280px',
      },
      fontFamily: {
        'headline': ['"Unbounded"', 'sans-serif'],
        'title': ['"Hanken Grotesk"', 'sans-serif'],
        'body': ['"Hanken Grotesk"', 'sans-serif'],
        'label': ['"Hanken Grotesk"', 'sans-serif'],
      },
      fontSize: {
        'headline-lg': ['34px', { lineHeight: '42px', fontWeight: '700', letterSpacing: '-0.02em' }],
        'subtitle-lg': ['19px', { lineHeight: '26px', fontWeight: '500' }],
        'kpi-md': ['28px', { lineHeight: '34px', fontWeight: '700' }],
        'title-md': ['16px', { lineHeight: '24px', fontWeight: '600' }],
        'nav-tab': ['15px', { lineHeight: '22px', fontWeight: '600' }],
        'body-md': ['14px', { lineHeight: '20px', fontWeight: '400' }],
        'label-md': ['12px', { lineHeight: '16px', fontWeight: '600' }],
        'micro-label': ['11px', { lineHeight: '16px', fontWeight: '600', letterSpacing: '0.06em' }],
      },
    },
  },
};
if (typeof module !== 'undefined') module.exports = globalThis.tailwind.config;
