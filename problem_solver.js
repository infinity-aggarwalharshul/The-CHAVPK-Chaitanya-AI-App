(function (root) {
  'use strict';

  const MODES = {
    light: { label: 'Light', maxActiveCases: 3, workstreamCount: 3 },
    standard: { label: 'Standard', maxActiveCases: 10, workstreamCount: 6 },
    heavy: { label: 'Heavy', maxActiveCases: 25, workstreamCount: 9 }
  };

  const WORKSTREAMS = [
    ['Baseline & outcome', 'Name a measurable baseline, target outcome, and accountable owner.', 'Baseline and target are approved by the decision owner.'],
    ['Root-cause validation', 'Gather evidence from affected users, process data, and system logs; separate symptoms from causes.', 'At least two independent evidence sources support the leading cause.'],
    ['Options & trade-offs', 'Compare a reversible pilot, a process change, and a technical change against cost, time, and risk.', 'Options and assumptions are documented with a selected approach.'],
    ['Pilot delivery', 'Run a time-boxed pilot with a rollback path and a representative user group.', 'Pilot completes without breaching the agreed safety or service limits.'],
    ['Data & measurement', 'Instrument the leading and guardrail metrics before changing the process.', 'Metric definitions, owners, and reporting cadence are agreed.'],
    ['Operations & ownership', 'Define the operating owner, escalation path, support runbook, and handover.', 'A named team can operate and support the change.'],
    ['Risk & compliance', 'Review privacy, security, regulatory, and third-party dependencies with qualified owners.', 'Required reviews are recorded before production rollout.'],
    ['Adoption & enablement', 'Prepare user communication, training, and a feedback channel for affected teams.', 'Pilot users have instructions and a route to report issues.'],
    ['Scale decision', 'Compare pilot outcomes with the baseline and decide whether to scale, revise, or stop.', 'The decision is supported by measured outcomes and recorded rationale.']
  ];

  function boundedInteger(value, name, min, max) {
    const number = Number(value);
    if (!Number.isInteger(number) || number < min || number > max) {
      throw new TypeError(`${name} must be an integer from ${min} to ${max}.`);
    }
    return number;
  }

  function buildPlan(input) {
    if (!input || typeof input !== 'object') {
      throw new TypeError('Problem details are required.');
    }
    const problem = typeof input.problem === 'string' ? input.problem.trim() : '';
    const desiredOutcome = typeof input.desiredOutcome === 'string' ? input.desiredOutcome.trim() : '';
    const constraints = typeof input.constraints === 'string' ? input.constraints.trim() : '';
    const mode = MODES[input.mode];
    if (problem.length < 20 || problem.length > 5000) {
      throw new TypeError('Describe the problem in 20 to 5000 characters.');
    }
    if (desiredOutcome.length < 8 || desiredOutcome.length > 1000) {
      throw new TypeError('Describe the desired outcome in 8 to 1000 characters.');
    }
    if (constraints.length > 1000) {
      throw new TypeError('Constraints must be 1000 characters or fewer.');
    }
    if (!mode) {
      throw new TypeError('Choose Light, Standard, or Heavy task mode.');
    }
    const impact = boundedInteger(input.impact, 'Impact', 1, 5);
    const urgency = boundedInteger(input.urgency, 'Urgency', 1, 5);
    const feasibility = boundedInteger(input.feasibility, 'Feasibility', 1, 5);
    const deadline = typeof input.deadline === 'string' ? input.deadline.trim() : '';
    if (deadline) {
      const parsedDeadline = new Date(`${deadline}T00:00:00Z`);
      if (!/^\d{4}-\d{2}-\d{2}$/.test(deadline) || Number.isNaN(parsedDeadline.getTime()) || parsedDeadline.toISOString().slice(0, 10) !== deadline) {
        throw new TypeError('Deadline must be a valid calendar date.');
      }
    }

    const impactPoints = impact * 20;
    const urgencyPoints = urgency * 20;
    const feasibilityPoints = feasibility * 20;
    const priorityScore = Math.round(impactPoints * 0.4 + urgencyPoints * 0.35 + feasibilityPoints * 0.25);
    const priority = priorityScore >= 80 ? 'Critical' : priorityScore >= 60 ? 'High' : priorityScore >= 40 ? 'Moderate' : 'Lower';
    const selectedWorkstreams = WORKSTREAMS.slice(0, mode.workstreamCount).map(([name, action, acceptance], index) => ({
      number: index + 1,
      name,
      action,
      acceptance,
      targetDay: [3, 7, 14, 30, 35, 45, 50, 60, 90][index]
    }));

    const risks = [
      { risk: 'The stated problem may be a symptom rather than the root cause.', mitigation: 'Validate the leading cause with affected users and independent evidence before committing to a solution.' },
      { risk: 'The target outcome may not be measurable with current data.', mitigation: 'Agree on a baseline, data owner, and metric definition before the pilot.' }
    ];
    if (feasibility <= 2) {
      risks.push({ risk: 'Delivery feasibility is rated low; timeline or dependencies may be underestimated.', mitigation: 'Reduce the pilot scope and confirm the critical dependency with its owner before scheduling.' });
    }
    if (impact >= 4) {
      risks.push({ risk: 'The high-impact change could create material service, financial, or user harm if rolled out broadly.', mitigation: 'Use a limited pilot, explicit guardrail metrics, and a tested rollback before wider rollout.' });
    }
    if (constraints) {
      risks.push({ risk: `Constraint to resolve: ${constraints}`, mitigation: 'Assign an owner and review this constraint at the first decision gate.' });
    }

    return {
      title: problem.slice(0, 100),
      problem,
      desiredOutcome,
      constraints,
      mode: mode.label.toLowerCase(),
      modeLabel: mode.label,
      maxActiveCases: mode.maxActiveCases,
      priorityScore,
      priority,
      scoreBreakdown: {
        impact: { rating: impact, weightedPoints: Math.round(impactPoints * 0.4) },
        urgency: { rating: urgency, weightedPoints: Math.round(urgencyPoints * 0.35) },
        feasibility: { rating: feasibility, weightedPoints: Math.round(feasibilityPoints * 0.25) }
      },
      deadline: deadline || null,
      workstreams: selectedWorkstreams,
      milestones: [
        { horizon: 'Days 0–30', outcome: 'Confirm the problem, baseline, root cause, owner, and pilot guardrails.' },
        { horizon: 'Days 31–60', outcome: 'Run the bounded pilot, review evidence, and resolve operational risks.' },
        { horizon: 'Days 61–90', outcome: 'Decide whether to scale, revise, or stop; document the decision and handover.' }
      ],
      metrics: [
        { name: 'Outcome metric', definition: desiredOutcome },
        { name: 'Guardrail metric', definition: 'A safety, quality, cost, or service measure that must not worsen beyond its agreed threshold.' },
        { name: 'Adoption metric', definition: 'Share of intended pilot users or cases using the agreed process successfully.' }
      ],
      risks,
      assumptions: [
        'The requester owns validation of facts, scope, and business impact.',
        'No external systems are changed by this plan; qualified owners approve operational actions.',
        'The score is a prioritization aid, not a financial forecast or an autonomous decision.'
      ],
      createdAt: new Date().toISOString()
    };
  }

  root.CHAVPKProblemSolver = { buildPlan, modes: MODES };
})(typeof window !== 'undefined' ? window : globalThis);
