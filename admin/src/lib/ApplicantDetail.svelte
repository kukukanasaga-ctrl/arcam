<script>
  let {
    app = null,
    fields = [],
    openSlots = 0,
    telegramReady = false,
    busy = false,
    onDecide,
  } = $props();

  let confirmChoice = $state('');

  function safeTelegramHref(raw) {
    const clean = String(raw || '').trim().replace(/^@/, '');
    return /^[A-Za-z0-9_]{3,32}$/.test(clean) ? `https://t.me/${clean}` : '';
  }

  function safeEmailHref(raw) {
    const clean = String(raw || '').trim();
    return /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(clean) ? `mailto:${clean}` : '';
  }

  function parseReview(raw) {
    const text = String(raw || '');
    const result = { summary: [], scores: [], missing: [], parsed: false, raw: text };
    if (!text.trim()) return result;
    let section = '';
    for (const line of text.split(/\r?\n/)) {
      const clean = line.trim().replace(/\*\*/g, '');
      if (!clean) continue;
      const upper = clean.toUpperCase();
      if (upper === 'SUMMARY' || upper.startsWith('SUMMARY')) {
        section = 'summary';
        continue;
      }
      if (upper === 'SCORES' || upper.startsWith('SCORES')) {
        section = 'scores';
        continue;
      }
      if (upper === 'MISSING' || upper.startsWith('MISSING')) {
        section = 'missing';
        continue;
      }
      if (section === 'scores') {
        const m = clean.match(/^(Idea|Commitment|Skills|Time)\s*:\s*(\d+(?:\.\d+)?)\s*\/\s*5(?:\s*[-–—:]\s*(.*))?$/i);
        if (m) {
          result.scores.push({
            name: m[1],
            value: Math.min(5, Math.max(0, parseFloat(m[2]))),
            note: (m[3] || '').trim(),
          });
        }
      } else if (section === 'summary') {
        result.summary.push(clean.replace(/^[-•*]\s*/, ''));
      } else if (section === 'missing') {
        result.missing.push(clean.replace(/^[-•*]\s*/, ''));
      }
    }
    result.parsed = result.scores.length > 0 || result.summary.length > 0 || result.missing.length > 0;
    return result;
  }

  let review = $derived(parseReview(app?.review));

  function openConfirm(choice) {
    confirmChoice = choice;
  }

  function cancelConfirm() {
    confirmChoice = '';
  }

  async function submitDecision() {
    const choice = confirmChoice;
    confirmChoice = '';
    await onDecide(app.id, choice);
  }
</script>

{#if !app}
  <div class="card detail-empty">
    <h3>Select an application</h3>
    <p>Choose an applicant from the list to inspect their AI screening summary and full answers.</p>
  </div>
{:else}
  <article class="card detail-panel">
    <div class="detail-head">
      <div>
        <div class="detail-eyebrow">
          <span>Application #{app.id}</span>
          {#if app.job_title}
            <span>·</span>
            <span>{app.job_title}</span>
          {/if}
          <span>·</span>
          <span>{app.created || 'Unknown date'}</span>
        </div>
        <h2>{app.name || 'Unnamed applicant'}</h2>
        <div class="detail-tags">
          {#if app.answers?.consent === 'yes'}
            <span class="consent-tag">18+ &amp; AI consent</span>
          {/if}
          <span class="badge {app.status}">{app.status}</span>
        </div>
      </div>

      {#if app.status === 'new'}
        <div class="decision-btns">
          <button
            type="button"
            class="btn-shortlist"
            disabled={busy || openSlots === 0}
            onclick={() => openConfirm('yes')}
            title={openSlots === 0 ? 'Add interview slots before shortlisting' : 'Shortlist applicant'}
          >
            ✓ Shortlist
          </button>
          <button
            type="button"
            class="btn-reject"
            disabled={busy}
            onclick={() => openConfirm('no')}
          >
            ✕ Reject
          </button>
        </div>
      {/if}
    </div>

    <div class="detail-body">
      {#if app.status === 'new'}
        <div class="decision-note">
          {#if openSlots === 0}
            <span class="warn-text">0 open slots — add slots via /addslot before shortlisting.</span>
          {:else}
            {openSlots} open interview {openSlots === 1 ? 'slot' : 'slots'} available.
          {/if}
        </div>
      {/if}

      <div class="chip-row">
        {#if safeEmailHref(app.answers?.email)}
          <a class="chip" href={safeEmailHref(app.answers.email)}>
            <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2" y="4" width="20" height="16" rx="2"/><path d="m22 7-10 6L2 7"/></svg>
            {app.answers.email}
          </a>
        {/if}
        {#if safeTelegramHref(app.answers?.username)}
          <a class="chip" href={safeTelegramHref(app.answers.username)} target="_blank" rel="noreferrer">
            <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/></svg>
            {app.answers.username}
          </a>
        {/if}
        {#if app.answers?.phone}
          <span class="chip">
            <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72c.13.96.36 1.9.7 2.81a2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45c.91.34 1.85.57 2.81.7A2 2 0 0 1 22 16.92z"/></svg>
            {app.answers.phone}
          </span>
        {/if}
        {#if app.answers?.university}
          <span class="chip">
            <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="4" y="2" width="16" height="20" rx="2"/><path d="M9 22v-4h6v4"/><path d="M8 6h.01M12 6h.01M16 6h.01M8 10h.01M12 10h.01M16 10h.01"/></svg>
            {app.answers.university}
          </span>
        {/if}
        {#if app.answers?.hours}
          <span class="chip">
            <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>
            {app.answers.hours} hrs/wk
          </span>
        {/if}
      </div>

      {#if review.parsed}
        <section class="ai-card">
          <div class="ai-head">
            <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9L12 3z" />
              <path d="M19 15l.9 2.1L22 18l-2.1.9L19 21l-.9-2.1L16 18l2.1-.9L19 15z" />
            </svg>
            <div>
              <div class="ai-title">AI screening summary</div>
              <div class="ai-sub">Human makes the final decision</div>
            </div>
          </div>

          {#if review.scores.length > 0}
            <div class="score-grid">
              {#each review.scores as s (s.name)}
                <div class="score-card" title={s.note || `${s.name} ${s.value} out of 5`}>
                  <div class="score-label">{s.name}: {s.value}/5</div>
                  <div class="score-track">
                    <div
                      class={s.value >= 4 ? 'score-fill good' : 'score-fill warn'}
                      style="width: {(s.value / 5) * 100}%"
                    ></div>
                  </div>
                </div>
              {/each}
            </div>
          {/if}

          <div class="ai-lists">
            <div>
              <h4>Summary / Key strengths</h4>
              {#if review.summary.length > 0}
                <ul>
                  {#each review.summary as item (item)}
                    <li>{item}</li>
                  {/each}
                </ul>
              {:else}
                <div class="meta">No summary recorded.</div>
              {/if}
            </div>
            <div>
              <h4>Missing / Follow-up</h4>
              {#if review.missing.length > 0}
                <ul>
                  {#each review.missing as item (item)}
                    <li>{item}</li>
                  {/each}
                </ul>
              {:else}
                <div class="meta">No follow-up points.</div>
              {/if}
            </div>
          </div>
        </section>
      {:else}
        <section class="review-box">
          <div class="box-head">
            <h3>AI screening summary</h3>
            <span class="meta">Human makes the final decision</span>
          </div>
          <pre class="review-text">{app.review || 'No AI review recorded yet.'}</pre>
        </section>
      {/if}

      <section class="answers-box">
        <h3>Application answers</h3>
        <div class="answers-grid">
          {#each fields as field (field.key)}
            {#if app.answers?.[field.key]}
              <div class="answer-item {['idea', 'why_now', 'past_projects'].includes(field.key) ? 'wide' : ''}">
                <div class="answer-label">{field.label}</div>
                <div class="answer-val">{app.answers[field.key]}</div>
              </div>
            {/if}
          {/each}
        </div>
      </section>
    </div>
  </article>

  {#if confirmChoice}
    <div class="modal-backdrop" role="presentation" onclick={cancelConfirm}>
      <div
        class="modal card"
        role="dialog"
        aria-modal="true"
        aria-labelledby="decision-modal-title"
        tabindex="-1"
        onclick={(e) => e.stopPropagation()}
        onkeydown={(e) => { if (e.key === 'Escape') cancelConfirm(); }}
      >
        <h3 id="decision-modal-title">
          {confirmChoice === 'yes' ? 'Shortlist applicant?' : 'Mark as not selected?'}
        </h3>
        <p>
          {#if confirmChoice === 'yes'}
            <strong>{app.name || `#${app.id}`}</strong> will be marked
            <strong>shortlisted</strong>
            {#if telegramReady}
              and sent a Telegram message with {openSlots} open interview {openSlots === 1 ? 'slot' : 'slots'}.
            {:else}
              (Telegram notifications are disabled because BOT_TOKEN is missing).
            {/if}
          {:else}
            <strong>{app.name || `#${app.id}`}</strong> will be marked
            <strong>rejected</strong>
            {#if telegramReady}
              and sent the polite rejection message on Telegram.
            {:else}
              (Telegram notifications are disabled because BOT_TOKEN is missing).
            {/if}
          {/if}
        </p>
        <div class="row end" style="margin-top: 20px;">
          <button type="button" class="secondary" onclick={cancelConfirm} disabled={busy}>
            Cancel
          </button>
          <button
            type="button"
            class={confirmChoice === 'yes' ? 'primary' : 'danger'}
            onclick={submitDecision}
            disabled={busy}
          >
            {confirmChoice === 'yes' ? 'Confirm shortlist' : 'Confirm not selected'}
          </button>
        </div>
      </div>
    </div>
  {/if}
{/if}
