<script>
  let { busy = false, error = '', onLogin } = $props();
  let email = $state('');
  let password = $state('');

  function submit(e) {
    e.preventDefault();
    const mail = email.trim().toLowerCase();
    const pw = password.trim();
    password = '';
    onLogin(mail, pw);
  }
</script>

<div class="card login">
  <h2>Admin login</h2>
  <form class="login" onsubmit={submit}>
    <p>Sign in with your admin email and password.</p>
    <label for="email">Email</label>
    <input
      id="email"
      type="email"
      bind:value={email}
      autocomplete="username"
      placeholder="you@example.com"
      disabled={busy}
    />
    <label for="pw">Password</label>
    <input
      id="pw"
      type="password"
      bind:value={password}
      autocomplete="current-password"
      placeholder="Admin password"
      disabled={busy}
    />
    {#if error}<div class="msg err">{error}</div>{/if}
    <div class="row" style="margin-top: 16px;">
      <button class="primary" type="submit" disabled={busy}>
        {busy ? 'Checking...' : 'Log in'}
      </button>
    </div>
  </form>
</div>
