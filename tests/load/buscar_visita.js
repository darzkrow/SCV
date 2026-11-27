/**
 * k6 Load Test: Buscar Visita (Search by DNI/Código)
 * 
 * Simulates 50 VUs searching for visits by DNI or codigo_visita
 * 
 * Thresholds:
 * - p95 < 1500ms
 * - error rate < 1%
 */

import http from 'k6/http';
import { check, sleep } from 'k6';
import { Rate, Trend } from 'k6/metrics';

const searchDuration = new Trend('search_duration');
const errorRate = new Rate('errors');

export const options = {
  stages: [
    { duration: '30s', target: 20 },
    { duration: '1m', target: 50 },
    { duration: '30s', target: 0 },
  ],
  thresholds: {
    http_req_duration: ['p(95)<1500'],
    http_req_failed: ['rate<0.01'],
    search_duration: ['p(95)<1500'],
    errors: ['rate<0.01'],
  },
};

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';
const API_PREFIX = '/api';

// Pre-generated test DNIs and codes (in real scenario, these would be from seeded data)
const TEST_DNIS = [
  'V-12345678', 'V-87654321', 'V-11111111', 'V-22222222', 'V-33333333',
  'E-12345678', 'E-87654321', 'G-12345678', 'P-ABC12345', 'J-12345678-9',
];

const TEST_CODES = [
  'VIS-A1B2C3', 'VIS-D4E5F6', 'VIS-G7H8I9', 'VIS-J0K1L2', 'VIS-M3N4O5',
];

function setup() {
  const loginRes = http.post(`${BASE_URL}${API_PREFIX}/auth/login/`, JSON.stringify({
    username: 'loadtest_user',
    password: 'LoadTest123!'
  }), {
    headers: { 'Content-Type': 'application/json' },
  });

  check(loginRes, { 'login successful': (r) => r.status === 200 });
  return { token: loginRes.json('access') };
}

export default function (data) {
  const token = data.token;
  const headers = {
    'Authorization': `Bearer ${token}`,
    'Content-Type': 'application/json',
    'X-Sede-Id': '00000000-0000-0000-0000-000000000001',
  };

  // Randomly choose search type
  const searchType = Math.random() < 0.6 ? 'dni' : 'codigo';

  let url;
  if (searchType === 'dni') {
    const dni = TEST_DNIS[Math.floor(Math.random() * TEST_DNIS.length)];
    url = `${BASE_URL}${API_PREFIX}/visitors/visitas/?dni=${encodeURIComponent(dni)}`;
  } else {
    const codigo = TEST_CODES[Math.floor(Math.random() * TEST_CODES.length)];
    url = `${BASE_URL}${API_PREFIX}/visitors/visitas/?codigo_visita=${encodeURIComponent(codigo)}`;
  }

  const start = Date.now();
  const res = http.get(url, { headers });
  const duration = Date.now() - start;
  searchDuration.add(duration);

  const success = check(res, {
    'search status 200': (r) => r.status === 200,
    'search duration < 1500ms': () => duration < 1500,
    'response has results': (r) => r.json('count') !== undefined,
  });

  if (!success) {
    errorRate.add(1);
  }

  sleep(Math.random() * 2 + 0.5); // 0.5-2.5s think time
}

export function handleSummary(data) {
  return {
    'stdout': textSummary(data),
    'summary.json': JSON.stringify(data),
  };
}

function textSummary(data) {
  const lines = [
    '=== Buscar Visita Load Test Summary ===',
    `Total Requests: ${data.metrics.http_reqs.values.count}`,
    `Error Rate: ${(data.metrics.http_req_failed.values.rate * 100).toFixed(2)}%`,
    `Avg Duration: ${data.metrics.http_req_duration.values.avg.toFixed(2)}ms`,
    `p95 Duration: ${data.metrics.http_req_duration.values['p(95)'].toFixed(2)}ms`,
    `Search p95: ${data.metrics.search_duration.values['p(95)']?.toFixed(2) || 'N/A'}ms`,
  ];
  return lines.join('\n');
}