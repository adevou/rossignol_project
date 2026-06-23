import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { DocsApp } from 'docs-apps';
import 'docs-apps/styles/index.css';
import './index.css';
import { config } from './docs.config';
import { contents } from './content';

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <DocsApp config={config} contents={contents} />
  </StrictMode>,
);