<script>
  let { busy = false, error = '', onLogin } = $props();

  let email = $state('');
  let password = $state('');
  let showPassword = $state(false);
  let localError = $state('');

  function submit(e) {
    e.preventDefault();
    localError = '';
    const mail = email.trim().toLowerCase();
    const pw = password.trim();
    if (!mail || !pw) {
      localError = 'Type your admin email and password.';
      return;
    }
    password = '';
    onLogin(mail, pw);
  }
</script>

<div class="auth-card">
  <section class="auth-form-panel">
    <div class="brand-chip">
      <span class="brand-dot" aria-hidden="true"></span>
      ARC Admin
    </div>

    <h2>Welcome back</h2>
    <p class="auth-lead">Sign in to manage applications, interviews, and job content.</p>

    <form class="auth-form" onsubmit={submit} novalidate>
      <label for="login-email">Email</label>
      <input
        id="login-email"
        type="email"
        bind:value={email}
        autocomplete="username"
        placeholder="you@example.com"
        disabled={busy}
      />

      <label for="login-password">Password</label>
      <div class="password-wrap">
        <input
          id="login-password"
          type={showPassword ? 'text' : 'password'}
          bind:value={password}
          autocomplete="current-password"
          placeholder="Admin password"
          disabled={busy}
        />
        <button
          type="button"
          class="pw-toggle"
          onclick={() => (showPassword = !showPassword)}
          aria-label={showPassword ? 'Hide password' : 'Show password'}
          title={showPassword ? 'Hide password' : 'Show password'}
          disabled={busy}
        >
          {#if showPassword}
            <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <path d="M17.94 17.94A10.94 10.94 0 0 1 12 20C7 20 2.73 16.11 1 12c.73-1.57 1.8-3.03 3.12-4.24" />
              <path d="M9.9 4.24A10.94 10.94 0 0 1 12 4c5 0 9.27 3.89 11 8a11.05 11.05 0 0 1-2.16 3.19" />
              <path d="M14.12 14.12a3 3 0 1 1-4.24-4.24" />
              <path d="M1 1l22 22" />
            </svg>
          {:else}
            <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7S1 12 1 12z" />
              <circle cx="12" cy="12" r="3" />
            </svg>
          {/if}
        </button>
      </div>

      {#if localError || error}
        <div class="auth-error" role="alert">{localError || error}</div>
      {/if}

      <button type="submit" class="split-btn" disabled={busy}>
        <span class="split-label">{busy ? 'Checking...' : 'Log in'}</span>
        <span class="split-chevron" aria-hidden="true">
          <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">
            <path d="M5 12h14" />
            <path d="M13 6l6 6-6 6" />
          </svg>
        </span>
      </button>
    </form>

    <p class="auth-foot">Use the admin email and password configured for this workspace.</p>
  </section>

  <aside class="auth-visual-panel" aria-hidden="true">
    <span class="deco deco-peach"></span>
    <span class="deco deco-orange"></span>
    <span class="deco deco-ring"></span>

    <div class="visual-content">
      <div class="visual-mark">ARC</div>
      <h3>Recruitment Admin</h3>
      <p>Applications, interviews, and job content in one calm workspace.</p>

      <div class="visual-points">
        <span>Applicant pipeline</span>
        <span>Interview scheduling</span>
        <span>Job &amp; FAQ editor</span>
      </div>
    </div>
  </aside>
</div>

<style>
  .auth-card {
    --teal: #1d9a89;
    --teal-deep: #14776b;
    --orange: #f49342;
    --peach: #f3c6bd;
    --ink: #173532;
    --muted: #647b77;
    --field-bg: #ffffff;
    --field-line: #d9e6e2;
    --field-focus: rgba(29, 154, 137, 0.22);
    --card-bg: #ffffff;
    --card-line: rgba(29, 154, 137, 0.12);
    --card-shadow: 0 28px 70px rgba(20, 65, 58, 0.18);
    --err: #c2410c;
    --err-bg: #fff3ec;
    position: relative;
    z-index: 1;
    width: min(920px, 100%);
    display: grid;
    grid-template-columns: minmax(0, 1.05fr) minmax(300px, 0.95fr);
    border-radius: 28px;
    overflow: hidden;
    background: var(--card-bg);
    border: 1px solid var(--card-line);
    box-shadow: var(--card-shadow);
  }

  :global([data-theme='dark']) .auth-card {
    --ink: #eaf6f3;
    --muted: #9ab4af;
    --field-bg: #0b1a18;
    --field-line: #22433e;
    --field-focus: rgba(45, 212, 191, 0.2);
    --card-bg: #0d1e1c;
    --card-line: rgba(45, 212, 191, 0.14);
    --card-shadow: 0 28px 80px rgba(0, 0, 0, 0.55);
    --err: #fdba74;
    --err-bg: rgba(244, 147, 66, 0.12);
  }

  .auth-form-panel {
    padding: 46px 46px 38px;
    display: flex;
    flex-direction: column;
    min-width: 0;
  }

  .brand-chip {
    align-self: flex-start;
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 6px 12px;
    border-radius: 999px;
    background: rgba(29, 154, 137, 0.1);
    color: var(--teal-deep);
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }

  :global([data-theme='dark']) .brand-chip {
    background: rgba(29, 154, 137, 0.2);
    color: #7be0d0;
  }

  .brand-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: var(--orange);
  }

  h2 {
    margin: 22px 0 8px;
    font-size: 28px;
    line-height: 1.15;
    letter-spacing: -0.02em;
    color: var(--ink);
  }

  .auth-lead {
    margin: 0 0 26px;
    font-size: 14px;
    line-height: 1.55;
    color: var(--muted);
  }

  .auth-form {
    display: flex;
    flex-direction: column;
  }

  .auth-form label {
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    color: var(--muted);
    margin: 0 0 7px;
  }

  .auth-form input {
    width: 100%;
    height: 48px;
    padding: 0 14px;
    margin: 0 0 16px;
    border-radius: 14px;
    border: 1.5px solid var(--field-line);
    background: var(--field-bg);
    color: var(--ink);
    font: inherit;
    font-size: 15px;
    outline: none;
    transition: border-color 0.16s ease, box-shadow 0.16s ease;
  }

  .auth-form input::placeholder {
    color: var(--muted);
    opacity: 0.65;
  }

  .auth-form input:focus {
    border-color: var(--teal);
    box-shadow: 0 0 0 4px var(--field-focus);
  }

  .auth-form input:disabled {
    opacity: 0.65;
  }

  .password-wrap {
    position: relative;
    margin-bottom: 16px;
  }

  .password-wrap input {
    margin: 0;
    padding-right: 50px;
  }

  .pw-toggle {
    position: absolute;
    top: 50%;
    right: 8px;
    transform: translateY(-50%);
    width: 36px;
    height: 36px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    border: 0;
    border-radius: 10px;
    background: transparent;
    color: var(--muted);
    cursor: pointer;
    padding: 0;
    box-shadow: none;
  }

  .pw-toggle:hover:not(:disabled) {
    background: rgba(29, 154, 137, 0.1);
    color: var(--teal);
    filter: none;
  }

  .pw-toggle:focus-visible {
    outline: 2px solid var(--teal);
    outline-offset: 1px;
  }

  .auth-error {
    margin: -2px 0 14px;
    padding: 10px 12px;
    border-radius: 12px;
    background: var(--err-bg);
    color: var(--err);
    font-size: 13px;
    line-height: 1.45;
  }

  .split-btn {
    display: flex;
    align-items: stretch;
    width: 100%;
    height: 52px;
    padding: 0;
    margin-top: 4px;
    border: 0;
    border-radius: 15px;
    overflow: hidden;
    background: linear-gradient(135deg, var(--teal), var(--teal-deep));
    color: #fff;
    font: inherit;
    font-size: 14px;
    font-weight: 800;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    cursor: pointer;
    box-shadow: 0 10px 22px rgba(29, 154, 137, 0.3);
    transition: transform 0.16s ease, box-shadow 0.16s ease, filter 0.16s ease;
  }

  .split-btn:hover:not(:disabled) {
    transform: translateY(-1px);
    filter: brightness(1.04);
    box-shadow: 0 14px 28px rgba(29, 154, 137, 0.36);
  }

  .split-btn:active:not(:disabled) {
    transform: translateY(0);
  }

  .split-btn:focus-visible {
    outline: 3px solid var(--orange);
    outline-offset: 2px;
  }

  .split-btn:disabled {
    opacity: 0.7;
    cursor: default;
  }

  .split-label {
    flex: 1;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    padding: 0 18px;
  }

  .split-chevron {
    width: 58px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    background: linear-gradient(135deg, var(--orange), #e27a24);
    color: #fff;
    flex-shrink: 0;
  }

  .auth-foot {
    margin: 22px 0 0;
    font-size: 12px;
    line-height: 1.5;
    color: var(--muted);
  }

  .auth-visual-panel {
    position: relative;
    overflow: hidden;
    padding: 46px 38px;
    display: flex;
    align-items: flex-end;
    background:
      radial-gradient(420px 300px at 88% 8%, rgba(243, 198, 189, 0.4), transparent 65%),
      linear-gradient(160deg, #1d9a89 0%, #14776b 60%, #0f5f56 100%);
    color: #fff;
    min-height: 430px;
  }

  .deco {
    position: absolute;
    border-radius: 50%;
    pointer-events: none;
  }

  .deco-peach {
    width: 240px;
    height: 240px;
    top: -70px;
    right: -70px;
    background: radial-gradient(circle at 35% 35%, #f8d9d2, #f3c6bd 65%, rgba(243, 198, 189, 0.4));
  }

  .deco-orange {
    width: 110px;
    height: 110px;
    left: -34px;
    bottom: 110px;
    background: linear-gradient(135deg, #f49342, #e27a24);
    opacity: 0.95;
  }

  .deco-ring {
    width: 180px;
    height: 180px;
    right: 28px;
    bottom: -70px;
    border: 28px solid rgba(243, 198, 189, 0.35);
    background: transparent;
  }

  .visual-content {
    position: relative;
    z-index: 1;
  }

  .visual-mark {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 52px;
    height: 52px;
    border-radius: 16px;
    background: rgba(255, 255, 255, 0.16);
    border: 1px solid rgba(255, 255, 255, 0.28);
    font-size: 15px;
    font-weight: 800;
    letter-spacing: 0.06em;
  }

  .visual-content h3 {
    margin: 18px 0 8px;
    font-size: 24px;
    line-height: 1.2;
    letter-spacing: -0.01em;
  }

  .visual-content > p {
    margin: 0 0 22px;
    font-size: 14px;
    line-height: 1.55;
    color: rgba(255, 255, 255, 0.82);
    max-width: 30ch;
  }

  .visual-points {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }

  .visual-points span {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 7px 11px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.14);
    border: 1px solid rgba(255, 255, 255, 0.2);
    font-size: 12px;
    font-weight: 600;
    color: #fff;
  }

  .visual-points span::before {
    content: '';
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: var(--peach);
  }

  @media (max-width: 820px) {
    .auth-card {
      grid-template-columns: 1fr;
    }

    .auth-form-panel {
      padding: 34px 26px 28px;
      order: 2;
    }

    .auth-visual-panel {
      min-height: 0;
      padding: 28px 26px 26px;
      align-items: flex-start;
      order: 1;
    }

    .visual-content h3 {
      font-size: 20px;
      margin-top: 12px;
    }

    .visual-content > p {
      display: none;
    }

    .visual-points {
      display: none;
    }

    .deco-peach {
      width: 170px;
      height: 170px;
      top: -60px;
      right: -50px;
    }

    .deco-orange {
      width: 76px;
      height: 76px;
      left: auto;
      right: 84px;
      bottom: -24px;
    }

    .deco-ring {
      width: 120px;
      height: 120px;
      right: -36px;
      bottom: -50px;
      border-width: 20px;
    }
  }

  @media (max-width: 480px) {
    .auth-form-panel {
      padding: 28px 20px 24px;
    }

    h2 {
      font-size: 24px;
    }

    .split-btn {
      height: 50px;
    }

    .split-chevron {
      width: 52px;
    }
  }
</style>
