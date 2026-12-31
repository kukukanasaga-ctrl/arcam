<script>
  let {
    overview,
    error = '',
    status = '',
    onOpenApplicants,
    onOpenContent,
    onOpenSlots,
  } = $props();

  let counts = $derived(overview?.counts || {
    total: 0, new: 0, shortlisted: 0, rejected: 0, open_slots: 0, booked_slots: 0, handoff: 0, people: 0,
  });

  let conversion = $derived(
    counts.total ? Math.round((counts.shortlisted / counts.total) * 100) : 0
  );

  let sources = $derived(
    (overview?.by_source || []).map((row) => ({
      ...row,
      pct: counts.total ? Math.round((row.count / counts.total) * 100) : 0,
    }))
  );

  let sourceCount = $derived(overview?.by_source?.length || 0);
</script>

<div class="stack">
  <header class="page-header">
    <div>
      <h1>Overview</h1>
      <div class="sub">Pipeline health, proportional sources, and application window.</div>
    </div>
    <div class="header-actions">
      <button type="button" class="primary" onclick={() => onOpenApplicants('new', null)}>
        Review applications ↗
      </button>
      <button type="button" class="secondary" onclick={() => onOpenContent('faq')}>
        Edit FAQ &amp; settings
      </button>
    </div>
  </header>

  {#if error}<div class="msg err top-msg">{error}</div>{/if}
  {#if status}<div class="msg ok top-msg">{status}</div>{/if}

  <section class="kpi-grid" aria-label="Key metrics">
    <button type="button" class="card kpi kpi-btn" onclick={() => onOpenApplicants('all', null)}>
      <div class="kpi-label">Total applications</div>
      <div class="kpi-value">{counts.total}</div>
      <div class="kpi-meta">{counts.people} pre-registered</div>
    </button>

    <button type="button" class="card kpi kpi-btn" onclick={() => onOpenApplicants('new', null)}>
      <div class="kpi-label">Needs review</div>
      <div class="kpi-value">{counts.new}</div>
      <div class="kpi-meta">Status: new</div>
    </button>

    <button type="button" class="card kpi kpi-btn" onclick={() => onOpenApplicants('shortlisted', null)}>
      <div class="kpi-label">Shortlisted</div>
      <div class="kpi-value">{counts.shortlisted}</div>
      <div class="kpi-meta ok">{conversion}% conversion rate</div>
    </button>

    <button type="button" class="card kpi kpi-btn" onclick={() => onOpenSlots && onOpenSlots()}>
      <div class="kpi-label">Open interview slots</div>
      <div class="kpi-value">{counts.open_slots}</div>
      <div class="kpi-meta">{counts.booked_slots} booked · Asia/Phnom_Penh</div>
    </button>
  </section>

  <div class="split-2">
    <section class="card">
      <div class="card-head">
        <div>
          <h2 class="card-title">Applications by source</h2>
          <div class="card-sub">{sourceCount === 1 ? '1 source' : `${sourceCount} sources`} · Proportional share</div>
        </div>
      </div>
      {#if sources.length === 0}
        <div class="empty-inline">No applications yet.</div>
      {:else}
        <div class="source-list">
          {#each sources as row (row.source)}
            <div class="source-row">
              <div>
                <div class="source-name">{row.source}</div>
                <div class="source-meta">{row.count} total · {row.shortlisted} shortlisted</div>
              </div>
              <div class="source-track" aria-hidden="true">
                <div class="source-fill" style="width: {Math.max(row.pct, 3)}%"></div>
              </div>
              <div class="source-pct">{row.pct}%</div>
            </div>
          {/each}
        </div>
      {/if}
    </section>

    <section class="card">
      <div class="card-head">
        <div>
          <h2 class="card-title">Recent applications</h2>
          <div class="card-sub">Latest candidates across all roles</div>
        </div>
        <button type="button" class="view-all" onclick={() => onOpenApplicants('all', null)}>
          View all →
        </button>
      </div>
      {#if !overview?.recent?.length}
        <div class="empty-inline">Waiting for the first applicant.</div>
      {:else}
        <div class="recent-list">
          {#each overview.recent as app (app.id)}
            <button
              type="button"
              class="recent-item"
              onclick={() => onOpenApplicants('all', app.id)}
            >
              <div class="recent-main">
                <div class="recent-name-row">
                  <span class="recent-id">#{app.id}</span>
                  <span class="recent-name">{app.name || 'Unnamed applicant'}</span>
                  {#if app.job_title}
                    <span class="job-tag">{app.job_title}</span>
                  {/if}
                </div>
                <div class="recent-meta">
                  {app.source || 'Unknown source'} · {app.created || '—'}
                </div>
              </div>
              <span class="badge {app.status}">{app.status}</span>
            </button>
          {/each}
        </div>
      {/if}
    </section>
  </div>

  <section class="card quick-actions">
    <div class="card-head" style="margin-bottom: 14px;">
      <h2 class="card-title">Quick actions</h2>
    </div>
    <div class="row">
      <button type="button" class="primary" onclick={() => onOpenApplicants('new', null)}>
        Review new applications
      </button>
      <button type="button" class="secondary" onclick={() => onOpenContent('job')}>
        Edit job description
      </button>
      <button type="button" class="secondary" onclick={() => onOpenContent('faq')}>
        Edit FAQ &amp; contact info
      </button>
    </div>
  </section>
</div>
