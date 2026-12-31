<script>
  let {
    jobs = [],
    selectedJobId = null,
    busy = false,
    error = '',
    status = '',
    botUsername = '',
    onSelectJob,
    onCreateJob,
    onToggleJobActive,
    onDeleteJob,
    onOpenJobApplicants,
  } = $props();

  let showNewJob = $state(false);
  let newJobTitle = $state('');
  let titleInput = $state(null);
  let search = $state('');
  let filter = $state('all');
  let copiedId = $state(null);
  let copiedTimer;

  $effect(() => {
    if (showNewJob && titleInput) titleInput.focus();
  });

  let counts = $derived.by(() => {
    const total = jobs.length;
    const open = jobs.filter((j) => j.is_active).length;
    const closed = total - open;
    const apps = jobs.reduce((sum, j) => sum + (j.app_count || 0), 0);
    const avg = total ? (apps / total).toFixed(1) : '0.0';
    return { total, open, closed, apps, avg };
  });

  let filteredJobs = $derived.by(() => {
    const q = search.trim().toLowerCase();
    return jobs.filter((job) => {
      if (filter === 'open' && !job.is_active) return false;
      if (filter === 'closed' && job.is_active) return false;
      if (!q) return true;
      return [String(job.id), job.title, job.company, job.location].some((v) =>
        String(v || '').toLowerCase().includes(q)
      );
    });
  });

  function openNewJob() {
    newJobTitle = '';
    showNewJob = true;
  }

  function closeNewJob() {
    showNewJob = false;
    newJobTitle = '';
  }

  function submitNewJob() {
    const title = newJobTitle.trim();
    if (!title) return;
    closeNewJob();
    onCreateJob(title);
  }

  async function copyApplyLink(job) {
    const base = botUsername ? `https://t.me/${botUsername}` : 'https://t.me';
    const link = `${base}?start=job_${job.id}`;
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(link);
      } else {
        const ta = document.createElement('textarea');
        ta.value = link;
        ta.style.position = 'fixed';
        ta.style.opacity = '0';
        document.body.appendChild(ta);
        ta.select();
        document.execCommand('copy');
        ta.remove();
      }
      copiedId = job.id;
      clearTimeout(copiedTimer);
      copiedTimer = setTimeout(() => { copiedId = null; }, 2000);
    } catch {
      // Clipboard is blocked in this browser.
    }
  }
</script>

<div class="stack">
  <header class="page-header">
    <div>
      <h1>Jobs</h1>
      <div class="sub">Select a job to view its description and FAQ, share Telegram apply links, and manage roles.</div>
    </div>
    <div class="header-actions">
      <button type="button" class="primary" onclick={openNewJob} disabled={busy}>+ Add job</button>
    </div>
  </header>

  {#if error}<div class="msg err top-msg">{error}</div>{/if}
  {#if status}<div class="msg ok top-msg">{status}</div>{/if}

  <section class="kpi-grid job-stats" aria-label="Job metrics">
    <div class="card kpi">
      <div class="kpi-label">Total Jobs</div>
      <div class="kpi-value">{counts.total}</div>
      <div class="kpi-meta">{counts.open} active listings</div>
    </div>
    <div class="card kpi">
      <div class="kpi-label">Total Applicants</div>
      <div class="kpi-value">{counts.apps}</div>
      <div class="kpi-meta">Across all posted roles</div>
    </div>
    <div class="card kpi">
      <div class="kpi-label">Avg. Applicants / Role</div>
      <div class="kpi-value">{counts.avg}</div>
      <div class="kpi-meta indigo">Bot intake active</div>
    </div>
  </section>

  <section class="card job-panel">
    <div class="job-toolbar">
      <input
        type="search"
        class="search-input"
        placeholder="Search jobs..."
        bind:value={search}
        disabled={busy}
      />
      <div class="pill-group" role="tablist" aria-label="Filter jobs by status">
        <button
          type="button"
          role="tab"
          aria-selected={filter === 'all'}
          class={filter === 'all' ? 'pill active' : 'pill'}
          onclick={() => { filter = 'all'; }}
        >
          All ({counts.total})
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={filter === 'open'}
          class={filter === 'open' ? 'pill active' : 'pill'}
          onclick={() => { filter = 'open'; }}
        >
          Open ({counts.open})
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={filter === 'closed'}
          class={filter === 'closed' ? 'pill active' : 'pill'}
          onclick={() => { filter = 'closed'; }}
        >
          Closed ({counts.closed})
        </button>
      </div>
    </div>

    {#if jobs.length === 0}
      <div class="empty-inline">
        No jobs yet. Click <strong>+ Add job</strong> to create the first job.
      </div>
    {:else if filteredJobs.length === 0}
      <div class="empty-inline">No jobs match your search or filter.</div>
    {:else}
      <div class="job-list">
        {#each filteredJobs as job (job.id)}
          <div class="job-row">
            <div class="job-row-main">
              <div class="job-row-head">
                <span class="job-id-chip">#{job.id}</span>
                <button type="button" class="job-title-btn" onclick={() => onSelectJob(job.id)} disabled={busy}>
                  {job.title || 'Untitled job'}
                </button>
                {#if job.faq_warnings?.length}
                  <span class="job-warn-dot" title="FAQ needs attention"></span>
                {/if}
                {#if job.company}
                  <span class="job-tag">{job.company}</span>
                {/if}
              </div>
              <div class="job-row-meta">
                {#if job.updated_at}
                  <span class="meta">Updated: {job.updated_at}</span>
                {/if}
                <span class="job-status {job.is_active ? 'open' : 'closed'}">
                  <span class="status-dot"></span>{job.is_active ? 'Open' : 'Closed'}
                </span>
              </div>
            </div>
            <div class="job-row-actions">
              <button
                type="button"
                class="link-apps"
                onclick={() => onOpenJobApplicants && onOpenJobApplicants(job.id)}
                disabled={busy}
              >
                <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                  <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" />
                  <circle cx="9" cy="7" r="4" />
                </svg>
                {job.app_count} application{job.app_count === 1 ? '' : 's'}
              </button>
              <button type="button" class="btn-copy" onclick={() => copyApplyLink(job)} disabled={busy}>
                <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                  <rect x="9" y="9" width="13" height="13" rx="2" />
                  <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
                </svg>
                {#if copiedId === job.id}
                  <span class="copy-done">Copied!</span>
                {:else}
                  Copy Apply Link
                {/if}
              </button>
              <button
                type="button"
                class="secondary"
                onclick={() => onToggleJobActive(job.id, !job.is_active)}
                disabled={busy}
              >
                {job.is_active ? 'Close Role' : 'Reopen Role'}
              </button>
              <button
                type="button"
                class="icon-btn danger-icon job-delete-btn"
                onclick={() => onDeleteJob(job.id)}
                disabled={busy || job.app_count > 0}
                title={job.app_count > 0 ? 'Close this job instead. It has applications.' : 'Delete this job'}
                aria-label="Delete job {job.title}"
              >
                <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                  <polyline points="3 6 5 6 21 6" />
                  <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6" />
                  <path d="M10 11v6" />
                  <path d="M14 11v6" />
                  <path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2" />
                </svg>
              </button>
            </div>
          </div>
        {/each}
      </div>
    {/if}
  </section>

  {#if showNewJob}
    <div class="modal-backdrop" role="presentation" onclick={closeNewJob}>
      <div
        class="modal card"
        role="dialog"
        aria-modal="true"
        aria-labelledby="new-job-modal-title"
        tabindex="-1"
        onclick={(e) => e.stopPropagation()}
        onkeydown={(e) => { if (e.key === 'Escape') closeNewJob(); }}
      >
        <h3 id="new-job-modal-title">Add job</h3>
        <p>Type a name for the new job. You can edit its details and FAQ after you create it.</p>
        <div class="field">
          <label for="new-job-title">Job title</label>
          <input
            id="new-job-title"
            type="text"
            placeholder="e.g. Junior Developer"
            bind:value={newJobTitle}
            bind:this={titleInput}
            disabled={busy}
            onkeydown={(e) => { if (e.key === 'Enter') submitNewJob(); }}
          />
        </div>
        <div class="row end" style="margin-top: 20px;">
          <button type="button" class="secondary" onclick={closeNewJob} disabled={busy}>
            Cancel
          </button>
          <button type="button" class="primary" onclick={submitNewJob} disabled={busy || !newJobTitle.trim()}>
            {busy ? 'Creating...' : 'Create job'}
          </button>
        </div>
      </div>
    </div>
  {/if}
</div>
