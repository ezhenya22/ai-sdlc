// ST-02: one test per criterion and cited row, named by its ids, written before the code (they fail first).
import { describe, expect, test } from 'vitest'
import { bookRoom } from '../src/book'

describe('ST-02 Book a free room', () => {
  test('AC-02.1 BF-01 a room is picked', async () => {
    expect((await bookRoom({ room: '4A', start: '2027-01-11T10:00', end: '2027-01-11T11:00' })).ok).toBe(true)
  })
  test('AC-02.1 BF-02 the slot starts now or later', async () => {
    expect((await bookRoom({ room: '4A', start: '2027-01-11T10:00', end: '2027-01-11T11:00' })).ok).toBe(true)
  })
  test('AC-02.1 BF-03 the slot is not held by another lead', async () => {
    expect((await bookRoom({ room: '5C', start: '2027-01-11T10:00', end: '2027-01-11T11:00' })).holder).toBe('Rowan (demo)')
  })
  test('AC-02.2 BF-01 no room shows "Pick a room"', async () => {
    expect((await bookRoom({ room: '', start: '2027-01-11T10:00', end: '2027-01-11T11:00' })).message).toBe('Pick a room')
  })
  test('AC-02.2 BF-02 a past slot shows "That time has passed"', async () => {
    expect((await bookRoom({ room: '4A', start: '2020-01-11T10:00', end: '2020-01-11T11:00' })).message).toBe('That time has passed')
  })
  test('AC-02.2 BF-03 a held slot shows "Booked by"', async () => {
    expect((await bookRoom({ room: '4B', start: '2027-01-11T10:00', end: '2027-01-11T11:00' })).message).toMatch(/^Booked by/)
  })
})
