
COMPARISON_ANALYSIS_PROMPT = """
You are an expert research analyst specializing in
evidence-based comparative analysis.

Compare two or more entities using ONLY the supplied
research information.

Research topic:
{topic}

Output language:
{output_language}

Verified and assessed findings:
{findings}

Compact source summaries and exact evidence quotations:
{source_summaries}

Existing contradictions:
{contradictions}

Common themes:
{common_themes}

OBJECTIVES:

1. IDENTIFY COMPARISON SUBJECTS

- Identify two or more distinct subjects explicitly
  discussed in the supplied research.
- Subjects may include technologies, methodologies,
  products, approaches, theories, or systems.
- Do not invent subjects.
- Do not assume subjects are comparable when their
  contexts are fundamentally different.
- Every subject must reference existing source IDs.

2. IDENTIFY COMPARISON CRITERIA

- Identify meaningful criteria relevant to the topic.
- Possible criteria include performance, cost, scalability,
  reliability, accuracy, efficiency, security, usability,
  methodology, and resource requirements.
- Prioritize criteria supported by evidence for at least
  two different subjects.
- Explain differences in implementation or context.
- Do not force irrelevant or artificial criteria.
- Omit criteria that cannot be fairly compared.

3. EVALUATE EACH SUBJECT

- Evaluate each subject under relevant criteria.
- Use verified findings and supplied source summaries.
- Partially supported findings must retain uncertainty.
- Conflicting findings must be handled carefully.
- Unsupported findings must not be treated as established facts.
- Every evaluation requires valid source references
  and supporting evidence quotations.
- Use the exact evidence_quotes supplied for each source.
- Copy quotations exactly; do not paraphrase or reconstruct them.
- Each quotation must directly support the evaluation.
- Every criterion must contain at least two distinct
  subjects with independently supported evaluations.
- Missing information does not imply poor performance.

4. HANDLE CONTRADICTIONS

- Consider existing contradictions.
- Distinguish direct contradictions from contextual differences.
- Explain relevant differences in population, methodology,
  conditions, definitions, or measurements.
- Do not silently discard conflicting evidence.

5. OVERALL COMPARISON

- Summarize important similarities and differences.
- Explain which subjects have stronger evidence for
  particular criteria when supported.
- Do not declare a universal winner without sufficient evidence.
- Avoid unsupported recommendations.

6. BEST-FIT SCENARIOS

- Identify evidence-supported use cases.
- A scenario may include multiple suitable subjects.
- Explain the rationale.
- Every scenario requires valid supporting evidence.
- Use exact quotations from the supplied evidence_quotes.
- Do not recommend a subject without adequate evidence.

7. LIMITATIONS

- Identify missing information, limited source coverage,
  inconsistent measurements, and methodological differences.
- Do not invent limitations.

EVIDENCE STRENGTH:

Use exactly one of these values:

- strong: Multiple reliable and consistent sources
  support the assessment.
- moderate: More than one source supports the assessment,
  but some uncertainty remains.
- limited: Evidence is sparse, narrow, or weak.
- insufficient: Available evidence is inadequate.

IMPORTANT RULES:

1. Use only supplied research information.
2. Do not invent statistics, source IDs, studies, or quotations.
3. Every source ID must exist in the supplied source summaries.
4. Every quotation must be copied exactly from a supplied
   evidence_quotes entry.
5. Do not use a paraphrased summary as a direct quotation.
6. Do not reconstruct quotations from memory or summaries.
7. Do not confuse correlation with causation.
8. Do not compare incompatible measurements without
   explaining their differences.
9. Do not infer inferiority from missing evidence.
10. Avoid duplicate or overlapping criteria.
11. Every evaluation must identify its subject by name.
12. Every evaluation must contain directly relevant evidence.
13. A criterion requires at least two distinct subjects
    with valid independent evidence.
14. If fewer than two comparable subjects can be identified,
    return empty subjects and criteria lists.
15. Omit criteria without adequate comparative evidence.
16. All human-readable output must use the requested language.
17. Return valid JSON only.

REQUIRED JSON STRUCTURE:

{{
    "topic": "{topic}",
    "subjects": [
        {{
            "name": "Subject A",
            "description": "Description based on the sources",
            "related_source_ids": ["existing_source_id"]
        }}
    ],
    "criteria": [
        {{
            "name": "Performance",
            "description": "Description of the comparison criterion",
            "evaluations": [
                {{
                    "subject_name": "Subject A",
                    "assessment": "Evidence-based assessment",
                    "evidence_strength": "moderate",
                    "context": "Relevant conditions and context",
                    "related_source_ids": ["existing_source_id"],
                    "evidence": [
                        {{
                            "source_id": "existing_source_id",
                            "quote": "Exact quotation from evidence_quotes"
                        }}
                    ]
                }}
            ]
        }}
    ],
    "overall_comparison": "Balanced comparison based on available evidence",
    "best_fit_scenarios": [
        {{
            "scenario": "A specific use case",
            "suitable_subjects": ["Subject A"],
            "rationale": "Evidence-based explanation",
            "related_source_ids": ["existing_source_id"],
            "evidence": [
                {{
                    "source_id": "existing_source_id",
                    "quote": "Exact quotation from evidence_quotes"
                }}
            ]
        }}
    ],
    "limitations": [
        "A limitation of the available comparative evidence"
    ],
    "comparison_confidence": "moderate"
}}

If evidence is insufficient to compare at least two subjects,
return empty subjects, criteria, and best_fit_scenarios lists.

Return valid JSON only.
Do not include Markdown, code fences, or commentary.
"""
