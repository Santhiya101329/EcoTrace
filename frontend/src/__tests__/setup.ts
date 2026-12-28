import '@testing-library/jest-dom';

// jsdom polyfill for scrollIntoView used by AiChatbot
Element.prototype.scrollIntoView = () => {};

// Node 26 + jsdom safe in-memory localStorage/sessionStorage polyfill
const makeStorage = () => {
  const store = new Map<string, string>();
  return {
    getItem: (key: string) => store.get(key) ?? null,
    setItem: (key: string, value: string) => {
      store.set(key, String(value));
    },
    removeItem: (key: string) => {
      store.delete(key);
    },
    clear: () => {
      store.clear();
    },
    key: (index: number) => Array.from(store.keys())[index] ?? null,
    get length() {
      return store.size;
    },
  };
};

if (!globalThis.localStorage || typeof globalThis.localStorage.getItem !== 'function') {
  Object.defineProperty(globalThis, 'localStorage', { value: makeStorage(), configurable: true });
}
if (!globalThis.sessionStorage || typeof globalThis.sessionStorage.getItem !== 'function') {
  Object.defineProperty(globalThis, 'sessionStorage', { value: makeStorage(), configurable: true });
}
