# Implementation Guide

## Quick Start

```bash
# Clone repo
git clone https://github.com/Stsak/healthcare-business-ontology.git
cd healthcare-business-ontology

# Install dependencies
pip install -r requirements.txt

# Run example
python examples/care_gap_agent.py
```

## Loading the Ontology

```python
from owlready2 import *

# Create world
world = World()

# Load core
world.get_ontology("ontology/core/hboo-core.owl").load()

# Load domains you need
world.get_ontology("ontology/domain/care-gap-management.owl").load()
world.get_ontology("ontology/domain/risk-adjustment.owl").load()
world.get_ontology("ontology/domain/vbc-operations.owl").load()

# Access ontology
hboo = world.get_ontology("http://purl.org/hboo/ontology/")

# Query
measures = list(hboo.HEDISMeasure.instances())
print(f"Loaded {len(measures)} HEDIS measures")
```

## Creating an Agent

```python
class MyBusinessAgent:
    def __init__(self, agent_id: str, capabilities: list):
        self.world = World()
        self.world.get_ontology("ontology/core/hboo-core.owl").load()
        self.hboo = self.world.get_ontology("http://purl.org/hboo/ontology/")
        
        # Register agent
        self.agent = self.hboo.AIAgent(agent_id)
        for cap in capabilities:
            self.agent.hasCapability.append(cap)
    
    def query(self, question_fn):
        """Execute competency question."""
        return question_fn(self.hboo)
```

## Design Pattern: Process Template Instantiation

```python
# Define template (done once, stored in ontology)
awv_template = hboo.CampaignTemplate("AWV_Campaign_Template")
awv_template.hasGoal = [hboo.Goal("Close AWV gaps for Medicare beneficiaries")]
awv_template.hasMeasure = [hboo.AWV]
awv_template.hasTrigger = [hboo.Trigger("12 months since last AWV")]

# Instantiate for Q2 2026
q2_campaign = hboo.Campaign("AWV_Q2_2026")
q2_campaign.hasTemplate = [awv_template]
q2_campaign.startDate = ["2026-04-01"]
q2_campaign.endDate = ["2026-06-30"]
```

## Design Pattern: Measure-Driven Logic

```python
# Get measure from ontology
measure = hboo.CDC_HbA1c

# Query properties (no hardcoding)
print(measure.lookbackPeriod[0])  # "P6M"
print(measure.ageRange[0])        # "18-75"

# Find eligible patients
def find_denominator(onto):
    return [
        p for p in onto.Patient.instances()
        if p.hasAge and 18 <= p.hasAge[0] <= 75
        and any("Diabetes" in str(c) for c in p.hasCondition)
    ]

patients = agent.query(find_denominator)
```

## Agent Coordination

```python
# Agent A creates task
task = hboo.Task("Task_001")
task.assignedTo = [agent_b]
task.requiresCapability = [hboo.CanScheduleAppointments]

# Agent B checks capabilities
if hboo.CanScheduleAppointments in agent_b.hasCapability:
    agent_b.claim_task(task)
```

## Payer-Specific Overlays

```python
# Base rules in ontology
# Overlay in YAML config
import yaml

with open("config/payer-overlays.yaml") as f:
    overlays = yaml.safe_load(f)

# Apply overlay for patient's payer
payer = patient.belongsToPayer[0]
if payer.name in overlays:
    rules = overlays[payer.name]
    # Modify campaign behavior
```

## Testing

```python
# Run tests
pytest tests/ -v

# Validate ontology consistency
from owlready2 import sync_reasoner
sync_reasoner()
```
