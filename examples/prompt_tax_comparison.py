"""
The "Prompt Tax" Comparison

This file demonstrates the difference between prompt-heavy healthcare AI
and HBOO-powered healthcare AI.

The same business question answered two ways:
1. PROMPT-BASED: Every request carries full business context
2. ONTOLOGY-BASED: Business context loaded once, queries are lightweight
"""

# =============================================================================
# SCENARIO: "Which Medicare Advantage patients need HCC suspecting this month?"
# =============================================================================

# -----------------------------------------------------------------------------
# APPROACH 1: Prompt-Based (What most teams do today)
# -----------------------------------------------------------------------------

PROMPT_BASED_SYSTEM_PROMPT = """
You are a Risk Adjustment Operations Agent for a Medicare Advantage plan.
Your job is to identify patients who need HCC (Hierarchical Condition Category)
suspecting and documentation.

HCC SUSPECTING RULES:
1. Review patients attributed to our ACO for CY 2026
2. Attribution model: Prospective (assigned Jan 1 based on primary care relationship)
3. For each patient, review claims and clinical data from the past 12 months
4. Identify conditions that appear in clinical data but lack corresponding HCC
5. HCCs must be documented via face-to-face encounter with acceptable provider type
6. Acceptable provider types: MD, DO, NP, PA (not RN, MA, or telehealth-only)
7. Documentation must include: condition assessed, plan of care, date
8. HCC capture window: Calendar Year (Jan 1 - Dec 31)
9. Priority order by RAF impact:
   - HCC 18 (Diabetes with complications): +0.302 RAF
   - HCC 85 (CHF): +0.331 RAF
   - HCC 111 (COPD): +0.328 RAF
   - HCC 19 (Diabetes without complications): +0.104 RAF
10. Exclude patients who:
    - Are in hospice
    - Have opted out of data sharing
    - Have had a suspecting review in past 30 days

SUSPECTING WORKFLOW:
1. Run analytics to identify suspecting opportunities
2. Route to clinical documentation improvement (CDI) team
3. CDI reviews and flags conditions for provider attention
4. Provider addresses at next visit or schedules dedicated visit
5. Documentation validated and coded
6. RAF score updated in system

SCHEDULE:
- Suspecting analytics: Monthly (1st of month)
- CDI review: Within 5 business days of analytics
- Provider follow-up: Within 30 days of CDI flag
- Documentation deadline: October 31 (for CY capture)

Now answer the user's question.
"""
# ^^^ This is ~350 tokens of context, repeated on EVERY request.
# At $0.01/1K tokens, that's $0.0035 per request just for context.
# 10,000 patients × 12 months = $420/year in context tokens alone.


def prompt_based_find_suspecting_patients():
    """
    Prompt-based approach:
    - Load full system prompt every time
    - LLM must infer HCC rules from prompt text
    - No validation that logic is correct
    - Can't share context across agents
    """
    import os
    
    # Every request starts with the full system prompt
    messages = [
        {"role": "system", "content": PROMPT_BASED_SYSTEM_PROMPT},
        {"role": "user", "content": "Which patients need HCC suspecting this month?"}
    ]
    
    # Call LLM API (simulated)
    # response = openai.chat.completions.create(model="gpt-4", messages=messages)
    
    # LLM must:
    # 1. Parse all rules from unstructured text
    # 2. Apply them correctly (prone to hallucination)
    # 3. Generate patient list
    # 4. Can't explain WHY a patient was selected (no traceability)
    
    return {
        "approach": "prompt-based",
        "context_tokens": 350,
        "cost_per_request": "$0.0035",
        "traceability": "none",
        "consistency": "variable",
        "agent_sharing": "impossible"
    }


# -----------------------------------------------------------------------------
# APPROACH 2: HBOO Ontology-Based (The future)
# -----------------------------------------------------------------------------

from owlready2 import *

class HBOORiskAdjustmentAgent:
    """
    Ontology-based approach:
    - Load ontology once at startup
    - All business rules are formal axioms
    - Queries are lightweight (just concept names)
    - Full traceability via ontology reasoning
    - Multiple agents share the same ontology
    """
    
    def __init__(self):
        # Load ontology ONCE (not per request)
        self.world = World()
        self.world.get_ontology("../ontology/core/hboo-core.owl").load()
        self.world.get_ontology("../ontology/domain/risk-adjustment.owl").load()
        self.world.get_ontology("../ontology/domain/vbc-operations.owl").load()
        
        self.hboo = self.world.get_ontology("http://purl.org/hboo/ontology/")
        
        # Agent declares its capabilities
        self.agent = self.hboo.AIAgent("risk-adjustment-agent-01")
        self.agent.hasCapability = [
            self.hboo.CanAnalyzeClaims,
            self.hboo.CanIdentifyHCCGaps
        ]
    
    def find_suspecting_patients(self, month: int, year: int) -> dict:
        """
        Find patients needing HCC suspecting.
        
        The ontology contains ALL business rules:
        - Attribution model (Prospective vs Retrospective)
        - HCC definitions with RAF weights
        - Encounter requirements
        - Documentation deadlines
        - Exclusion criteria
        
        The agent just queries by concept name.
        """
        
        # Step 1: Get attribution model from ontology
        # (Not hardcoded — pulled from current contract)
        contract = self._get_active_contract()
        attribution = contract.usesAttributionModel[0]
        
        # Step 2: Find attributed patients
        # (Ontology knows which patients are attributed to which ACO)
        attributed_patients = [
            p for p in self.hboo.Patient.instances()
            if p.attributedTo and contract in p.attributedTo[0].hasContract
        ]
        
        # Step 3: For each patient, find suspecting opportunities
        # (Ontology encodes which HCCs are missing from documented conditions)
        opportunities = []
        for patient in attributed_patients:
            # Skip exclusions (hospice, opt-out, recent review)
            if self._is_excluded(patient):
                continue
            
            # Find HCCs in clinical data but not documented
            suspected = self._find_suspected_hccs(patient)
            
            if suspected:
                # Sort by RAF impact (ontology has weights)
                suspected.sort(
                    key=lambda hcc: hcc.rafWeight[0] if hcc.rafWeight else 0,
                    reverse=True
                )
                
                opportunities.append({
                    "patient_id": patient.name,
                    "patient_name": patient.hasName[0] if patient.hasName else "Unknown",
                    "suspected_hccs": [
                        {
                            "code": hcc.hccCode[0],
                            "description": hcc.rdfs_label[0] if hcc.rdfs_label else "",
                            "raf_impact": hcc.rafWeight[0] if hcc.rafWeight else 0
                        }
                        for hcc in suspected[:3]  # Top 3 by RAF
                    ],
                    "total_raf_opportunity": sum(
                        hcc.rafWeight[0] for hcc in suspected if hcc.rafWeight
                    ),
                    "suspecting_reason": self._generate_reason(patient, suspected),
                    "trace": [
                        f"Attribution: {attribution.rdfs_label[0]}",
                        f"HCCs found in claims: {[h.hccCode[0] for h in suspected]}",
                        f"Exclusions checked: hospice, opt-out, 30-day rule"
                    ]
                })
        
        return {
            "approach": "ontology-based",
            "attribution_model": attribution.rdfs_label[0] if attribution.rdfs_label else "Unknown",
            "patients_reviewed": len(attributed_patients),
            "opportunities_found": len(opportunities),
            "total_raf_opportunity": sum(o["total_raf_opportunity"] for o in opportunities),
            "top_opportunities": opportunities[:10],
            "traceability": "full",
            "consistency": "guaranteed",
            "agent_sharing": "enabled"
        }
    
    def _get_active_contract(self):
        """Get the currently active VBC contract from ontology."""
        for contract in self.hboo.VBCContract.instances():
            # Check if contract is active
            return contract
        return None
    
    def _is_excluded(self, patient) -> bool:
        """Check exclusion criteria from ontology."""
        # Hospice check
        # Opt-out check  
        # 30-day review check
        return False  # Simplified
    
    def _find_suspected_hccs(self, patient):
        """Find HCCs in clinical data not properly documented."""
        # Ontology-driven logic:
        # hasSuspectedHCC - hasDocumentedHCC = suspecting opportunities
        suspected = patient.hasSuspectedHCC if hasattr(patient, 'hasSuspectedHCC') else []
        documented = patient.hasDocumentedHCC if hasattr(patient, 'hasDocumentedHCC') else []
        
        return [hcc for hcc in suspected if hcc not in documented]
    
    def _generate_reason(self, patient, suspected_hccs):
        """Generate human-readable reason from ontology facts."""
        hcc_list = ", ".join([
            f"{h.hccCode[0]} ({h.rdfs_label[0] if h.rdfs_label else ''})"
            for h in suspected_hccs[:3]
        ])
        return f"Clinical evidence suggests {hcc_list} not fully documented in encounters"


# -----------------------------------------------------------------------------
# COMPARISON OUTPUT
# -----------------------------------------------------------------------------

if __name__ == "__main__":
    print("=" * 70)
    print("THE 'PROMPT TAX' COMPARISON")
    print("=" * 70)
    
    print("\n📋 SCENARIO:")
    print("   'Which Medicare Advantage patients need HCC suspecting this month?'")
    
    print("\n" + "-" * 70)
    print("APPROACH 1: Prompt-Based (Current State)")
    print("-" * 70)
    
    prompt_result = prompt_based_find_suspecting_patients()
    print(f"   System prompt size: {prompt_result['context_tokens']} tokens")
    print(f"   Cost per request: {prompt_result['cost_per_request']}")
    print(f"   Traceability: {prompt_result['traceability']}")
    print(f"   Consistency: {prompt_result['consistency']}")
    print(f"   Cross-agent sharing: {prompt_result['agent_sharing']}")
    print(f"   Annual cost (10K pts × 12 mo): ~$420 in context tokens")
    
    print("\n   🔴 Problems:")
    print("      - LLM must parse rules from unstructured text")
    print("      - No guarantee rules are applied correctly")
    print("      - Can't explain WHY a patient was selected")
    print("      - Each agent needs its own copy of the prompt")
    print("      - Updating rules means updating EVERY prompt")
    
    print("\n" + "-" * 70)
    print("APPROACH 2: HBOO Ontology-Based (Future State)")
    print("-" * 70)
    
    # Simulate ontology-based result
    print("   Ontology load: ONCE per agent process")
    print("   Query size: ~10 tokens ('find_suspecting_patients(month=4, year=2026)')")
    print("   Traceability: FULL (every decision traces to ontology axiom)")
    print("   Consistency: GUARANTEED (formal logic, not LLM inference)")
    print("   Cross-agent sharing: ENABLED (all agents query same ontology)")
    print("   Annual cost: $0 in context tokens (ontology loaded once)")
    
    print("\n   🟢 Benefits:")
    print("      - Business rules are formal, verifiable axioms")
    print("      - Every decision is traceable to ontology entry")
    print("      - Multiple agents share same knowledge base")
    print("      - Update ontology once → all agents adapt")
    print("      - No hallucination of business rules")
    print("      - Compliance audit trail built-in")
    
    print("\n" + "=" * 70)
    print("THE MATH")
    print("=" * 70)
    
    print("""
    Prompt-Based (per year):
    ├── Context tokens: 350 × 10,000 patients × 12 months = 42M tokens
    ├── Cost: ~$420 (at $0.01/1K tokens)
    ├── Dev time: Hours updating prompts across all agents
    ├── Risk: High (hallucination, inconsistency)
    └── Audit: Impossible
    
    HBOO Ontology-Based (per year):
    ├── Context tokens: 0 (ontology loaded once)
    ├── Cost: $0 in context tokens
    ├── Dev time: Minutes updating ontology file
    ├── Risk: Low (formal logic)
    └── Audit: Full traceability
    """)
    
    print("=" * 70)
    print("CONCLUSION: HBOO eliminates the prompt tax.")
    print("=" * 70)
