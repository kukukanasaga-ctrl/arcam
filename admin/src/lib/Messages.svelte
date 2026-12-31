<script>
  let {
    threads = [],
    apps = [],
    busy = false,
    error = '',
    status = '',
    onReply,
    onMarkRead,
    onRefresh,
    onOpenApplicant = null,
  } = $props();

  let selectedChatId = $state(null);
  let replyText = $state('');
  let search = $state('');

  const QUICK_REPLIES = [
    {
      label: 'Here is your direct application form link...',
      text: 'Hello! Here is your direct application form link. Open the bot and use /apply to start your application.',
    },
    {
      label: 'You have been shortlisted! Please pick an interview slot...',
      text: 'Congratulations! You have been shortlisted. Please pick an interview slot from the options we sent you.',
    },
    {
      label: 'Thank you for applying to ARC...',
      text: 'Thank you for applying to ARC. We received your application and will contact you soon.',
    },
  ];

  let appByChat = $derived.by(() => {
    const map = new Map();
    for (const a of apps || []) {
      if (a.chat_id != null && !map.has(a.chat_id)) map.set(a.chat_id, a);
    }
    return map;
  });

  $effect(() => {
    if (selectedChatId === null && threads.length > 0) {
      selectedChatId = threads[0].chat_id;
    }
    if (selectedChatId !== null && !threads.some((t) => t.chat_id === selectedChatId)) {
      selectedChatId = threads.length ? threads[0].chat_id : null;
    }
  });

  let selectedThread = $derived(threads.find((t) => t.chat_id === selectedChatId) || null);
  let selectedApp = $derived(selectedThread ? appByChat.get(selectedThread.chat_id) || null : null);

  let selectedJobTitle = $derived.by(() => {
    if (!selectedThread) return '';
    if (selectedApp?.job_title) return selectedApp.job_title;
    const msgs = selectedThread.messages || [];
    for (let i = msgs.length - 1; i >= 0; i--) {
      if (msgs[i].job_title) return msgs[i].job_title;
    }
    return '';
  });

  let selectedHandle = $derived.by(() => {
    const raw = String(selectedApp?.answers?.username || '').trim();
    if (!raw) return '';
    return raw.startsWith('@') ? raw : `@${raw}`;
  });

  let filteredThreads = $derived(
    search.trim()
      ? threads.filter((t) => {
          const q = search.toLowerCase();
          return (
            (t.user_name || '').toLowerCase().includes(q) ||
            (t.last_text || '').toLowerCase().includes(q) ||
            String(t.chat_id).includes(q)
          );
        })
      : threads
  );

  let dateSeparator = $derived(
    selectedThread && selectedThread.messages && selectedThread.messages.length
      ? longDate(selectedThread.messages[0].created_at || selectedThread.last_at)
      : ''
  );

  function selectThread(chatId) {
    selectedChatId = chatId;
    replyText = '';
    if (onMarkRead) onMarkRead(chatId);
  }

  async function sendReply() {
    const text = replyText.trim();
    if (!text || !selectedChatId || busy) return;
    const ok = await onReply(selectedChatId, text);
    if (ok) replyText = '';
  }

  function useTemplate(t) {
    replyText = t.text;
  }

  function threadLabel(t) {
    return t.user_name ? `${t.user_name}` : `Chat ${t.chat_id}`;
  }

  function threadJobTitle(t) {
    if (t.chat_id != null) {
      const app = appByChat.get(t.chat_id);
      if (app?.job_title) return app.job_title;
    }
    const msgs = t.messages || [];
    for (let i = msgs.length - 1; i >= 0; i--) {
      if (msgs[i].job_title) return msgs[i].job_title;
    }
    return '';
  }

  function initials(name) {
    const parts = (name || '').trim().split(/\s+/).filter(Boolean);
    if (parts.length === 0) return '?';
    if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
    return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
  }

  function formatTime(v) {
    if (!v) return '';
    const m = String(v).match(/(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})/);
    if (!m) return String(v).slice(11, 16);
    let h = parseInt(m[4], 10);
    const min = m[5];
    const ampm = h >= 12 ? 'PM' : 'AM';
    h = h % 12 || 12;
    return `${h}:${min} ${ampm}`;
  }

  function longDate(v) {
    if (!v) return '';
    const m = String(v).match(/(\d{4})-(\d{2})-(\d{2})/);
    if (!m) return '';
    const d = new Date(`${m[1]}-${m[2]}-${m[3]}T00:00:00`);
    return d.toLocaleDateString('en-US', {
      weekday: 'long',
      year: 'numeric',
      month: 'long',
      day: 'numeric',
    });
  }
</script>

<div class="stack">
  <header class="page-header">
    <div>
      <h1>Message</h1>
      <div class="sub">Unified Telegram candidate inbox with one-click recruitment templates</div>
    </div>
  </header>

  {#if error}<div class="msg err top-msg">{error}</div>{/if}

  <div class="inbox">
    <aside class="card thread-panel">
      <div class="thread-head">
        <span class="thread-heading">Conversations ({threads.length})</span>
        <div class="thread-head-right">
          <span class="bot-live"><span class="live-dot"></span>Bot Live</span>
          <button type="button" class="refresh-btn" onclick={() => onRefresh && onRefresh()} disabled={busy} title="Refresh conversations" aria-label="Refresh conversations">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a9 9 0 1 1-3-6.7"/><polyline points="21 3 21 9 15 9"/></svg>
          </button>
        </div>
      </div>

      <div class="search-wrap">
        <svg class="search-icon" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>
        <input type="text" class="search" placeholder="Search conversations..." bind:value={search} />
      </div>

      <div class="thread-scroll">
        {#if filteredThreads.length === 0}
          <div class="empty">No messages yet.</div>
        {:else}
          {#each filteredThreads as t (t.chat_id)}
            <button
              type="button"
              class={t.chat_id === selectedChatId ? 'thread active' : 'thread'}
              onclick={() => selectThread(t.chat_id)}
            >
              <div class="avatar-wrap">
                <span class="avatar">{initials(threadLabel(t))}</span>
              </div>
              <div class="thread-body">
                <div class="thread-row">
                  <span class="name">{threadLabel(t)}</span>
                  <span class="time">{formatTime(t.last_at)}</span>
                </div>
                {#if threadJobTitle(t)}
                  <div class="job-tag">{threadJobTitle(t)}</div>
                {/if}
                <div class="preview">{t.last_text}</div>
              </div>
              {#if t.unread > 0}
                <span class="unread">{t.unread}</span>
              {/if}
            </button>
          {/each}
        {/if}
      </div>
    </aside>

    <section class="card chat-panel">
      {#if !selectedThread}
        <div class="empty chat-empty">Select a conversation to view messages.</div>
      {:else}
        <header class="chat-head">
          <div class="chat-head-left">
            <span class="avatar avatar-lg">{initials(threadLabel(selectedThread))}</span>
            <div class="chat-ident">
              <div class="chat-name-row">
                <span class="chat-name">{threadLabel(selectedThread)}</span>
                {#if selectedApp}
                  <span class="badge {selectedApp.status}">{selectedApp.status}</span>
                {/if}
              </div>
              <div class="chat-sub">
                Chat ID: {selectedThread.chat_id}{#if selectedHandle} · {selectedHandle}{/if}
                {#if selectedJobTitle} · {selectedJobTitle}{/if}
              </div>
            </div>
          </div>
          <button
            type="button"
            class="profile-btn"
            onclick={() => onOpenApplicant && onOpenApplicant(selectedThread.chat_id)}
          >
            View Applicant Profile
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14"/><polyline points="12 5 19 12 12 19"/></svg>
          </button>
        </header>

        <div class="messages">
          {#if dateSeparator}
            <div class="date-sep">
              <span class="date-line-h"></span>
              <span class="date-label">{dateSeparator}</span>
              <span class="date-line-h"></span>
            </div>
          {/if}
          {#each selectedThread.messages as m (m.id)}
            <div class={m.direction === 'out' ? 'bubble-row out' : 'bubble-row in'}>
              <div class={m.direction === 'out' ? 'bubble out' : 'bubble in'}>
                <div class="text">{m.text}</div>
              </div>
              <div class="msg-meta">{formatTime(m.created_at)}</div>
            </div>
          {/each}
        </div>

        {#if status && status.includes('sent')}
          <div class="reply-sent">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>
            {status}
          </div>
        {/if}

        <div class="composer">
          <div class="quick-replies" aria-label="Quick replies">
            {#each QUICK_REPLIES as tpl (tpl.label)}
              <button type="button" class="quick-chip" onclick={() => useTemplate(tpl)} disabled={busy}>
                + {tpl.label}
              </button>
            {/each}
          </div>
          <div class="reply-bar">
            <input
              type="text"
              class="reply-input"
              placeholder="Type a reply via Telegram Bot..."
              bind:value={replyText}
              disabled={busy}
              onkeydown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault();
                  sendReply();
                }
              }}
            />
            <button type="button" class="send" onclick={sendReply} disabled={busy || !replyText.trim()}>
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/></svg>
              Send
            </button>
          </div>
        </div>
      {/if}
    </section>
  </div>
</div>

<style>
  .inbox {
    display: grid;
    grid-template-columns: minmax(0, 4fr) minmax(0, 8fr);
    gap: 16px;
    height: calc(100vh - 220px);
    min-height: 480px;
  }
  .thread-panel {
    padding: 0;
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }
  .thread-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding: 14px 16px;
    border-bottom: 1px solid var(--line-soft);
  }
  .thread-heading {
    font-size: 14px;
    font-weight: 700;
    color: var(--text-strong);
  }
  .thread-head-right {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .bot-live {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    font-size: 11.5px;
    font-weight: 650;
    color: var(--ok);
  }
  .live-dot {
    width: 7px;
    height: 7px;
    border-radius: 999px;
    background: var(--ok);
  }
  .refresh-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    padding: 5px;
    border-radius: 8px;
    background: transparent;
    color: var(--muted);
    border: 1px solid transparent;
  }
  .refresh-btn:hover:not(:disabled) { background: var(--panel); color: var(--text-strong); filter: none; }
  .search-wrap {
    position: relative;
    margin: 12px 14px 8px;
  }
  .search-icon {
    position: absolute;
    left: 11px;
    top: 50%;
    transform: translateY(-50%);
    color: var(--muted);
    pointer-events: none;
  }
  .search {
    width: 100%;
    border: 1px solid var(--line);
    border-radius: 10px;
    padding: 9px 12px 9px 32px;
    font-size: 13px;
    background: var(--input-bg);
    color: var(--text);
    box-sizing: border-box;
  }
  .thread-scroll {
    flex: 1;
    overflow-y: auto;
    padding: 4px 10px 12px;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .thread {
    display: flex;
    align-items: flex-start;
    gap: 10px;
    width: 100%;
    text-align: left;
    border: 1px solid transparent;
    background: transparent;
    padding: 11px;
    border-radius: 12px;
    cursor: pointer;
  }
  .thread:hover { background: var(--panel); filter: none; }
  .thread.active { background: var(--accent-soft); border-color: var(--accent-border); }
  .avatar-wrap { flex-shrink: 0; }
  .avatar {
    width: 38px;
    height: 38px;
    border-radius: 999px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    background: var(--accent);
    color: #fff;
    font-size: 12px;
    font-weight: 700;
    flex-shrink: 0;
  }
  .avatar-lg { width: 42px; height: 42px; font-size: 13px; }
  .thread-body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 3px; }
  .thread-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
  }
  .thread .name { font-weight: 700; font-size: 13.5px; color: var(--text-strong); }
  .thread .time { font-size: 11px; color: var(--muted); white-space: nowrap; }
  .thread .job-tag {
    align-self: flex-start;
    font-size: 10.5px;
    font-weight: 600;
    color: var(--accent);
    background: var(--card);
    border: 1px solid var(--accent-border);
    border-radius: 6px;
    padding: 1px 6px;
    max-width: 100%;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .thread .preview {
    font-size: 12px;
    color: var(--muted);
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }
  .unread {
    background: var(--warn);
    color: #fff;
    border-radius: 999px;
    padding: 1px 7px;
    font-size: 11px;
    font-weight: 700;
    flex-shrink: 0;
  }
  .empty { padding: 18px; color: var(--muted); font-size: 13px; text-align: center; }
  .chat-panel {
    padding: 0;
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }
  .chat-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 14px 18px;
    border-bottom: 1px solid var(--line-soft);
    flex-wrap: wrap;
  }
  .chat-head-left { display: flex; align-items: center; gap: 11px; min-width: 0; }
  .chat-ident { min-width: 0; }
  .chat-name-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .chat-name { font-size: 15px; font-weight: 700; color: var(--text-strong); }
  .chat-sub { font-size: 12px; color: var(--muted); margin-top: 3px; }
  .profile-btn {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    background: var(--card);
    border: 1px solid var(--line);
    color: var(--text);
    border-radius: 10px;
    padding: 8px 12px;
    font-size: 12.5px;
    font-weight: 600;
  }
  .profile-btn:hover:not(:disabled) { background: var(--card-hover); filter: none; }
  .messages {
    flex: 1;
    overflow-y: auto;
    padding: 16px 18px;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .date-sep { display: flex; align-items: center; gap: 10px; margin-bottom: 2px; }
  .date-line-h { flex: 1; height: 1px; background: var(--line-soft); }
  .date-label { font-size: 11px; color: var(--muted); white-space: nowrap; }
  .bubble-row { display: flex; flex-direction: column; max-width: 72%; }
  .bubble-row.in { align-self: flex-start; }
  .bubble-row.out { align-self: flex-end; align-items: flex-end; }
  .bubble { padding: 10px 14px; border-radius: 14px; font-size: 13.5px; line-height: 1.45; }
  .bubble.in { background: var(--panel); border: 1px solid var(--line-soft); border-bottom-left-radius: 4px; }
  .bubble.out { background: var(--accent); color: #fff; border-bottom-right-radius: 4px; }
  .bubble .text { white-space: pre-wrap; word-break: break-word; }
  .msg-meta { display: flex; align-items: center; gap: 4px; font-size: 10.5px; color: var(--muted); margin-top: 4px; }
  .reply-sent {
    align-self: center;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    margin: 2px 18px 6px;
    background: var(--ok-soft);
    color: var(--ok);
    border: 1px solid var(--ok-border);
    padding: 4px 12px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 650;
    width: fit-content;
  }
  .composer { border-top: 1px solid var(--line-soft); padding: 10px 16px 14px; display: flex; flex-direction: column; gap: 10px; }
  .quick-replies { display: flex; gap: 8px; overflow-x: auto; padding-bottom: 2px; }
  .quick-chip {
    flex-shrink: 0;
    border: 1px solid var(--line);
    background: var(--panel);
    color: var(--muted);
    border-radius: 999px;
    padding: 5px 11px;
    font-size: 11.5px;
    font-weight: 500;
    white-space: nowrap;
  }
  .quick-chip:hover:not(:disabled) { border-color: var(--accent-border); color: var(--accent); background: var(--accent-soft); filter: none; }
  .reply-bar { display: flex; align-items: center; gap: 8px; }
  .reply-input {
    flex: 1;
    border: 1px solid var(--line);
    border-radius: 10px;
    padding: 10px 14px;
    font-size: 13.5px;
    background: var(--input-bg);
    color: var(--text);
  }
  .send {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    background: var(--accent);
    color: #fff;
    border: 0;
    border-radius: 10px;
    padding: 10px 16px;
    cursor: pointer;
    font-weight: 650;
    font-size: 13px;
  }
  .send:disabled { opacity: 0.5; cursor: default; }
  .chat-empty { margin: auto; }
  @media (max-width: 1040px) {
    .inbox { grid-template-columns: 1fr; height: auto; }
    .thread-panel { max-height: 320px; }
    .chat-panel { min-height: 480px; }
  }
</style>
