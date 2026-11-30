// ST-01: book a free room (broken fixture: every K rule should fire on this story).
import type { SupabaseClient } from '@supabase/supabase-js'

export async function bookSlot(db: SupabaseClient, room: string, start: Date, end: Date) {
  if (!room) return { ok: false, message: 'Please choose a room' }
  const { data, error } = await db.from('bookings').insert({ room, starts_at: start, ends_at: end })
  if (error) return { ok: false, message: 'Something went wrong' }
  return { ok: true, booking: data }
}
