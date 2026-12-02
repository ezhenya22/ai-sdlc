import { useCallback, useEffect, useState } from 'react';
import { Footer } from './Footer';
import { Closed, Invite, Limited, OrgHome, OwnRoom, PickSeat, Refused, SeatHome } from './screens/Room';
import { setRoomManifest } from './lib/install';
import { MyTrips, NewTrip, ReviseTrip, TeamTrips, TripView } from './screens/Trips';
import { OrgReport } from './screens/Report';
import { startNewTripForm } from './lib/trips';
import { browserSeats, FULL, holdSeat, keepWindowSeat, loadSeat, openedRoom, openRoom, ROOM_CODE, roomStatus, sayError, seatsOpenElsewhere, signIn, takeSeat, THREE_OPEN, windowSeat, type Seat } from './lib/session';

type View =
  | { kind: 'loading' }
  | { kind: 'error'; message: string }
  | { kind: 'closed'; expired: boolean }
  | { kind: 'limited' }
  | { kind: 'pick'; code: string; busy: boolean; heldInRoom: number; continueAs: Seat[]; canTake: boolean; refusal: string | null }
  | { kind: 'own'; seat: Seat; busy: boolean }
  | { kind: 'seat'; seat: Seat; justSeated?: boolean };

const roomFromUrl = () => new URLSearchParams(location.search).get('r')?.toUpperCase() ?? null;
/** A screen's link opened by a seat whose cell in "Who may do what" says "no" (AC-20.1): the title of the refusal, or
 *  null when the seat may open it. The server refuses the data anyway (AC-20.4); this keeps the screen honest. */
export function refusedTitle(role: Seat['role'], screen: string): string | null {
  if (screen === 'invite' && role !== 'org_leader') return 'Invite to this room';                    // PM-20
  if (screen === 'report' && role !== 'org_leader') return 'Org report link';                        // PM-12
  if (screen === 'new' && role !== 'traveler') return 'New trip';                                    // PM-02
  if (screen.startsWith('revise/') && role !== 'traveler') return 'Trip link';                       // PM-02
  if (screen.startsWith('trip/') && role === 'org_leader') return 'Trip link';                       // PM-01
  return null;
}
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

  /** What a window with no seat in this room is offered (AC-10.4, AC-10.7; "Continue as" per ADR-007). */
  const offer = async (code: string, full: boolean, refusal: string | null = null): Promise<View> => {
    const held = await browserSeats(code);
    const open = await seatsOpenElsewhere();
    const continueAs = held.filter((s) => !open.has(s.seat_id));
    const canTake = !full && held.length < 3;
    const why = refusal ?? (full ? FULL : !canTake && continueAs.length === 0 ? THREE_OPEN : null);
    return { kind: 'pick', code, busy: false, heldInRoom: held.length, continueAs, canTake, refusal: why };
  };

  const start = useCallback(async () => {
    try {
      await signIn();
      const code = roomFromUrl();
      const mine = windowSeat();
      if (code) {
        const status = ROOM_CODE.test(code) ? await roomStatus(code) : 'closed';
        if (status === 'closed' || status === 'expired') return setView({ kind: 'closed', expired: status === 'expired' });
        const seat = mine?.code === code ? await loadSeat(mine.seat_id) : null;
        return setView(seat ? { kind: 'seat', seat } : await offer(code, status === 'full'));
      }
      // No room link: this window's seat (a reload, AC-18.1); else the room this device opened, while it is still
      // open, offered before any new room is created (AC-18.3); else a new room (AC-11.1).
      if (mine && (await roomStatus(mine.code)) === 'open') {
        const seat = await loadSeat(mine.seat_id);
        if (seat) return setView({ kind: 'seat', seat });
      }
      const own = openedRoom();
      if (own && (await roomStatus(own.code)) === 'open') {
        const seat = await loadSeat(own.seat_id);
        if (seat) return setView({ kind: 'own', seat, busy: false });
      }
      const opened = await openRoom();
      setView({ kind: 'seat', seat: (await loadSeat(opened.seat_id)) ?? opened });   // with the room's id, for live updates
    } catch (e) {
      if ((e as Error).message === 'rate_limited') return setView({ kind: 'limited' });
      setView({ kind: 'error', message: sayError((e as Error).message) });
    }
  }, []);

  // A window that shows a seat holds its lock, so other windows of this browser don't offer it (ADR-007).
  const seatId = view.kind === 'seat' ? view.seat.seat_id : null;
  useEffect(() => { if (seatId) holdSeat(seatId); }, [seatId]);
  // The icon saved from a seated window opens this room's link (AC-18.5).
  const seatCode = view.kind === 'seat' ? view.seat.code : null;
  useEffect(() => { if (seatCode) setRoomManifest(seatCode); }, [seatCode]);

  useEffect(() => { void start(); }, [start]);

  const pick = async (role: 'traveler' | 'manager') => {
    if (view.kind !== 'pick') return;
    setView({ ...view, busy: true });
    try {
      const taken = await takeSeat(view.code, role);
      setView({ kind: 'seat', seat: (await loadSeat(taken.seat_id)) ?? taken, justSeated: true });   // with the org's rule
    } catch (e) {
      const code = (e as Error).message;
      if (code === 'room_closed') return setView({ kind: 'closed', expired: false });
      try {
        if (code === 'room_full' || code === 'seat_limit') return setView(await offer(view.code, code === 'room_full', sayError(code)));
        setView({ kind: 'error', message: sayError(code) });
      } catch (again) {
        setView({ kind: 'error', message: sayError((again as Error).message) });   // the re-read failed too: say so
      }
    }
  };

  const resume = (seat: Seat) => { keepWindowSeat(seat); setView({ kind: 'seat', seat }); };

  const openOwn = () => { location.href = import.meta.env.BASE_URL; };

  const refused = view.kind === 'seat' ? refusedTitle(view.seat.role, screen) : null;
  let body;
  if (view.kind === 'loading') body = <p className="hint" role="status">Opening the room…</p>;
  else if (view.kind === 'error') body = <p className="msg bad" role="alert">{view.message}</p>;
  else if (view.kind === 'closed') body = <Closed expired={view.expired} onOpenOwn={openOwn} />;
  else if (view.kind === 'limited') body = <Limited />;
  else if (view.kind === 'own') body = <OwnRoom seat={view.seat} busy={view.busy} onContinue={() => resume(view.seat)} />;
  else if (view.kind === 'pick') body = <PickSeat code={view.code} busy={view.busy} heldInRoom={view.heldInRoom} continueAs={view.continueAs} canTake={view.canTake}
    refusal={view.refusal} onPick={pick} onContinue={resume} />;
  else if (refused) body = <Refused seat={view.seat} title={refused} onBack={() => go('')} />;
  else if (screen === 'invite') body = <Invite seat={view.seat} onBack={() => go('')} />;
  else if (view.seat.role === 'org_leader' && screen === 'report') body = <OrgReport seat={view.seat} onBack={() => go('')} />;
  else if (view.seat.role === 'org_leader') body = <OrgHome seat={view.seat} onInvite={() => go('invite')} onReport={() => go('report')} />;
  else if (view.seat.role === 'traveler' && screen === 'new') body = <NewTrip seat={view.seat} onBack={() => go('')} onDone={() => go('')} />;
  else if ((view.seat.role === 'traveler' || view.seat.role === 'manager') && screen.startsWith('trip/')) {
    const id = screen.slice(5);
    body = <TripView seat={view.seat} id={id} onBack={() => go('')} onRevise={() => go(`revise/${id}`)} />;
  }
  else if (view.seat.role === 'traveler' && screen.startsWith('revise/')) {
    const id = screen.slice(7);
    body = <ReviseTrip seat={view.seat} id={id} onBack={() => go(`trip/${id}`)} onDone={() => go(`trip/${id}`)} />;
  }
  else if (view.seat.role === 'traveler') body = <MyTrips key={screen} seat={view.seat} justSeated={!!view.justSeated} onNew={() => { startNewTripForm(view.seat.seat_id); go('new'); }} onOpen={(id) => go(`trip/${id}`)} />;
  else if (view.seat.role === 'manager') body = <TeamTrips key={screen} seat={view.seat} justSeated={!!view.justSeated} onOpen={(id) => go(`trip/${id}`)} />;
  else body = <SeatHome seat={view.seat} justSeated={!!view.justSeated} />;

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
