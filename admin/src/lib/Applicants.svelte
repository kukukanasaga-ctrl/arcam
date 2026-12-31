<script>
  import ApplicantDetail from './ApplicantDetail.svelte';

  let {
    apps = [],
    sources = [],
    fields = [],
    jobs = [],
    jobFilter = '',
    openSlots = 0,
    telegramReady = false,
    statusFilter = 'all',
    sourceFilter = '',
    searchQuery = '',
    selectedId = null,
    statusCounts = { total: 0, new: 0, shortlisted: 0, rejected: 0 },
    busy = false,
    error = '',
    status = '',
    onFilterChange,
    onSelectApp,
    onDecide,
    onExport,
  } = $props();

  let statuses = $derived([
    { id: 'all', label: 'All', count: statusCounts.total ?? 0 },
    { id: 'new', label: 'New', count: statusCounts.new ?? 0 },
    { id: 'shortlisted', label: 'Shortlisted', count: statusCounts.shortlisted ?? 0 },
    { id: 'rejected', label: 'Rejected', count: statusCounts.rejected ?? 0 },
  ]);

  let selectedApp = $derived(apps.find((a) => a.id === selectedId) || apps[0] || null);
</script>

<div class="stack">
  <header class="page-header">
    <div>
      <h1>Applicants</h1>
      <div class="sub">Review AI screening summaries, filter candidates, export CSV, and decide.</div>
    </div>
    <div class="header-actions">
      <button type="button" class="secondary" onclick={onExport} disabled={busy}>
        <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" style="vertical-align: -2px; margin-right: 6px;">
          <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
          <polyline points="7 10 12 15 17 10" />
          <line x1="12" y1="15" x2="12" y2="3" />
        </svg>
        Export CSV
      </button>
    </div>
  </header>

  {#if error}<div class="msg err top-msg">{error}</div>{/if}
  {#if status}<div class="msg ok top-msg">{status}</div>{/if}

  <section class="card filter-card">
    <div class="filter-bar">
      <div class="filter-search">
        <svg class="search-icon" viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <circle cx="11" cy="11" r="8" />
          <path d="m21 21-4.3-4.3" />
        </svg>
        <input
          type="search"
          class="search-input"
          placeholder="Search name, email, school, or idea..."
          value={searchQuery}
          oninput={(e) => onFilterChange({ q: e.currentTarget.value })}
        />
      </div>
      <select
        class="select-input"
        aria-label="Filter by job"
        value={jobFilter}
        onchange={(e) => onFilterChange({ job: e.currentTarget.value })}
      >
        <option value="">All jobs</option>
        {#each jobs as job (job.id)}
          <option value={String(job.id)}>#{job.id} {job.title}</option>
        {/each}
      </select>
      <select
        class="select-input"
        aria-label="Filter by source"
        value={sourceFilter}
        onchange={(e) => onFilterChange({ source: e.currentTarget.value })}
      >
        <option value="">All sources</option>
        {#each sources as src (src)}
          <option value={src}>{src}</option>
        {/each}
      </select>

      <div class="status-tabs" role="tablist" aria-label="Filter by status">
        {#each statuses as st (st.id)}
          <button
            type="button"
            role="tab"
            aria-selected={statusFilter === st.id}
            class={statusFilter === st.id ? 'status-tab active' : 'status-tab'}
            onclick={() => onFilterChange({ status: st.id })}
          >
            {st.label} ({st.count})
          </button>
        {/each}
      </div>
    </div>
  </section>

  <div class="applicants-split">
    <section class="card list-panel sticky-list" aria-label="Applicants list">
      <div class="list-meta">
        <span>{apps.length} {apps.length === 1 ? 'application' : 'applications'}</span>
      </div>
      {#if apps.length === 0}
        <div class="empty-inline">No applications match the current filters.</div>
      {:else}
        <div class="app-list">
          {#each apps as item (item.id)}
            <button
              type="button"
              class={selectedApp?.id === item.id ? 'candidate-card active' : 'candidate-card'}
              onclick={() => onSelectApp(item.id)}
            >
              <div class="candidate-top">
                <div>
                  <span class="candidate-id">#{item.id}</span>
                  <span class="candidate-name">{item.name || 'Unnamed'}</span>
                </div>
                <span class="badge {item.status}">{item.status}</span>
              </div>
              <div class="candidate-role">{item.job_title || item.answers?.university || item.source || '—'}</div>
              <div class="candidate-date">{item.created || '—'}</div>
            </button>
          {/each}
        </div>
      {/if}
    </section>

    <div class="detail-wrap">
      {#key selectedApp?.id}
        <ApplicantDetail
          app={selectedApp}
          {fields}
          {openSlots}
          {telegramReady}
          {busy}
          {onDecide}
        />
      {/key}
    </div>
  </div>
</div>
