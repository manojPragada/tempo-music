/**
 * The 16:9 pixel size to create the YouTube player at (§10.1). The embedded
 * player fixes its video layout at creation time, so we size it to the device's
 * largest realistic expanded box up front — never the small docked size — so a
 * square source pillarboxes centred instead of sticking to the top-left when the
 * box grows. CSS then scales the iframe down to whatever box it occupies.
 */
export function creationPlayerSize(): { width: number; height: number } {
  const screenW =
    typeof window === "undefined"
      ? 1280
      : Math.max(window.innerWidth, window.screen?.width ?? 0);
  // Cap at 1280 (720p box); phones scale down, desktops rarely exceed this pane.
  const width = Math.min(Math.max(Math.round(screenW), 360), 1280);
  return { width, height: Math.round((width * 9) / 16) };
}
