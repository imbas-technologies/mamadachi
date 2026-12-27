import assert from "node:assert/strict";
import test from "node:test";
import { duration, newNight, press, screen, wait } from "../src/lib/demo.mjs";
import { readEmail } from "../src/lib/email.mjs";

test("opens on the last feed, with the other side next", () => {
  const s = screen(newNight());
  assert.deepEqual([s.clock, s.fed, s.next, s.state], ["3:12 am", "2h 47m", "Left", "Awake"]);
});

test("both sides within 30 minutes are one feed; next side is opposite the first", () => {
  const n = newNight();
  press(n, "nurse_left");
  wait(n, 15);
  press(n, "nurse_right");
  assert.equal(n.feeds.length, 2);
  assert.equal(screen(n).next, "Right");
});

test("a bottle doesn't change the next side", () => {
  const n = newNight();
  press(n, "bottle");
  assert.equal(screen(n).next, "Left");
  assert.equal(screen(n).fed, "now");
});

test("sleep starts and stops, and time passes", () => {
  const n = newNight();
  press(n, "sleep");
  wait(n, 60);
  assert.deepEqual([screen(n).state, screen(n).stateFor], ["Asleep", "1h 00m"]);
  press(n, "sleep");
  assert.equal(screen(n).state, "Awake");
  assert.equal(duration(5), "5m");
});

test("emails are tidied, and bad ones refused", () => {
  assert.equal(readEmail("  Mia@Example.com "), "mia@example.com");
  for (const bad of ["", null, "mia", "a b@c.de", "mia@example", `${"a".repeat(250)}@b.co`]) assert.equal(readEmail(bad), null);
});
