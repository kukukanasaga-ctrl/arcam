<script>
  import { EMPTY_JOB_FIELDS, formatJobFields } from './format.js';

  let {
    mode = $bindable('structured'),
    fields = $bindable({ ...EMPTY_JOB_FIELDS }),
    hasSavedFields = false,
    description = $bindable(''),
    maxLen = 3800,
    titleTaken = false,
    busy = false,
    error = '',
    status = '',
    onSave,
    onCancel = null,
  } = $props();

  let previewText = $derived(
    mode === 'structured' ? formatJobFields(fields) : description.trim()
  );
  let overLimit = $derived(previewText.length > maxLen);
</script>

<div class="grid">
  <section class="card">
    <div class="section-head">
      <h2>Edit job details</h2>
      <div class="pill-group" role="tablist" aria-label="Job editor mode">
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
          Raw text
        </button>
      </div>
    </div>

    {#if mode === 'structured'}
      {#if !hasSavedFields && description.trim()}
        <div class="msg info">
          Your current Telegram text is placed in <strong>Description</strong> below so nothing is lost. Fill in the remaining fields and click Save to publish the structured version.
        </div>
      {/if}

      <div class="field-grid">
        <div class="field">
          <label for="job-title">Job title</label>
          <input
            id="job-title"
            bind:value={fields.title}
            placeholder="e.g. Junior Full-Stack Developer"
            disabled={busy}
          />
        </div>
        <div class="field">
          <label for="job-company">Company / Program</label>
          <input
            id="job-company"
            bind:value={fields.company}
            placeholder="e.g. ARC Solopreneurship Program"
            disabled={busy}
          />
        </div>

        <div class="field">
          <label for="job-salary">Salary / Compensation</label>
          <input
            id="job-salary"
            bind:value={fields.salary}
            placeholder="e.g. $600–$1,000 / month or Stipend"
            disabled={busy}
          />
        </div>
        <div class="field">
          <label for="job-exp">Experience</label>
          <input
            id="job-exp"
            bind:value={fields.experience}
            placeholder="e.g. 1–2 years / Fresh graduates welcome"
            disabled={busy}
          />
        </div>

        <div class="field">
          <label for="job-location">Location / Mode</label>
          <input
            id="job-location"
            bind:value={fields.location}
            placeholder="e.g. Phnom Penh · Hybrid / On-site"
            disabled={busy}
          />
        </div>
        <div class="field">
          <label for="job-type">Employment type / Duration</label>
          <input
            id="job-type"
            bind:value={fields.employment_type}
            placeholder="e.g. Full-time / 12 weeks"
            disabled={busy}
          />
        </div>

        <div class="field wide">
          <label for="job-desc">
            Job description
            <span class="field-hint">Role summary & responsibilities</span>
          </label>
          <textarea
            id="job-desc"
            class="medium-ta"
            bind:value={fields.description}
            placeholder="Summarize the role, mission, and what the person will work on..."
            disabled={busy}
          ></textarea>
        </div>

        <div class="field wide">
          <label for="job-req">
            Requirements
            <span class="field-hint">Skills, education, languages (use • bullets)</span>
          </label>
          <textarea
            id="job-req"
            class="compact-ta"
            bind:value={fields.requirements}
            placeholder="• Strong communication in English and Khmer&#10;• Comfortable learning AI tools"
            disabled={busy}
          ></textarea>
        </div>

        <div class="field wide">
          <label for="job-ben">Benefits / What you get</label>
          <textarea
            id="job-ben"
            class="compact-ta"
            bind:value={fields.benefits}
            placeholder="• Weekly 1-on-1 coaching&#10;• Workspace & learning budget"
            disabled={busy}
          ></textarea>
        </div>

        <div class="field">
          <label for="job-dates">Key dates / Deadline</label>
          <textarea
            id="job-dates"
            class="compact-ta"
            bind:value={fields.dates}
            placeholder="• Apply by: Jan 20, 2027&#10;• Start date: Feb 1, 2027"
            disabled={busy}
          ></textarea>
        </div>
        <div class="field">
          <label for="job-contact">Contact details</label>
          <textarea
            id="job-contact"
            class="compact-ta"
            bind:value={fields.contact}
            placeholder="Email: hr@example.com&#10;Phone: +855 ..."
            disabled={busy}
          ></textarea>
        </div>

        <div class="field wide">
          <label for="job-apply">How to apply</label>
          <input
            id="job-apply"
            bind:value={fields.how_to_apply}
            placeholder="e.g. Tap Apply below and answer 10 short questions."
            disabled={busy}
          />
        </div>
      </div>
    {:else}
      <label for="desc-raw">Raw Telegram message</label>
      <textarea
        id="desc-raw"
        bind:value={description}
        placeholder="Write the job description here..."
        disabled={busy}
      ></textarea>
    {/if}

    <div class="row between save-footer">
      <span class={overLimit ? 'meta over' : 'meta'}>
        {previewText.length} / {maxLen} characters (Telegram limit)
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
          disabled={busy || overLimit || !previewText || titleTaken}
        >
          {busy ? 'Saving...' : 'Save job post'}
        </button>
      </div>
    </div>

    {#if titleTaken}
      <div class="msg err">Another job already uses this title. Type a different title to save.</div>
    {/if}
    {#if error}<div class="msg err">{error}</div>{/if}
    {#if status}<div class="msg ok">{status}</div>{/if}
    <p class="hint">
      Both structured fields and the formatted message are saved to this job. The bot shows it when an applicant opens this job.
    </p>
  </section>

  <aside class="card sticky-preview">
    <div class="preview-title">Live preview in Telegram</div>
    <div class="bubble">{previewText || 'Fill in the job fields to preview the message.'}</div>
    <div class="mock-btns">
      <div class="mock-btn">📝 ដាក់ពាក្យ Apply</div>
      <div class="mock-btn">💬 សួរសំណួរ Ask a question</div>
    </div>
  </aside>
</div>
