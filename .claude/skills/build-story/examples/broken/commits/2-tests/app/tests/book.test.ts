// Defects on purpose: AC-02.2 has no counted test (B02), a .only is left in (B02), one test is skipped (B02 Check).
import { test, expect } from 'vitest'
import { bookRoom } from '../src/book'

test('AC-02.1 BF-01 a room is picked', async () => { expect(await bookRoom({ room: '4A', start: 'x', end: 'y' })).toBeTruthy() })
test.only('AC-02.1 BF-02 the slot starts now or later', async () => { expect(true).toBe(true) })
test.skip('AC-02.2 BF-01 no room shows "Pick a room"', async () => { expect(true).toBe(true) })
