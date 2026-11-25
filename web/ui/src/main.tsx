// The entry point: put the App into <div id="root"> of index.html.
// StrictMode runs extra checks in development only (it renders twice to find unsafe side effects).
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { App } from './App';
import './styles.css';

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
