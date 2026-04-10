/**
 * k6 load test for Project Atlas RAG
 *
 * Usage:
 *   k6 run scripts/k6_load_test.js                         # default: 1k users
 *   k6 run -e VUS=5000 scripts/k6_load_test.js             # 5k users
 *   k6 run -e VUS=10000 scripts/k6_load_test.js            # 10k users
 *   k6 run -e VUS=1000 -e URL=http://localhost:8000 scripts/k6_load_test.js
 */

import http from 'k6/http';
import { check, sleep } from 'k6';
import { Rate, Trend, Counter } from 'k6/metrics';

const BASE_URL = __ENV.URL || 'http://rag-alb-2111991491.us-east-1.elb.amazonaws.com';
const VUS      = parseInt(__ENV.VUS || '1000');

const errorRate    = new Rate('error_rate');
const submitTrend  = new Trend('submit_latency_ms', true);
const acceptedCount = new Counter('requests_accepted');
const rejectedCount = new Counter('requests_rejected');

export const options = {
  stages: [
    { duration: '10s', target: VUS },   // ramp up
    { duration: '15s', target: VUS },   // hold
    { duration: '5s',  target: 0  },    // ramp down
  ],
  thresholds: {
    error_rate:         ['rate < 0.10'],   // less than 10% errors
    submit_latency_ms:  ['p(95) < 3000'],  // submit should be fast (just enqueue)
    http_req_duration:  ['p(95) < 5000'],
  },
};

const QUERIES = [
  'What is the disaster recovery RTO for Project Atlas?',
  'Which regions are supported for production traffic?',
  'How long are audit logs retained?',
  'When should the on-call engineer page the database team?',
  'What are the SLA targets for the API?',
  'What is the on-call escalation policy?',
  'What is the RPO for Project Atlas?',
  'How does Redis reduce worker load?',
  'What is a cache stampede and how is it prevented?',
  'How does hybrid retrieval affect latency?',
  'What is the canary deployment size?',
  'How are embeddings generated?',
  'What is the p95 latency alert threshold?',
  'How long must staging run before a production deployment?',
  'What happens after a severity one incident is resolved?',
  'How does FAISS perform vector search?',
  'What is blameless incident response?',
  'How are service credentials managed and rotated?',
  'What encryption standard is used for data at rest?',
  'What is the vulnerability patching SLA for critical issues?',
];

function maybeUniqueQuery(query) {
  // ~10% of requests bypass cache to simulate new/unseen queries
  if (Math.random() < 0.10) {
    return `${query} [${Math.random().toString(36).slice(2, 8)}]`;
  }
  return query;
}

export default function () {
  const base = QUERIES[Math.floor(Math.random() * QUERIES.length)];
  const query = maybeUniqueQuery(base);

  const res = http.post(
    `${BASE_URL}/queries`,
    JSON.stringify({ query }),
    {
      headers: { 'Content-Type': 'application/json' },
      timeout: '10s',
      tags: { name: 'submit_query' },
    }
  );

  submitTrend.add(res.timings.duration);

  const ok = check(res, {
    'status 200': (r) => r.status === 200,
    'has request_id': (r) => {
      try { return !!JSON.parse(r.body).request_id; } catch { return false; }
    },
  });

  if (ok) {
    acceptedCount.add(1);
    errorRate.add(0);
  } else {
    rejectedCount.add(1);
    errorRate.add(1);
  }

  sleep(1);
}
