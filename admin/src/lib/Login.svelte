<script>
  import { supabase, supabaseConfigured } from './supabase.js';

  let { busy = false, error = '', onLogin } = $props();
  let password = $state('');

  let mode = $state(supabaseConfigured ? 'supabase' : 'password');
  let email = $state('');
  let accountPassword = $state('');
  let accountBusy = $state(false);
  let accountError = $state('');

  function submit(e) {
    e.preventDefault();
    const trimmed = password.trim();
    password = '';
    onLogin(trimmed);
  }

  async function submitAccount(e) {
    e.preventDefault();
    accountError = '';
    const mail = email.trim();
    if (!mail || !accountPassword) {
      accountError = 'Type your email and password.';
      return;
    }
    accountBusy = true;
    try {
      const { data, error: signInError } = await supabase.auth.signInWithPassword({
        email: mail,
        password: accountPassword,
      });
      if (signInError) {
        accountError = signInError.message || 'Sign in failed.';
        return;
      }
      const token = data?.session?.access_token;
      if (!token) {
        accountError = 'Could not get a session token.';
        return;
      }
      accountPassword = '';
      onLogin(token);
    } catch (err) {
      accountError = err?.message || 'Sign in failed.';
    } finally {
      accountBusy = false;
    }
  }
</script>

<div class="card login">
  <h2>Admin login</h2>

  {#if supabaseConfigured}
    <div class="row" style="margin-bottom: 14px; gap: 8px;">
      <button
        type="button"
        class={mode === 'supabase' ? 'primary' : 'secondary'}
        onclick={() => { mode = 'supabase'; accountError = ''; }}
      >
        Supabase account
      </button>
      <button
        type="button"
        class={mode === 'password' ? 'primary' : 'secondary'}
        onclick={() => { mode = 'password'; accountError = ''; }}
      >
        Admin password
      </button>
    </div>
  {/if}

  {#if mode === 'supabase' && supabaseConfigured}
    <p>Sign in with your Supabase Auth account (email and password).</p>
    <form onsubmit={submitAccount}>
      <label for="sb-email">Email</label>
      <input
        id="sb-email"
        type="email"
        bind:value={email}
        autocomplete="username"
        placeholder="you@example.com"
        disabled={busy || accountBusy}
      />
      <label for="sb-pw">Password</label>
      <input
        id="sb-pw"
        type="password"
        bind:value={accountPassword}
        autocomplete="current-password"
        placeholder="Account password"
        disabled={busy || accountBusy}
      />
      {#if accountError || error}<div class="msg err">{accountError || error}</div>{/if}
      <div class="row" style="margin-top: 16px;">
        <button class="primary" type="submit" disabled={busy || accountBusy}>
          {busy || accountBusy ? 'Checking...' : 'Sign in'}
        </button>
      </div>
    </form>
  {:else}
    <form class="login" onsubmit={submit}>
      <p>Type the admin password from your <code>.env</code> file (ADMIN_PASSWORD).</p>
      <label for="pw">Password</label>
      <input
        id="pw"
        type="password"
        bind:value={password}
        autocomplete="current-password"
        placeholder="Admin password"
      />
      {#if error}<div class="msg err">{error}</div>{/if}
      <div class="row" style="margin-top: 16px;">
        <button class="primary" type="submit" disabled={busy}>
          {busy ? 'Checking...' : 'Log in'}
        </button>
      </div>
    </form>
  {/if}
</div>
