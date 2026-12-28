// The pixel face from the enclosure model, in a few moods. Each is an SVG path
// on a 16 x 16 grid.
const awake = [
  "................", ".....######.....", "...##......##...", "..#..........#..",
  ".#............#.", ".#..##....##..#.", "#...##....##...#", "#......##......#",
  "#..#........#..#", "#...#......#...#", "#....######....#", ".#............#.",
  ".#............#.", "..#..........#..", "...##......##...", ".....######.....",
];
const change = (rows) => awake.map((row, i) => rows[i] ?? row);
const path = (art) => art.flatMap((row, y) => [...row].flatMap((c, x) => (c === "#" ? [`M${x} ${y}h1v1h-1z`] : []))).join("");

const blank = "#..............#";
export const AWAKE = path(awake);
export const ASLEEP = path(change({ 5: ".#............#.", 6: "#..###....###..#", 8: blank, 9: blank, 10: "#......##......#" }));
export const SORRY = path(change({ 8: blank, 9: "#.....####.....#", 10: "#....#....#....#" }));
