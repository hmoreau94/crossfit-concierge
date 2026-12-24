<script lang="ts">
  import { untrack } from "svelte";
  import { api, ApiError } from "../lib/api";
  import { app } from "../lib/state.svelte";
  import { clearData } from "../lib/sw";

  /** `code` comes from an invite, or from a link to choose a new password (`reset`). `ondone` drops that link. */
  let { code, reset = false, ondone }: { code?: string; reset?: boolean; ondone: () => void } = $props();
  let email = $state("");
  let name = $state("");
  let password = $state("");
  let invite = $state<{ email: string | null; name: string | null } | null>(null);
  let bad = $state(false);
  let busy = $state(false);
  let err = $state<ApiError | null>(null);

  async function lookUp() {
    invite = await api.invite(code!);
    email = invite.email ?? email; name ||= invite.name ?? "";
  }
  const failed = (x: unknown) => { if (x instanceof ApiError && x.status === 404) bad = true; else err = x instanceof ApiError ? x : null; };
  $effect(() => { if (code) untrack(lookUp).catch(failed); });

  async function submit(e: Event) {
    e.preventDefault();
    busy = true; err = null;
    try {
      if (code && !invite) await lookUp();  // the first look-up failed (no connection) or is not back yet
      const me = code ? await api.accept(code, { name, password, email: invite?.email ? undefined : email }) : await api.login(email, password);
      await clearData();  // before anything loads: never show the previous account's cached answers
      if (reset) {  // someone else may be signed in here: start again with nothing in memory
        app.me = me;  // saved on the phone too, in case the reload is offline
        return location.replace(location.pathname);
      }
      app.me = me;
      ondone();
      await app.loadAll();
    } catch (x) {
      failed(x);
    }
    busy = false;
  }
</script>

<div id="app" class="auth">
  <form onsubmit={submit}>
    <h1>{reset ? "Choose a new password" : code ? "Join Crossfit Concierge" : "Sign in"}</h1>
    {#if bad}
      <div class="banner bad"><div><b>This link doesn’t work any more</b>{reset ? "It may have been used or expired. Ask for a new one." : "If you’ve already created your account, sign in. If not, ask for a new link."}</div></div>
      <button type="button" class="btn" onclick={ondone}>{app.me ? "Continue" : "Sign in"}</button>
    {:else}
      {#if reset}
        <p class="s">Your classes and settings stay. Your other devices will be signed out.</p>
      {:else if code}
        <ul class="how">
          <li>Books your weekly classes as soon as they open.</li>
          <li>Shows the workout of the day for your level.</li>
          <li>Needs the Deciplus login you use for the gym. You’ll connect it after this.</li>
        </ul>
      {/if}
      {#if code && !reset}<label>First name<input bind:value={name} autocomplete="given-name" required /></label>{/if}
      <!-- shown even when it comes from the invite: the phone saves it with the password -->
      <label>Email<input type="email" bind:value={email} autocomplete="username" readonly={!!invite?.email} required={!code || !!invite} /></label>
      <label>{reset ? "New password" : "Password"}{code ? " (10+ characters)" : ""}<input type="password" bind:value={password} autocomplete={code ? "new-password" : "current-password"} minlength={code ? 10 : 1} required /></label>
      {#if err}<div class="err" role="alert"><b>{err.title}.</b> {err.message}</div>{/if}
      {#if !code}<p class="s">Forgot your password? Ask the person who invited you for a new password link.</p>{/if}
      <button class="btn" disabled={busy}>{busy ? "…" : reset ? "Save and sign in" : code ? "Create my account" : "Sign in"}</button>
      {#if code}<button type="button" class="btn g" onclick={ondone}>{app.me ? "Not now" : reset ? "Sign in instead" : "I already have an account"}</button>{/if}
    {/if}
  </form>
</div>
