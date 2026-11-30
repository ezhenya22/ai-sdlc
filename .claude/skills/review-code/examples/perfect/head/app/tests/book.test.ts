import { describe, expect, test } from 'vitest'
import { bookSlot, MESSAGES } from '../src/book'
import { demoClient, inHours } from './helpers'

describe('ST-01 book a free room', () => {
  test('AC-01.1 RF-01 a room picked books the slot', async () => {
    const r = await bookSlot(demoClient('Taylor (demo)'), 'Room A', inHours(1), inHours(2), 'k-1')
    expect(r.ok).toBe(true)
  })
  test('AC-01.1 RF-02 a start now or later books the slot', async () => {
    const r = await bookSlot(demoClient('Taylor (demo)'), 'Room B', inHours(0), inHours(1), 'k-6')
    expect(r.ok).toBe(true)
  })
  test('AC-01.1 RF-04 an end after the start books the slot', async () => {
    const r = await bookSlot(demoClient('Taylor (demo)'), 'Room C', inHours(3), inHours(4), 'k-7')
    expect(r.ok).toBe(true)
  })
  test('AC-01.1 NL-01 the slot shows within 2 seconds', async () => {
    const seen = await demoClient('Quinn (demo)').waitForBooking('Room A', 2000)
    expect(seen.persona).toBe('Taylor (demo)')
  })
  test('AC-01.2 RF-01 no room picked shows "Pick a room"', async () => {
    const r = await bookSlot(demoClient('Taylor (demo)'), '', inHours(1), inHours(2), 'k-2')
    expect(r).toEqual({ ok: false, message: MESSAGES.room })
  })
  test('AC-01.2 RF-02 a start in the past shows "That time has passed"', async () => {
    const r = await bookSlot(demoClient('Taylor (demo)'), 'Room A', inHours(-1), inHours(1), 'k-3')
    expect(r).toEqual({ ok: false, message: MESSAGES.past })
  })
  test('AC-01.2 RF-04 an end before the start shows "End is before the start"', async () => {
    const r = await bookSlot(demoClient('Taylor (demo)'), 'Room A', inHours(2), inHours(1), 'k-4')
    expect(r).toEqual({ ok: false, message: MESSAGES.order })
  })
  test('AC-01.3 NL-02 a booking longer than the limit is refused', async () => {
    const r = await bookSlot(demoClient('Taylor (demo)'), 'Room A', inHours(1), inHours(30), 'k-5')
    expect(r.ok).toBe(false)
  })
})
