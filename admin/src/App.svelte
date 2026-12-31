<script>
  import { onDestroy, onMount } from 'svelte';
  import { createApiClient } from './lib/api.js';
  import { startLiveSubscription } from './lib/realtime.js';
  import { supabase } from './lib/supabase.js';
  import Login from './lib/Login.svelte';
  import Sidebar from './lib/Sidebar.svelte';
  import ThemeToggle from './lib/ThemeToggle.svelte';
  import Overview from './lib/Overview.svelte';
  import Applicants from './lib/Applicants.svelte';
  import ContentEditor from './lib/ContentEditor.svelte';
  import JobDetail from './lib/JobDetail.svelte';
  import Slots from './lib/Slots.svelte';
  import Connectors from './lib/Connectors.svelte';
  import Messages from './lib/Messages.svelte';

  function initialTheme() {
    return document.documentElement.getAttribute('data-theme') === 'light' ? 'light' : 'dark';
  }

  const EMPTY_JOB_FIELDS = {
    title: '',
    company: '',
    location: '',
    employment_type: '',
    salary: '',
    experience: '',
    description: '',
    requirements: '',
    benefits: '',
    dates: '',
    how_to_apply: '',
    contact: '',
  };

  const EMPTY_FAQ_FIELDS = {
    cost: '',
    equity: '',
    schedule: '',
    location: '',
    eligibility: '',
    language: '',
    phone: '',
    email: '',
    telegram: '',
    website: '',
    support_hours: '',
    notes: '',
  };

  let theme = $state(initialTheme());
  let key = $state(sessionStorage.getItem('admin_key') || '');
  let loaded = $state(false);
  let busy = $state(false);
  let error = $state('');
  let status = $state('');

  let view = $state('overview');
  let contentTab = $state('job');
  let contentEditing = $state(false);

  let overview = $state(null);

  let apps = $state([]);
  let sources = $state([]);
  let fields = $state([]);
  let appJobs = $state([]);
  let openSlots = $state(0);
  let telegramReady = $state(false);
  let statusFilter = $state('all');
  let sourceFilter = $state('');
  let jobFilter = $state('');
  let searchQuery = $state('');
  let selectedId = $state(null);

  let jobs = $state([]);
  let selectedJobId = $state(null);
  let slots = $state([]);
  let slotsNow = $state('');
  let slotApplicants = $state([]);
  let connectors = $state([]);
  let messageThreads = $state([]);
  let appDirectory = $state([]);
  let jobMode = $state('structured');
  let jobFields = $state({ ...EMPTY_JOB_FIELDS });
  let hasSavedFields = $state(false);
  let description = $state('');
  let maxJobLen = $state(3800);
  let faqMode = $state('structured');
  let faqFields = $state({ ...EMPTY_FAQ_FIELDS });
  let faqItems = $state([]);
  let hasSavedFaqFields = $state(false);
  let faqContent = $state('');
  let maxFaqLen = $state(20000);
  let faqWarnings = $state([]);

  let selectedJob = $derived(jobs.find((j) => j.id === selectedJobId) || null);
  let unreadMessages = $derived(messageThreads.reduce((sum, t) => sum + (t.unread || 0), 0));
  let botUsername = $derived(overview?.bot_username || '');
  let statusCounts = $derived({
    total: overview?.counts?.total || 0,
    new: overview?.counts?.new || 0,
    shortlisted: overview?.counts?.shortlisted || 0,
    rejected: overview?.counts?.rejected || 0,
  });

  let searchTimer;
  let liveStatus = $state('');
  let liveStops = [];
  let liveRefreshTimer;

  const { api, download } = createApiClient({
    getKey: () => key,
    onUnauthorized: logout,
  });

  function stopLiveUpdates() {
    clearTimeout(liveRefreshTimer);
    for (const stop of liveStops) {
      try {
        stop();
      } catch {}
    }
    liveStops = [];
    liveStatus = '';
  }

  function startLiveUpdates() {
    stopLiveUpdates();
    const refreshApps = () => {
      clearTimeout(liveRefreshTimer);
      liveRefreshTimer = setTimeout(() => {
        Promise.all([loadOverview(), loadApps(), loadAppDirectory()]).catch((e) => {
          error = e.message;
        });
      }, 250);
    };
    liveStops.push(
      startLiveSubscription({
        name: 'apps',
        token: key,
        onChange: refreshApps,
        onStatus: (s) => {
          if (s !== 'error') liveStatus = s;
        },
      }),
    );
    liveStops.push(
      startLiveSubscription({
        name: 'messages',
        token: key,
        onChange: () => {
          loadMessages().catch(() => {});
        },
        onStatus: () => {},
      }),
    );
  }

  function toggleTheme() {
    theme = theme === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', theme);
    try {
      localStorage.setItem('admin_theme', theme);
    } catch {}
  }

  function clearFlash() {
    error = '';
    status = '';
  }

  function applyJobPayload(job) {
    description = job.description || '';
    jobFields = { ...EMPTY_JOB_FIELDS, ...(job.fields || {}) };
    hasSavedFields = Boolean(job.has_fields);
    const mode = job.job_mode || job.mode;
    jobMode = mode === 'raw' ? 'raw' : 'structured';
    if (typeof job.max_job_len === 'number') maxJobLen = job.max_job_len;
    else if (typeof job.max === 'number') maxJobLen = job.max;
  }

  function applyFaqPayload(faq) {
    faqContent = faq.content || '';
    faqFields = { ...EMPTY_FAQ_FIELDS, ...(faq.fields || {}) };
    faqItems = Array.isArray(faq.items) ? faq.items : [];
    hasSavedFaqFields = Boolean(faq.has_fields);
    faqMode = faq.mode === 'raw' ? 'raw' : 'structured';
    if (typeof faq.max_faq_len === 'number') maxFaqLen = faq.max_faq_len;
    else if (typeof faq.max === 'number') maxFaqLen = faq.max;
    faqWarnings = faq.warnings || faq.faq_warnings || [];
  }

  async function loadJobs() {
    const data = await api('/api/jobs');
    jobs = data.jobs || [];
    if (typeof data.max_job_len === 'number') maxJobLen = data.max_job_len;
    if (typeof data.max_faq_len === 'number') maxFaqLen = data.max_faq_len;
    if (selectedJobId && !jobs.some((j) => j.id === selectedJobId)) {
      selectedJobId = jobs[0]?.id ?? null;
    } else if (!selectedJobId && jobs.length > 0) {
      selectedJobId = jobs[0].id;
    }
  }

  async function loadJobContent(jobId) {
    if (!jobId) {
      applyJobPayload({});
      applyFaqPayload({});
      return;
    }
    const job = await api(`/api/jobs/${jobId}`);
    applyJobPayload(job);
    applyFaqPayload({
      content: job.faq_content,
      fields: job.faq_fields,
      items: job.faq_items,
      has_fields: job.has_faq_fields,
      mode: job.faq_mode,
      max_faq_len: job.max_faq_len,
      warnings: job.faq_warnings,
    });
  }

  async function loadOverview() {
    overview = await api('/api/overview');
  }

  async function loadApps() {
    const params = new URLSearchParams();
    if (statusFilter !== 'all') params.set('status', statusFilter);
    if (sourceFilter) params.set('source', sourceFilter);
    if (jobFilter) params.set('job_id', jobFilter);
    if (searchQuery.trim()) params.set('q', searchQuery.trim());
    const qs = params.toString();
    const data = await api(qs ? `/api/apps?${qs}` : '/api/apps');
    apps = data.apps || [];
    sources = data.sources || [];
    fields = data.fields || [];
    appJobs = data.jobs || [];
    openSlots = data.open_slots || 0;
    telegramReady = Boolean(data.telegram_ready);
    if (selectedId && !apps.some((a) => a.id === selectedId)) {
      selectedId = apps[0]?.id ?? null;
    } else if (!selectedId && apps.length > 0) {
      selectedId = apps[0].id;
    }
  }

  async function loadContent() {
    await loadJobs();
    await loadJobContent(selectedJobId);
  }

  async function loadSlots() {
    const data = await api('/api/slots');
    slots = data.slots || [];
    slotsNow = data.now || '';
    slotApplicants = data.applicants || [];
  }

  async function loadConnectors() {
    const data = await api('/api/connectors');
    connectors = data.connectors || [];
  }

  async function loadMessages() {
    const data = await api('/api/messages');
    messageThreads = data.threads || [];
  }

  async function loadAppDirectory() {
    const data = await api('/api/apps');
    appDirectory = data.apps || [];
  }

  async function loadAll() {
    clearFlash();
    busy = true;
    try {
      await Promise.all([loadOverview(), loadApps(), loadContent(), loadMessages(), loadAppDirectory()]);
      loaded = true;
      startLiveUpdates();
    } catch (e) {
      error = e.message;
    }
    busy = false;
  }

  async function handleLogin(pw) {
    if (!pw) {
      error = 'Type the admin password.';
      return;
    }
    key = pw;
    sessionStorage.setItem('admin_key', key);
    await loadAll();
  }

  function logout() {
    stopLiveUpdates();
    try {
      supabase?.auth.signOut();
    } catch {}
    key = '';
    loaded = false;
    overview = null;
    apps = [];
    selectedId = null;
    jobs = [];
    selectedJobId = null;
    jobFilter = '';
    description = '';
    jobFields = { ...EMPTY_JOB_FIELDS };
    hasSavedFields = false;
    faqContent = '';
    faqFields = { ...EMPTY_FAQ_FIELDS };
    faqItems = [];
    hasSavedFaqFields = false;
    faqWarnings = [];
    contentEditing = false;
    sessionStorage.removeItem('admin_key');
  }

  async function selectView(next) {
    clearFlash();
    contentEditing = false;
    view = next;
    if (next === 'slots') {
      busy = true;
      try {
        await loadSlots();
      } catch (e) {
        error = e.message;
      }
      busy = false;
    } else if (next === 'connectors') {
      busy = true;
      try {
        await loadConnectors();
      } catch (e) {
        error = e.message;
      }
      busy = false;
    } else if (next === 'messages') {
      busy = true;
      try {
        await loadMessages();
      } catch (e) {
        error = e.message;
      }
      busy = false;
    }
  }

  async function handleScheduleInterview(at, appIds) {
    clearFlash();
    busy = true;
    try {
      const data = await api('/api/interviews', {
        method: 'POST',
        body: JSON.stringify({ at, app_ids: appIds }),
      });
      await Promise.all([loadSlots(), loadOverview(), loadApps()]);
      const results = data.results || [];
      const scheduled = results.filter((r) => r.ok);
      const failed = results.filter((r) => !r.ok);
      const tgSent = scheduled.filter((r) => r.telegram_sent).length;
      const mailSent = scheduled.filter((r) => r.email_sent).length;
      const warnings = [];
      for (const r of scheduled) {
        if (!r.telegram_sent) warnings.push(`${r.name || `#${r.app_id}`}: Telegram not sent (${r.telegram_error || 'unknown error'}).`);
        if (!r.email_sent) warnings.push(`${r.name || `#${r.app_id}`}: email not sent (${r.email_error || 'unknown error'}).`);
      }
      for (const r of failed) warnings.push(`#${r.app_id}: ${r.error}`);
      const parts = [`Scheduled ${scheduled.length} interview${scheduled.length === 1 ? '' : 's'} at ${data.at}.`];
      parts.push(`Telegram sent: ${tgSent}/${scheduled.length}.`);
      parts.push(`Email sent: ${mailSent}/${scheduled.length}.`);
      if (warnings.length) {
        error = warnings.join(' ');
      }
      status = parts.join(' ');
      busy = false;
      return scheduled.length > 0;
    } catch (e) {
      error = e.message;
      busy = false;
      return false;
    }
  }

  async function handleConnectConnector(id, fields) {
    clearFlash();
    busy = true;
    try {
      const data = await api(`/api/connectors/${id}`, {
        method: 'POST',
        body: JSON.stringify({ fields }),
      });
      connectors = data.connectors || [];
      status = 'Saved credentials to .env. This connector is ready.';
      busy = false;
      return true;
    } catch (e) {
      error = e.message;
      busy = false;
      return false;
    }
  }

  async function handleReplyMessage(chatId, text) {
    clearFlash();
    busy = true;
    try {
      await api('/api/messages/reply', {
        method: 'POST',
        body: JSON.stringify({ chat_id: chatId, text }),
      });
      await loadMessages();
      status = 'Reply sent.';
      busy = false;
      return true;
    } catch (e) {
      error = e.message;
      busy = false;
      return false;
    }
  }

  async function handleMarkRead(chatId) {
    try {
      await api('/api/messages/read', {
        method: 'POST',
        body: JSON.stringify({ chat_id: chatId }),
      });
      await loadMessages();
    } catch (e) {
      // ignore
    }
  }

  async function handleDeleteSlot(slotId) {
    clearFlash();
    busy = true;
    try {
      await api(`/api/slots/${slotId}`, { method: 'DELETE' });
      await Promise.all([loadSlots(), loadOverview()]);
      status = 'Slot deleted.';
    } catch (e) {
      error = e.message;
    }
    busy = false;
  }

  async function openApplicants(filterStatus = 'all', targetId = null) {
    clearFlash();
    statusFilter = filterStatus;
    sourceFilter = '';
    jobFilter = '';
    searchQuery = '';
    selectedId = targetId;
    view = 'applicants';
    busy = true;
    try {
      await loadApps();
    } catch (e) {
      error = e.message;
    }
    busy = false;
  }

  async function openJobApplicants(jobId) {
    clearFlash();
    statusFilter = 'all';
    sourceFilter = '';
    jobFilter = String(jobId);
    searchQuery = '';
    selectedId = null;
    view = 'applicants';
    busy = true;
    try {
      await loadApps();
    } catch (e) {
      error = e.message;
    }
    busy = false;
  }

  function openApplicantByChat(chatId) {
    const found = appDirectory.find((a) => a.chat_id === chatId);
    openApplicants('all', found?.id ?? null);
  }

  async function handleTestConnector(id) {
    clearFlash();
    const data = await api('/api/connectors');
    connectors = data.connectors || [];
    const item = connectors.find((c) => c.id === id);
    return Boolean(item?.connected);
  }

  function openContent(tab = 'job') {
    clearFlash();
    contentEditing = false;
    const target = selectedJobId || jobs[0]?.id || null;
    if (target) {
      handleSelectJob(target, tab);
    } else {
      contentTab = tab;
      view = 'content';
    }
  }

  function handleFilterChange(patch) {
    if ('status' in patch) statusFilter = patch.status;
    if ('source' in patch) sourceFilter = patch.source;
    if ('job' in patch) jobFilter = patch.job;
    if ('q' in patch) searchQuery = patch.q;

    if ('q' in patch) {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => {
        loadApps().catch((e) => { error = e.message; });
      }, 180);
    } else {
      loadApps().catch((e) => { error = e.message; });
    }
  }

  async function handleDecide(appId, choice) {
    clearFlash();
    busy = true;
    try {
      const data = await api(`/api/apps/${appId}/decide`, {
        method: 'POST',
        body: JSON.stringify({ choice }),
      });
      await Promise.all([loadApps(), loadOverview(), loadAppDirectory()]);
      if (data.warning) {
        error = data.warning;
      } else {
        const label = choice === 'yes' ? 'shortlisted' : 'marked not selected';
        status = data.notified
          ? `Application #${appId} ${label} and applicant notified on Telegram.`
          : `Application #${appId} ${label}.`;
      }
    } catch (e) {
      error = e.message;
    }
    busy = false;
  }

  async function handleExport() {
    clearFlash();
    busy = true;
    try {
      await download('/api/apps/export', 'applications.csv');
      status = 'Downloaded applications.csv.';
    } catch (e) {
      error = e.message;
    }
    busy = false;
  }

  async function handleSaveJob() {
    clearFlash();
    if (!selectedJobId) {
      error = 'Create a job first.';
      return;
    }
    busy = true;
    try {
      const body =
        jobMode === 'structured'
          ? { mode: 'structured', fields: jobFields }
          : { mode: 'raw', description };
      const data = await api(`/api/jobs/${selectedJobId}`, {
        method: 'PUT',
        body: JSON.stringify(body),
      });
      applyJobPayload(data);
      faqWarnings = data.faq_warnings || faqWarnings;
      await Promise.all([loadJobs(), loadOverview()]);
      contentEditing = false;
      status =
        jobMode === 'structured'
          ? 'Saved job post. Applicants see the formatted version on /start.'
          : 'Saved. Applicants see this when they open this job.';
    } catch (e) {
      error = e.message;
    }
    busy = false;
  }

  async function handleSaveFaq() {
    clearFlash();
    if (!selectedJobId) {
      error = 'Create a job first.';
      return;
    }
    busy = true;
    try {
      const body =
        faqMode === 'structured'
          ? { mode: 'structured', fields: faqFields, items: faqItems }
          : { mode: 'raw', content: faqContent };
      const data = await api(`/api/jobs/${selectedJobId}/faq`, {
        method: 'PUT',
        body: JSON.stringify(body),
      });
      applyFaqPayload({
        content: data.faq_content,
        fields: data.faq_fields,
        items: data.faq_items,
        has_fields: data.has_faq_fields,
        mode: data.faq_mode,
        max_faq_len: data.max_faq_len,
        warnings: data.faq_warnings,
      });
      await Promise.all([loadJobs(), loadOverview()]);
      contentEditing = false;
      status = 'Saved this job\'s FAQ. The bot uses it immediately on the next question.';
    } catch (e) {
      error = e.message;
    }
    busy = false;
  }

  async function handleSelectJob(jobId, tab = 'job') {
    clearFlash();
    contentEditing = false;
    contentTab = tab;
    if (jobId === selectedJobId && view === 'job') return;
    selectedJobId = jobId;
    view = 'job';
    busy = true;
    try {
      await loadJobContent(jobId);
    } catch (e) {
      error = e.message;
    }
    busy = false;
  }

  function closeJobPage() {
    clearFlash();
    contentEditing = false;
    view = 'content';
  }

  async function handleCreateJob(title) {
    clearFlash();
    busy = true;
    try {
      const data = await api('/api/jobs', {
        method: 'POST',
        body: JSON.stringify({
          mode: 'structured',
          title: (title || '').trim() || 'New job',
          is_active: true,
        }),
      });
      await loadJobs();
      selectedJobId = data.id;
      await loadJobContent(selectedJobId);
      await Promise.all([loadApps(), loadOverview()]);
      contentTab = 'job';
      contentEditing = false;
      view = 'job';
      status = `Created job #${data.id}. Click Edit to fill in the job details and FAQ, then save.`;
    } catch (e) {
      error = e.message;
    }
    busy = false;
  }

  async function handleToggleJobActive(jobId, nextActive) {
    clearFlash();
    busy = true;
    try {
      await api(`/api/jobs/${jobId}`, {
        method: 'PUT',
        body: JSON.stringify({ is_active: nextActive }),
      });
      await Promise.all([loadJobs(), loadOverview(), loadApps()]);
      if (jobId === selectedJobId) await loadJobContent(selectedJobId);
      status = nextActive
        ? 'Job reopened. Applicants can see it and apply again.'
        : 'Job closed. Applicants can no longer see it or apply to it.';
    } catch (e) {
      error = e.message;
    }
    busy = false;
  }

  async function handleDeleteJob(jobId) {
    const job = jobs.find((j) => j.id === jobId);
    const label = job ? `"${job.title}"` : `#${jobId}`;
    if (!window.confirm(`Delete job ${label} and its FAQ? Applications are kept.`)) return;
    clearFlash();
    busy = true;
    try {
      await api(`/api/jobs/${jobId}`, { method: 'DELETE' });
      if (selectedJobId === jobId) selectedJobId = null;
      await loadJobs();
      await loadJobContent(selectedJobId);
      await Promise.all([loadApps(), loadOverview()]);
      status = `Deleted job ${label}.`;
    } catch (e) {
      error = e.message;
    }
    busy = false;
  }

  let pageTitle = $derived(
    view === 'overview'
      ? 'Overview'
      : view === 'applicants'
        ? 'Applicants'
        : view === 'job'
          ? selectedJob?.title || 'Job'
          : view === 'slots'
            ? 'Interview slots'
                      : view === 'connectors'
            ? 'Connectors'
            : view === 'messages'
              ? 'Message'
              : 'Jobs'
  );
  let pageSub = $derived(
    view === 'overview'
      ? 'Pipeline health, sources, and application window.'
      : view === 'applicants'
        ? 'Review AI screening summaries, filter candidates, export CSV, and decide.'
        : view === 'job'
          ? 'View the job description and FAQ for this job. Click Edit to change them.'
          : view === 'slots'
            ? 'Click a day to schedule an interview, pick applicants, and send email and Telegram invites.'
            : view === 'connectors'
              ? 'Apps and channels connected to this recruitment workspace.'
              : view === 'messages'
                ? 'Read and reply to applicant messages.'
                : 'Select a job to view its description and FAQ.'
  );

  onMount(() => {
    if (key) loadAll();
  });

  onDestroy(stopLiveUpdates);
</script>

{#if !loaded}
  <main class="login-shell">
    <div class="login-topbar">
      <ThemeToggle {theme} onToggle={toggleTheme} />
    </div>
    <header class="login-header">
      <h1>ARC <span>Recruitment Admin</span></h1>
      <div class="sub">Manage applicants, job details, and FAQ.</div>
    </header>
    <Login {busy} {error} onLogin={handleLogin} />
  </main>
{:else}
  <div class="app-shell">
    <Sidebar
      activeView={view === 'job' ? 'content' : view}
      totalApps={overview?.counts?.total || 0}
      totalJobs={overview?.counts?.total_jobs || 0}
      {unreadMessages}
      {theme}
      onToggleTheme={toggleTheme}
      onSelect={selectView}
      onLogout={logout}
    />

    <main class="workspace">
      {#if view === 'job'}
        <header class="page-header">
          <div>
            <h1>{pageTitle}</h1>
            <div class="sub">{pageSub}</div>
          </div>
        </header>
      {/if}
      {#if liveStatus}
        <div class="live-pill" title="Supabase Realtime live updates">
          <span class="status-dot"></span>
          {liveStatus === 'live' ? 'Live updates on' : `Live: ${liveStatus}`}
        </div>
      {/if}

      {#if view === 'overview'}
        <Overview
          {overview}
          {error}
          {status}
          onOpenApplicants={openApplicants}
          onOpenContent={openContent}
          onOpenSlots={() => selectView('slots')}
        />
      {:else if view === 'applicants'}
        <Applicants
          {apps}
          {sources}
          {fields}
          jobs={appJobs}
          {jobFilter}
          {openSlots}
          {telegramReady}
          {statusFilter}
          {sourceFilter}
          {searchQuery}
          {selectedId}
          {statusCounts}
          {busy}
          {error}
          {status}
          onFilterChange={handleFilterChange}
          onSelectApp={(id) => { selectedId = id; }}
          onDecide={handleDecide}
          onExport={handleExport}
        />
      {:else if view === 'slots'}
        <Slots
          {slots}
          applicants={slotApplicants}
          now={slotsNow}
          {busy}
          {error}
          {status}
          onSchedule={handleScheduleInterview}
          onDeleteSlot={handleDeleteSlot}
        />
      {:else if view === 'connectors'}
        <Connectors
          {connectors}
          {botUsername}
          {busy}
          {error}
          {status}
          onConnect={handleConnectConnector}
          onTest={handleTestConnector}
        />
      {:else if view === 'messages'}
        <Messages
          threads={messageThreads}
          apps={appDirectory}
          {busy}
          {error}
          {status}
          onReply={handleReplyMessage}
          onMarkRead={handleMarkRead}
          onRefresh={loadMessages}
          onOpenApplicant={openApplicantByChat}
        />
      {:else if view === 'job'}
        <JobDetail
          job={selectedJob}
          otherTitles={jobs.filter((j) => j.id !== selectedJobId).map((j) => (j.title || '').trim().toLowerCase())}
          activeTab={contentTab}
          bind:editing={contentEditing}
          bind:jobMode
          bind:jobFields
          {hasSavedFields}
          bind:description
          {maxJobLen}
          bind:faqMode
          bind:faqFields
          bind:faqItems
          {hasSavedFaqFields}
          bind:faqContent
          {maxFaqLen}
          {faqWarnings}
          {busy}
          {error}
          {status}
          onBack={closeJobPage}
          onTabChange={(tab) => { clearFlash(); contentEditing = false; contentTab = tab; }}
          onSaveJob={handleSaveJob}
          onSaveFaq={handleSaveFaq}
        />
      {:else}
        <ContentEditor
          {jobs}
          {selectedJobId}
          {busy}
          {error}
          {status}
          {botUsername}
          onSelectJob={handleSelectJob}
          onCreateJob={handleCreateJob}
          onToggleJobActive={handleToggleJobActive}
          onDeleteJob={handleDeleteJob}
          onOpenJobApplicants={openJobApplicants}
        />
      {/if}
    </main>
  </div>
{/if}
