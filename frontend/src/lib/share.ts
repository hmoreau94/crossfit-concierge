import { app } from "./state.svelte";

/** Send a message with the share sheet, or copy it where there is none. */
export async function shareText(text: string, copied: string, failed: string) {
  try {
    if (navigator.share) return await navigator.share({ text });
    await navigator.clipboard.writeText(text);
    app.toast(copied);
  } catch (e) {
    if ((e as Error).name !== "AbortError") app.toast(failed); // AbortError: closed by the member
  }
}
