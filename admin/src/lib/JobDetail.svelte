<script>
  import JobEditor from './JobEditor.svelte';
  import FaqEditor from './FaqEditor.svelte';
  import { formatFaq, formatJobFields } from './format.js';

  let {
    job = null,
    otherTitles = [],
    activeTab = 'job',
    editing = $bindable(false),
    jobMode = $bindable('structured'),
    jobFields = $bindable({}),
    hasSavedFields = false,
    description = $bindable(''),
    maxJobLen = 3800,
    faqMode = $bindable('structured'),
    faqFields = $bindable({}),
    faqItems = $bindable([]),
    hasSavedFaqFields = false,
    faqContent = $bindable(''),
    maxFaqLen = 20000,
    faqWarnings = [],
    busy = false,
    error = '',
    status = '',
    onBack,
    onTabChange,
    onSaveJob,
    onSaveFaq,
  } = $props();

  let jobPreview = $derived(
    jobMode === 'structured' ? formatJobFields(jobFields) : description.trim()
  );
  let faqPreview = $derived(
    faqMode === 'structured' ? formatFaq(faqFields, faqItems) : faqContent.trim()
  );
  let titleTaken = $derived.by(() => {
    if (jobMode !== 'structured') return false;
    const title = String(jobFields.title || '').trim().toLowerCase();
    return Boolean(title) && otherTitles.includes(title);
  });

  function changeTab(tab) {
    if (tab !== activeTab) {
      editing = false;
      onTabChange(tab);
    }
  }
</script>

<div class="stack">
  <div class="row">
    <button type="button" class="ghost" onclick={onBack}>
      ← All jobs
    </button>
  </div>

  {#if !job}
    <div class="card empty-inline">This job does not exist.</div>
  {:else}
    <div class="subtabs" role="tablist" aria-label="Job content">
      <button
        type="button"
        role="tab"
        aria-selected={activeTab === 'job'}
        class={activeTab === 'job' ? 'subtab active' : 'subtab'}
        onclick={() => changeTab('job')}
      >
        Job Description
      </button>
      <button
        type="button"
        role="tab"
        aria-selected={activeTab === 'faq'}
        class={activeTab === 'faq' ? 'subtab active' : 'subtab'}
        onclick={() => changeTab('faq')}
      >
        FAQ for this job
        {#if faqWarnings.length > 0}
          <span class="nav-dot inline"></span>
        {/if}
      </button>
    </div>

    {#if activeTab === 'job'}
      {#if editing}
        <JobEditor
          bind:mode={jobMode}
          bind:fields={jobFields}
          {hasSavedFields}
          bind:description
          maxLen={maxJobLen}
          {titleTaken}
          {busy}
          {error}
          {status}
          onSave={onSaveJob}
          onCancel={() => { editing = false; }}
        />
      {:else}
        <div class="grid">
          <section class="card">
            <div class="section-head">
              <h2>#{job.id} {job.title}</h2>
              <div class="row">
                <span class="badge {job.is_active ? 'shortlisted' : 'rejected'}">
                  {job.is_active ? 'Open' : 'Closed'}
                </span>
                <button type="button" class="primary" onclick={() => { editing = true; }} disabled={busy}>
                  Edit
                </button>
              </div>
            </div>
            {#if error}<div class="msg err">{error}</div>{/if}
            {#if status}<div class="msg ok">{status}</div>{/if}
            {#if jobPreview}
              <div class="bubble">{jobPreview}</div>
            {:else}
              <div class="empty-inline">No job description yet. Click Edit to add one.</div>
            {/if}
            <div class="mock-btns">
              <div class="mock-btn">📝 ដាក់ពាក្យ Apply</div>
              <div class="mock-btn">💬 សួរសំណួរ Ask a question</div>
            </div>
          </section>

          <aside class="card sticky-preview">
            <div class="preview-title">Job info</div>
            <div class="stack" style="gap: 8px;">
              <div class="meta">Applications: {job.app_count}</div>
              {#if job.updated_at}<div class="meta">Updated: {job.updated_at}</div>{/if}
              <div class="meta">
                FAQ: {job.faq_warnings?.length ? job.faq_warnings[0] : 'Ready'}
              </div>
            </div>
          </aside>
        </div>
      {/if}
    {:else}
      {#if editing}
        <FaqEditor
          bind:mode={faqMode}
          bind:fields={faqFields}
          bind:items={faqItems}
          bind:content={faqContent}
          hasSavedFields={hasSavedFaqFields}
          maxLen={maxFaqLen}
          warnings={faqWarnings}
          {busy}
          {error}
          {status}
          onSave={onSaveFaq}
          onCancel={() => { editing = false; }}
        />
      {:else}
        <div class="grid">
          <section class="card">
            <div class="section-head">
              <h2>FAQ for #{job.id} {job.title}</h2>
              <button type="button" class="primary" onclick={() => { editing = true; }} disabled={busy}>
                Edit FAQ
              </button>
            </div>
            {#if error}<div class="msg err">{error}</div>{/if}
            {#if status}<div class="msg ok">{status}</div>{/if}
            {#if faqWarnings.length > 0}
              <div class="warn-list" style="margin-bottom: 14px;">
                {#each faqWarnings as warning (warning)}
                  <div class="msg warn">{warning}</div>
                {/each}
              </div>
            {/if}
            {#if faqPreview}
              <div class="bubble md-preview">{faqPreview}</div>
            {:else}
              <div class="empty-inline">No FAQ yet for this job. Click Edit FAQ to add one.</div>
            {/if}
          </section>

          <aside class="card sticky-preview">
            <div class="preview-title">How the bot uses this FAQ</div>
            <p class="hint" style="margin-top: 0;">
              The AI answers questions about this job using <strong>only</strong> this job's description and this FAQ.
              Anything it cannot answer is sent to your admin Telegram chat.
            </p>
          </aside>
        </div>
      {/if}
    {/if}
  {/if}
</div>
