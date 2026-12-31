<script>
  let {
    slots = [],
    applicants = [],
    now = '',
    busy = false,
    error = '',
    status = '',
    onSchedule,
    onDeleteSlot,
  } = $props();

  let mode = $state('week');
  let anchor = $state(new Date());

  let modalOpen = $state(false);
  let modalDate = $state('');
  let modalTime = $state('');
  let modalSelected = $state([]);
  let modalError = $state('');
  let modalSearch = $state('');
  let timeInput = $state(null);

  const WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

  function pad2(n) {
    return String(n).padStart(2, '0');
  }

  function ymd(d) {
    return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;
  }

  function startOfMonth(d) {
    return new Date(d.getFullYear(), d.getMonth(), 1);
  }

  function startOfWeek(d) {
    const x = new Date(d.getFullYear(), d.getMonth(), d.getDate());
    x.setDate(x.getDate() - x.getDay());
    return x;
  }

  function addDays(d, n) {
    const x = new Date(d.getFullYear(), d.getMonth(), d.getDate());
    x.setDate(x.getDate() + n);
    return x;
  }

  function parseYmd(key) {
    return new Date(`${key}T00:00:00`);
  }

  function weekdayShort(key) {
    return parseYmd(key).toLocaleDateString('en-US', { weekday: 'short' });
  }

  function slotState(slot) {
    if (slot.booked) return 'booked';
    if (now && slot.at < now) return 'past';
    return 'open';
  }

  function timeLabel(at) {
    return String(at || '').slice(11, 16);
  }

  function slotDateKey(slot) {
    return String(slot.at || '').slice(0, 10);
  }

  let byDate = $derived.by(() => {
    const map = new Map();
    for (const slot of slots) {
      const key = slotDateKey(slot);
      if (!map.has(key)) map.set(key, []);
      map.get(key).push({ ...slot, state: slotState(slot) });
    }
    for (const list of map.values()) list.sort((a, b) => a.at.localeCompare(b.at));
    return map;
  });

  let cells = $derived.by(() => {
    const baseMonth = startOfMonth(anchor).getMonth();
    let days = [];
    if (mode === 'week') {
      const start = startOfWeek(anchor);
      days = Array.from({ length: 7 }, (_, i) => addDays(start, i));
    } else {
      const start = startOfWeek(startOfMonth(anchor));
      days = Array.from({ length: 42 }, (_, i) => addDays(start, i));
    }
    const todayKey = ymd(new Date());
    return days.map((d) => {
      const key = ymd(d);
      return {
        key,
        day: d.getDate(),
        monthShort: d.toLocaleDateString('en-US', { month: 'short' }),
        weekday: d.toLocaleDateString('en-US', { weekday: 'short' }),
        outside: mode === 'month' && d.getMonth() !== baseMonth,
        isToday: key === todayKey,
        items: byDate.get(key) || [],
      };
    });
  });

  let rangeLabel = $derived.by(() => {
    const fmt = (d) => d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
    if (mode === 'week') {
      const start = cells[0]?.key ? parseYmd(cells[0].key) : new Date();
      const end = cells[6]?.key ? parseYmd(cells[6].key) : start;
      if (start.getFullYear() !== end.getFullYear()) {
        return `${fmt(start)}, ${start.getFullYear()} – ${fmt(end)}, ${end.getFullYear()}`;
      }
      return `${fmt(start)} – ${fmt(end)}, ${end.getFullYear()}`;
    }
    const first = startOfMonth(anchor);
    const lastKey = cells[41]?.key;
    const last = lastKey ? parseYmd(lastKey) : first;
    const firstLabel = first.toLocaleDateString('en-US', { month: 'long', year: 'numeric' });
    if (first.getFullYear() === last.getFullYear() && first.getMonth() === last.getMonth()) {
      return firstLabel;
    }
    const lastLabel = last.toLocaleDateString('en-US', { month: 'long', year: 'numeric' });
    if (first.getFullYear() === last.getFullYear()) {
      return `${first.toLocaleDateString('en-US', { month: 'long' })} – ${lastLabel}`;
    }
    return `${firstLabel} – ${lastLabel}`;
  });

  let totals = $derived.by(() => {
    const booked = slots.filter((s) => s.booked).length;
    const open = slots.filter((s) => !s.booked && s.at >= now).length;
    return { booked, open };
  });

  let modalDateLabel = $derived(
    modalDate
      ? parseYmd(modalDate).toLocaleDateString('en-US', {
          weekday: 'long',
          year: 'numeric',
          month: 'long',
          day: 'numeric',
        })
      : ''
  );

  let filteredApplicants = $derived.by(() => {
    const q = modalSearch.trim().toLowerCase();
    if (!q) return applicants;
    return applicants.filter((a) =>
      [a.name, a.email, a.job_title].some((v) => String(v || '').toLowerCase().includes(q))
    );
  });

  function shift(dir) {
    if (mode === 'week') {
      anchor = addDays(anchor, 7 * dir);
    } else {
      anchor = new Date(anchor.getFullYear(), anchor.getMonth() + dir, 1);
    }
  }

  function goToday() {
    anchor = new Date();
  }

  function setMode(next) {
    if (next === mode) return;
    mode = next;
  }

  function openModal(dateKey) {
    modalDate = dateKey;
    modalTime = '';
    modalSelected = [];
    modalError = '';
    modalSearch = '';
    modalOpen = true;
  }

  function openAddSlot() {
    openModal(ymd(new Date()));
  }

  function closeModal() {
    modalOpen = false;
    modalError = '';
  }

  function toggleApplicant(id) {
    if (modalSelected.includes(id)) {
      modalSelected = modalSelected.filter((x) => x !== id);
    } else {
      modalSelected = [...modalSelected, id];
    }
  }

  function toggleAllFiltered() {
    const ids = filteredApplicants.map((a) => a.id);
    const allSelected = ids.length > 0 && ids.every((id) => modalSelected.includes(id));
    if (allSelected) {
      modalSelected = modalSelected.filter((id) => !ids.includes(id));
    } else {
      modalSelected = [...new Set([...modalSelected, ...ids])];
    }
  }

  async function submitModal() {
    modalError = '';
    if (!modalDate || !modalTime) {
      modalError = 'Pick a date and a time.';
      return;
    }
    if (modalSelected.length === 0) {
      modalError = 'Select at least one applicant.';
      return;
    }
    const at = `${modalDate} ${modalTime}`;
    const ok = await onSchedule(at, modalSelected);
    if (ok) {
      modalOpen = false;
      modalSelected = [];
    }
  }
</script>

<div class="stack">
  <header class="page-header">
    <div>
      <h1>Interview slots</h1>
      <div class="sub">Schedule interviews and sync availability with Telegram · Asia/Phnom_Penh</div>
    </div>
    <div class="header-actions">
      <button type="button" class="primary" onclick={openAddSlot} disabled={busy}>+ Add Slot</button>
      <div class="pill-group" role="tablist" aria-label="Calendar view">
        <button
          type="button"
          role="tab"
          aria-selected={mode === 'week'}
          class={mode === 'week' ? 'pill active' : 'pill'}
          onclick={() => setMode('week')}
        >
          Week
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={mode === 'month'}
          class={mode === 'month' ? 'pill active' : 'pill'}
          onclick={() => setMode('month')}
        >
          Month
        </button>
      </div>
    </div>
  </header>

  {#if error}<div class="msg err top-msg">{error}</div>{/if}
  {#if status}<div class="msg ok top-msg">{status}</div>{/if}

  <section class="card">
    <div class="cal-controls">
      <div class="row">
        <button type="button" class="cal-nav" onclick={() => shift(-1)} aria-label="Previous">‹</button>
        <button type="button" class="cal-nav" onclick={() => shift(1)} aria-label="Next">›</button>
        <strong class="cal-range">{rangeLabel}</strong>
        <button type="button" class="secondary" onclick={goToday}>Today</button>
      </div>
      <div class="legend" aria-label="Slot legend">
        <span><span class="legend-dot open"></span>{totals.open} Available</span>
        <span><span class="legend-dot booked"></span>{totals.booked} Booked</span>
      </div>
    </div>

    {#if mode === 'week'}
      <div class="week-grid">
        {#each cells as cell (cell.key)}
          <div class={cell.isToday ? 'week-col today' : 'week-col'}>
            <div class="week-col-head">
              <span class="weekday">{cell.weekday}</span>
              {#if cell.isToday}
                <span class="today-chip">Today</span>
              {:else}
                <span class="date-chip">{cell.monthShort} {cell.day}</span>
              {/if}
            </div>
            <div class="week-col-body">
              {#each cell.items as slot (slot.id)}
                {#if slot.state === 'booked'}
                  <div class="slot-card booked" title="Booked by {slot.applicant || `chat ${slot.chat_id}`}">
                    <div class="slot-top">
                      <span class="slot-time">{timeLabel(slot.at)} (30m)</span>
                      <span class="slot-state">Booked ✓</span>
                    </div>
                    <div class="slot-name">{slot.applicant || `Chat ${slot.chat_id}`}</div>
                    <div class="slot-meta">
                      <svg viewBox="0 0 24 24" width="11" height="11" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2" y="6" width="14" height="12" rx="2"/><path d="m16 10 6-4v12l-6-4"/></svg>
                      {slot.job_title || 'Interview'} · Google Meet
                    </div>
                  </div>
                {:else if slot.state === 'past'}
                  <div class="slot-card past">
                    <div class="slot-top">
                      <span class="slot-time">{timeLabel(slot.at)} (30m)</span>
                      <span class="slot-state">Past</span>
                    </div>
                    <div class="slot-meta">No one booked this slot</div>
                  </div>
                {:else}
                  <div
                    class="slot-card clickable"
                    role="button"
                    tabindex="0"
                    title="Click to assign applicant"
                    onclick={() => openModal(cell.key)}
                    onkeydown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); openModal(cell.key); } }}
                  >
                    <div class="slot-top">
                      <span class="slot-time">{timeLabel(slot.at)} (30m)</span>
                      <button
                        type="button"
                        class="slot-delete"
                        onclick={(e) => { e.stopPropagation(); onDeleteSlot(slot.id); }}
                        disabled={busy}
                        aria-label="Delete slot {slot.at}"
                        title="Delete slot"
                      >×</button>
                    </div>
                    <div class="slot-state">Available</div>
                    <div class="slot-hint">Click to assign applicant</div>
                    <div class="slot-meta">
                      <svg viewBox="0 0 24 24" width="11" height="11" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2" y="6" width="14" height="12" rx="2"/><path d="m16 10 6-4v12l-6-4"/></svg>
                      Google Meet
                    </div>
                  </div>
                {/if}
              {/each}
              <button type="button" class="open-slot-btn" onclick={() => openModal(cell.key)} disabled={busy}>
                + Open slot
              </button>
            </div>
          </div>
        {/each}
      </div>
    {:else}
      <div class="cal-grid">
        {#each WEEKDAYS as day (day)}
          <div class="cal-weekday">{day}</div>
        {/each}
        {#each cells as cell (cell.key)}
          <div
            class="cal-cell cal-clickable {cell.outside ? 'outside' : ''} {cell.isToday ? 'today' : ''}"
            role="button"
            tabindex="0"
            aria-label="Schedule interview on {cell.key}"
            onclick={() => openModal(cell.key)}
            onkeydown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                openModal(cell.key);
              }
            }}
          >
            <div class="cal-daynum">
              {#if cell.outside}
                <span class="cal-daynum-out">{cell.monthShort} {cell.day}</span>
              {:else}
                <span>{cell.day}</span>
              {/if}
            </div>
            {#if cell.items.length > 0}
              <div class="cal-slots">
                {#each cell.items as slot (slot.id)}
                  {#if slot.state === 'booked'}
                    <div class="slot-card booked" title="Booked by {slot.applicant || `chat ${slot.chat_id}`}">
                      <div class="slot-top">
                        <span class="slot-time">{timeLabel(slot.at)}</span>
                        <span class="slot-state">Booked</span>
                      </div>
                      <div class="slot-name">{slot.applicant || `Chat ${slot.chat_id}`}</div>
                    </div>
                  {:else}
                    <div class="slot-card {slot.state === 'past' ? 'past' : ''}">
                      <div class="slot-top">
                        <span class="slot-time">{timeLabel(slot.at)}</span>
                        {#if slot.state === 'open'}
                          <button
                            type="button"
                            class="slot-delete"
                            onclick={(e) => { e.stopPropagation(); onDeleteSlot(slot.id); }}
                            disabled={busy}
                            aria-label="Delete slot {slot.at}"
                            title="Delete slot"
                          >×</button>
                        {:else}
                          <span class="slot-state">Past</span>
                        {/if}
                      </div>
                      {#if slot.state === 'open'}
                        <div class="slot-state">Available</div>
                      {/if}
                    </div>
                  {/if}
                {/each}
              </div>
            {/if}
          </div>
        {/each}
      </div>
    {/if}

    <p class="hint" style="margin-top: 12px;">
      Click an available slot or a day to schedule an interview and invite applicants. Applicants also see and book any Available slot in Telegram.
    </p>
  </section>

  {#if modalOpen}
    <div class="modal-backdrop" role="presentation" onclick={closeModal}>
      <div
        class="modal card invite-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="invite-modal-title"
        tabindex="-1"
        onclick={(e) => e.stopPropagation()}
        onkeydown={(e) => { if (e.key === 'Escape') closeModal(); }}
      >
        <h3 id="invite-modal-title">Schedule interview</h3>
        <p>{modalDateLabel}</p>

        <div class="row" style="margin-top: 14px; align-items: flex-end;">
          <div class="field" style="min-width: 160px;">
            <label for="invite-date">Date</label>
            <input id="invite-date" type="date" bind:value={modalDate} disabled={busy} />
          </div>
          <div class="field" style="min-width: 130px;">
            <label for="invite-time">Time</label>
            <input id="invite-time" type="time" bind:value={modalTime} bind:this={timeInput} disabled={busy} />
          </div>
        </div>

        <div class="invite-applicants">
          <div class="section-head" style="margin-bottom: 8px;">
            <span class="invite-label">Applicants ({modalSelected.length} selected)</span>
            <button type="button" class="link-btn" onclick={toggleAllFiltered} disabled={busy || filteredApplicants.length === 0}>
              {filteredApplicants.length > 0 && filteredApplicants.every((a) => modalSelected.includes(a.id))
                ? 'Unselect all'
                : 'Select all'}
            </button>
          </div>
          <input
            type="search"
            placeholder="Search name, email, or job..."
            bind:value={modalSearch}
            disabled={busy}
          />
          {#if applicants.length === 0}
            <div class="empty-inline">No applications yet.</div>
          {:else if filteredApplicants.length === 0}
            <div class="empty-inline">No applicants match your search.</div>
          {:else}
            <div class="invite-list">
              {#each filteredApplicants as app (app.id)}
                <label class="invite-row {modalSelected.includes(app.id) ? 'selected' : ''}">
                  <input
                    type="checkbox"
                    checked={modalSelected.includes(app.id)}
                    onchange={() => toggleApplicant(app.id)}
                    disabled={busy}
                  />
                  <span class="invite-main">
                    <span class="invite-name">#{app.id} {app.name || 'Unnamed applicant'}</span>
                    <span class="invite-meta">
                      {#if app.job_title}{app.job_title} · {/if}
                      {app.email || 'No email'}
                      {#if app.slot_at} · Booked: {app.slot_at}{/if}
                    </span>
                  </span>
                  <span class="badge {app.status}">{app.status}</span>
                </label>
              {/each}
            </div>
          {/if}
        </div>

        {#if modalError}<div class="msg err">{modalError}</div>{/if}
        <p class="hint">
          Each selected applicant gets this interview time. We send a Telegram message and a professional email to each of them.
        </p>
        <div class="row end" style="margin-top: 14px;">
          <button type="button" class="secondary" onclick={closeModal} disabled={busy}>
            Cancel
          </button>
          <button
            type="button"
            class="primary"
            onclick={submitModal}
            disabled={busy || !modalDate || !modalTime || modalSelected.length === 0}
          >
            {busy ? 'Scheduling...' : 'Schedule & notify'}
          </button>
        </div>
      </div>
    </div>
  {/if}
</div>
