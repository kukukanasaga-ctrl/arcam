<script>
  let {
    connectors = [],
    botUsername = '',
    busy = false,
    error = '',
    status = '',
    onConnect,
    onTest = null,
  } = $props();

  let modalConnector = $state(null);
  let modalValues = $state({});
  let modalError = $state('');
  let testingId = $state(null);
  let testResult = $state(null);

  const DISPLAY_NAMES = {
    telegram: 'Telegram Bot',
    email: 'Email (SMTP)',
    facebook: 'Facebook Page',
    linkedin: 'LinkedIn Organization',
  };

  function displayName(item) {
    return DISPLAY_NAMES[item.id] || item.name;
  }

  function iconKind(id) {
    if (['telegram', 'email', 'facebook', 'linkedin'].includes(id)) return id;
    return 'email';
  }

  function healthText(item) {
    if (!item.connected) {
      if (item.id === 'facebook') return 'OAuth integration ready';
      if (item.id === 'linkedin') return 'Requires Company Admin token';
      return 'Not connected';
    }
    if (item.id === 'telegram') {
      const handle = botUsername ? `@${botUsername}` : (item.account || 'Bot connected');
      return `Webhook active · ${handle}`;
    }
    return item.account || 'Connection is ready.';
  }

  function openConnect(item) {
    modalConnector = item;
    modalValues = {};
    for (const f of item.fields || []) modalValues[f.key] = '';
    modalError = '';
  }

  function closeConnect() {
    modalConnector = null;
    modalError = '';
  }

  async function submitConnect() {
    modalError = '';
    const fields = modalConnector?.fields || [];
    for (const f of fields) {
      const val = String(modalValues[f.key] || '').trim();
      if (f.required && !val) {
        modalError = `${f.label} is required.`;
        return;
      }
    }
    const ok = await onConnect(modalConnector.id, { ...modalValues });
    if (ok) {
      closeConnect();
    } else {
      modalError = 'Could not save. Check the fields and try again.';
    }
  }

  async function testConnection(item) {
    if (testingId) return;
    testingId = item.id;
    testResult = null;
    try {
      let ok = false;
      if (onTest) {
        ok = await onTest(item.id);
      } else {
        ok = Boolean(item.connected);
      }
      testResult = { id: item.id, ok };
    } catch {
      testResult = { id: item.id, ok: false };
    }
    testingId = null;
  }
</script>

<div class="stack">
  <header class="page-header">
    <div>
      <h1>Connectors</h1>
      <div class="sub">Manage integrations, verify webhook health, and send test payloads.</div>
    </div>
  </header>

  {#if error}<div class="msg err top-msg">{error}</div>{/if}
  {#if status}<div class="msg ok top-msg">{status}</div>{/if}

  {#if busy && connectors.length === 0}
    <div class="card empty-inline">Loading connectors...</div>
  {:else}
    <section class="connector-grid" aria-label="Connected apps">
      {#each connectors as item (item.id)}
        <article class="card connector-card">
          <div class="connector-top">
            <div class="connector-id">
              <div class="connector-icon {iconKind(item.id)}" aria-hidden="true">
                {#if item.id === 'telegram'}
                  <svg viewBox="0 0 24 24" width="21" height="21" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/></svg>
                {:else if item.id === 'email'}
                  <svg viewBox="0 0 24 24" width="21" height="21" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="4" width="20" height="16" rx="2"/><path d="m22 7-10 6L2 7"/></svg>
                {:else if item.id === 'facebook'}
                  <svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor"><path d="M14 8h3V4h-3a4 4 0 0 0-4 4v3H7v4h3v6h4v-6h3l1-4h-4V8z"/></svg>
                {:else}
                  <svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor"><path d="M4.98 3.5a2.5 2.5 0 1 1 0 5 2.5 2.5 0 0 1 0-5zM3 9h4v12H3zM9 9h3.8v1.7h.05c.53-1 1.83-2.05 3.77-2.05 4.03 0 4.78 2.65 4.78 6.1V21h-4v-5.5c0-1.3-.02-3-1.83-3-1.83 0-2.1 1.43-2.1 2.9V21H9z"/></svg>
                {/if}
              </div>
              <div class="connector-name">{displayName(item)}</div>
            </div>
            <span class={item.connected ? 'status-pill emerald' : 'status-pill slate'}>
              {#if item.connected}<span class="status-dot"></span>{/if}
              {item.connected ? 'Connected' : 'Not connected'}
            </span>
          </div>

          <p class="connector-desc">{item.description}</p>

          <div class={item.connected ? 'health-bar ok' : 'health-bar'}>
            {#if item.connected}
              <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="20 6 9 17 4 12"/></svg>
            {/if}
            <span>{healthText(item)}</span>
          </div>

          {#if testResult && testResult.id === item.id}
            <div class={testResult.ok ? 'test-feedback' : 'test-feedback bad'}>
              {testResult.ok ? 'Connection OK — credentials are active.' : 'Connection failed — check credentials.'}
            </div>
          {/if}

          <div class="connector-actions">
            {#if item.connected}
              <button type="button" class="secondary" onclick={() => openConnect(item)} disabled={busy}>
                Edit credentials
              </button>
              <button
                type="button"
                class="soft"
                onclick={() => testConnection(item)}
                disabled={busy || testingId === item.id}
              >
                {testingId === item.id ? 'Testing...' : 'Test Connection'}
              </button>
            {:else}
              <button type="button" class="primary" onclick={() => openConnect(item)} disabled={busy}>
                Connect
              </button>
            {/if}
          </div>
        </article>
      {/each}
    </section>
  {/if}

  {#if modalConnector}
    <div class="modal-backdrop" role="presentation" onclick={closeConnect}>
      <div
        class="modal card"
        role="dialog"
        aria-modal="true"
        aria-labelledby="connect-modal-title"
        tabindex="-1"
        onclick={(e) => e.stopPropagation()}
        onkeydown={(e) => { if (e.key === 'Escape') closeConnect(); }}
      >
        <h3 id="connect-modal-title">Connect {displayName(modalConnector)}</h3>
        <p>These credentials are saved to <code>.env</code> on the server. They are hidden on this page.</p>
        {#each modalConnector.fields || [] as f (f.key)}
          <div class="field" style="margin-top: 12px;">
            <label for="conn-{f.key}">{f.label}{#if !f.required} <span class="field-hint">optional</span>{/if}</label>
            <input
              id="conn-{f.key}"
              type={f.type === 'password' ? 'password' : 'text'}
              placeholder={f.placeholder || ''}
              autocomplete="off"
              bind:value={modalValues[f.key]}
              disabled={busy}
            />
          </div>
        {/each}
        {#if modalError}<div class="msg err">{modalError}</div>{/if}
        <div class="row end" style="margin-top: 20px;">
          <button type="button" class="secondary" onclick={closeConnect} disabled={busy}>
            Cancel
          </button>
          <button type="button" class="primary" onclick={submitConnect} disabled={busy}>
            {busy ? 'Saving...' : 'Save & connect'}
          </button>
        </div>
      </div>
    </div>
  {/if}
</div>
