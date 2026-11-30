import { supabase } from './supabase';

// One guest sign-in per browser (Supabase keeps it in localStorage); one seat per window (sessionStorage), ADR-007.
export type Role = 'traveler' | 'manager' | 'org_leader';
export type Seat = { seat_id: string; code: string; role: Role; persona: string; org_rule?: string };

const WINDOW_SEAT = 'travel.seat';
const OPENED_ROOM = 'travel.openedRoom';
export const ROOM_CODE = /^[0-9A-HJKMNP-TV-Z]{16}$/;

export async function signIn(): Promise<void> {
  const { data } = await supabase().auth.getSession();
  if (data.session) return;
  const { error } = await supabase().auth.signInAnonymously();
  if (error) throw error;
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

/** 'expired': this call closed the room (30 days, NL-09); 'closed': closed earlier, or never existed. */
export async function roomStatus(code: string): Promise<'open' | 'closed' | 'expired'> {
  const { data, error } = await supabase().rpc('room_status', { p_code: code });
  if (error) throw error;
  return data;
}

/** Reads a seat this sign-in holds, through row-level security. null: the seat is gone; a read error throws. */
export async function loadSeat(seat_id: string): Promise<Seat | null> {
  const { data, error } = await supabase().from('seats').select('id, role, persona, rooms(code, org_rule)').eq('id', seat_id).maybeSingle();
  if (error) throw new Error(error.message);
  if (!data) return null;
  const room = data.rooms as unknown as { code: string; org_rule: string } | null;
  if (!room) return null;
  return { seat_id: data.id, role: data.role as Role, persona: data.persona, code: room.code, org_rule: room.org_rule };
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
export function sayError(code: string): string {
  if (code === 'room_full') return 'This room is full. Ask the person who invited you to open a new room.';
  return 'Something went wrong. Check your connection and try again.';
}

export const shortLink = (code: string) => `${location.origin}${import.meta.env.BASE_URL}?r=${code}`;
export const groupCode = (code: string) => code.replace(/(.{4})(?=.)/g, '$1 ');
