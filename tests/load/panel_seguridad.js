/**
 * k6 Load Test: Panel de Seguridad (Active Visits)
 * 
 * Simulates 20 VUs polling the active visits panel
 * 
 * Thresholds:
 * - p95 < 1500ms
 * - error rate < 1%
 */

import http from 'k6/http';
import { check, sleep } from 'k6';
import { Rate, Trend } from 'k6/metrics';

const panelDuration = new Trend('panel_duration');
const errorRate = new Rate('errors');

export const options = {
  stages: [
    { duration: '30s', target: 10 },
    { duration: '1m', target: 20 },
    { duration: '30s', target: 0 },
  ],
  thresholds: {
    http_req_duration: ['p(95)<1500'],
    http_req_failed: ['rate<0.01'],
    panel_duration: ['p(95)<1500'],
    errors: ['rate<0.01'],
  },
};

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';
const API_PREFIX = '/api';

function setup() {
  const loginRes = http.post(`${BASE_URL}${API_PREFIX}/auth/login/`, JSON.stringify({
    username: 'loadtest_seguridad',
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

  // Panel de seguridad: active visits (EN_INSTALACIONES)
  const url = `${BASE_URL}${API_PREFIX}/visitors/visitas/?estado=EN_INSTALACIONES&page_size=50`;

  const start = Date.now();
  const res = http.get(url, { headers });
  const duration = Date.now() - start;
  panelDuration.add(duration);

  const success = check(res, {
    'panel status 200': (r) => r.status === 200,
    'panel duration < 1500ms': () => duration < 1500,
    'response has results array': (r) => Array.isArray(r.json('results')),
    'all visits are EN_INSTALACIONES': (r) => {
      const visits = r.json('results');
      return visits.every(v => v.estado === 'EN_INSTALACIONES');
    },
  });

  if (!success) {
    errorRate.add(1);
  }

  // Poll every 5-10 seconds (typical security panel refresh)
  sleep(Math.random() * 5 + 5);
}

export function handleSummary(data) {
  return {
    'stdout': textSummary(data),
    'summary.json': JSON.stringify(data),
  };
}

function textSummary(data) {
  const lines = [
    '=== Panel Seguridad Load Test Summary ===',
    `Total Requests: ${data.metrics.http_reqs.values.count}`,
    `Error Rate: ${(data.metrics.http_req_failed.values.rate * 100).toFixed(2)}%`,
    `Avg Duration: ${data.metrics.http_req_duration.values.avg.toFixed(2)}ms`,
    `p95 Duration: ${data.metrics.http_req_duration.values['p(95)'].toFixed(2)}ms`,
    `Panel p95: ${data.metrics.panel_duration.values['p(95)']?.toFixed(2) || 'N/A'}ms`,
  ];
  return lines.join('\n');
}