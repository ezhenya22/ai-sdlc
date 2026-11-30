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

export async function roomStatus(code: string): Promise<'open' | 'closed'> {
  const { data, error } = await supabase().rpc('room_status', { p_code: code });
  if (error) throw error;
  return data;
}

/** Reads a seat this sign-in holds, through row-level security. */
export async function loadSeat(seat_id: string): Promise<Seat | null> {
  const { data, error } = await supabase().from('seats').select('id, role, persona, rooms(code, org_rule)').eq('id', seat_id).maybeSingle();
  if (error || !data) return null;
  const room = data.rooms as unknown as { code: string; org_rule: string } | null;
  if (!room) return null;
  return { seat_id: data.id, role: data.role as Role, persona: data.persona, code: room.code, org_rule: room.org_rule };
}

export async function openRoom(): Promise<Seat> {
  const { data, error } = await supabase().rpc('open_room');
  if (error) throw error;
  const s = data as Seat;
  keepOpenedRoom(s);
  keepWindowSeat(s);
  return s;
}

export async function takeSeat(code: string, role: 'traveler' | 'manager'): Promise<Seat> {
  const { data, error } = await supabase().rpc('take_seat', { p_code: code, p_role: role });
  if (error) throw new Error(error.message);
  const s = data as Seat;
  keepWindowSeat(s);
  return s;
}

export const shortLink = (code: string) => `${location.origin}${import.meta.env.BASE_URL}?r=${code}`;
export const groupCode = (code: string) => code.replace(/(.{4})(?=.)/g, '$1 ');
