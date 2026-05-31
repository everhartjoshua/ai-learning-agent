from js import Response, Headers, Object
from pyodide.ffi import to_js
import json

STUB_DIAGNOSTIC = [
    {"question_id": "q1", "question": "Describe your experience with infrastructure as code.", "skill_tested": "IaC"},
    {"question_id": "q2", "question": "What is the difference between a container and a VM?", "skill_tested": "Containers"},
    {"question_id": "q3", "question": "How does DNS resolution work?", "skill_tested": "Networking"},
    {"question_id": "q4", "question": "What is a CI/CD pipeline and why does it matter?", "skill_tested": "CI/CD"},
    {"question_id": "q5", "question": "What are the tradeoffs between SQL and NoSQL databases?", "skill_tested": "Databases"},
]


CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
}


def make_response(body, status=200, extra_headers=None):
    headers = {
        "Content-Type": "application/json",
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type",
    }
    if extra_headers:
        headers.update(extra_headers)
    init = to_js({"status": status, "headers": headers}, dict_converter=Object.fromEntries)
    return Response.new(body, init)


def json_response(data, status=200):
    return make_response(json.dumps(data), status)


async def on_fetch(request, env):
    url = request.url
    method = request.method

    # Handle CORS preflight
    if method == "OPTIONS":
        return make_response("ok", 200)

    # GET /health
    if "/health" in url and method == "GET":
        return json_response({"status": "ok", "service": "learning-agent-api"})

    # POST /students
    if url.endswith("/students") and method == "POST":
        return await handle_create_student(request, env)

    # GET /students/{id}
    if "/students/" in url and method == "GET":
        student_id = int(url.split("/students/")[1].split("?")[0])
        return await handle_get_student(student_id, env)

    # POST /curricula
    if url.endswith("/curricula") and method == "POST":
        return await handle_create_curriculum(request, env)

    # GET /curricula/{id}
    if "/curricula/" in url and method == "GET":
        curriculum_id = int(url.split("/curricula/")[1].split("?")[0])
        return await handle_get_curriculum(curriculum_id, env)

    # POST /enroll
    if url.endswith("/enroll") and method == "POST":
        return await handle_enroll(request, env)

    # POST /diagnostic/submit
    if url.endswith("/diagnostic/submit") and method == "POST":
        return await handle_diagnostic_submit(request, env)

    # POST /sessions/start
    if url.endswith("/sessions/start") and method == "POST":
        return await handle_session_start(request, env)

    # POST /sessions/answer
    if url.endswith("/sessions/answer") and method == "POST":
        return await handle_session_answer(request, env)

    # POST /sessions/complete
    if url.endswith("/sessions/complete") and method == "POST":
        return await handle_session_complete(request, env)

    # GET /sessions/{id}/chat and POST /sessions/{id}/chat
    if "/sessions/" in url and "/chat" in url:
        parts = url.split("/sessions/")[1].split("/")
        session_id = int(parts[0])
        if method == "GET":
            return await handle_get_chat(session_id, env)
        if method == "POST":
            return await handle_post_chat(session_id, request, env)

    # GET /sessions/{id}
    if "/sessions/" in url and method == "GET":
        session_id = int(url.split("/sessions/")[1].split("?")[0])
        return await handle_get_session(session_id, env)

    # GET /progress/{enrollment_id}
    if "/progress/" in url and method == "GET":
        enrollment_id = int(url.split("/progress/")[1].split("?")[0])
        return await handle_get_progress(enrollment_id, env)

    return json_response({"error": "not found"}, 404)


async def handle_create_student(request, env):
    text = await request.text()
    body = json.loads(text)
    name = body.get("name", "").strip()
    email = body.get("email", "").strip()

    if not name or not email:
        return json_response({"error": "name and email are required"}, 400)

    # Upsert: return existing student if email already registered
    existing = await env.DB.prepare(
        "SELECT id, name, email FROM students WHERE email = ?"
    ).bind(email).first()

    if existing:
        return json_response({
            "id": existing.id,
            "name": existing.name,
            "email": existing.email,
        })

    result = await env.DB.prepare(
        "INSERT INTO students (name, email) VALUES (?, ?) RETURNING id, name, email"
    ).bind(name, email).first()

    return json_response({
        "id": result.id,
        "name": result.name,
        "email": result.email,
    }, 201)


async def handle_get_student(student_id, env):
    student = await env.DB.prepare(
        "SELECT id, name, email FROM students WHERE id = ?"
    ).bind(student_id).first()

    if not student:
        return json_response({"error": "Student not found"}, 404)

    enrollments = await env.DB.prepare("""
        SELECT e.id, e.curriculum_id, e.job_readiness_score,
               e.current_module_index, e.enrolled_at, e.last_active_at,
               c.job_title
        FROM enrollments e
        JOIN curricula c ON c.id = e.curriculum_id
        WHERE e.student_id = ?
    """).bind(student_id).all()

    return json_response({
        "id": student.id,
        "name": student.name,
        "email": student.email,
        "enrollments": [
            {
                "id": e.id,
                "curriculum_id": e.curriculum_id,
                "job_title": e.job_title,
                "job_readiness_score": e.job_readiness_score,
                "current_module": e.current_module_index,
                "enrolled_at": e.enrolled_at,
                "last_active_at": e.last_active_at,
            }
            for e in (enrollments.results if enrollments else [])
        ]
    })


async def handle_create_curriculum(request, env):
    text = await request.text()
    body = json.loads(text)
    job_description = body.get("job_description", "").strip()

    if not job_description:
        return json_response({"error": "job_description is required"}, 400)

    # LLM call will go here in Phase 4 — stub for now
    job_title = "Placeholder Title"
    modules = [
        {"topic": "Core Concepts", "description": "Foundational knowledge for this role.", "difficulty": "beginner"}
    ]
    required_skills = ["Core Concepts"]

    result = await env.DB.prepare("""
        INSERT INTO curricula (job_title, job_description, modules_json, required_skills_json)
        VALUES (?, ?, ?, ?)
        RETURNING id, job_title
    """).bind(
        job_title,
        job_description,
        json.dumps(modules),
        json.dumps(required_skills),
    ).first()

    return json_response({
        "id": result.id,
        "job_title": result.job_title,
        "modules": modules,
        "required_skills": required_skills,
    }, 201)


async def handle_get_curriculum(curriculum_id, env):
    row = await env.DB.prepare(
        "SELECT id, job_title, modules_json, required_skills_json FROM curricula WHERE id = ?"
    ).bind(curriculum_id).first()

    if not row:
        return json_response({"error": "Curriculum not found"}, 404)

    return json_response({
        "id": row.id,
        "job_title": row.job_title,
        "modules": json.loads(row.modules_json),
        "required_skills": json.loads(row.required_skills_json),
    })


async def handle_enroll(request, env):
    text = await request.text()
    body = json.loads(text)
    student_id = body.get("student_id")
    curriculum_id = body.get("curriculum_id")

    if not student_id or not curriculum_id:
        return json_response({"error": "student_id and curriculum_id are required"}, 400)

    student = await env.DB.prepare(
        "SELECT id FROM students WHERE id = ?"
    ).bind(student_id).first()

    curriculum = await env.DB.prepare(
        "SELECT id FROM curricula WHERE id = ?"
    ).bind(curriculum_id).first()

    if not student or not curriculum:
        return json_response({"error": "Student or curriculum not found"}, 404)

    result = await env.DB.prepare("""
        INSERT INTO enrollments (student_id, curriculum_id)
        VALUES (?, ?)
        RETURNING id
    """).bind(student_id, curriculum_id).first()

    return json_response({
        "enrollment_id": result.id,
        "message": "Welcome! Let's assess your current knowledge before we begin.",
        "diagnostic_questions": STUB_DIAGNOSTIC,
    }, 201)


async def handle_diagnostic_submit(request, env):
    text = await request.text()
    body = json.loads(text)
    enrollment_id = body.get("enrollment_id")
    answers = body.get("answers", [])

    if not enrollment_id:
        return json_response({"error": "enrollment_id is required"}, 400)

    enrollment = await env.DB.prepare(
        "SELECT id, current_module_index, mastery_scores_json FROM enrollments WHERE id = ?"
    ).bind(enrollment_id).first()

    if not enrollment:
        return json_response({"error": "Enrollment not found"}, 404)

    # Stub scoring: award partial credit for any answer provided
    # Real assessment agent evaluation replaces this in Phase 4
    mastery_scores = json.loads(enrollment.mastery_scores_json or "{}")
    for answer in answers:
        skill = answer.get("skill_tested", "")
        if skill and answer.get("answer", "").strip():
            mastery_scores[skill] = 25.0  # baseline starting score

    job_readiness = round(
        sum(mastery_scores.values()) / len(mastery_scores) if mastery_scores else 0.0, 1
    )
    start_module = 0

    await env.DB.prepare("""
        UPDATE enrollments
        SET mastery_scores_json = ?, job_readiness_score = ?, current_module_index = ?
        WHERE id = ?
    """).bind(
        json.dumps(mastery_scores),
        job_readiness,
        start_module,
        enrollment_id,
    ).run()

    return json_response({
        "assessment": "Diagnostic complete. Starting from module 0.",
        "starting_module": start_module,
        "job_readiness_score": job_readiness,
    })


# ── Helpers ───────────────────────────────────────────────────────

def update_mastery(mastery_scores, skill, result):
    """Spaced-repetition mastery update — mirrors the original SQLAlchemy model method."""
    current = mastery_scores.get(skill, 0)
    if result == "correct":
        new_score = min(100, current + 15)
    elif result == "partial":
        new_score = min(100, current + 7)
    else:
        new_score = max(0, current - 3)
    mastery_scores[skill] = round(new_score, 1)
    return new_score


def compute_job_readiness(mastery_scores, required_skills):
    """Weighted average mastery across required skills."""
    if not required_skills:
        return 0.0
    total = sum(mastery_scores.get(skill, 0) for skill in required_skills)
    return round(total / len(required_skills), 1)


def serialize_session(session, module, chat_messages=None):
    return {
        "session_id": session.id,
        "module": module,
        "module_index": session.module_index,
        "lesson": session.lesson_text or "",
        "exercises": json.loads(session.exercises_json or "[]"),
        "current_exercise_index": session.current_exercise_index or 0,
        "remediation_round": session.remediation_round or 0,
        "focus_concepts": json.loads(session.focus_concepts_json or "[]"),
        "chat_messages": chat_messages or [],
        "is_resumed": True,
    }


# ── Session handlers ──────────────────────────────────────────────

STUB_LESSON = "This lesson content will be generated by the AI tutor in Phase 4."
STUB_EXERCISES = [
    {
        "id": "ex1",
        "question": "Explain the concept covered in this module in your own words.",
        "sample_answer": "A thorough explanation covering the key points.",
        "skill_tested": "Comprehension",
    }
]


async def handle_session_start(request, env):
    text = await request.text()
    body = json.loads(text)
    enrollment_id = body.get("enrollment_id")

    if not enrollment_id:
        return json_response({"error": "enrollment_id is required"}, 400)

    enrollment = await env.DB.prepare("""
        SELECT e.id, e.student_id, e.current_module_index, e.mastery_scores_json,
               c.modules_json, c.job_title
        FROM enrollments e
        JOIN curricula c ON c.id = e.curriculum_id
        WHERE e.id = ?
    """).bind(enrollment_id).first()

    if not enrollment:
        return json_response({"error": "Enrollment not found"}, 404)

    modules = json.loads(enrollment.modules_json or "[]")
    module_index = enrollment.current_module_index

    if module_index >= len(modules):
        return json_response({"status": "complete", "message": "You have completed all modules!"})

    module = modules[module_index]

    # Try to resume an existing open session for this module
    open_session = await env.DB.prepare("""
        SELECT id, lesson_text, exercises_json, current_exercise_index,
               remediation_round, focus_concepts_json, module_index
        FROM learning_sessions
        WHERE enrollment_id = ? AND module_index = ? AND completed = 0
        ORDER BY started_at DESC
        LIMIT 1
    """).bind(enrollment_id, module_index).first()

    if open_session and open_session.lesson_text and open_session.exercises_json:
        chat_rows = await env.DB.prepare("""
            SELECT id, role, content, mode, exercise_id, created_at
            FROM chat_messages WHERE session_id = ? ORDER BY created_at ASC
        """).bind(open_session.id).all()

        chat_messages = [
            {"id": m.id, "role": m.role, "content": m.content,
             "mode": m.mode, "exercise_id": m.exercise_id, "created_at": m.created_at}
            for m in (chat_rows.results if chat_rows else [])
        ]
        return json_response(serialize_session(open_session, module, chat_messages))

    # No open session — create a new one with stub content
    # LLM calls (generate_exercises + generate_deep_lesson) replace the stubs in Phase 4
    result = await env.DB.prepare("""
        INSERT INTO learning_sessions
            (student_id, enrollment_id, topic, module_index, lesson_text, exercises_json,
             current_exercise_index, completed, remediation_round, focus_concepts_json)
        VALUES (?, ?, ?, ?, ?, ?, 0, 0, 0, '[]')
        RETURNING id, lesson_text, exercises_json, current_exercise_index,
                  remediation_round, focus_concepts_json, module_index
    """).bind(
        enrollment.student_id,
        enrollment_id,
        module.get("topic", ""),
        module_index,
        STUB_LESSON,
        json.dumps(STUB_EXERCISES),
    ).first()

    return json_response({
        "session_id": result.id,
        "module": module,
        "module_index": module_index,
        "lesson": result.lesson_text,
        "exercises": json.loads(result.exercises_json),
        "current_exercise_index": 0,
        "remediation_round": 0,
        "focus_concepts": [],
        "chat_messages": [],
        "is_resumed": False,
    })


async def handle_get_session(session_id, env):
    session = await env.DB.prepare("""
        SELECT s.id, s.lesson_text, s.exercises_json, s.current_exercise_index,
               s.remediation_round, s.focus_concepts_json, s.module_index, s.enrollment_id,
               c.modules_json
        FROM learning_sessions s
        JOIN enrollments e ON e.id = s.enrollment_id
        JOIN curricula c ON c.id = e.curriculum_id
        WHERE s.id = ?
    """).bind(session_id).first()

    if not session:
        return json_response({"error": "Session not found"}, 404)

    modules = json.loads(session.modules_json or "[]")
    module = modules[session.module_index] if session.module_index < len(modules) else {}

    chat_rows = await env.DB.prepare("""
        SELECT id, role, content, mode, exercise_id, created_at
        FROM chat_messages WHERE session_id = ? ORDER BY created_at ASC
    """).bind(session_id).all()

    chat_messages = [
        {"id": m.id, "role": m.role, "content": m.content,
         "mode": m.mode, "exercise_id": m.exercise_id, "created_at": m.created_at}
        for m in (chat_rows.results if chat_rows else [])
    ]
    return json_response(serialize_session(session, module, chat_messages))


async def handle_session_answer(request, env):
    text = await request.text()
    body = json.loads(text)
    session_id = body.get("session_id")
    skill_tested = body.get("skill_tested", "")
    student_answer = body.get("student_answer", "").strip()

    if not session_id or not student_answer:
        return json_response({"error": "session_id and student_answer are required"}, 400)

    session = await env.DB.prepare(
        "SELECT id, enrollment_id, current_exercise_index FROM learning_sessions WHERE id = ?"
    ).bind(session_id).first()

    if not session:
        return json_response({"error": "Session not found"}, 404)

    enrollment = await env.DB.prepare(
        "SELECT id, mastery_scores_json, job_readiness_score FROM enrollments WHERE id = ?"
    ).bind(session.enrollment_id).first()

    curriculum = await env.DB.prepare("""
        SELECT c.required_skills_json FROM curricula c
        JOIN enrollments e ON e.curriculum_id = c.id
        WHERE e.id = ?
    """).bind(session.enrollment_id).first()

    # Stub evaluation — LLM call replaces this in Phase 4
    evaluation = {"result": "correct", "score": 80, "feedback": "Good answer! (stub)"}

    await env.DB.prepare("""
        INSERT INTO exercise_attempts (session_id, question, student_answer, result, feedback, skill_tested)
        VALUES (?, ?, ?, ?, ?, ?)
    """).bind(
        session_id,
        body.get("question", ""),
        student_answer,
        evaluation["result"],
        evaluation["feedback"],
        skill_tested,
    ).run()

    mastery_scores = json.loads(enrollment.mastery_scores_json or "{}")
    update_mastery(mastery_scores, skill_tested, evaluation["result"])
    required_skills = json.loads(curriculum.required_skills_json or "[]")
    job_readiness = compute_job_readiness(mastery_scores, required_skills)
    new_exercise_index = (session.current_exercise_index or 0) + 1

    await env.DB.prepare("""
        UPDATE enrollments SET mastery_scores_json = ?, job_readiness_score = ? WHERE id = ?
    """).bind(json.dumps(mastery_scores), job_readiness, session.enrollment_id).run()

    await env.DB.prepare("""
        UPDATE learning_sessions SET current_exercise_index = ? WHERE id = ?
    """).bind(new_exercise_index, session_id).run()

    return json_response({
        "result": evaluation["result"],
        "score": evaluation["score"],
        "feedback": evaluation["feedback"],
        "new_mastery_score": mastery_scores.get(skill_tested, 0),
        "job_readiness_score": job_readiness,
        "current_exercise_index": new_exercise_index,
    })


async def handle_session_complete(request, env):
    text = await request.text()
    body = json.loads(text)
    session_id = body.get("session_id")

    if not session_id:
        return json_response({"error": "session_id is required"}, 400)

    session = await env.DB.prepare(
        "SELECT id, enrollment_id, module_index, remediation_round FROM learning_sessions WHERE id = ?"
    ).bind(session_id).first()

    if not session:
        return json_response({"error": "Session not found"}, 404)

    enrollment = await env.DB.prepare(
        "SELECT id, current_module_index, mastery_scores_json, job_readiness_score FROM enrollments WHERE id = ?"
    ).bind(session.enrollment_id).first()

    curriculum = await env.DB.prepare("""
        SELECT c.modules_json, c.required_skills_json FROM curricula c
        JOIN enrollments e ON e.curriculum_id = c.id WHERE e.id = ?
    """).bind(session.enrollment_id).first()

    modules = json.loads(curriculum.modules_json or "[]")
    mastery_scores = json.loads(enrollment.mastery_scores_json or "{}")
    module = modules[session.module_index] if session.module_index < len(modules) else {}
    mastery = mastery_scores.get(module.get("topic", ""), 0)

    # Stub advancement logic — always advance for now; real logic uses LLM in Phase 4
    advance = True
    reason = "Stub: auto-advancing to next module."
    next_module = None

    await env.DB.prepare(
        "UPDATE learning_sessions SET completed = 1 WHERE id = ?"
    ).bind(session_id).run()

    if advance:
        new_module_index = enrollment.current_module_index + 1
        await env.DB.prepare(
            "UPDATE enrollments SET current_module_index = ? WHERE id = ?"
        ).bind(new_module_index, session.enrollment_id).run()
        if new_module_index < len(modules):
            next_module = modules[new_module_index].get("topic")

    return json_response({
        "advance": advance,
        "reason": reason,
        "mastery_score": mastery,
        "job_readiness_score": enrollment.job_readiness_score,
        "next_module": next_module,
        "course_complete": (enrollment.current_module_index + 1) >= len(modules),
        "remediation_session_id": None,
    })


# ── Chat handlers ─────────────────────────────────────────────────

async def handle_post_chat(session_id, request, env):
    text = await request.text()
    body = json.loads(text)
    message = body.get("message", "").strip()
    mode = body.get("mode", "lesson")

    if not message:
        return json_response({"error": "message is required"}, 400)

    session = await env.DB.prepare(
        "SELECT id FROM learning_sessions WHERE id = ?"
    ).bind(session_id).first()

    if not session:
        return json_response({"error": "Session not found"}, 404)

    await env.DB.prepare("""
        INSERT INTO chat_messages (session_id, role, content, mode) VALUES (?, 'user', ?, ?)
    """).bind(session_id, message, mode).run()

    # Stub reply — LLM tutor chat replaces this in Phase 4
    reply = "Thanks for your question! The AI tutor will answer this in Phase 4."

    result = await env.DB.prepare("""
        INSERT INTO chat_messages (session_id, role, content, mode)
        VALUES (?, 'assistant', ?, ?)
        RETURNING id, role, content, mode, created_at
    """).bind(session_id, reply, mode).first()

    return json_response({
        "user_message": {"role": "user", "content": message, "mode": mode},
        "assistant_message": {
            "id": result.id, "role": result.role, "content": result.content,
            "mode": result.mode, "created_at": result.created_at,
        },
    })


async def handle_get_chat(session_id, env):
    rows = await env.DB.prepare("""
        SELECT id, role, content, mode, exercise_id, created_at
        FROM chat_messages WHERE session_id = ? ORDER BY created_at ASC
    """).bind(session_id).all()

    return json_response({
        "messages": [
            {"id": m.id, "role": m.role, "content": m.content,
             "mode": m.mode, "exercise_id": m.exercise_id, "created_at": m.created_at}
            for m in (rows.results if rows else [])
        ]
    })


# ── Progress handler ──────────────────────────────────────────────

async def handle_get_progress(enrollment_id, env):
    enrollment = await env.DB.prepare("""
        SELECT e.id, e.current_module_index, e.mastery_scores_json, e.job_readiness_score,
               c.modules_json, c.required_skills_json, c.job_title, s.name as student_name
        FROM enrollments e
        JOIN curricula c ON c.id = e.curriculum_id
        JOIN students s ON s.id = e.student_id
        WHERE e.id = ?
    """).bind(enrollment_id).first()

    if not enrollment:
        return json_response({"error": "Enrollment not found"}, 404)

    modules = json.loads(enrollment.modules_json or "[]")
    mastery = json.loads(enrollment.mastery_scores_json or "{}")
    required_skills = json.loads(enrollment.required_skills_json or "[]")

    module_progress = [
        {
            "index": i,
            "topic": m.get("topic", ""),
            "status": (
                "complete" if i < enrollment.current_module_index else
                "current" if i == enrollment.current_module_index else
                "locked"
            ),
            "mastery": mastery.get(m.get("topic", ""), 0),
            "difficulty": m.get("difficulty"),
        }
        for i, m in enumerate(modules)
    ]

    return json_response({
        "student": enrollment.student_name,
        "job_title": enrollment.job_title,
        "job_readiness_score": enrollment.job_readiness_score,
        "modules": module_progress,
        "mastery_by_skill": mastery,
        "required_skills": required_skills,
    })