import { createClient, type SupabaseClient } from '@supabase/supabase-js';

// The app holds only the publishable key, which is public by design: row-level security protects the data (ADR-009).
// Reads go through row-level security; every write is one database function called with .rpc(...).
let client: SupabaseClient | null = null;

export function supabase(): SupabaseClient {
  if (client) return client;
  const url = import.meta.env.VITE_SUPABASE_URL as string | undefined;
  const key = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY as string | undefined;
  if (!url || !key) throw new Error('VITE_SUPABASE_URL and VITE_SUPABASE_PUBLISHABLE_KEY must be set at build time');
  client = createClient(url, key, { auth: { persistSession: true, storageKey: 'travel-auth' } });
  return client;
}
