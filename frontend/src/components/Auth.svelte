<script lang="ts">
  import { api, ApiError } from "../lib/api";
  import { app } from "../lib/state.svelte";
  import { clearData } from "../lib/sw";

  let { code = null }: { code?: string | null } = $props();
  let email = $state("");
  let name = $state("");
  let password = $state("");
  let invite = $state<{ email: string | null; name: string | null } | null>(null);
  let bad = $state(false);
  let busy = $state(false);
  let err = $state<ApiError | null>(null);

  $effect(() => {
    if (!code) return;
    api.invite(code).then((i) => { invite = i; email = i.email ?? ""; name = i.name ?? ""; }).catch(() => (bad = true));
  });

  async function submit(e: Event) {
    e.preventDefault();
    busy = true; err = null;
    try {
      const me = code ? await api.accept(code, { name, password, email: invite?.email ? undefined : email }) : await api.login(email, password);
      history.replaceState(null, "", location.pathname);
      await clearData();  // before anything loads: never show the previous account's cached answers
      app.me = me;
      await app.loadAll();
    } catch (x) {
      err = x instanceof ApiError ? x : null;
    }
    busy = false;
  }
</script>

<div id="app" class="auth">
  <form onsubmit={submit}>
    <h1>{code ? "Join Crossfit Concierge" : "Sign in"}</h1>
    {#if bad}
      <div class="banner bad"><div><b>This invite doesn’t work</b>It may have been used or expired. Ask for a new one.</div></div>
    {:else}
      {#if code}<p class="s">Pick a password. You’ll connect your Deciplus account on the next step.</p>{/if}
      {#if code}<label>First name<input bind:value={name} autocomplete="given-name" required /></label>{/if}
      {#if !(code && invite?.email)}<label>Email<input type="email" bind:value={email} autocomplete="email" required /></label>{/if}
      <label>Password{code ? " (10+ characters)" : ""}<input type="password" bind:value={password} autocomplete={code ? "new-password" : "current-password"} minlength={code ? 10 : 1} required /></label>
      {#if err}<div class="err" role="alert"><b>{err.title}.</b> {err.message}</div>{/if}
      {#if !code}<p class="s">Forgot your password? Ask the person who invited you.</p>{/if}
      <button class="btn" disabled={busy}>{busy ? "…" : code ? "Create my account" : "Sign in"}</button>
    {/if}
  </form>
</div>
