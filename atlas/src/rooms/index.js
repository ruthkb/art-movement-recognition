// The rooms in visiting order. Each loads on its own, so a room's weight is paid on entering it.
export const ROOMS = ['cloud', 'galaxy', 'harmony', 'elements', 'origin'];

const LOAD = {
  cloud: () => import('./cloud/index.js'),
  galaxy: () => import('./galaxy/index.js'),
  harmony: () => import('./harmony/index.js'),
  elements: () => import('./elements/index.js'),
  origin: () => import('./origin/index.js'),
};

export const loadRoom = async (id) => (await LOAD[id]()).default;
