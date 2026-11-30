// ST-01: book a free room. The server decides (ADR-001); the screen shows the pack's messages word for word.
import type { SupabaseClient } from '@supabase/supabase-js'

export const MESSAGES = {
  room: 'Pick a room',
  past: 'That time has passed',
  order: 'End is before the start',
} as const

export async function bookSlot(db: SupabaseClient, room: string, start: Date, end: Date, key: string) {
  const { data, error } = await db.rpc('book_slot', {
    p_room: room, p_start: start.toISOString(), p_end: end.toISOString(), p_key: key,
  })
  if (error) return { ok: false as const, message: error.message }
  return { ok: true as const, booking: data }
}
