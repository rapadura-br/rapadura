// Entry of the built service: `react-router build` first, then `node server/main.js`.
import { fileURLToPath } from 'node:url';

const { start } = await import('../build/server/index.js');
await start(process.env, fileURLToPath(new URL('../build/client', import.meta.url)));
