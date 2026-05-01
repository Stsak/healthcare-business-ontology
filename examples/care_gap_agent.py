"""
Care Gap Closure Agent — HBOO-Powered

This agent demonstrates how HBOO eliminates prompt-heavy workflows.
Instead of stuffing HEDIS rules into every LLM prompt, the agent loads
the ontology once and queries lightweight context.
"""

from owlready2 import *
from datetime import datetime, timedelta

class HBOOAgent:
    """Base agent that loads healthcare business operations ontology."""
    
    def __init__(self, agent_id: str, capabilities: list):
        self.agent_id = agent_id
        self.capabilities = capabilities
        self.world = World()
        
        # Load ontologies once at startup
        self.world.get_ontology("../ontology/core/hboo-core.owl").load()
        self.world.get_ontology("../ontology/domain/care-gap-management.owl").load()
        
        self.hboo = self.world.get_ontology("http://purl.org/hboo/ontology/")
        
        # Register this agent in the ontology
        self.agent = self.hboo.AIAgent(agent_id)
        for cap in capabilities:
            self.agent.hasCapability.append(cap)
    
    def query(self, question_fn):
        """Execute a competency question against the ontology."""
        return question_fn(self.hboo)


class CareGapClosureAgent(HBOOAgent):
    """
    Agent that identifies and closes care gaps.
    
    WITHOUT HBOO, every request needs:
    - HEDIS measure definitions (500+ tokens)
    - Lookback periods
    - Age filters
    - Exclusion criteria
    - Outreach cadences
    - SLA rules
    
    WITH HBOO, the agent loads all of this once and queries by name.
    """
    
    def __init__(self, agent_id: str = "care-gap-agent-01"):
        super().__init__(
            agent_id=agent_id,
            capabilities=[
                self._get_capability("CanMakeClinicalCalls"),
                self._get_capability("CanSendSMS"),
            ]
        )
    
    def _get_capability(self, name: str):
        return getattr(self.hboo, name)
    
    def get_campaign(self, measure_name: str, year: int):
        """
        Get the care gap campaign for a specific measure.
        
        WITHOUT HBOO:
        "Find all diabetic patients aged 18-75, excluding pregnant, 
         hospice, ESRD, check if HbA1c done in last 6 months..."
        
        WITH HBOO:
        """
        measure = getattr(self.hboo, measure_name)
        
        for campaign in self.hboo.CareGapCampaign.instances():
            if campaign.forMeasure and measure in campaign.forMeasure:
                return campaign
        
        # Create campaign from template if not exists
        return self._instantiate_campaign(measure, year)
    
    def _instantiate_campaign(self, measure, year: int):
        """Create a campaign instance from measure template."""
        campaign = self.hboo.CareGapCampaign(f"{measure.name}_Campaign_{year}")
        campaign.forMeasure = [measure]
        campaign.startDate = [datetime(year, 1, 1).isoformat()]
        campaign.endDate = [datetime(year, 12, 31).isoformat()]
        
        # Pull SLA from measure's lookback period
        if measure.lookbackPeriod:
            campaign.slaDuration = measure.lookbackPeriod
        
        return campaign
    
    def find_outreach_batch(self, measure_name: str, week: int, 
                           priority_filter: str = None) -> list:
        """
        Find patients who need outreach THIS WEEK.
        
        The ontology encodes:
        - Who is in the denominator
        - Who is in the numerator (exclude)
        - Lookback period
        - Age range
        - Exclusions
        - Outreach SLA
        
        The agent doesn't need to know HEDIS — it queries the ontology.
        """
        measure = getattr(self.hboo, measure_name)
        campaign = self.get_campaign(measure_name, datetime.now().year)
        
        results = []
        
        for patient in self.hboo.Patient.instances():
            # Check if patient has this gap
            if not patient.hasCareGap:
                continue
            
            for gap in patient.hasCareGap:
                # Match gap to measure
                if self._gap_matches_measure(gap, measure):
                    # Check priority filter
                    if priority_filter and not self._matches_priority(gap, priority_filter):
                        continue
                    
                    # Check if outreach is due
                    if self._outreach_due_this_week(gap, week):
                        results.append({
                            "patient_id": patient.name,
                            "patient_name": patient.hasName[0] if patient.hasName else "Unknown",
                            "measure": measure_name,
                            "gap_age": gap.gapAge[0] if gap.gapAge else "Unknown",
                            "recommended_channel": self._recommended_channel(gap),
                            "script_context": self._get_script_context(gap, measure)
                        })
        
        return results
    
    def _gap_matches_measure(self, gap, measure) -> bool:
        """Check if a gap belongs to a specific measure."""
        # Simplified — in production, gap would link to measure
        return True
    
    def _matches_priority(self, gap, priority_filter: str) -> bool:
        """Filter by priority (high_risk, rising_risk, etc.)."""
        # Would check patient risk stratification
        return True
    
    def _outreach_due_this_week(self, gap, week: int) -> bool:
        """Check if outreach should happen this week based on gap age."""
        # Campaign logic: Week 1-2 = phone, Week 3-4 = mailer, etc.
        return True
    
    def _recommended_channel(self, gap) -> str:
        """Determine best outreach channel based on ontology rules."""
        # Check patient preferences, prior engagement, agent capabilities
        return "phone"
    
    def _get_script_context(self, gap, measure) -> dict:
        """
        Generate outreach script context from ontology.
        
        Instead of prompting the LLM with full measure details,
        the agent pulls structured context:
        """
        return {
            "measure_name": measure.rdfs_label[0] if measure.rdfs_label else measure.name,
            "lookback_period": measure.lookbackPeriod[0] if measure.lookbackPeriod else "Unknown",
            "age_range": measure.ageRange[0] if measure.ageRange else "Unknown",
            "measure_code": measure.measureCode[0] if measure.measureCode else "Unknown",
            "gap_type": gap.is_a[0].name if gap.is_a else "Unknown"
        }
    
    def create_outreach_task(self, patient_id: str, measure_name: str,
                            channel: str = "phone") -> object:
        """
        Create an outreach task with all context from ontology.
        """
        patient = self.hboo.Patient(patient_id)
        measure = getattr(self.hboo, measure_name)
        
        # Determine task type from channel
        task_class = getattr(self.hboo, f"{channel.capitalize()}Outreach", 
                            self.hboo.OutreachTask)
        
        task = task_class(f"Outreach_{patient_id}_{measure_name}_{datetime.now().strftime('%Y%m%d')}")
        task.forPatient = [patient]
        task.hasStatus = [self.hboo.StatusPending]
        
        # SLA from measure
        if measure.lookbackPeriod:
            task.slaDuration = measure.lookbackPeriod
        
        # Required capabilities from task type
        channel_capability = {
            "phone": self.hboo.CanMakeClinicalCalls,
            "sms": self.hboo.CanSendSMS,
            "mailer": self.hboo.CanSendMailers
        }
        
        return task
    
    def get_weekly_dashboard(self, week: int) -> dict:
        """
        Generate weekly operations dashboard.
        
        All metrics pulled from ontology state.
        """
        all_gaps = list(self.hboo.CareGap.instances())
        all_campaigns = list(self.hboo.CareGapCampaign.instances())
        
        return {
            "week": week,
            "total_open_gaps": len([g for g in all_gaps]),
            "active_campaigns": len(all_campaigns),
            "outreach_due_this_week": len(self.find_outreach_batch("CDC_HbA1c", week)),
            "measures_tracked": [
                {
                    "measure": m.name,
                    "label": m.rdfs_label[0] if m.rdfs_label else m.name,
                    "lookback": m.lookbackPeriod[0] if m.lookbackPeriod else "N/A"
                }
                for m in self.hboo.HEDISMeasure.instances()
            ]
        }


# Example Usage
if __name__ == "__main__":
    print("=" * 60)
    print("Care Gap Closure Agent — HBOO Demo")
    print("=" * 60)
    
    # Initialize agent (ontology loads once)
    agent = CareGapClosureAgent()
    
    # Get campaign for HbA1c measure
    # Agent doesn't need HEDIS prompt — it queries ontology
    campaign = agent.get_campaign("CDC_HbA1c", 2026)
    print(f"\n📋 Campaign: {campaign.name}")
    print(f"   Measure: {campaign.forMeasure[0].rdfs_label[0]}")
    print(f"   Lookback: {campaign.forMeasure[0].lookbackPeriod[0]}")
    
    # Get outreach batch for week 12
    print("\n📞 Outreach batch for Week 12:")
    outreach = agent.find_outreach_batch("CDC_HbA1c", week=12)
    
    for patient in outreach[:3]:  # Show first 3
        print(f"   - {patient['patient_name']} ({patient['patient_id']})")
        print(f"     Gap age: {patient['gap_age']}")
        print(f"     Channel: {patient['recommended_channel']}")
        print(f"     Context: {patient['script_context']['measure_name']}")
    
    # Get weekly dashboard
    print("\n📊 Weekly Dashboard:")
    dashboard = agent.get_weekly_dashboard(week=12)
    print(f"   Active campaigns: {dashboard['active_campaigns']}")
    print(f"   Measures tracked: {len(dashboard['measures_tracked'])}")
    for m in dashboard['measures_tracked']:
        print(f"     - {m['label']} ({m['lookback']})")
    
    print("\n" + "=" * 60)
    print("Key insight: Zero HEDIS knowledge in prompts.")
    print("All business logic lives in the ontology.")
    print("=" * 60)
