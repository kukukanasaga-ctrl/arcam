<script>
  import { EMPTY_FAQ_FIELDS, formatFaq } from './format.js';

  let {
    mode = $bindable('structured'),
    fields = $bindable({ ...EMPTY_FAQ_FIELDS }),
    items = $bindable([]),
    content = $bindable(''),
    hasSavedFields = false,
    maxLen = 20000,
    warnings = [],
    busy = false,
    error = '',
    status = '',
    onSave,
    onCancel = null,
  } = $props();

  let previewText = $derived(
    mode === 'structured' ? formatFaq(fields, items) : content.trim()
  );
  let overLimit = $derived(previewText.length > maxLen);
  let liveWarnings = $derived.by(() => {
    const out = [];
    const trimmed = previewText.trim();
    if (!trimmed) {
      out.push('FAQ is empty — the bot will hand off every question to a human.');
      return out;
    }
    if (trimmed.includes('Replace with the official FAQ')) {
      out.push('Placeholder text is still present in data/faq.md.');
    }
    const hasContact = trimmed.split('\n').some((line) => {
      const low = line.trim().replace(/^[-*]\s*/, '').replaceAll('**', '').toLowerCase();
      if (/^(contact|phone|email|telegram):/.test(low)) {
        return low.split(':', 2)[1]?.trim().length > 0;
      }
      return false;
    });
    if (!hasContact) {
      out.push('No contact info found (fill in Phone, Email, or Telegram).');
    }
    return out;
  });

  function addItem() {
    items = [...items, { q: '', a: '' }];
  }

  function removeItem(idx) {
    items = items.filter((_, i) => i !== idx);
  }

  function moveItem(idx, dir) {
    const target = idx + dir;
    if (target < 0 || target >= items.length) return;
    const copy = [...items];
    [copy[idx], copy[target]] = [copy[target], copy[idx]];
    items = copy;
  }
</script>

<div class="grid">
  <section class="card">
    <div class="section-head">
      <h2>Edit official FAQ</h2>
      <div class="pill-group" role="tablist" aria-label="FAQ editor mode">
        <button
          type="button"
          role="tab"
          aria-selected={mode === 'structured'}
          class={mode === 'structured' ? 'pill active' : 'pill'}
          onclick={() => { mode = 'structured'; }}
        >
          Structured form
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={mode === 'raw'}
          class={mode === 'raw' ? 'pill active' : 'pill'}
          onclick={() => { mode = 'raw'; }}
        >
          Raw Markdown
        </button>
      </div>
    </div>

    {#if mode === 'structured'}
      {#if !hasSavedFields && content.includes('Replace with the official FAQ')}
        <div class="msg info">
          Fill in the fields below and click <strong>Save FAQ</strong> to set the FAQ for this job. The bot reads it immediately on the next question.
        </div>
      {/if}

      <div class="faq-group">
        <h3 class="group-title">Quick facts</h3>
        <div class="field-grid">
          <div class="field">
            <label for="faq-cost">Cost</label>
            <input id="faq-cost" bind:value={fields.cost} placeholder="e.g. Free to join" disabled={busy} />
          </div>
          <div class="field">
            <label for="faq-equity">Equity / Terms</label>
            <input id="faq-equity" bind:value={fields.equity} placeholder="e.g. 5%–30% case by case" disabled={busy} />
          </div>
          <div class="field">
            <label for="faq-schedule">Schedule / Hours</label>
            <input id="faq-schedule" bind:value={fields.schedule} placeholder="e.g. 12 weeks, Mon–Fri 9:00–17:00" disabled={busy} />
          </div>
          <div class="field">
            <label for="faq-location">Location</label>
            <input id="faq-location" bind:value={fields.location} placeholder="e.g. AUPP Technology Center, Phnom Penh" disabled={busy} />
          </div>
          <div class="field">
            <label for="faq-elig">Eligibility</label>
            <input id="faq-elig" bind:value={fields.eligibility} placeholder="e.g. Age 18+, based in Cambodia" disabled={busy} />
          </div>
          <div class="field">
            <label for="faq-lang">Language</label>
            <input id="faq-lang" bind:value={fields.language} placeholder="e.g. English and Khmer" disabled={busy} />
          </div>
        </div>
      </div>

      <div class="faq-group">
        <h3 class="group-title">Official contact details</h3>
        <div class="field-grid">
          <div class="field">
            <label for="faq-phone">Phone</label>
            <input id="faq-phone" bind:value={fields.phone} placeholder="e.g. +855 12 345 678" disabled={busy} />
          </div>
          <div class="field">
            <label for="faq-email">Email</label>
            <input id="faq-email" bind:value={fields.email} placeholder="e.g. admissions@example.com" disabled={busy} />
          </div>
          <div class="field">
            <label for="faq-tg">Telegram</label>
            <input id="faq-tg" bind:value={fields.telegram} placeholder="e.g. @arc_support" disabled={busy} />
          </div>
          <div class="field">
            <label for="faq-web">Website / Social</label>
            <input id="faq-web" bind:value={fields.website} placeholder="e.g. https://example.org" disabled={busy} />
          </div>
          <div class="field wide">
            <label for="faq-hours">Support / Office hours</label>
            <input id="faq-hours" bind:value={fields.support_hours} placeholder="e.g. Mon–Fri, 9:00–17:00 (Phnom Penh)" disabled={busy} />
          </div>
        </div>
      </div>

      <div class="faq-group">
        <div class="section-head" style="margin-bottom: 10px;">
          <h3 class="group-title" style="margin: 0;">Custom Q&amp;A</h3>
          <button type="button" class="secondary" onclick={addItem} disabled={busy}>
            + Add question
          </button>
        </div>

        {#if items.length === 0}
          <div class="empty-inline qa-empty">
            No custom Q&amp;A items yet. Click <strong>+ Add question</strong> for common applicant questions.
          </div>
        {:else}
          <div class="qa-list">
            {#each items as item, idx (idx)}
              <div class="qa-card">
                <div class="qa-head">
                  <span class="meta">Question #{idx + 1}</span>
                  <div class="row">
                    <button
                      type="button"
                      class="icon-btn"
                      title="Move up"
                      aria-label="Move question up"
                      disabled={busy || idx === 0}
                      onclick={() => moveItem(idx, -1)}
                    >↑</button>
                    <button
                      type="button"
                      class="icon-btn"
                      title="Move down"
                      aria-label="Move question down"
                      disabled={busy || idx === items.length - 1}
                      onclick={() => moveItem(idx, 1)}
                    >↓</button>
                    <button
                      type="button"
                      class="icon-btn danger-icon"
                      title="Remove question"
                      aria-label="Remove question"
                      disabled={busy}
                      onclick={() => removeItem(idx)}
                    >✕</button>
                  </div>
                </div>
                <label for="qa-q-{idx}">Question</label>
                <input
                  id="qa-q-{idx}"
                  bind:value={item.q}
                  placeholder="e.g. Do I need a technical background?"
                  disabled={busy}
                />
                <label for="qa-a-{idx}" style="margin-top: 10px;">Answer</label>
                <textarea
                  id="qa-a-{idx}"
                  class="compact-ta"
                  bind:value={item.a}
                  placeholder="e.g. No engineering background is required."
                  disabled={busy}
                ></textarea>
              </div>
            {/each}
          </div>
        {/if}
      </div>

      <div class="faq-group" style="margin-bottom: 0;">
        <label for="faq-notes">Additional notes <span class="field-hint">Optional official policy or details</span></label>
        <textarea
          id="faq-notes"
          class="compact-ta"
          bind:value={fields.notes}
          placeholder="Any other official details the AI may use to answer questions..."
          disabled={busy}
        ></textarea>
      </div>
    {:else}
      <label for="faq-raw">Raw Markdown</label>
      <textarea
        id="faq-raw"
        bind:value={content}
        placeholder="Add verified answers about cost, equity, schedule, location, and contact details..."
        disabled={busy}
      ></textarea>
    {/if}

    <div class="row between save-footer">
      <span class={overLimit ? 'meta over' : 'meta'}>
        {previewText.length} / {maxLen} characters
      </span>
      <div class="row">
        {#if onCancel}
          <button type="button" class="ghost" onclick={onCancel} disabled={busy}>
            Cancel
          </button>
        {/if}
        <button
          type="button"
          class="primary"
          onclick={onSave}
          disabled={busy || overLimit}
        >
          {busy ? 'Saving...' : 'Save FAQ'}
        </button>
      </div>
    </div>

    {#if error}<div class="msg err">{error}</div>{/if}
    {#if status}<div class="msg ok">{status}</div>{/if}
    <p class="hint">
      Compiled and saved to this job. The bot uses this job's FAQ on every question — no restart required.
    </p>
  </section>

  <aside class="stack sticky-preview">
    <div class="card">
      <div class="preview-title">FAQ readiness check</div>
      {#if liveWarnings.length === 0 && warnings.length === 0}
        <div class="msg ok" style="margin-top: 0;">
          Ready! Contact info is filled in and no placeholder text remains.
        </div>
      {:else if liveWarnings.length === 0}
        <div class="msg info" style="margin-top: 0;">
          Ready to save — click <strong>Save FAQ</strong> to update <code>data/faq.md</code>.
        </div>
      {:else}
        <div class="warn-list">
          {#each liveWarnings as warning (warning)}
            <div class="msg warn">{warning}</div>
          {/each}
        </div>
      {/if}
      <p class="hint" style="margin-top: 12px;">
        The AI answers using <strong>only</strong> the Job Description and this FAQ. Anything not clearly answered here is handed off to your admin Telegram chat.
      </p>
    </div>

    <div class="card">
      <div class="preview-title">Live preview (this job's FAQ)</div>
      <div class="bubble md-preview">{previewText || 'Empty FAQ — fill in fields or add a Q&A item.'}</div>
    </div>
  </aside>
</div>
