// ST-01: the room list is read through row-level security; nothing here writes.
import { db } from './db'

export async function listRooms() {
  const { data } = await db.from('rooms').select('id, name, held')
  return data ?? []
}
