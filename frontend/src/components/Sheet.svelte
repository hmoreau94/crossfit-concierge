<script lang="ts">
  import { onMount } from "svelte";
  import type { Snippet } from "svelte";
  let { onclose, children }: { onclose: () => void; children: Snippet } = $props();
  let panel: HTMLElement;
  let root: HTMLElement;
  const FOCUSABLE = 'a[href],button:not([disabled]),input:not([disabled]),select,textarea,[tabindex]:not([tabindex="-1"])';

  // A real modal: the page behind is inert, focus moves in, stays in, and returns to what opened it.
  onMount(() => {
    // Tabs open their sheets from inside <main>, which is made inert below: move the sheet to the app root first,
    // otherwise the sheet is inert too and nothing in it (switch, Done, Escape, backdrop) responds to a tap.
    document.getElementById("app")?.appendChild(root);
    const opener = document.activeElement as HTMLElement | null;
    const behind = [...document.querySelectorAll<HTMLElement>("#app > header, #app > main, #app > nav")];
    behind.forEach((el) => el.setAttribute("inert", ""));
    const title = panel.querySelector("h2");
    if (title) {
      title.id ||= "sheet-title-" + Math.random().toString(36).slice(2, 8);
      panel.setAttribute("aria-labelledby", title.id);
    } else panel.setAttribute("aria-label", "Dialog");
    (panel.querySelector<HTMLElement>(FOCUSABLE) ?? panel).focus({ preventScroll: true });  // the first control can be at the end of a long sheet
    return () => {
      behind.forEach((el) => el.removeAttribute("inert"));
      if (opener?.isConnected) opener.focus();
    };
  });

  function onkeydown(e: KeyboardEvent) {
    if (e.key === "Escape") return onclose();
    if (e.key !== "Tab") return;
    const items = [...panel.querySelectorAll<HTMLElement>(FOCUSABLE)];
    if (!items.length) return e.preventDefault();
    const first = items[0], last = items[items.length - 1];
    if (e.shiftKey && (document.activeElement === first || document.activeElement === panel)) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  }
</script>

<svelte:window {onkeydown} />
<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
<div class="sheet on" bind:this={root} onclick={(e) => e.target === e.currentTarget && onclose()}>
  <div role="dialog" aria-modal="true" tabindex="-1" bind:this={panel}>
    <div class="grab" aria-hidden="true"></div>
    {@render children()}
  </div>
</div>
