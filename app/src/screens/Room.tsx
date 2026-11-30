import { useEffect, useState } from 'react';
import QRCode from 'qrcode';
import { groupCode, shortLink, type Seat } from '../lib/session';

const ROLE_NAME = { traveler: 'Traveler', manager: 'Manager', org_leader: 'Org leader' } as const;

export function SeatLine({ seat }: { seat: Seat }) {
  return <p className="seatline">{ROLE_NAME[seat.role]} seat · {seat.persona}</p>;
}

export function RoomCode({ code }: { code: string }) {
  return <p className="hint">Demo room <span className="code" data-testid="room-code" data-code={code}>{groupCode(code)}</span></p>;
}

/** Org leader home (prototype #o-home), AC-11.1. */
export function OrgHome({ seat, onInvite }: { seat: Seat; onInvite: () => void }) {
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
  useEffect(() => {
    QRCode.toString(link, { type: 'svg', margin: 2, errorCorrectionLevel: 'M' }).then(setSvg, () => setQrFailed(true));
  }, [link]);
  const doCopy = async () => {
    try {
      if (!navigator.clipboard?.writeText) throw new Error('no clipboard');
      await navigator.clipboard.writeText(link);
      setCopy('copied');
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
      {copy === 'copied' && <p className="msg" role="status">Copied</p>}
      {copy === 'failed' && <p className="msg bad" role="alert">Couldn't copy. Select the text and copy it by hand.</p>}
      <button className="btn" onClick={doCopy}>Copy link</button>
      <p className="hint">Phones scan the QR code; laptops click the link pasted in the chat. Both open this same room.</p>
      <button className="btn secondary" onClick={onBack}>Back to Org</button>
    </section>
  );
}

/** Seat choice for a guest who joined by link (prototype #st11-guest), AC-11.3. */
export function PickSeat({ code, onPick, busy }: { code: string; onPick: (r: 'traveler' | 'manager') => void; busy: boolean }) {
  return (
    <section aria-labelledby="h-pick">
      <h2 id="h-pick">Pick a seat</h2>
      <p className="seatline">No seat yet · joined by link</p>
      <RoomCode code={code} />
      <button className="btn" disabled={busy} onClick={() => onPick('traveler')}>Traveler</button>
      <button className="btn" disabled={busy} onClick={() => onPick('manager')}>Manager</button>
      <p className="hint">You get an invented demo name. No sign-up, no name, email or phone number.</p>
      <p className="msg">Only Traveler and Manager. The org-leader seat belongs to the guest who opened the room.</p>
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

/** A Traveler or Manager seat's first screen. ST-10 and ST-01 fill it in. */
export function SeatHome({ seat }: { seat: Seat }) {
  return (
    <section aria-labelledby="h-seat">
      <h2 id="h-seat">{seat.role === 'manager' ? 'Team trips' : 'My trips'}</h2>
      <SeatLine seat={seat} />
      <RoomCode code={seat.code} />
    </section>
  );
}

/** A screen the seat may not use, opened by its address (PM-20 for the invite screen). */
export function Refused({ seat, onBack }: { seat: Seat; onBack: () => void }) {
  return (
    <section aria-labelledby="h-refused">
      <h2 id="h-refused">Invite to this room</h2>
      <SeatLine seat={seat} />
      <p className="msg bad">Your seat can't do this</p>
      <button className="btn" onClick={onBack}>{seat.role === 'manager' ? 'Back to Team trips' : 'Back to My trips'}</button>
    </section>
  );
}
