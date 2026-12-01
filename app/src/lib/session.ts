import { supabase } from './supabase';

// One guest sign-in per browser (Supabase keeps it in localStorage); one seat per window (sessionStorage), ADR-007.
export type Role = 'traveler' | 'manager' | 'org_leader';
export type Seat = { seat_id: string; code: string; role: Role; persona: string; org_rule?: string; room_id?: string };

const WINDOW_SEAT = 'travel.seat';
const OPENED_ROOM = 'travel.openedRoom';
export const ROOM_CODE = /^[0-9A-HJKMNP-TV-Z]{16}$/;

/** This browser's guest sign-in. A kept sign-in is checked with the server first: one deleted when its rooms closed
 *  (ST-11, close_expired_rooms) would still hold a valid token for up to an hour, so it is replaced, not trusted. */
export async function signIn(): Promise<void> {
  const { data } = await supabase().auth.getSession();
  if (data.session) {
    const { data: who, error } = await supabase().auth.getUser();
    if (!error && who.user) return;
    if (error && !/not.*found|does not exist|invalid|jwt/i.test(error.message) && error.status !== 401 && error.status !== 403) throw new Error(error.message);
    await supabase().auth.signOut({ scope: 'local' });
  }
  const { error } = await supabase().auth.signInAnonymously();
  if (error) throw new Error(error.status === 429 ? 'rate_limited' : error.message);       // NL-10, Supabase's own limit
}

/** The seats this browser's sign-in holds in a room, newest first (ADR-007: up to 3, one per window). */
export async function browserSeats(code: string): Promise<Seat[]> {
  const { data, error } = await supabase().from('seats').select('id, role, persona, taken_at, rooms!inner(code, org_rule)')
    .eq('rooms.code', code).order('taken_at', { ascending: false });
  if (error) throw new Error(error.message);
  return (data ?? []).map((d) => {
    const room = d.rooms as unknown as { code: string; org_rule: string };
    return { seat_id: d.id, role: d.role as Role, persona: d.persona, code: room.code, org_rule: room.org_rule };
  });
}

// Each window holds a lock named after its seat while it shows it (ADR-007, Web Locks), so another window of the same
// browser knows which seats are in use. A browser without Web Locks treats every seat as free.
const lockName = (seat_id: string) => `travel-seat-${seat_id}`;
export function holdSeat(seat_id: string): void {
  void navigator.locks?.request(lockName(seat_id), { ifAvailable: true }, (lock) => (lock ? new Promise<void>(() => undefined) : undefined));
}
export async function seatsOpenElsewhere(): Promise<Set<string>> {
  const q = await navigator.locks?.query();
  return new Set((q?.held ?? []).map((l) => l.name ?? '').filter((n) => n.startsWith('travel-seat-')).map((n) => n.slice('travel-seat-'.length)));
}

export function windowSeat(): { seat_id: string; code: string } | null {
  try { return JSON.parse(sessionStorage.getItem(WINDOW_SEAT) ?? 'null'); } catch { return null; }
}
export function keepWindowSeat(s: Seat) {
  sessionStorage.setItem(WINDOW_SEAT, JSON.stringify({ seat_id: s.seat_id, code: s.code }));
}
export function openedRoom(): { seat_id: string; code: string } | null {
  try { return JSON.parse(localStorage.getItem(OPENED_ROOM) ?? 'null'); } catch { return null; }
}
function keepOpenedRoom(s: Seat) {
  localStorage.setItem(OPENED_ROOM, JSON.stringify({ seat_id: s.seat_id, code: s.code }));
}

/** 'expired': this call closed the room (30 days, NL-09); 'closed': closed earlier, or never existed; 'full': 24 seats
 *  taken (NL-17). */
export type RoomStatus = 'open' | 'closed' | 'expired' | 'full';
export async function roomStatus(code: string): Promise<RoomStatus> {
  const { data, error } = await supabase().rpc('room_status', { p_code: code });
  if (error) throw error;
  return data;
}

/** Reads a seat this sign-in holds, through row-level security. null: the seat is gone; a read error throws. */
export async function loadSeat(seat_id: string): Promise<Seat | null> {
  const { data, error } = await supabase().from('seats').select('id, role, persona, rooms(id, code, org_rule)').eq('id', seat_id).maybeSingle();
  if (error) throw new Error(error.message);
  if (!data) return null;
  const room = data.rooms as unknown as { id: string; code: string; org_rule: string } | null;
  if (!room) return null;
  return { seat_id: data.id, role: data.role as Role, persona: data.persona, code: room.code, org_rule: room.org_rule, room_id: room.id };
}

// A request key per action (ADR-009): kept in this window until the reply is stored, so a retry or a reload before
// the reply sends the same key and the server returns the first result instead of writing twice.
function requestKey(action: string): string {
  const k = `travel.request.${action}`;
  const kept = sessionStorage.getItem(k);
  if (kept) return kept;
  const fresh = crypto.randomUUID();
  sessionStorage.setItem(k, fresh);
  return fresh;
}
const doneWith = (action: string) => sessionStorage.removeItem(`travel.request.${action}`);

export async function openRoom(): Promise<Seat> {
  const { data, error } = await supabase().rpc('open_room', { p_request: requestKey('open_room') });
  if (error) throw new Error(error.message);
  const s = data as Seat;
  keepOpenedRoom(s);
  keepWindowSeat(s);
  doneWith('open_room');
  return s;
}

export async function takeSeat(code: string, role: 'traveler' | 'manager'): Promise<Seat> {
  const action = `take_seat.${code}.${role}`;
  const { data, error } = await supabase().rpc('take_seat', { p_code: code, p_role: role, p_request: requestKey(action) });
  if (error) throw new Error(error.message);
  const s = data as Seat;
  keepWindowSeat(s);
  doneWith(action);
  return s;
}

/** The words a person sees for a server refusal: the PRD's own where it has them. */
export const FULL = 'This room is full. Ask the person who invited you to open a new room.';
export const THREE_OPEN = 'This browser already holds 3 seats in this room. Use one of its windows.';
export const RATE_LIMITED = 'Too many people joined in the last hour. Try again in a few minutes.';
export function sayError(code: string): string {
  if (code === 'room_full') return FULL;
  if (code === 'seat_limit') return THREE_OPEN;
  if (code === 'rate_limited') return RATE_LIMITED;
  return 'Something went wrong. Check your connection and try again.';
}

export const shortLink = (code: string) => `${location.origin}${import.meta.env.BASE_URL}?r=${code}`;
export const groupCode = (code: string) => code.replace(/(.{4})(?=.)/g, '$1 ');
