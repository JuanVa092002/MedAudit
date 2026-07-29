import { writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = dirname(fileURLToPath(import.meta.url));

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

const content = `export const environment = {
  production: true,
  apiUrl: '${apiUrl.replace(/'/g, "\\'")}',
  healthUrl: '${healthUrl.replace(/'/g, "\\'")}',
};
`;

writeFileSync(join(root, '../src/environments/environment.production.ts'), content, 'utf8');
console.log(`[set-env] apiUrl=${apiUrl}`);
