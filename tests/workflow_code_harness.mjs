import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const workflow = JSON.parse(
  fs.readFileSync(path.join(root, 'workflows', 'jobsite-job-watch.json'), 'utf8')
);
const node = workflow.nodes.find((item) => item.type === 'n8n-nodes-base.code');
assert.ok(node, 'workflow must contain the Code node');
assert.equal(node.name, 'Filter new jobs and build digest');
const code = node.parameters.jsCode;

const realRows = JSON.parse(
  fs.readFileSync(path.join(root, 'examples', 'real-run.json'), 'utf8')
);

const settings = {
  keyword: 'python',
  location: 'London',
  searchUrls: '',
  domain: 'www.jobsite.co.uk',
  maxResults: 10,
  useResidentialProxy: true,
  proxyCountry: 'GB',
  titleFilter: '',
  locationFilter: '',
  excludeKeyword: '',
  workFromHomeOnly: false,
  minSalary: 0,
  stateDays: 30,
  slackWebhookUrl: 'https://hooks.slack.com/services/REPLACE/WITH/YOUR/WEBHOOK',
};

function runCode(input, staticData, config = settings) {
  const $input = { all: () => input.map((json) => ({ json })) };
  const $getWorkflowStaticData = (scope) => {
    assert.equal(scope, 'global');
    return staticData;
  };
  const $ = (name) => {
    assert.equal(name, 'Set watch settings');
    return { first: () => ({ json: config }) };
  };
  const fn = new Function('$input', '$getWorkflowStaticData', '$', code);
  return fn($input, $getWorkflowStaticData, $);
}

// First run: all five live rows are new, newest first, salaries parsed.
const state1 = {};
const first = runCode(realRows, state1);
assert.equal(first.length, 1, 'first run returns one digest item');
assert.equal(first[0].json.count, 5);
assert.equal(first[0].json.subject, 'Jobsite jobs: 5 new jobs');
assert.equal(first[0].json.jobs.length, 5);
const ids = first[0].json.jobs.map((job) => job.job_id);
assert.deepEqual(ids, ['108476205', '108475839', '108475328', '108471837', '108466793']);

const devops = first[0].json.jobs[0];
assert.equal(devops.title, 'DevOps Engineer x2 - SC - Kubernetes - Neurodiverse - Python, Java, C++');
assert.equal(devops.salary_min, 50000);
assert.equal(devops.salary_max, 55000);
assert.equal(devops.salary_period, 'year');
assert.equal(devops.salary_currency, 'GBP');
assert.equal(devops.salary_annual_min, 50000);
assert.equal(devops.posted_date, '2026-12-17');
assert.equal(devops.source, 'jobsite');

const negotiable = first[0].json.jobs[1];
assert.equal(negotiable.salary, 'Negotiable');
assert.equal(negotiable.salary_min, null);
assert.equal(negotiable.salary_max, null);
assert.equal(negotiable.salary_period, '');
assert.equal(negotiable.posted_date, '2026-12-17');

const lead = first[0].json.jobs[2];
assert.equal(lead.salary_min, 120000);
assert.equal(lead.salary_max, 140000);
assert.equal(lead.salary_period, 'year');
assert.equal(lead.salary_currency, 'GBP');

const kRange = first[0].json.jobs[3];
assert.equal(kRange.salary_min, 50000);
assert.equal(kRange.salary_max, 70000);
assert.equal(kRange.salary_period, 'year');

const principal = first[0].json.jobs[4];
assert.equal(principal.salary_min, 90000);
assert.equal(principal.salary_max, 120000);

assert.ok(first[0].json.digest.includes('Jobsite jobs: 5 new jobs'));
assert.ok(first[0].json.digest.includes('https://apify.com/benthepythondev/jobsite-scraper'));
assert.ok(first[0].json.digest.includes('Lead Software Engineer Python API - FinTech'));
assert.equal(first[0].json.digest.endsWith('Powered by https://apify.com/benthepythondev/jobsite-scraper'), true);
assert.equal(first[0].json.slackWebhookUrl, settings.slackWebhookUrl);
assert.equal(Object.keys(state1.jobsiteJobsSeen).length, 5);
assert.ok(state1.jobsiteJobsSeen['108476205'] > 0);

// Second run with the same rows: no new jobs, nothing sent.
const second = runCode(realRows, state1);
assert.deepEqual(second, [], 'second run returns no items');
assert.equal(Object.keys(state1.jobsiteJobsSeen).length, 5);

// Third run: one new job, one no_results marker and one seen job; only the new job is returned.
const newRow = {
  job_id: '999999999',
  title: 'Senior Platform Engineer',
  company: 'Example Co',
  location: 'Remote, UK',
  url: 'https://www.jobsite.co.uk/job/senior-platform-engineer/example-co-job999999999',
  posted: '2026-12-17T18:00:00.000Z',
  work_from_home: true,
  salary: 'Up to £450 per day',
  company_logo: '',
  company_url: '',
  search: 'https://www.jobsite.co.uk/jobs/python/in-London',
};
const third = runCode([{ status: 'no_results' }, realRows[0], newRow], state1);
assert.equal(third.length, 1);
assert.equal(third[0].json.count, 1);
assert.equal(third[0].json.jobs[0].job_id, '999999999');
assert.equal(third[0].json.jobs[0].salary_min, null);
assert.equal(third[0].json.jobs[0].salary_max, 450);
assert.equal(third[0].json.jobs[0].salary_period, 'day');
assert.equal(third[0].json.jobs[0].salary_annual_max, 99000);
assert.equal(third[0].json.jobs[0].work_from_home, true);
assert.ok(third[0].json.digest.includes('Remote'));
assert.ok(state1.jobsiteJobsSeen['999999999'] > 0);

// Local filters: minSalary compares the annualized maximum, title and location are case-insensitive.
const filteredState = {};
const filtered = runCode(realRows, filteredState, {
  ...settings,
  titleFilter: 'software',
  locationFilter: 'city',
  minSalary: 100000,
});
assert.equal(filtered.length, 1);
assert.deepEqual(filtered[0].json.jobs.map((job) => job.job_id), ['108466793']);
assert.equal(filtered[0].json.jobs[0].salary_annual_max, 120000);

// Exclude filter and workFromHomeOnly.
const remoteAndExclude = runCode([realRows[2], newRow], {}, {
  ...settings,
  excludeKeyword: 'example co',
  workFromHomeOnly: true,
});
assert.deepEqual(remoteAndExclude, [], 'excludeKeyword removes the only remote row');

const remoteOnly = runCode([realRows[2], newRow], {}, {
  ...settings,
  workFromHomeOnly: true,
});
assert.deepEqual(remoteOnly[0].json.jobs.map((job) => job.job_id), ['999999999']);

// Empty input and only a no_results marker produce no items.
assert.deepEqual(runCode([], {}), []);
assert.deepEqual(runCode([{ status: 'no_results' }], {}), []);

// State entries older than stateDays are pruned, recent ones stay.
const pruneState = {
  jobsiteJobsSeen: {
    '108475839': Date.now() - 2 * 86400000,
    'old-job': Date.now() - 31 * 86400000,
  },
};
const pruned = runCode([realRows[3]], pruneState, { ...settings });
assert.equal(pruned[0].json.jobs.length, 1);
assert.equal(pruned[0].json.jobs[0].job_id, '108466793');
assert.ok(pruneState.jobsiteJobsSeen['108475839'], 'recent seen key kept');
assert.equal('old-job' in pruneState.jobsiteJobsSeen, false, 'stale seen key pruned');
assert.ok(pruneState.jobsiteJobsSeen['108466793']);

console.log('all checks passed');
