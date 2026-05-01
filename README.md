# Healthcare Business Operations Ontology (HBOO)

> An ontology layer that lets AI agents *know* healthcare business processes instead of inferring them from prompts every time.

## The Problem

Today's healthcare AI agents are **prompt-heavy**. Every task requires massive context windows stuffed with:
- "You're a care gap closure agent..."
- "In value-based care, HEDIS measures require..."
- "For Medicare Advantage risk adjustment, HCC codes must be captured during..."

This is slow, expensive, error-prone, and unscalable. Agents reinvent the wheel on every request.

## The Solution

**HBOO is a formal business playbook** encoded as an ontology. Agents load it once and *just know*:

- What processes exist and how they connect
- Who's responsible for what
- What triggers each task
- What success looks like
- How to hand off between agents

```
Without HBOO:
Agent → [LLM prompt: 2000 tokens of business context] → Task

With HBOO:
Agent → [query ontology: 50 tokens] → Task
         ↑______shared knowledge______↑
```

## Domains Covered

| Domain | What Agents Know | Example Task |
|--------|-----------------|--------------|
**Value-Based Care (VBC)** | Shared savings models, attribution, benchmark calculations | "Which attributed patients are trending toward negative margin?" |
**Risk Adjustment** | HCC capture timelines, RAF scoring, encounter documentation requirements | "Which patients have incomplete HCC documentation for this calendar year?" |
**Care Gap Closure** | HEDIS/STAR measure logic, lookback periods, numerator/denominator rules | "What AWV outreach should happen this week to close gap for patients turning 65?" |
**Revenue Cycle** | Prior auth requirements, denial reasons, appeal timelines, clean claim rules | "Will this prior auth request be auto-approved or need clinical review?" |
**Population Health** | Risk stratification logic, outreach cadences, engagement thresholds | "Which rising-risk patients should get a care manager call this month?" |

## How It Works

### 1. Process Templates (Encoded in Ontology)

```
AnnualWellnessVisitCampaign
├── Trigger: Patient turns 65 OR 12 months since last AWV
├── Owner: PopulationHealth_Agent
├── Tasks:
│   ├── IdentifyEligiblePatients (Day 0)
│   ├── SendOutreach (Day 1-3)
│   ├── ScheduleAppointment (Day 3-7)
│   ├── ConductAWV (Day 7-30)
│   ├── CloseGap (Day 30)
│   └── EscalateIfNotClosed (Day 45)
├── Success: CPT 99386/99387 billed + gap closed
├── SLA: 60 days from trigger
└── Handoff: If no-show → Retention_Agent
```

### 2. Agent Loads Ontology Once

```python
from hboo import load_operations_ontology

ops = load_operations_ontology()
# Agent now "knows" all VBC, risk adjustment, care gap processes
```

### 3. Agent Queries Lightweight Context

```python
# Instead of prompting: "How do I identify care gaps for diabetes patients?"
# Agent queries ontology:
campaign = ops.CareGapCampaign.find_by_measure("HbA1c")
tasks = campaign.get_tasks_for_week(12)  # Week 12 of year
patients = ops.Patient.find_eligible_for(campaign)
```

### 4. Agents Coordinate Through Shared Process State

```python
# Scheduling agent sees task needs scheduling
# It queries ontology for SLA, required provider type, location constraints
# It doesn't need to be told — it KNOWS from the ontology
```

## Repository Structure

```
healthcare-business-ontology/
├── docs/
│   ├── 01-architecture.md              # Upper ontology + business operations layer
│   ├── 02-vbc-operations.md            # Value-based care domain
│   ├── 03-risk-adjustment.md           # HCC/RAF domain
│   ├── 04-care-gap-management.md       # HEDIS/STAR domain
│   ├── 05-revenue-cycle.md             # Prior auth, claims, denials
│   ├── 06-population-health.md         # Risk stratification, outreach
│   ├── 07-agent-process-ontology.md    # How agents use the ontology
│   └── 08-implementation.md            # Python + OWLReady2 guide
├── ontology/
│   ├── core/
│   │   └── hboo-core.owl               # Business operations upper ontology
│   ├── domain/
│   │   ├── vbc-operations.owl
│   │   ├── risk-adjustment.owl
│   │   ├── care-gap-management.owl
│   │   ├── revenue-cycle.owl
│   │   └── population-health.owl
│   └── agent/
│       └── agent-process.owl           # Agent coordination layer
├── examples/
│   ├── vbc-margin-analysis.py          # "Which patients are unprofitable?"
│   ├── hcc-capture-campaign.py         # "Who needs HCC documentation?"
│   ├── care-gap-outreach.py            # "Who should we call this week?"
│   └── prior-auth-router.py            # "Route this auth request"
├── tests/
│   └── test_operations.py
├── config/
│   └── care-gap-rules.yaml             # Business rules as config
└── requirements.txt
```

## Core Principles

1. **Process Over Data** — This ontology models *how work gets done*, not just what entities exist
2. **Agent-Native** — Every concept is designed for autonomous agent consumption
3. **Composable** — Small teams use one domain; enterprises compose all five
4. **Executable** — Not just documentation — runnable Python that loads, reasons, and executes
5. **Business-Valid** — Encodes actual healthcare business rules, not generic workflow patterns

## Quick Example: Care Gap Campaign

```python
from hboo import load_operations_ontology
from datetime import datetime

# Load once per agent process
ops = load_operations_ontology()

# Get the HbA1c care gap campaign for Q2
# Agent doesn't need to know HEDIS rules — ontology has them
campaign = ops.CareGapCampaign.find_by_measure("HbA1c", year=2026)

# Find patients who need outreach THIS WEEK
# Ontology knows lookback period, age filters, exclusion criteria
outreach_list = campaign.get_outreach_batch(
    week=12,
    exclude_recent_contact=14,  # days
    priority="high_risk"
)

# For each patient, create task with pre-filled context from ontology
for patient in outreach_list:
    task = ops.create_task(
        campaign=campaign,
        patient=patient,
        task_type="PhoneOutreach",
        # SLA pulled from ontology automatically
        deadline=campaign.sla_for("PhoneOutreach"),
        # Required capability from ontology
        required_capability=ops.CanMakeClinicalCalls
    )
    
    # Ontology knows the script context
    task.context = campaign.outreach_context_for(patient)
```

## Why This Beats Prompt Engineering

| Prompt-Based Agent | HBOO-Powered Agent |
|-------------------|-------------------|
| "You are a care gap agent. HEDIS requires HbA1c every 6 months for diabetic patients aged 18-75, excluding pregnant patients, those with end-stage renal disease, or hospice..." (500 tokens) | `campaign = ops.CareGapCampaign("HbA1c")` (10 tokens) |
| Must re-explain VBC attribution logic on every request | Loads once from ontology |
| Can't share context across agents | All agents query same ontology |
| Hallucinates business rules | Rules are formal, verifiable |
| Can't explain *why* it did something | Every decision traces to ontology axiom |
| Can't adapt to new payer contracts without retraining | Update ontology → all agents adapt |

## License

MIT License
