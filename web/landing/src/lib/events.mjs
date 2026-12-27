// The default button layout, in the order of the buttons on the board (SW1 to SW8).
// Keep in step with DEFAULT_BUTTONS in ../app/services/catalog.py.
export const BUTTONS = [
  { slug: "nurse_left", label: "Nursing, left", cat: "feeding", icon: "L" },
  { slug: "nurse_right", label: "Nursing, right", cat: "feeding", icon: "R" },
  { slug: "bottle", label: "Bottle", cat: "feeding", icon: "bottle" },
  { slug: "wet", label: "Wet diaper", cat: "diaper", icon: "drop" },
  { slug: "dirty", label: "Dirty diaper", cat: "diaper", icon: "poop" },
  { slug: "sleep", label: "Sleep", cat: "sleep", icon: "moon" },
  { slug: "pump", label: "Pumping", cat: "pump", icon: "pump" },
  { slug: "medicine", label: "Medicine", cat: "health", icon: "pill" },
];
