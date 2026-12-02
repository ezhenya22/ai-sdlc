// ST-18: "Add to Home Screen" (AC-18.4) and an icon that opens this same room (AC-18.5).
// Where the browser has its own install prompt (Chrome on Android), it fires `beforeinstallprompt` once; we keep it and
// open it from our button. Where it has none (Safari on iPhone), the card shows the written steps instead.
type InstallPrompt = Event & { prompt: () => Promise<void>; userChoice?: Promise<unknown> };
let deferred: InstallPrompt | null = null;
const listeners = new Set<() => void>();
if (typeof window !== 'undefined') {
  addEventListener('beforeinstallprompt', (e) => { e.preventDefault(); deferred = e as InstallPrompt; listeners.forEach((f) => f()); });
}
/** A browser's prompt can be opened once (review Check J5, ST-18): opened, it is dropped, so a second tap gets the
 *  written steps instead of a call the browser rejects. */
export async function openInstallPrompt(): Promise<boolean> {
  const p = deferred;
  if (!p) return false;
  deferred = null;
  try { await p.prompt(); await p.userChoice; return true; } catch { return false; }
}
export function onInstallPrompt(f: () => void) { listeners.add(f); return () => { listeners.delete(f); }; }

/** True when the page runs as the installed app (opened from the home-screen icon). */
export function standalone(): boolean {
  if (typeof window === 'undefined') return false;
  return matchMedia?.('(display-mode: standalone)').matches || (navigator as Navigator & { standalone?: boolean }).standalone === true;
}

const DISMISSED = 'travel.installDismissed';
export const installDismissed = () => localStorage.getItem(DISMISSED) === '1';
export const dismissInstall = () => localStorage.setItem(DISMISSED, '1');

/** Points the page's manifest at this room, so the icon saved from here opens the room link (and so "Continue as"),
 *  never the app's bare address, which would open a new room. Browsers read the manifest when the icon is added. */
export function setRoomManifest(code: string) {
  const link = document.querySelector<HTMLLinkElement>('link[rel="manifest"]');
  if (!link) return;
  const base = new URL(import.meta.env.BASE_URL, location.origin);
  const manifest = {
    name: 'Business travel requests', short_name: 'Travel requests',
    start_url: new URL(`?r=${encodeURIComponent(code)}`, base).href, scope: base.href,
    display: 'standalone', background_color: '#ffffff', theme_color: '#001e60',
    icons: [{ src: new URL('icon.svg', base).href, sizes: 'any', type: 'image/svg+xml', purpose: 'any' }],
  };
  const old = link.href;
  link.href = URL.createObjectURL(new Blob([JSON.stringify(manifest)], { type: 'application/manifest+json' }));
  if (old.startsWith('blob:')) URL.revokeObjectURL(old);
}
