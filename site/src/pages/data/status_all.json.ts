// Publishes the last full run's summary unchanged at /data/status_all.json (DECISIONS 78; /status/ is built from it).
import { statusAll } from '../../lib/products';

export const GET = () => new Response(JSON.stringify(statusAll ?? {}), { headers: { 'Content-Type': 'application/json; charset=utf-8' } });
