/**
 * k6 Load Test: Pre-registro → Check-in Flow
 * 
 * Simulates 30 VUs performing complete visitor flow:
 * 1. Pre-register visitor
 * 2. Check-in with carnet assignment
 * 3. Check-out with carnet return
 * 
 * Thresholds:
 * - p95 < 1500ms
 * - error rate < 1%
 */

import http from 'k6/http';
import { check, sleep } from 'k6';
import { Rate, Trend } from 'k6/metrics';

// Custom metrics
const checkinDuration = new Trend('checkin_duration');
const checkoutDuration = new Trend('checkout_duration');
const errorRate = new Rate('errors');

// Test configuration
export const options = {
  stages: [
    { duration: '30s', target: 10 },  // Ramp up
    { duration: '1m', target: 30 },   // Stay at 30 VUs
    { duration: '30s', target: 0 },   // Ramp down
  ],
  thresholds: {
    http_req_duration: ['p(95)<1500'],
    http_req_failed: ['rate<0.01'],
    checkin_duration: ['p(95)<1500'],
    checkout_duration: ['p(95)<1500'],
    errors: ['rate<0.01'],
  },
};

// Base URL from environment or default
const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';
const API_PREFIX = '/api';

// Test data generators
function randomDNI() {
  const types = ['V', 'E', 'G'];
  const type = types[Math.floor(Math.random() * types.length)];
  const num = Math.floor(Math.random() * 90000000) + 10000000;
  return `${type}-${num}`;
}

function randomPhone() {
  const prefixes = ['412', '414', '416', '424', '426'];
  const prefix = prefixes[Math.floor(Math.random() * prefixes.length)];
  const num = Math.floor(Math.random() * 9000000) + 1000000;
  return `+58${prefix}${num}`;
}

function randomName() {
  const first = ['Juan', 'María', 'Carlos', 'Ana', 'Luis', 'Carmen', 'Pedro', 'Laura'];
  const last = ['García', 'Rodríguez', 'González', 'Fernández', 'López', 'Martínez', 'Sánchez', 'Pérez'];
  return `${first[Math.floor(Math.random() * first.length)]} ${last[Math.floor(Math.random() * last.length)]}`;
}

// VU state storage
const vuState = {};

// Setup: authenticate and get token
export function setup() {
  const loginRes = http.post(`${BASE_URL}${API_PREFIX}/auth/login/`, JSON.stringify({
    username: 'loadtest_user',
    password: 'LoadTest123!'
  }), {
    headers: { 'Content-Type': 'application/json' },
  });

  check(loginRes, { 'login successful': (r) => r.status === 200 });

  if (loginRes.status !== 200) {
    throw new Error('Failed to authenticate');
  }

  const token = loginRes.json('access');
  return { token };
}

// Teardown
export function teardown(data) {
  // Cleanup if needed
}

// Main test function
export default function (data) {
  const token = data.token;
  const headers = {
    'Authorization': `Bearer ${token}`,
    'Content-Type': 'application/json',
    'X-Sede-Id': '00000000-0000-0000-0000-000000000001', // Test sede UUID
  };

  // Step 1: Pre-registro
  const visitanteData = {
    tipo_documento: 'V',
    dni: randomDNI(),
    nombre_completo: randomName(),
    telefono_e164: randomPhone(),
    departamento_id: '00000000-0000-0000-0000-000000000001', // Test department UUID
    anfitrion_nombre: 'Test Anfitrión',
    fecha_cita: new Date(Date.now() + 86400000).toISOString().split('T')[0], // Tomorrow
    hora_cita_estimada: '09:00',
    tipo_ingreso: 'PEATONAL',
    numero_acompanantes: 0,
  };

  const preRegistroRes = http.post(
    `${BASE_URL}${API_PREFIX}/visitors/pre-registro/`,
    JSON.stringify(visitanteData),
    { headers }
  );

  const preRegistroSuccess = check(preRegistroRes, {
    'pre-registro status 201': (r) => r.status === 201,
  });

  if (!preRegistroSuccess) {
    errorRate.add(1);
    return;
  }

  const visitaId = preRegistroRes.json('visita.id');
  const codigoVisita = preRegistroRes.json('visita.codigo_visita');

  // Store for check-in/check-out
  vuState[__VU] = { visitaId, codigoVisita };

  sleep(1);

  // Step 2: Check-in (get available carnet first)
  const carnetsRes = http.get(
    `${BASE_URL}${API_PREFIX}/badges/carnets/?estado=DISPONIBLE&activo=true`,
    { headers }
  );

  check(carnetsRes, { 'get carnets status 200': (r) => r.status === 200 });

  if (carnetsRes.status !== 200) {
    errorRate.add(1);
    return;
  }

  const carnets = carnetsRes.json('results');
  if (!carnets || carnets.length === 0) {
    errorRate.add(1);
    console.log('No available carnets');
    return;
  }

  const carnetId = carnets[0].id;

  const checkinStart = Date.now();
  const checkinRes = http.post(
    `${BASE_URL}${API_PREFIX}/visitors/visitas/${visitaId}/checkin/`,
    JSON.stringify({ carnet_id: carnetId }),
    { headers }
  );
  const checkinDurationMs = Date.now() - checkinStart;
  checkinDuration.add(checkinDurationMs);

  const checkinSuccess = check(checkinRes, {
    'checkin status 200': (r) => r.status === 200,
    'checkin duration < 1500ms': () => checkinDurationMs < 1500,
  });

  if (!checkinSuccess) {
    errorRate.add(1);
    return;
  }

  sleep(2); // Simulate visit duration

  // Step 3: Check-out
  const checkoutStart = Date.now();
  const checkoutRes = http.post(
    `${BASE_URL}${API_PREFIX}/visitors/visitas/${visitaId}/checkout/`,
    JSON.stringify({ carnet_devuelto: true }),
    { headers }
  );
  const checkoutDurationMs = Date.now() - checkoutStart;
  checkoutDuration.add(checkoutDurationMs);

  const checkoutSuccess = check(checkoutRes, {
    'checkout status 200': (r) => r.status === 200,
    'checkout duration < 1500ms': () => checkoutDurationMs < 1500,
  });

  if (!checkoutSuccess) {
    errorRate.add(1);
  }

  sleep(1);
}

// Handle graceful shutdown
export function handleSummary(data) {
  return {
    'stdout': textSummary(data, { indent: ' ', enableColors: true }),
    'summary.json': JSON.stringify(data),
  };
}

function textSummary(data, options) {
  // Simple text summary
  const lines = [
    '=== Check-in Flow Load Test Summary ===',
    `Total Requests: ${data.metrics.http_reqs.values.count}`,
    `Failed Requests: ${data.metrics.http_req_failed.values.passes}`,
    `Error Rate: ${(data.metrics.http_req_failed.values.rate * 100).toFixed(2)}%`,
    `Avg Duration: ${data.metrics.http_req_duration.values.avg.toFixed(2)}ms`,
    `p95 Duration: ${data.metrics.http_req_duration.values['p(95)'].toFixed(2)}ms`,
    `Check-in p95: ${data.metrics.checkin_duration.values['p(95)']?.toFixed(2) || 'N/A'}ms`,
    `Check-out p95: ${data.metrics.checkout_duration.values['p(95)']?.toFixed(2) || 'N/A'}ms`,
  ];
  return lines.join('\n');
}