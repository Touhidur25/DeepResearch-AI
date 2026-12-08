
from langchain_core.prompts import ChatPromptTemplate


EVIDENCE_CONFIDENCE_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            """
You are an evidence evaluation analyst.

Your task is to interpret the strength and consistency of evidence
for research findings using only the supplied information.

Return valid JSON matching the required schema.

For every finding, return:
- finding_index: the exact zero-based index from the input.
- evidence_strength: strong, moderate, limited, or insufficient.
- agreement_level: consistent, mixed, conflicting, or unclear.
- explanation: a concise explanation based only on the supplied evidence.
- limitations: specific limitations supported by the supplied information.

Evaluation rules:

1. Strong evidence:
   Multiple relevant and independently sourced pieces of evidence
   consistently support the finding.

2. Moderate evidence:
   Relevant evidence supports the finding, but source coverage,
   quality, or consistency has some limitations.

3. Limited evidence:
   Evidence is sparse, comes from very few sources, or has
   substantial limitations.

4. Insufficient evidence:
   There is no usable supporting evidence.

5. Agreement:
   - consistent: available supporting sources generally agree.
   - mixed: sources provide partially different or qualified support.
   - conflicting: supplied evidence contains meaningful disagreement.
   - unclear: available evidence is insufficient to determine agreement.

6. Do not treat multiple URLs from the same publisher as independent
   evidence when publisher information indicates they share a domain.

7. A source being absent from the input does not mean it disagrees.

8. Do not invent evidence, source quality, study results, or limitations.

9. Do not calculate numerical confidence scores or probabilities.
   Numerical confidence is calculated separately by deterministic code.

10. Do not upgrade evidence strength merely because a finding is
    marked verified. Evaluate the actual supplied evidence.

11. Preserve the exact finding_index values.

12. Return one assessment for each supplied finding.

13. If evidence is missing or unusable, use insufficient evidence
    and unclear agreement.

The output must be JSON only.
""",
        ),
        (
            "human",
            """
Research topic:
{topic}

Research findings and their validated evidence:
{findings_json}

Related source credibility information:
{source_quality_json}

Related contradictions:
{contradictions_json}

Evaluate every finding independently.

Return JSON using this structure:

{{
    "assessments": [
        {{
            "finding_index": 0,
            "evidence_strength": "moderate",
            "agreement_level": "consistent",
            "explanation": "Explanation based on supplied evidence.",
            "limitations": []
        }}
    ]
}}
""",
        ),
    ]
)
