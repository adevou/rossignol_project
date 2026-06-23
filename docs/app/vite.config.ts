import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

const __dirname = path.dirname(fileURLToPath(import.meta.url));

function resolveComponentsSrc(): string {
  // Prefer npm link so Vite resolves peer deps from /app/node_modules
  const linkedSrc = path.resolve(__dirname, 'node_modules/docs-apps/src');
  if (fs.existsSync(linkedSrc)) {
    return linkedSrc;
  }

  if (process.env.DOCS_COMPONENTS_PATH) {
    return path.join(process.env.DOCS_COMPONENTS_PATH, 'src');
  }

  return path.resolve(__dirname, '../components/src');
}

const componentsSrc = resolveComponentsSrc();

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    preserveSymlinks: true,
    alias: {
      'docs-apps/styles/index.css': path.join(componentsSrc, 'styles/index.css'),
      'docs-apps': componentsSrc,
    },
  },
  server: {
    host: '0.0.0.0',
    port: 5173,
    fs: {
      allow: [path.resolve(__dirname, '..'), componentsSrc],
    },
  },
  optimizeDeps: {
    include: [
      'react',
      'react-dom',
      'react-router-dom',
      'react-markdown',
      'remark-gfm',
      'mermaid',
      'lucide-react',
      'zustand',
      'sonner',
    ],
  },
});