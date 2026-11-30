// Defects on purpose: a direct table write (B04) and a key in the code (B09).
import { createClient } from '@supabase/supabase-js'
const db = createClient('https://demo.example.invalid', '@SECRET@')

export async function bookRoom(input: { room: string; start: string; end: string }) {
  return db.from('bookings')
    .insert({ room: input.room, starts_at: input.start, ends_at: input.end })
}
