import { useEffect, useRef, useState } from 'react';
import QRCode from 'qrcode';
import { groupCode, shortLink, type Seat } from '../lib/session';
import { dismissInstall, installDismissed, onInstallPrompt, openInstallPrompt, standalone } from '../lib/install';

const ROLE_NAME = { traveler: 'Traveler', manager: 'Manager', org_leader: 'Org leader' } as const;

export function SeatLine({ seat }: { seat: Seat }) {
  return <p className="seatline">{ROLE_NAME[seat.role]} seat · {seat.persona}</p>;
}

export function RoomCode({ code }: { code: string }) {
  return <p className="hint">Demo room <span className="code" data-testid="room-code" data-code={code}>{groupCode(code)}</span></p>;
}

/** Org leader home (prototype #o-home), AC-11.1. */
export function OrgHome({ seat, onInvite, onReport }: { seat: Seat; onInvite: () => void; onReport: () => void }) {
  return (
    <section aria-labelledby="h-org">
      <h2 id="h-org">Org</h2>
      <SeatLine seat={seat} />
      <p className="msg">Your demo room is ready, with its seeded demo history.</p>
      <RoomCode code={seat.code} />
      <p className="sec">Org rule</p>
      <div className="card">
        <p><strong>{seat.org_rule === 'notice_only' ? 'Notice only' : 'Approval required'}</strong></p>
        <p className="hint">SAMPLE: configurable, not Walmart policy</p>
      </div>
      <button className="btn secondary" onClick={onReport}>Org report</button>
      <button className="btn" onClick={onInvite}>Invite</button>
    </section>
  );
}

/** Invite screen (prototype #st11-invite, #st11-copied, #st11-copyfail), AC-11.2, AC-11.5, AC-11.6. */
export function Invite({ seat, onBack }: { seat: Seat; onBack: () => void }) {
  const link = shortLink(seat.code);
  const [svg, setSvg] = useState('');
  const [qrFailed, setQrFailed] = useState(false);
  const [copy, setCopy] = useState<'idle' | 'copied' | 'failed'>('idle');
  const [flash, setFlash] = useState(false);
  const timer = useRef<number | undefined>(undefined);
  useEffect(() => {
    QRCode.toString(link, { type: 'svg', margin: 2, errorCorrectionLevel: 'M' }).then(setSvg, () => setQrFailed(true));
  }, [link]);
  const doCopy = async () => {
    try {
      if (!navigator.clipboard?.writeText) throw new Error('no clipboard');
      await navigator.clipboard.writeText(link);
      setCopy('copied');
      setFlash(true); window.clearTimeout(timer.current); timer.current = window.setTimeout(() => setFlash(false), 2000);   // CR-04: the button itself confirms, for 2 seconds
    } catch {
      setCopy('failed');
    }
  };
  return (
    <section aria-labelledby="h-invite">
      <h2 id="h-invite">Invite to this room</h2>
      <SeatLine seat={seat} />
      <RoomCode code={seat.code} />
      {qrFailed
        ? <p className="msg bad" role="alert">The QR code couldn't be drawn. Share the short link below instead.</p>
        : <div className="qr" role="img" aria-label="QR code for this room's link"
            dangerouslySetInnerHTML={{ __html: svg.replace(/<svg /, '<svg aria-hidden="true" focusable="false" ') }} />}
      <p className="sec">Short link</p>
      <p className="card"><span className="code link" data-testid="short-link">{link}</span></p>
      <button className="btn" onClick={doCopy}>{flash ? 'Copied ✓' : 'Copy link'}</button>
      {copy === 'copied' && <p className="hint" role="status">Copied</p>}
      {copy === 'failed' && <p className="msg bad" role="alert">Couldn't copy. Select the text and copy it by hand.</p>}
      <p className="hint">Phones scan the QR code; laptops click the link pasted in the chat. Both open this same room.</p>
      <button className="btn secondary" onClick={onBack}>Back to Org</button>
    </section>
  );
}

/** The seat line above the choice: what this window has, and what this browser holds in the room (all its seats). */
function pickSeatLine(refused: boolean, heldInRoom: number): string {
  const holds = heldInRoom === 1 ? 'one seat' : `${heldInRoom} seats`;
  if (refused) return heldInRoom ? `No new seat · this browser holds ${holds} here` : 'No seat';
  if (standalone()) return 'Opened from the home-screen icon';                                     // prototype #st18-icon
  return heldInRoom ? 'This window has no seat yet · same device' : 'No seat yet · joined by link';
}

/** Seat choice in a room (prototype #st11-guest, #st10-scan, #st10-window2, #st10-full; "Continue as" as in #st18-continue).
 *  continueAs: this browser's seats here that no open window uses, newest first. canTake: fewer than 3 held (NL-18)
 *  and the room is not full (NL-17). refusal: the full room or the 3-seat message. AC-10.3, AC-10.4, AC-10.7, AC-11.3. */
export function PickSeat({ code, heldInRoom, continueAs, canTake, refusal, busy, onPick, onContinue }: {
  code: string; heldInRoom: number; continueAs: Seat[]; canTake: boolean; refusal: string | null; busy: boolean;
  onPick: (r: 'traveler' | 'manager') => void; onContinue: (s: Seat) => void;
}) {
  const held = continueAs.length;
  return (
    <section aria-labelledby="h-pick">
      <h2 id="h-pick">{refusal ? 'Room link' : 'Pick a seat'}</h2>
      <p className="seatline">{pickSeatLine(!!refusal, heldInRoom)}</p>
      <RoomCode code={code} />
      {refusal && <p className="msg bad" role="alert">{refusal}</p>}
      {held > 0 && <>
        <p className="sec">Continue as</p>
        {continueAs.map((s) => (
          <button key={s.seat_id} className="btn" disabled={busy} onClick={() => onContinue(s)}>{ROLE_NAME[s.role]} · {s.persona}</button>
        ))}
      </>}
      {canTake && <>
        {held > 0 && <p className="sec">Take a new seat</p>}
        <button className="btn" disabled={busy} onClick={() => onPick('traveler')}>Traveler</button>
        <button className="btn" disabled={busy} onClick={() => onPick('manager')}>Manager</button>
        <p className="hint">You get an invented demo name. No sign-up, no name, email or phone number.</p>
        <p className="hint">Nothing to install, no app store, no sign-up.</p>
        <p className="msg">Only Traveler and Manager. The org-leader seat belongs to the guest who opened the room.</p>
      </>}
    </section>
  );
}

/** Supabase refused a new guest sign-in: 30 an hour per network address (prototype #st10-limit), AC-10.6. */
export function Limited() {
  return (
    <section aria-labelledby="h-limit">
      <h2 id="h-limit">Room link</h2>
      <p className="seatline">No seat</p>
      <p className="msg bad" role="alert">Too many people joined in the last hour. Try again in a few minutes.</p>
      <p className="hint">No seat is taken and no room is created. Guests who already hold a seat keep working.</p>
    </section>
  );
}

/** A room link that reached 30 days just now (prototype #st11-closed, AC-11.4), or closed earlier or never existed
 *  (prototype #st10-closed). */
export function Closed({ expired, onOpenOwn }: { expired: boolean; onOpenOwn: () => void }) {
  return (
    <section aria-labelledby="h-closed">
      <h2 id="h-closed">Room link</h2>
      <p className="seatline">{expired ? 'No seat · a room opened 30 days ago' : 'No seat'}</p>
      <p className="msg bad">This room has closed</p>
      <p className="hint">A room closes 30 days after it opens, and its trips, personas and history are deleted.</p>
      <button className="btn" onClick={onOpenOwn}>Open my own room</button>
    </section>
  );
}

/** A Manager seat's first screen (prototype #st10-persona), AC-10.3; the team's trips come with ST-02 and ST-03.
 *  A Traveler seat lands on My trips (ST-01, screens/Trips.tsx). */
export function SeatHome({ seat, justSeated }: { seat: Seat; justSeated: boolean }) {
  return (
    <section aria-labelledby="h-seat">
      <h2 id="h-seat">{seat.role === 'manager' ? 'Team trips' : 'My trips'}</h2>
      <SeatLine seat={seat} />
      {justSeated && <p className="msg" role="status">You are {seat.persona}, {ROLE_NAME[seat.role]}.</p>}
      <RoomCode code={seat.code} />
    </section>
  );
}

/** A link opened straight to a screen this seat may not use (AC-20.1; prototype #st20-trav-report, #st20-org-trip):
 *  the screen's name, the refusal and the way home, and none of the screen's data. */
export function Refused({ seat, title, onBack }: { seat: Seat; title: string; onBack: () => void }) {
  const back = seat.role === 'manager' ? 'Back to Team trips' : seat.role === 'org_leader' ? 'Back to Org' : 'Back to My trips';
  return (
    <section aria-labelledby="h-refused">
      <h2 id="h-refused">{title}</h2>
      <SeatLine seat={seat} />
      <p className="msg bad">Your seat can't do this</p>
      <button className="btn" onClick={onBack}>{back}</button>
    </section>
  );
}

/** The room this device opened, offered before any new room is created (AC-18.3, prototype #st18-own-room). */
export function OwnRoom({ seat, onContinue }: { seat: Seat; onContinue: () => void }) {
  return (
    <section aria-labelledby="h-own">
      <h2 id="h-own">Your room on this device</h2>
      <p className="seatline">This window has no seat yet · opened with no room link</p>
      <RoomCode code={seat.code} />
      <button className="btn" onClick={onContinue}>Continue as {ROLE_NAME[seat.role]} · {seat.persona}</button>
    </section>
  );
}

/** "Add to Home Screen" for a guest who joined (AC-18.4, prototype #st18-install): the browser's own prompt where it
 *  has one, the written steps where it does not; "Not now" hides it on this device and the app keeps working. */
export function InstallOffer() {
  const [hidden, setHidden] = useState(() => standalone() || installDismissed());
  const [steps, setSteps] = useState(false);
  const [, rerender] = useState(0);
  useEffect(() => onInstallPrompt(() => rerender((n) => n + 1)), []);
  if (hidden) return null;
  const add = async () => {
    if (!(await openInstallPrompt())) setSteps(true);
  };
  return (
    <div className="card" data-testid="install">
      <p><strong>Open this room in one tap next time</strong></p>
      <button className="btn secondary" onClick={add}>Add to Home Screen</button>
      <button className="btn secondary" onClick={() => { dismissInstall(); setHidden(true); }}>Not now</button>
      {steps && <>
        <p className="sec">On iPhone</p>
        <ol><li>Tap Share in Safari.</li><li>Tap Add to Home Screen.</li></ol>
      </>}
    </div>
  );
}
