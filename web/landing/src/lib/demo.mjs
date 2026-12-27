// The rules behind the hero demo. They copy the real backend (../app/services/stats.py):
// feeding presses within 30 minutes are one feed, and the next side is the
// opposite of the side the last nursing feed started on.
const FEED_GAP = 30;

/** Times are minutes since midnight. The demo opens at 3:12 am. */
export function newNight() {
  return {
    now: 192,
    feeds: [{ start: 25, last: 38, side: "R" }],
    wet: 1,
    dirty: 0,
    asleep: false,
    sleepChanged: 185,
  };
}

/** Logs one press and returns the sentence to show under the device. */
export function press(night, slug) {
  if (slug === "nurse_left" || slug === "nurse_right" || slug === "bottle") {
    const side = slug === "nurse_left" ? "L" : slug === "nurse_right" ? "R" : null;
    const feed = night.feeds.at(-1);
    if (feed && night.now - feed.last <= FEED_GAP) {
      feed.last = night.now;
      feed.side ??= side;
      return "Added to this feed.";
    }
    night.feeds.push({ start: night.now, last: night.now, side });
    return "Feed logged. Check the screen.";
  }
  if (slug === "sleep") {
    night.asleep = !night.asleep;
    night.sleepChanged = night.now;
    return night.asleep ? "Asleep. Press it again when the baby wakes." : "Awake again. Nap saved.";
  }
  if (slug === "wet" || slug === "dirty") {
    night[slug] += 1;
    return slug === "wet" ? "Wet diaper logged." : "Dirty diaper logged.";
  }
  return slug === "pump" ? "Pumping logged." : "Medicine logged.";
}

export function wait(night, minutes) {
  night.now += minutes;
}

export function duration(minutes) {
  if (minutes < 1) return "now";
  const h = Math.floor(minutes / 60);
  const m = Math.round(minutes % 60);
  return h ? `${h}h ${String(m).padStart(2, "0")}m` : `${m}m`;
}

export function clock(minutes) {
  const h = Math.floor(minutes / 60) % 24;
  return `${h % 12 || 12}:${String(Math.floor(minutes % 60)).padStart(2, "0")} ${h < 12 ? "am" : "pm"}`;
}

/** What the e-paper shows. */
export function screen(night) {
  const nursed = night.feeds.filter((f) => f.side).at(-1);
  return {
    clock: clock(night.now),
    fed: duration(night.now - night.feeds.at(-1).start),
    next: nursed?.side === "L" ? "Right" : "Left",
    state: night.asleep ? "Asleep" : "Awake",
    stateFor: duration(night.now - night.sleepChanged),
    totals: `${night.wet} wet ${night.dirty} dirty`,
  };
}
