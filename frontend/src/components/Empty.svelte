<script lang="ts">
  // An empty or failed block: say what is going on and offer the next step.
  let { icon = "calendar", title, text = "", action = "", onaction = () => {} }: {
    icon?: "calendar" | "barbell" | "clock" | "moon" | "offline"; title: string; text?: string; action?: string; onaction?: () => void;
  } = $props();
</script>

<div class="card empty2">
  <span class="ei" aria-hidden="true">
    <svg viewBox="0 0 24 24">
      {#if icon === "calendar"}<rect x="3" y="5" width="18" height="16" rx="4" /><path d="M8 3v4M16 3v4M3 10h18" />
      {:else if icon === "barbell"}<path d="M3 10v4M7 7v10M17 7v10M21 10v4M7 12h10" />
      {:else if icon === "clock"}<circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" />
      {:else if icon === "moon"}<path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z" />
      {:else}<path d="M3 3l18 18M8.5 8.8A10 10 0 0 0 3 12M2 8.8a15 15 0 0 1 6-3.4M12 18.5v.5M7.5 14.5a6 6 0 0 1 3-1.5M16 11a10 10 0 0 1 5 1.5M13.5 13.2a6 6 0 0 1 3 1.3" />{/if}
    </svg>
  </span>
  <h3>{title}</h3>
  {#if text}<p>{text}</p>{/if}
  {#if action}<button class="btn sm" onclick={onaction}>{action}</button>{/if}
</div>
