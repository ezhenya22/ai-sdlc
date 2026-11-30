import { describe, expect, test } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { App } from './App';
import { FOOTER_TEXT } from './Footer';

// Scaffolding check (DEP-02, CLAUDE.md brand rule): not a story's acceptance test, so the name cites no AC id.
describe('shell', () => {
  test('every page footer says it is independent work', () => {
    expect(FOOTER_TEXT).toBe('Independent work, not affiliated with Walmart.');
    expect(renderToStaticMarkup(<App />)).toContain(`<footer>${FOOTER_TEXT}</footer>`);
  });
});
