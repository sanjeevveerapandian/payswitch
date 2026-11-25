// Runs before every test file: adds DOM matchers like toBeInTheDocument(), and fills in browser
// features jsdom does not have.
import '@testing-library/jest-dom/vitest';
import { cleanup } from '@testing-library/react';
import { afterEach } from 'vitest';

// Remove what each test rendered, so the next test starts from an empty page.
afterEach(() => cleanup());

// jsdom has <dialog> but not showModal()/close(): enough of them for the drawer.
HTMLDialogElement.prototype.showModal = function () { this.setAttribute('open', ''); };
HTMLDialogElement.prototype.close = function () { this.removeAttribute('open'); this.dispatchEvent(new Event('close')); };
