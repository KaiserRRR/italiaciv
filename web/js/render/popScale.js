// Population thresholds in the renderer were set on US metros. world.json city_pop_scale (0.2 for Italy, matched on
// city rank against the US file) brings them to this world's sizes; the populations shown to people stay real.
let K = 1;
export const setPopScale = (k) => { K = Number.isFinite(k) && k > 0 ? k : 1; };
export const popScale = () => K;
