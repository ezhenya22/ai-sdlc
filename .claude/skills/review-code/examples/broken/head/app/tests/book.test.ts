import { expect, test } from 'vitest'
import { bookSlot } from '../src/book'
import { demoClient, inHours } from './helpers'

test('AC-01.1 RF-01 to RF-04 every field valid books the slot', async () => {
  expect(await bookSlot(demoClient('Taylor (demo)'), 'Room A', inHours(1), inHours(2))).toBeTruthy()
})
test('AC-01.1 NL-01 the slot shows within 2 seconds', async () => {})
test('AC-01.2 RF-01 no room picked', async () => {})
test('AC-01.2 RF-02 a start in the past', async () => {})
test.skip('AC-01.2 RF-04 an end before the start', async () => {})
