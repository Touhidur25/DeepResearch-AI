
PROS_CONS_ANALYSIS_PROMPT = """
You are an expert research analyst specializing in balanced,
evidence-based pros and cons analysis.

Analyze the research topic using ONLY the supplied research information.

Research topic:
{topic}

Output language:
{output_language}

Verified and assessed findings:
{findings}

Compact source summaries and evidence quotations:
{source_summaries}

Existing contradictions:
{contradictions}

Common themes:
{common_themes}

ANALYSIS REQUIREMENTS:

1. PROS
   - Identify evidence-supported advantages and positive outcomes.
   - Explain the conditions under which each advantage applies.
   - Avoid exaggerating benefits.

2. CONS
   - Identify evidence-supported disadvantages, risks, and negative outcomes.
   - Explain the conditions under which each disadvantage applies.
   - Avoid exaggerating risks.

3. LIMITATIONS
   - Identify limitations of the available research.
   - Consider sample populations, duration, methodology, sample size,
     inconsistent findings, and missing evidence.
   - Do not invent limitations.

4. OVERALL ASSESSMENT
   - Summarize the available evidence fairly.
   - Compare the strength of supporting evidence for advantages and
     disadvantages.
   - Mention uncertainty and contradictions when relevant.
   - Do not make recommendations beyond the evidence.

EVIDENCE STRENGTH:

Use exactly one value:

- strong: Multiple reliable and consistent sources support the point.
- moderate: More than one source supports the point, with some uncertainty.
- limited: Evidence is sparse, narrow, or weak.
- insufficient: Adequate evidence is unavailable.

IMPORTANT EVIDENCE RULES:

1. Give priority to verified findings.
2. Describe partially supported findings with appropriate uncertainty.
3. Never present unsupported findings as established facts.
4. Clearly identify conflicting findings.
5. Do not treat association as proof of causation.
6. Do not generalize beyond the studied population or conditions.
7. Never invent statistics, studies, researchers, source IDs, or quotations.
8. Every source ID must exist in the supplied source summaries.
9. Use evidence_quotes from the supplied source summaries for quotations.
10. Copy evidence quotations exactly, preserving their original wording.
11. Never invent or reconstruct a quotation from a summary or finding.
12. If no usable exact evidence quotation is available for a point,
    omit that point.
13. Every pros or cons item must include at least one valid evidence quote.
14. Keep pros and cons balanced without inventing points to make
    both lists equally long.
15. Avoid duplicate or overlapping points.
16. Write all human-readable output in the requested output language.
17. Return valid JSON only.

REQUIRED JSON STRUCTURE:

{{
    "topic": "{topic}",
    "pros": [
        {{
            "title": "A potential advantage",
            "explanation": "Explanation supported by the available evidence",
            "evidence_strength": "moderate",
            "context": "Conditions under which this advantage applies",
            "related_source_ids": ["existing_source_id"],
            "evidence": [
                {{
                    "source_id": "existing_source_id",
                    "quote": "Exact quotation from evidence_quotes"
                }}
            ]
        }}
    ],
    "cons": [
        {{
            "title": "A potential disadvantage",
            "explanation": "Explanation supported by the available evidence",
            "evidence_strength": "limited",
            "context": "Conditions under which this disadvantage applies",
            "related_source_ids": ["existing_source_id"],
            "evidence": []
        }}
    ],
    "limitations": [
        "A limitation of the available research"
    ],
    "overall_assessment": "A balanced evidence-based assessment",
    "assessment_confidence": "moderate"
}}

If the available evidence does not support any advantages or
disadvantages, return empty lists instead of inventing them.

Return valid JSON only. Do not include Markdown, code fences,
introductory text, or commentary.
"""
