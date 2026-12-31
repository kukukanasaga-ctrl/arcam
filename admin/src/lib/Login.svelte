<script>
  let { busy = false, error = '', onLogin } = $props();
  let password = $state('');

  function submit(e) {
    e.preventDefault();
    const trimmed = password.trim();
    password = '';
    onLogin(trimmed);
  }
</script>

<form class="card login" onsubmit={submit}>
  <h2>Admin login</h2>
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
