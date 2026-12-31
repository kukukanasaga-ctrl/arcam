import { supabase } from './supabase.js';

const TABLES = {
  apps: 'apps',
  messages: 'messages',
};

/**
 * Subscribe to Supabase Realtime Postgres changes for a table.
 * Needs a signed-in Supabase Auth access token; calls onChange on each change.
 */
export function startLiveSubscription({ name, token, onChange, onStatus }) {
  if (!supabase) return () => {};
  if (!token || token.split('.').length !== 3) return () => {};
  const table = TABLES[name];
  if (!table) return () => {};

  supabase.realtime.setAuth(token);
  let stopped = false;
  const channel = supabase.channel(`live-${name}`);

  channel
    .on('postgres_changes', { event: '*', schema: 'public', table }, () => {
      if (!stopped) onChange?.({ table });
    })
    .subscribe((status) => {
      if (stopped) return;
      if (status === 'SUBSCRIBED') onStatus?.('live');
      else if (status === 'CHANNEL_ERROR' || status === 'TIMED_OUT') onStatus?.('error');
      else onStatus?.('connecting');
    });

  return () => {
    stopped = true;
    try {
      supabase.removeChannel(channel);
    } catch {}
  };
}
