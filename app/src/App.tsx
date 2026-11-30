import { useCallback, useEffect, useState } from 'react';
import { Footer } from './Footer';
import { Closed, Invite, OrgHome, PickSeat, Refused, SeatHome } from './screens/Room';
import { loadSeat, openedRoom, openRoom, ROOM_CODE, roomStatus, sayError, signIn, takeSeat, windowSeat, type Seat } from './lib/session';

type View =
  | { kind: 'loading' }
  | { kind: 'error'; message: string }
  | { kind: 'closed'; expired: boolean }
  | { kind: 'pick'; code: string; busy: boolean }
  | { kind: 'seat'; seat: Seat };

const roomFromUrl = () => new URLSearchParams(location.search).get('r')?.toUpperCase() ?? null;
const screenFromHash = () => (typeof location === 'undefined' ? '' : location.hash.replace(/^#/, ''));

// The app shell: decides which screen this window shows. Every write is a database function (lib/session.ts).
export function App() {
  const [view, setView] = useState<View>({ kind: 'loading' });
  const [screen, setScreen] = useState(screenFromHash());

  useEffect(() => {
    const onHash = () => setScreen(screenFromHash());
    addEventListener('hashchange', onHash);
    return () => removeEventListener('hashchange', onHash);
  }, []);

  const go = (s: string) => { location.hash = s; setScreen(s); };

  const start = useCallback(async () => {
    try {
      await signIn();
      const code = roomFromUrl();
      const mine = windowSeat();
      if (code) {
        const status = ROOM_CODE.test(code) ? await roomStatus(code) : 'closed';
        if (status !== 'open') return setView({ kind: 'closed', expired: status === 'expired' });
        const seat = mine?.code === code ? await loadSeat(mine.seat_id) : null;
        return setView(seat ? { kind: 'seat', seat } : { kind: 'pick', code, busy: false });
      }
      // No room link: this window's seat, else the room this device opened while it is still open (AC-11.1).
      for (const kept of [mine, openedRoom()]) {
        if (kept && (await roomStatus(kept.code)) === 'open') {
          const seat = await loadSeat(kept.seat_id);
          if (seat) return setView({ kind: 'seat', seat });
        }
      }
      setView({ kind: 'seat', seat: await openRoom() });
    } catch (e) {
      setView({ kind: 'error', message: sayError((e as Error).message) });
    }
  }, []);

  useEffect(() => { void start(); }, [start]);

  const pick = async (role: 'traveler' | 'manager') => {
    if (view.kind !== 'pick') return;
    setView({ ...view, busy: true });
    try {
      setView({ kind: 'seat', seat: await takeSeat(view.code, role) });
    } catch (e) {
      if ((e as Error).message === 'room_closed') return setView({ kind: 'closed', expired: false });
      setView({ kind: 'error', message: sayError((e as Error).message) });
    }
  };

  const openOwn = () => { location.href = import.meta.env.BASE_URL; };

  let body;
  if (view.kind === 'loading') body = <p className="hint" role="status">Opening the room…</p>;
  else if (view.kind === 'error') body = <p className="msg bad" role="alert">{view.message}</p>;
  else if (view.kind === 'closed') body = <Closed expired={view.expired} onOpenOwn={openOwn} />;
  else if (view.kind === 'pick') body = <PickSeat code={view.code} busy={view.busy} onPick={pick} />;
  else if (screen === 'invite') body = view.seat.role === 'org_leader' ? <Invite seat={view.seat} onBack={() => go('')} /> : <Refused seat={view.seat} onBack={() => go('')} />;
  else if (view.seat.role === 'org_leader') body = <OrgHome seat={view.seat} onInvite={() => go('invite')} />;
  else body = <SeatHome seat={view.seat} />;

  return (
    <div className="app">
      <header className="appbar">
        <h1>Business travel</h1>
        <span className="demo-badge">Demo</span>
      </header>
      <main>{body}</main>
      <Footer />
    </div>
  );
}
