const assert = require('node:assert/strict');
const fs = require('node:fs');
const test = require('node:test');
const vm = require('node:vm');

const context = { window: {} };
vm.runInNewContext(
  fs.readFileSync(new URL('../problem_solver.js', `file://${__filename}`), 'utf8'),
  context
);
const { buildPlan } = context.window.CHAVPKProblemSolver;

const validInput = {
  problem: 'Support requests are taking too long to resolve and customers are escalating.',
  desiredOutcome: 'Reduce the time to resolve customer requests.',
  constraints: 'Two support engineers are available for the pilot.',
  mode: 'light',
  impact: 5,
  urgency: 5,
  feasibility: 3,
  deadline: '2027-01-31'
};

test('builds a scored, bounded action plan for each task mode', () => {
  const expected = {
    light: { workstreams: 3, maxActiveCases: 3 },
    standard: { workstreams: 6, maxActiveCases: 10 },
    heavy: { workstreams: 9, maxActiveCases: 25 }
  };

  for (const [mode, limits] of Object.entries(expected)) {
    const plan = buildPlan({ ...validInput, mode });
    assert.equal(plan.mode, mode);
    assert.equal(plan.workstreams.length, limits.workstreams);
    assert.equal(plan.maxActiveCases, limits.maxActiveCases);
    assert.equal(plan.priorityScore, 90);
    assert.equal(plan.milestones.length, 3);
    assert.ok(plan.risks.length >= 3);
    assert.ok(plan.assumptions.length > 0);
  }
});

test('rejects missing, oversized, and invalidly rated problem details', () => {
  assert.throws(() => buildPlan({ ...validInput, problem: 'too short' }), /20 to 5000/);
  assert.throws(() => buildPlan({ ...validInput, desiredOutcome: '' }), /desired outcome/);
  assert.throws(() => buildPlan({ ...validInput, impact: 6 }), /Impact/);
  assert.throws(() => buildPlan({ ...validInput, mode: 'unlimited' }), /task mode/);
  assert.throws(() => buildPlan({ ...validInput, deadline: '2027-99-31' }), /calendar date/);
});

test('retains the input as text and carries explicit decision assumptions', () => {
  const problem = '<script>alert(1)</script> Customer support backlog';
  const plan = buildPlan({ ...validInput, problem });
  assert.equal(plan.problem, problem);
  assert.ok(plan.assumptions.some(assumption => assumption.includes('not a financial forecast')));
});
