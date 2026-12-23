import react from '@vitejs/plugin-react'
import type { Plugin } from 'vite'
import { defineConfig } from 'vitest/config'

// 공개 데모(--mode demo)에만 넣는 CSP. 밖의 주소는 하나도 부르지 않는다(D-0014)
const CSP = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'"

const demoPolicy: Plugin = {
  name: 'cue-route-demo-csp',
  transformIndexHtml: (html) => html.replace(
    '<meta charset="UTF-8" />',
    (charset) => `${charset}\n    <meta http-equiv="Content-Security-Policy" content="${CSP}" />`,
  ),
}

export default defineConfig(({ mode }) => ({
  plugins: [react(), mode === 'demo' && demoPolicy],
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
  test: { environment: 'jsdom', globals: true },
}))
