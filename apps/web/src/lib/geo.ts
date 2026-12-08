// The parts of d3-geo the globe uses. A production build serves them as a file of their own,
// loaded after the first story (vite.config.ts), so the page itself stays small.
export { geoDistance, geoInterpolate, geoOrthographic, geoPath } from 'd3-geo';
