import { writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = dirname(fileURLToPath(import.meta.url));
const isVercel = process.env.VERCEL === '1';

function deriveHealthUrl(apiUrl) {
  if (process.env.HEALTH_URL?.trim()) {
    return process.env.HEALTH_URL.trim();
  }

  if (apiUrl.endsWith('/api/v1/')) {
    return `${apiUrl.slice(0, -'/api/v1/'.length)}health`;
  }

  if (apiUrl.endsWith('/api/v1')) {
    return `${apiUrl.slice(0, -'/api/v1'.length)}/health`;
  }

  return 'http://localhost:8000/health';
}

const apiUrl = process.env.API_URL?.trim() || 'http://localhost:8000/api/v1';
const healthUrl = deriveHealthUrl(apiUrl);
const apiConfigured = Boolean(process.env.API_URL?.trim()) && !apiUrl.includes('localhost');

if (isVercel && !process.env.API_URL?.trim()) {
  console.warn(
    '[set-env] API_URL no definida en Vercel. Configúrala cuando el backend esté en AWS y redeploya.'
  );
}

const environmentTs = `export const environment = {
  production: true,
  apiUrl: '${apiUrl.replace(/'/g, "\\'")}',
  healthUrl: '${healthUrl.replace(/'/g, "\\'")}',
  apiConfigured: ${apiConfigured},
};
`;

const configJson = JSON.stringify(
  {
    apiUrl,
    healthUrl,
    apiConfigured,
    builtAt: new Date().toISOString(),
  },
  null,
  2
);

writeFileSync(join(root, '../src/environments/environment.production.ts'), environmentTs, 'utf8');
writeFileSync(join(root, '../public/config.json'), configJson, 'utf8');
console.log(`[set-env] apiUrl=${apiUrl} apiConfigured=${apiConfigured}`);
