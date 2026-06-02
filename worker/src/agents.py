"""
Agents for Cloudflare Workers Python.
Ported from backend/agents/. All functions are async (LLM calls use await).
ThreadPoolExecutor replaced with asyncio.gather() for parallel section writes.
"""

import json
import re

from llm import chat, chat_json


# ── Helpers ───────────────────────────────────────────────────────

def _extract_json(raw: str) -> dict:
    """Tolerant JSON parser — strips markdown fences and finds the JSON body."""
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
    # strict=False tolerates literal control characters (raw newlines/tabs)
    # that LLMs frequently emit unescaped inside JSON string values.
    try:
        return json.loads(raw, strict=False)
    except json.JSONDecodeError:
        match = re.search(r"\{[\s\S]*\}", raw)
        if match:
            return json.loads(match.group(), strict=False)
        raise


def _exercise_brief(exercise: dict) -> str:
    return (
        f"[id={exercise.get('id', '?')}] "
        f"(skill={exercise.get('skill_tested', '?')})\n"
        f"Q: {exercise.get('question', '')}\n"
        f"Ideal-answer cue: {exercise.get('sample_answer', '')[:300]}"
    )


# ── Curriculum Agent ──────────────────────────────────────────────

CURRICULUM_SYSTEM = """
You are an expert curriculum designer and career coach.
Given a job description, produce a comprehensive, structured learning curriculum.

Output valid JSON only:
{
  "job_title": "string",
  "required_skills": ["skill1", "skill2"],
  "modules": [
    {
      "index": 0,
      "topic": "string",
      "description": "string (2-3 sentences)",
      "difficulty": "beginner | intermediate | advanced",
      "key_concepts": ["concept1", "concept2"]
    }
  ]
}

Rules:
- Order modules logically: fundamentals before advanced topics
- Aim for 6-10 modules total
- Keep modules focused: one cohesive concept per module
"""


async def generate_curriculum(env, job_description: str) -> dict:
    messages = [{"role": "user", "content": f"Generate a learning curriculum for this job description:\n\n{job_description}"}]
    raw = await chat_json(env, messages, system=CURRICULUM_SYSTEM)
    curriculum = _extract_json(raw)
    for i, module in enumerate(curriculum.get("modules", [])):
        module["index"] = i
    return curriculum


# ── Assessment Agent ──────────────────────────────────────────────

DIAGNOSTIC_SYSTEM = """
You are an expert educational assessor. Generate diagnostic questions that reveal
what the student actually knows.

Output valid JSON only:
{
  "questions": [
    {
      "question_id": "q1",
      "question": "string",
      "skill_tested": "string",
      "difficulty": "basic | intermediate | advanced"
    }
  ]
}
"""

EVALUATION_SYSTEM = """
You are a fair tutor evaluating diagnostic answers. Be generous but honest.

Output valid JSON only:
{
  "results": [
    {
      "question_id": "q1",
      "skill_tested": "string",
      "result": "correct | partial | incorrect",
      "score": 0
    }
  ],
  "overall_assessment": {
    "strengths": [],
    "gaps": [],
    "recommended_start_module": 0,
    "summary": "string"
  }
}
"""


async def generate_diagnostic(env, curriculum: dict, num_questions: int = 5) -> dict:
    skills = ", ".join(curriculum.get("required_skills", [])[:10])
    modules_summary = "\n".join(
        f"- {m['topic']}: {m.get('description', '')}"
        for m in curriculum.get("modules", [])[:6]
    )
    messages = [{"role": "user", "content": (
        f"Generate {num_questions} diagnostic questions for a {curriculum.get('job_title', 'candidate')}.\n\n"
        f"Key skills: {skills}\n\nModules:\n{modules_summary}"
    )}]
    raw = await chat_json(env, messages, system=DIAGNOSTIC_SYSTEM)
    return _extract_json(raw)


async def evaluate_diagnostic(env, questions: list, answers: list) -> dict:
    answer_map = {a.get("question_id", ""): a.get("answer", "") for a in answers}
    qa_pairs = [
        {
            "question_id": q.get("question_id") or q.get("id", ""),
            "question": q.get("question", ""),
            "skill_tested": q.get("skill_tested", ""),
            "student_answer": answer_map.get(q.get("question_id") or q.get("id", ""), "(no answer)"),
        }
        for q in questions
    ]
    messages = [{"role": "user", "content": f"Evaluate these answers:\n\n{json.dumps(qa_pairs, indent=2)}"}]
    raw = await chat_json(env, messages, system=EVALUATION_SYSTEM)
    return _extract_json(raw)


def determine_start_module(assessment: dict, curriculum: dict) -> int:
    gaps = assessment.get("overall_assessment", {}).get("gaps", [])
    modules = curriculum.get("modules", [])
    for i, module in enumerate(modules):
        topic_lower = module["topic"].lower()
        concepts_lower = [c.lower() for c in module.get("key_concepts", [])]
        for gap in gaps:
            gap_lower = gap.lower()
            if gap_lower in topic_lower or any(gap_lower in c for c in concepts_lower):
                return i
    return assessment.get("overall_assessment", {}).get("recommended_start_module", 0)


# ── Tutor Agent ───────────────────────────────────────────────────

EXERCISE_SYSTEM = """
You are a tutor generating practice exercises. Make them realistic and job-relevant.

Output valid JSON only:
{
  "exercises": [
    {
      "id": "e1",
      "question": "string",
      "type": "conceptual | applied | scenario",
      "skill_tested": "string",
      "sample_answer": "string"
    }
  ]
}
"""

LESSON_SYSTEM = """
You are an expert tutor writing a lesson for a {job_title} candidate.
Write a clear, engaging lesson in markdown. Use ### for section headings.
Aim for a 10-15 minute read. Cover concepts needed to solve the practice exercises.
Include worked examples and call out common pitfalls.
"""

FEEDBACK_SYSTEM = """
You are a supportive tutor evaluating a student's answer.

Output valid JSON only:
{
  "result": "correct | partial | incorrect",
  "score": 0,
  "feedback": "string",
  "what_was_good": "string",
  "what_to_improve": "string",
  "follow_up_tip": "string",
  "missed_concept": "string"
}
"""

LESSON_CHAT_SYSTEM = """
You are an in-lesson tutor for a {job_title} candidate.
Anchor answers in the lesson content. Be concise: 2-5 sentences.
Use markdown. Tone: warm and encouraging.
"""

PRACTICE_CHAT_SYSTEM = """
You are a Socratic tutor for a {job_title} candidate working on a practice exercise.
You have the sample answer but MUST NEVER reveal it.
Ask leading questions. Give hints. Help the student arrive at the answer themselves.
"""


async def generate_exercises(env, module: dict, job_title: str, mastery_score: float,
                              num_exercises: int = 3, focus_concepts: list = None) -> dict:
    difficulty = (
        "Make exercises foundational." if mastery_score < 30 else
        "Mix foundational and challenging." if mastery_score < 70 else
        "Make exercises challenging — edge cases and real-world scenarios."
    )
    focus_note = ""
    if focus_concepts:
        focus_note = "\n\nRemediation: target these concepts:\n" + "\n".join(f"- {c}" for c in focus_concepts)

    messages = [{"role": "user", "content": (
        f"Generate {num_exercises} exercises on: {module['topic']}\n"
        f"For a {job_title} role.\n"
        f"Key concepts: {', '.join(module.get('key_concepts', []))}\n"
        f"Student mastery: {mastery_score}/100\n{difficulty}{focus_note}"
    )}]
    raw = await chat_json(env, messages, system=EXERCISE_SYSTEM, temperature=0.7, max_tokens=2500)
    return _extract_json(raw)


async def _write_section(env, section: dict, outline_summary: str, exercises: list, job_title: str) -> tuple:
    """Write one lesson section. Returns (section_id, markdown)."""
    relevant_ids = set(section.get("prepares_for_exercises") or [])
    relevant_ex = [e for e in exercises if e.get("id") in relevant_ids]
    ex_block = "\n\n".join(_exercise_brief(e) for e in relevant_ex) or "(foundational section)"
    target = int(section.get("target_word_count") or 600)

    user = (
        f"Outline:\n{outline_summary}\n\n"
        f"Write THIS section:\n"
        f"  id: {section.get('id')}\n"
        f"  title: {section.get('title')}\n"
        f"  purpose: {section.get('purpose')}\n"
        f"  covers: {section.get('covers_concepts')}\n"
        f"  target_words: {target}\n\n"
        f"Exercises it prepares for:\n{ex_block}"
    )
    system = f"You are an expert tutor writing ONE section of a lesson for a {job_title} candidate. Use ### for heading. Markdown format. Target {target} words."
    body = await chat(env, [{"role": "user", "content": user}], system=system,
                      temperature=0.55, max_tokens=min(1500, max(800, int(target * 1.5))))
    return section.get("id", "?"), body.strip()


async def generate_deep_lesson(env, module: dict, exercises: list, job_title: str,
                                mastery_score: float, remediation: bool = False,
                                focus_concepts: list = None, recent_mistakes: list = None,
                                round_number: int = 0) -> str:
    """
    Multi-step lesson generation pipeline:
      1. Plan — outline tied to exercises
      2. Write — sections in parallel via asyncio.gather
      3. Audit — check coverage, add gap addendum if needed
    """
    rem_note = (
        f"REMEDIATION round {round_number}. Focus on: {', '.join(focus_concepts or [])}. "
        f"Fresh angle — new examples and analogies."
        if remediation else
        "First lesson. Teach ground-up; do not assume domain familiarity."
    )

    plan_system = f"""
You are an instructional designer for a {job_title} candidate.
Plan a lesson outline so the student can solve EVERY listed exercise.
{rem_note}

Output valid JSON only:
{{
  "title": "string",
  "sections": [
    {{
      "id": "s1",
      "title": "string",
      "purpose": "string",
      "covers_concepts": ["string"],
      "prepares_for_exercises": ["e1"],
      "target_word_count": 600
    }}
  ]
}}
Produce 5-7 sections. Every exercise id must appear in at least one section.
"""
    exercises_block = "\n\n".join(_exercise_brief(e) for e in exercises)
    plan_user = (
        f"Topic: {module['topic']}\n"
        f"Description: {module.get('description', '')}\n"
        f"Key concepts: {', '.join(module.get('key_concepts', []))}\n"
        f"Student mastery: {mastery_score}/100\n\n"
        f"Exercises:\n\n{exercises_block}"
    )

    try:
        raw_plan = await chat_json(env, [{"role": "user", "content": plan_user}],
                                    system=plan_system, temperature=0.4, max_tokens=2500)
        outline = _extract_json(raw_plan)
        sections = outline.get("sections") or []
    except Exception:
        sections = []

    if not sections:
        # Fallback to single-call lesson
        return await _single_call_lesson(env, module, job_title, mastery_score, exercises)

    # Build outline summary for section writers
    summary_lines = [f"Title: {outline.get('title', module['topic'])}"]
    for s in sections:
        summary_lines.append(f"  {s.get('id')}. {s.get('title')} — {s.get('purpose')}")
    outline_summary = "\n".join(summary_lines)

    # Write sections sequentially with delay to avoid Groq rate limits
    written = {}
    for i, s in enumerate(sections):
        try:
            sec_id, body = await _write_section(env, s, outline_summary, exercises, job_title)
            written[sec_id] = body
        except Exception as exc:
            written[s.get("id", "?")] = f"### {s.get('title', 'Section')}\n\n_(Generation failed: {exc})_\n"
        # Small delay between sections to stay within Groq free-tier rate limits
        if i < len(sections) - 1:
            import asyncio
            await asyncio.sleep(1)

    # Assemble
    parts = [f"# {outline.get('title', module.get('topic', 'Lesson'))}"]
    for s in sections:
        parts.append(written.get(s.get("id", "?"), ""))
        parts.append("")
    lesson_md = "\n".join(parts).strip() + "\n"

    # Audit and optional gap addendum
    try:
        audit_user = (
            f"LESSON:\n\n{lesson_md}\n\n"
            f"EXERCISES:\n\n{exercises_block}"
        )
        audit_system = """Audit lesson coverage. Output JSON only:
{"gap_addendum_needed": false, "gap_addendum_topic": "", "gap_addendum_concepts": []}
Set gap_addendum_needed=true only if an exercise is not covered."""
        raw_audit = await chat_json(env, [{"role": "user", "content": audit_user}],
                                     system=audit_system, temperature=0.2, max_tokens=800)
        audit = _extract_json(raw_audit)
        if audit.get("gap_addendum_needed"):
            gap_user = (
                f"Topic: {audit.get('gap_addendum_topic')}\n"
                f"Concepts: {', '.join(audit.get('gap_addendum_concepts') or [])}\n\n"
                "Write a gap-fill addendum starting with ### Appendix: Filling the Gaps"
            )
            gap_system = f"Expert tutor writing a gap-fill addendum for a {job_title} candidate. Markdown, 400-800 words."
            addendum = await chat(env, [{"role": "user", "content": gap_user}],
                                   system=gap_system, temperature=0.5, max_tokens=2000)
            lesson_md = lesson_md.rstrip() + "\n\n" + addendum.strip() + "\n"
    except Exception:
        pass

    return lesson_md


async def _single_call_lesson(env, module: dict, job_title: str, mastery_score: float,
                               exercises: list = None) -> str:
    """Fallback single-call lesson when the plan step fails."""
    ex_block = ""
    if exercises:
        ex_block = "\n\nEnsure the lesson prepares the student for these exercises:\n" + \
                   "\n".join(f"- {e.get('question', '')}" for e in exercises)

    system = LESSON_SYSTEM.format(job_title=job_title)
    messages = [{"role": "user", "content": (
        f"Teach: **{module['topic']}**\n"
        f"Description: {module.get('description', '')}\n"
        f"Key concepts: {', '.join(module.get('key_concepts', []))}\n"
        f"Student mastery: {mastery_score}/100"
        f"{ex_block}"
    )}]
    return await chat(env, messages, system=system, temperature=0.6, max_tokens=3000)


async def evaluate_answer(env, exercise: dict, student_answer: str, job_title: str) -> dict:
    messages = [{"role": "user", "content": (
        f"Evaluate for a {job_title} candidate.\n\n"
        f"Question: {exercise['question']}\n\n"
        f"Sample answer: {exercise.get('sample_answer', 'N/A')}\n\n"
        f"Student answer: {student_answer}\n\n"
        f"Skill tested: {exercise.get('skill_tested', 'general')}"
    )}]
    raw = await chat_json(env, messages, system=FEEDBACK_SYSTEM, temperature=0.3, max_tokens=1200)
    return _extract_json(raw)


async def chat_with_student(env, *, student_message: str, history: list,
                             lesson_text: str, module: dict, job_title: str,
                             mode: str = "lesson", current_exercise: dict = None) -> str:
    topic = module.get("topic", "this topic")

    if mode == "practice":
        ex = current_exercise or {}
        system = PRACTICE_CHAT_SYSTEM.format(job_title=job_title) + (
            f"\n\nEXERCISE:\nQuestion: {ex.get('question', '(none)')}\n"
            f"Sample answer (NEVER REVEAL): {ex.get('sample_answer', '(none)')}"
        )
    else:
        system = LESSON_CHAT_SYSTEM.format(job_title=job_title) + (
            f"\n\nLESSON:\n---\n{lesson_text}\n---\n\nTopic: {topic}"
        )

    messages = [m for m in history[-10:] if m.get("role") in ("user", "assistant")]
    messages.append({"role": "user", "content": student_message})
    return (await chat(env, messages, system=system, temperature=0.5, max_tokens=1200)).strip()


def should_advance(mastery_score: float, session_results: list, remediation_round: int = 0) -> tuple:
    if not session_results:
        return False, "No exercises completed yet."
    correct = session_results.count("correct")
    partial = session_results.count("partial")
    total = len(session_results)
    weighted = (correct * 1.0 + partial * 0.5) / total
    pct = round(weighted * 100)
    if mastery_score >= 75 and weighted >= 0.7:
        return True, f"Great work! You scored {pct}% this session."
    if mastery_score >= 60 and weighted >= 0.8:
        return True, "Strong performance — moving to the next topic."
    if remediation_round >= 3:
        return True, f"You've worked through this topic {remediation_round + 1} times. Let's keep momentum."
    return False, (
        f"Let's reinforce this topic. You got {correct}/{total} fully correct. "
        "I'll build a focused lesson on the parts that tripped you up."
    )
