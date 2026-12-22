<script lang="ts">
  // Grey placeholders in the shape of what is loading, so the screen does not jump when data arrives.
  let { kind = "rows", n = 3 }: { kind?: "rows" | "board" | "bar"; n?: number } = $props();
</script>

<div class="sk" role="status" aria-busy="true">
  <span class="sr">Loading</span>
  {#if kind === "bar"}
    <div class="card tight"><div class="row"><span class="b dt"></span><span class="grow"><span class="b ln"></span><span class="b ln n"></span></span><span class="b pl"></span></div></div>
  {:else if kind === "board"}
    <div class="card">
      <span class="b ln n"></span>
      {#each Array(n) as _, i (i)}<div class="row"><span class="b dt sm"></span><span class="grow"><span class={["b ln", i % 2 === 0 && "w"]}></span></span></div>{/each}
    </div>
  {:else}
    <div class="card tight">
      {#each Array(n) as _, i (i)}<div class="row"><span class="b dt"></span><span class="grow"><span class={["b ln", i % 2 === 0 && "w"]}></span><span class="b ln n"></span></span><span class="b pl"></span></div>{/each}
    </div>
  {/if}
</div>
