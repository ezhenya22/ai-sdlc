// ST-02: a booking is written only by the database function book_room (ADR-009 pattern); the app never writes a table.
import { db } from './db'

export async function bookRoom(input: { room: string; start: string; end: string }) {
  const { data, error } = await db.rpc('book_room', { p_room: input.room, p_start: input.start, p_end: input.end })
  if (error) return { ok: false, message: error.message }
  return { ok: true, holder: data.holder }
}
