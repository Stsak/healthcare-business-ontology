# HBOO Architecture

## Design Philosophy

Healthcare Business Operations Ontology (HBOO) is designed around a single insight:

> **Most healthcare business logic is process logic, not data logic.**

An EHR stores *what happened*. HBOO encodes *what should happen, when, by whom, under what conditions, and what success looks like.*

## The "Prompt Tax" Problem

Current healthcare AI systems pay a heavy "prompt tax" — every request requires restating business context:

```
[SYSTEM PROMPT — repeated on EVERY request]
You are a care gap closure agent for a Medicare Advantage plan.
HEDIS measure CDC-HbA1c requires:
- Patients 18-75 with diabetes
- Excluding: pregnant, hospice, ESRD
- Lookback: 6 months for HbA1c lab (LOINC 4548-4)
- Age-adjusted thresholds: <8% if 18-64, <9% if 65-75
- Outreach SLA: 45 days from gap open
- If no response to phone after 3 attempts → mailer
- If no response to mailer after 2 weeks → care manager escalation
...
[500 tokens later]
Now tell me: which patients need outreach this week?
```

**HBOO eliminates this tax** by encoding all of the above into a formal ontology that agents load once.

## Architecture Layers

```
┌─────────────────────────────────────────────────────────────┐
│              AGENT COORDINATION LAYER                       │
│   (Agent capabilities, handoffs, negotiation, escalation)   │
├─────────────────────────────────────────────────────────────┤
│              BUSINESS OPERATIONS LAYER                      │
│   Value-Based Care │ Risk Adjustment │ Care Gaps │ Rev Cycle│
├─────────────────────────────────────────────────────────────┤
│              PROCESS FOUNDATION LAYER                       │
│   Campaign │ Task │ SLA │ Trigger │ Outcome │ Resource     │
├─────────────────────────────────────────────────────────────┤
│              CORE ENTITY LAYER                              │
│   Patient │ Provider │ Organization │ Payer │ Measure       │
├─────────────────────────────────────────────────────────────┤
│              UPPER ONTOLOGY LAYER                           │
│   Process │ Continuant │ Agent │ Goal │ Constraint         │
└─────────────────────────────────────────────────────────────┘
```

### Layer 1: Upper Ontology

Borrowed from BFO but simplified for business operations:

| Concept | Meaning | Example |
|---------|---------|---------|
| **Process** | Something that happens over time | Care gap campaign, prior auth review |
| **Continuant** | Something that persists | Patient, measure, contract |
| **Agent** | Entity that can act | AI agent, care manager, provider |
| **Goal** | Desired state | Close gap, capture HCC, reduce ALOS |
| **Constraint** | Limitation on process | SLA, budget, regulatory requirement |

### Layer 2: Core Entity Layer

The "nouns" of healthcare business:

| Entity | What It Is | Key Properties |
|--------|-----------|----------------|
| `Patient` | Person under care | Risk score, attribution, eligibility |
| `Provider` | Entity delivering care | Credentials, network status, panel size |
| `Organization` | Group or facility | Tax ID, contracts, quality scores |
| `Payer` | Insurance entity | Plan type, benefit design, VBC contracts |
| `Measure` | Quality or financial metric | Type, threshold, lookback period, exclusions |

### Layer 3: Process Foundation Layer

The "verbs" — reusable process building blocks:

| Concept | Purpose |
|---------|---------|
| `Campaign` | Orchestrated multi-step effort toward a goal |
| `Task` | Single unit of work with assignee and deadline |
| `Trigger` | Event that initiates a process |
| `SLA` | Time constraint on task completion |
| `Outcome` | Measurable result of a process |
| `Resource` | Required asset (staff time, system access, budget) |

### Layer 4: Domain Operations Layer

**Value-Based Care (VBC)**
- Attribution logic (prospective, retrospective, hybrid)
- Benchmark setting
- Shared savings/distribution
- Performance scoring

**Risk Adjustment**
- HCC capture windows (CY vs. PY)
- RAF score targets
- Encounter documentation requirements
- Suspecting workflows

**Care Gap Management**
- Measure definitions (HEDIS, STAR, HEDIS-like)
- Lookback periods
- Numerator/denominator logic
- Outreach cadences

**Revenue Cycle**
- Prior authorization requirements by service
- Clean claim rules
- Denial reason taxonomy
- Appeal workflows and timelines

**Population Health**
- Risk stratification models
- Outreach prioritization
- Engagement scoring
- Care management enrollment criteria

### Layer 5: Agent Coordination Layer

How AI agents use the ontology:
- Capability declarations
- Task claiming and delegation
- State synchronization
- Exception escalation

## Key Design Patterns

### Pattern 1: Process Template Instantiation

A `CampaignTemplate` is like a class — it defines the blueprint. A `Campaign` is an instance running right now.

```
CampaignTemplate: AWV_Gap_Closure_2026
├── measure: AWV (Annual Wellness Visit)
├── target_population: Medicare beneficiaries, 12+ months since last AWV
├── tasks (template):
│   ├── Identify (auto, Day 0)
│   ├── Outreach (phone, Day 1-7)
│   ├── Schedule (phone/portal, Day 3-14)
│   ├── Reminder (SMS, Day -1)
│   ├── NoShowFollowUp (phone, Day +1)
│   └── CloseGap (auto, upon billing)
├── slas:
│   ├── Identify → Outreach: 3 days
│   ├── Outreach → Schedule: 7 days
│   └── Start → Close: 60 days
├── escalation:
│   └── If gap open at Day 45 → CareManager intervention
└── success_criteria: CPT G0438/G0439 billed

Instantiated as:
Campaign: AWV_Campaign_Q2_2026
├── runs: April 1 - June 30
├── status: Active
├── tasks (instances with actual patients assigned)
└── metrics: 1,250 identified, 840 reached, 620 scheduled, 410 completed
```

### Pattern 2: Measure-Driven Logic

Every healthcare business rule is ultimately about a `Measure`. HBOO makes measures first-class citizens:

```
Measure: CDC_HbA1c
├── type: HEDIS
├── denominator:
│   ├── condition: Diabetes (ICD E10-E13)
│   ├── age: 18-75
│   └── exclusions: [Pregnant, Hospice, ESRD]
├── numerator:
│   ├── lab: HbA1c (LOINC 4548-4)
│   ├── lookback: 6 months
│   └── thresholds:
│       ├── age_18_64: <8.0%
│       └── age_65_75: <9.0%
├── gap_logic:
│   └── NOT numerator → gap_open
├── outreach_sla: 45 days
├── attribution: Prospective (Jan 1 assignment)
└── payer_specific_rules:
    └── MA_Plan_X:
        └── additional_exclusion: Recent bariatric surgery
```

An agent querying this doesn't need to know HEDIS — it queries the ontology:

```python
measure = ops.Measure.get("CDC_HbA1c")
gap_patients = measure.find_denominator_minus_numerator(
    as_of_date="2026-04-15"
)
```

### Pattern 3: Agent Capability Matching

Tasks specify required capabilities; agents declare what they can do:

```
Task: Schedule AWV for Patient_12345
├── required_capabilities: [CanScheduleAppointments, CanAccessMedicareData]
├── preferred_capabilities: [SpeaksSpanish]
└── sla: 2026-04-22

Agent_A: [CanScheduleAppointments, CanSendSMS, CanAccessMedicareData]
Agent_B: [CanScheduleAppointments, CanMakePhoneCalls, SpeaksSpanish]

→ Ontology routes to Agent_B (matches preferred capability)
```

### Pattern 4: Payer Contract Variability

Different payers have different rules. HBOO encodes this as overlay ontologies:

```
BaseRule: AWV for Medicare = once per 12 months
PayerOverlay_MA_Plan_A:
  └── modification: Also covers annual depression screening
  └── additional_task: PHQ-2 administration

PayerOverlay_MA_Plan_B:
  └── modification: Requires in-person (no telehealth AWV)
  └── constraint: Must be PCP, not specialist
```

Agents automatically apply the right overlay based on patient's payer.

## Competency Questions (What Agents Can Ask)

| ID | Question | Domain |
|----|----------|--------|
| CQ-VBC-01 | Which attributed patients are projected to miss benchmark? | VBC |
| CQ-VBC-02 | What's the shared savings distribution for this ACO contract? | VBC |
| CQ-RA-01 | Which patients have RAF scores below documented conditions? | Risk Adjustment |
| CQ-RA-02 | What HCCs are missing from encounters in the last 30 days? | Risk Adjustment |
| CQ-CG-01 | Which care gaps close this week with outreach? | Care Gaps |
| CQ-CG-02 | What outreach sequence should Patient X receive for measure Y? | Care Gaps |
| CQ-RC-01 | Will this prior auth require clinical review? | Revenue Cycle |
| CQ-RC-02 | What's the appeal deadline for denial code CO-16? | Revenue Cycle |
| CQ-PH-01 | Which rising-risk patients have no care manager touch in 90 days? | Pop Health |
| CQ-PH-02 | What's the optimal outreach channel for this patient segment? | Pop Health |

## Comparison to FHIR

| Aspect | FHIR | HBOO |
|--------|------|------|
| **Focus** | Clinical data exchange | Business process execution |
| **Unit of work** | Resource (Patient, Encounter) | Process (Campaign, Task) |
| **Temporal logic** | Point-in-time facts | Campaign timelines, SLAs, triggers |
| **Agent context** | None | Full agent capability model |
| **Business rules** | None | Measure logic, payer overlays, escalation rules |
| **Use case** | "What happened?" | "What should happen next, by when, and who does it?" |

FHIR and HBOO are complementary. HBOO uses FHIR as a data source but adds the business operations layer on top.

## Implementation Stack

- **OWLReady2** for ontology access in Python
- **SQLite backend** for persistence
- **YAML config** for payer-specific overlays
- **FastAPI** for agent-accessible ontology service (optional)

## Next Steps

- [Value-Based Care Operations](02-vbc-operations.md)
- [Risk Adjustment](03-risk-adjustment.md)
- [Care Gap Management](04-care-gap-management.md)
- [Revenue Cycle](05-revenue-cycle.md)
- [Agent Process Ontology](07-agent-process-ontology.md)
