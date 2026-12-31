<script>
  import ThemeToggle from './ThemeToggle.svelte';

  let {
    activeView = 'overview',
    totalApps = 0,
    totalJobs = 0,
    unreadMessages = 0,
    theme = 'light',
    onToggleTheme,
    onSelect,
    onLogout,
  } = $props();
</script>

<aside class="sidebar">
  <div class="brand">
    <div class="brand-mark" aria-hidden="true">A</div>
    <div>
      <div class="brand-title">ARC Admin</div>
      <div class="brand-sub">Recruitment Console</div>
    </div>
  </div>

  <nav class="nav" aria-label="Primary navigation">
    <button
      type="button"
      class={activeView === 'overview' ? 'nav-item active' : 'nav-item'}
      onclick={() => onSelect('overview')}
    >
      <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M3 10.5 12 3l9 7.5" />
        <path d="M5 9.5V21h14V9.5" />
      </svg>
      <span>Overview</span>
    </button>

    <button
      type="button"
      class={activeView === 'applicants' ? 'nav-item active' : 'nav-item'}
      onclick={() => onSelect('applicants')}
    >
      <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" />
        <circle cx="9" cy="7" r="4" />
        <path d="M22 21v-2a4 4 0 0 0-3-3.87" />
        <path d="M16 3.13a4 4 0 0 1 0 7.75" />
      </svg>
      <span>Applicants</span>
      {#if totalApps > 0}
        <span class="nav-count">{totalApps}</span>
      {/if}
    </button>

    <button
      type="button"
      class={activeView === 'content' || activeView === 'job' ? 'nav-item active' : 'nav-item'}
      onclick={() => onSelect('content')}
    >
      <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <rect x="2" y="7" width="20" height="14" rx="2" />
        <path d="M16 7V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v2" />
      </svg>
      <span>Jobs</span>
      {#if totalJobs > 0}
        <span class="nav-count">{totalJobs}</span>
      {/if}
    </button>

    <button
      type="button"
      class={activeView === 'slots' ? 'nav-item active' : 'nav-item'}
      onclick={() => onSelect('slots')}
    >
      <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <rect x="3" y="4" width="18" height="18" rx="2" />
        <line x1="16" y1="2" x2="16" y2="6" />
        <line x1="8" y1="2" x2="8" y2="6" />
        <line x1="3" y1="10" x2="21" y2="10" />
      </svg>
      <span>Slots</span>
    </button>

    <button
      type="button"
      class={activeView === 'messages' ? 'nav-item active' : 'nav-item'}
      onclick={() => onSelect('messages')}
    >
      <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
      </svg>
      <span>Message</span>
      {#if unreadMessages > 0}
        <span class="nav-count amber">{unreadMessages}</span>
      {/if}
    </button>

    <button
      type="button"
      class={activeView === 'connectors' ? 'nav-item active' : 'nav-item'}
      onclick={() => onSelect('connectors')}
    >
      <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M9 17H7A5 5 0 0 1 7 7h2" />
        <path d="M15 7h2a5 5 0 0 1 0 10h-2" />
        <line x1="8" y1="12" x2="16" y2="12" />
      </svg>
      <span>Connectors</span>
    </button>
  </nav>

  <div class="sidebar-foot">
    <ThemeToggle {theme} full onToggle={onToggleTheme} />
    <button type="button" class="ghost full" onclick={onLogout}>Log out</button>
  </div>
</aside>
