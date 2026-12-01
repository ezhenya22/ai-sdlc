import { useEffect, useState } from 'react';
import { supabase } from './supabase';

/**
 * Live updates (ADR-011): listens on the room's private channel, which carries only "something changed" and is open
 * to sign-ins that hold a seat in the room. Returns a number that goes up after each change (debounced), so a screen
 * re-reads through its own seat. No trip data ever comes this way.
 */
export function useRoomSignal(roomId: string | undefined): number {
  const [tick, setTick] = useState(0);
  useEffect(() => {
    if (!roomId) return;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let alive = true;
    const c = supabase();
    let channel: ReturnType<typeof c.channel> | undefined;
    void (async () => {
      const { data } = await c.auth.getSession();
      await c.realtime.setAuth(data.session?.access_token ?? null);
      if (!alive) return;
      channel = c.channel(`room:${roomId}`, { config: { private: true } })
        .on('broadcast', { event: 'changed' }, () => {
          clearTimeout(timer);
          timer = setTimeout(() => setTick((t) => t + 1), 150);   // one submit sends a few signals: re-read once
        })
        // Re-read once the channel has joined: a change made between this screen's first read and the join would
        // otherwise wait for the next change to show (found in ST-02's notice test right after a reload).
        .subscribe((status) => { if (status === 'SUBSCRIBED') setTick((t) => t + 1); });
    })();
    return () => { alive = false; clearTimeout(timer); if (channel) void c.removeChannel(channel); };
  }, [roomId]);
  return tick;
}
