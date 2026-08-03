/**
 * Genera environment.*.ts y proxy.conf.json desde API_URL (.env / env vars).
 *
 * Prioridad: process.env > .env.local > .env
 *
 * Desarrollo local con API remota (AWS/Render/túnel):
 *   - Si API_URL es https://host/api/v1 (no localhost), ng serve usa proxy
 *     same-origin (/api/v1 → host) para evitar CORS en el navegador.
 * Producción (Vercel):
 *   - Embebe /api/v1 y /health; vercel.json reescribe al upstream.
 * Producción (Firebase u otro host sin proxy):
 *   - Embebe la URL absoluta del API. Requiere CORS_ORIGINS del origen Firebase.
 *   - Firebase Hosting NO puede reescribir /api a un host externo (solo Vercel).
 */
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = dirname(fileURLToPath(import.meta.url));
const frontendRoot = join(root, '..');
const isVercel = process.env.VERCEL === '1';
const mode = process.argv.includes('--production')
  ? 'production'
  : process.argv.includes('--development')
    ? 'development'
    : 'all';

function loadEnvFile(filePath) {
  if (!existsSync(filePath)) {
    return {};
  }

  const env = {};
  for (const rawLine of readFileSync(filePath, 'utf8').split(/\r?\n/)) {
    const line = rawLine.trim();
    if (!line || line.startsWith('#')) {
      continue;
    }
    const eq = line.indexOf('=');
    if (eq <= 0) {
      continue;
    }
    const key = line.slice(0, eq).trim();
    let value = line.slice(eq + 1).trim();
    if (
      (value.startsWith('"') && value.endsWith('"')) ||
      (value.startsWith("'") && value.endsWith("'"))
    ) {
      value = value.slice(1, -1);
    }
    env[key] = value;
  }
  return env;
}

function resolveEnv() {
  const fromDotEnv = {
    ...loadEnvFile(join(frontendRoot, '.env')),
    ...loadEnvFile(join(frontendRoot, '.env.local')),
  };

  const merged = { ...fromDotEnv };
  for (const key of ['API_URL', 'HEALTH_URL', 'API_PROXY_TARGET']) {
    if (process.env[key]?.trim()) {
      merged[key] = process.env[key].trim();
    }
  }
  return merged;
}

function normalizeApiUrl(raw) {
  const value = (raw || '').trim().replace(/\/+$/, '');
  if (!value) {
    return 'http://localhost:8000/api/v1';
  }
  if (value.startsWith('/')) {
    return value.endsWith('/api/v1') ? value : `${value.replace(/\/+$/, '')}/api/v1`.replace(/\/api\/v1\/api\/v1$/, '/api/v1');
  }
  if (!value.includes('/api/')) {
    return `${value}/api/v1`;
  }
  return value;
}

function deriveHealthUrl(apiUrl, explicitHealthUrl) {
  if (explicitHealthUrl?.trim()) {
    return explicitHealthUrl.trim().replace(/\/+$/, '');
  }

  if (apiUrl.startsWith('/')) {
    return '/health';
  }

  try {
    const url = new URL(apiUrl);
    const path = url.pathname.replace(/\/+$/, '');
    if (path.endsWith('/api/v1')) {
      url.pathname = `${path.slice(0, -'/api/v1'.length)}/health` || '/health';
      return url.toString().replace(/\/$/, '');
    }
  } catch {
    // fallback
  }

  if (apiUrl.endsWith('/api/v1/')) {
    return `${apiUrl.slice(0, -'/api/v1/'.length)}health`;
  }
  if (apiUrl.endsWith('/api/v1')) {
    return `${apiUrl.slice(0, -'/api/v1'.length)}/health`;
  }
  return 'http://localhost:8000/health';
}

function isLocalHost(apiUrl) {
  try {
    if (apiUrl.startsWith('/')) {
      return true;
    }
    const { hostname } = new URL(apiUrl);
    return hostname === 'localhost' || hostname === '127.0.0.1';
  } catch {
    return false;
  }
}

function proxyTargetFromApiUrl(apiUrl, explicitTarget) {
  if (explicitTarget?.trim()) {
    return explicitTarget.trim().replace(/\/+$/, '');
  }
  if (apiUrl.startsWith('/')) {
    return null;
  }
  try {
    const url = new URL(apiUrl);
    return `${url.protocol}//${url.host}`;
  } catch {
    return null;
  }
}

function writeEnvironment(fileName, { production, apiUrl, healthUrl, apiConfigured }) {
  const content = `export const environment = {
  production: ${production},
  apiUrl: '${apiUrl.replace(/'/g, "\\'")}',
  healthUrl: '${healthUrl.replace(/'/g, "\\'")}',
  apiConfigured: ${apiConfigured},
};
`;
  writeFileSync(join(frontendRoot, 'src', 'environments', fileName), content, 'utf8');
}

function writeProxyConfig(target) {
  const proxyPath = join(frontendRoot, 'proxy.conf.json');
  if (!target) {
    writeFileSync(
      proxyPath,
      JSON.stringify(
        {
          '/api': {
            target: 'http://localhost:8000',
            secure: false,
            changeOrigin: true,
            logLevel: 'info',
          },
          '/health': {
            target: 'http://localhost:8000',
            secure: false,
            changeOrigin: true,
            logLevel: 'info',
          },
        },
        null,
        2
      ),
      'utf8'
    );
    return;
  }

  writeFileSync(
    proxyPath,
    JSON.stringify(
      {
        '/api': {
          target,
          secure: true,
          changeOrigin: true,
          logLevel: 'info',
        },
        '/health': {
          target,
          secure: true,
          changeOrigin: true,
          logLevel: 'info',
        },
      },
      null,
      2
    ),
    'utf8'
  );
}

/** Proxy same-origin en Vercel para evitar CORS del navegador → API remota. */
function writeVercelConfig(target) {
  const vercelPath = join(frontendRoot, 'vercel.json');
  const base = {
    $schema: 'https://openapi.vercel.sh/vercel.json',
    framework: 'angular',
    buildCommand: 'npm run build',
    outputDirectory: 'dist/auditor-medico/browser',
    installCommand: 'npm ci',
  };

  const spaFallback = {
    source: '/(.*)',
    destination: '/index.html',
  };

  if (!target) {
    writeFileSync(
      vercelPath,
      JSON.stringify({ ...base, rewrites: [spaFallback] }, null, 2) + '\n',
      'utf8'
    );
    return;
  }

  writeFileSync(
    vercelPath,
    JSON.stringify(
      {
        ...base,
        rewrites: [
          {
            source: '/api/:path*',
            destination: `${target}/api/:path*`,
          },
          {
            source: '/health',
            destination: `${target}/health`,
          },
          spaFallback,
        ],
      },
      null,
      2
    ) + '\n',
    'utf8'
  );
}

const env = resolveEnv();
const rawApiUrl = normalizeApiUrl(env.API_URL || process.env.API_URL);
const hasExplicitApiUrl = Boolean((env.API_URL || process.env.API_URL || '').trim());
const proxyTarget = proxyTargetFromApiUrl(rawApiUrl, env.API_PROXY_TARGET);
const remoteUpstream = Boolean(proxyTarget) && !isLocalHost(rawApiUrl);

// ng serve: proxy same-origin cuando la API es remota.
// Producción: solo Vercel puede reescribir /api → upstream. Firebase/otros usan URL absoluta + CORS.
const useDevSameOriginProxy = remoteUpstream;
const useProdSameOriginProxy = remoteUpstream && isVercel;

const apiConfigured = hasExplicitApiUrl || !isVercel;

if (isVercel && !hasExplicitApiUrl) {
  console.warn(
    '[set-env] API_URL no definida. Configúrala en Vercel apuntando a tu API y redeploya.'
  );
}

if (mode === 'all' || mode === 'development') {
  const devApiUrl = useDevSameOriginProxy ? '/api/v1' : rawApiUrl;
  const devHealthUrl = useDevSameOriginProxy
    ? '/health'
    : deriveHealthUrl(rawApiUrl, env.HEALTH_URL || process.env.HEALTH_URL);
  writeEnvironment('environment.ts', {
    production: false,
    apiUrl: devApiUrl,
    healthUrl: devHealthUrl,
    apiConfigured,
  });
  writeEnvironment('environment.development.ts', {
    production: false,
    apiUrl: devApiUrl,
    healthUrl: devHealthUrl,
    apiConfigured,
  });
  writeProxyConfig(
    useDevSameOriginProxy
      ? proxyTarget
      : isLocalHost(rawApiUrl)
        ? 'http://localhost:8000'
        : proxyTarget
  );
}

let publishedApiUrl = rawApiUrl;
let publishedHealthUrl = deriveHealthUrl(rawApiUrl, env.HEALTH_URL || process.env.HEALTH_URL);
let publishedProxyTarget = null;

if (mode === 'all' || mode === 'production') {
  const prodApiUrl = useProdSameOriginProxy
    ? '/api/v1'
    : rawApiUrl.startsWith('/')
      ? 'http://localhost:8000/api/v1'
      : rawApiUrl;
  const prodHealthUrl = useProdSameOriginProxy
    ? '/health'
    : deriveHealthUrl(prodApiUrl, env.HEALTH_URL || process.env.HEALTH_URL);
  writeEnvironment('environment.production.ts', {
    production: true,
    apiUrl: prodApiUrl,
    healthUrl: prodHealthUrl,
    apiConfigured,
  });
  // Regenerar vercel.json con el upstream actual (o sin proxy si es local).
  writeVercelConfig(useProdSameOriginProxy ? proxyTarget : null);
  publishedApiUrl = prodApiUrl;
  publishedHealthUrl = prodHealthUrl;
  publishedProxyTarget = useProdSameOriginProxy ? proxyTarget : null;
} else if (useDevSameOriginProxy) {
  publishedApiUrl = '/api/v1';
  publishedHealthUrl = '/health';
  publishedProxyTarget = proxyTarget;
}

writeFileSync(
  join(frontendRoot, 'public', 'config.json'),
  JSON.stringify(
    {
      apiUrl: publishedApiUrl,
      healthUrl: publishedHealthUrl,
      upstreamApiUrl: rawApiUrl,
      proxyTarget: publishedProxyTarget,
      apiConfigured,
      builtAt: new Date().toISOString(),
    },
    null,
    2
  ),
  'utf8'
);

console.log(`[set-env] upstreamApiUrl=${rawApiUrl}`);
console.log(`[set-env] browser apiUrl=${publishedApiUrl}`);
console.log(`[set-env] browser healthUrl=${publishedHealthUrl}`);
if (useDevSameOriginProxy && (mode === 'all' || mode === 'development')) {
  console.log(`[set-env] ng serve same-origin proxy → ${proxyTarget}`);
}
if (useProdSameOriginProxy && (mode === 'all' || mode === 'production')) {
  console.log(`[set-env] Vercel same-origin rewrite → ${proxyTarget}`);
} else if (remoteUpstream && (mode === 'all' || mode === 'production')) {
  console.log(
    '[set-env] producción con URL absoluta (Firebase/hosting sin proxy). Asegura CORS_ORIGINS.'
  );
}
console.log(`[set-env] apiConfigured=${apiConfigured}`);
