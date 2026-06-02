from js import Response, Object
from pyodide.ffi import to_js
import json

import agents


def make_response(body, status=200):
    headers = {
        "Content-Type": "application/json",
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type",
    }
    init = to_js({"status": status, "headers": headers}, dict_converter=Object.fromEntries)
    return Response.new(body, init)


def json_response(data, status=200):
    return make_response(json.dumps(data), status)


async def on_fetch(request, env):
    try:
        return await _handle(request, env)
    except Exception as e:
        return json_response({"error": f"Internal server error: {type(e).__name__}: {str(e)}"}, 500)


async def _handle(request, env):
    url = request.url
    method = request.method

    if method == "OPTIONS":
        return make_response("ok", 200)

    if "/health" in url and method == "GET":
        return await handle_health(env)

    if url.endswith("/students") and method == "POST":
        return await handle_create_student(request, env)

    if "/students/" in url and method == "GET":
        student_id = int(url.split("/students/")[1].split("?")[0])
        return await handle_get_student(student_id, env)

    if url.endswith("/curricula") and method == "POST":
        return await handle_create_curriculum(request, env)

    if "/curricula/" in url and method == "GET":
        curriculum_id = int(url.split("/curricula/")[1].split("?")[0])
        return await handle_get_curriculum(curriculum_id, env)

    if url.endswith("/enroll") and method == "POST":
        return await handle_enroll(request, env)

    if url.endswith("/diagnostic/submit") and method == "POST":
        return await handle_diagnostic_submit(request, env)

    if url.endswith("/sessions/start") and method == "POST":
        return await handle_session_start(request, env)

    if url.endswith("/sessions/answer") and method == "POST":
        return await handle_session_answer(request, env)

    if url.endswith("/sessions/complete") and method == "POST":
        return await handle_session_complete(request, env)

    if "/sessions/" in url and "/chat" in url:
        parts = url.split("/sessions/")[1].split("/")
        session_id = int(parts[0])
        if method == "GET":
            return await handle_get_chat(session_id, env)
        if method == "POST":
            return await handle_post_chat(session_id, request, env)

    if "/sessions/" in url and method == "GET":
        session_id = int(url.split("/sessions/")[1].split("?")[0])
        return await handle_get_session(session_id, env)

    if "/progress/" in url and method == "GET":
        enrollment_id = int(url.split("/progress/")[1].split("?")[0])
        return await handle_get_progress(enrollment_id, env)

    return json_response({"error": "not found"}, 404)


# ── Health ───────────────────────────────────────

async def handle_health(env):
    """Liveness + dependency check. Verifies the Worker is serving and that
    its D1 binding is reachable with a trivial query. Returns 503 if the
    database check fails so the CI post-deploy smoke test catches a Worker
    that deployed but cannot reach its data layer."""
    checks = {"api": "ok"}
    status = 200
    try:
        await env.DB.prepare("SELECT 1").first()
        checks["database"] = "ok"
    except Exception as e:  # noqa: BLE001 - report any failure as degraded
        checks["database"] = f"error: {type(e).__name__}"
        status = 503
    return json_response(
        {
            "status": "ok" if status == 200 else "degraded",
            "service": "learning-agent-api",
            "checks": checks,
        },
        status,
    )


# ── Students ──────────────────────────────────────────────────────

async def handle_create_student(request, env):
    text = await request.text()
    body = json.loads(text)
    name = body.get("name", "").strip()
    email = body.get("email", "").strip()

    if not name or not email:
        return json_response({"error": "name and email are required"}, 400)

    existing = await env.DB.prepare(
        "SELECT id, name, email FROM students WHERE email = ?"
    ).bind(email).first()

    if existing:
        return json_response({"id": existing.id, "name": existing.name, "email": existing.email})

    result = await env.DB.prepare(
        "INSERT INTO students (name, email) VALUES (?, ?) RETURNING id, name, email"
    ).bind(name, email).first()

    return json_response({"id": result.id, "name": result.name, "email": result.email}, 201)


async def handle_get_student(student_id, env):
    student = await env.DB.prepare(
        "SELECT id, name, email FROM students WHERE id = ?"
    ).bind(student_id).first()

    if not student:
        return json_response({"error": "Student not found"}, 404)

    enrollments = await env.DB.prepare("""
        SELECT e.id, e.curriculum_id, e.job_readiness_score,
               e.current_module_index, e.enrolled_at, e.last_active_at, c.job_title
        FROM enrollments e JOIN curricula c ON c.id = e.curriculum_id
        WHERE e.student_id = ?
    """).bind(student_id).all()

    return json_response({
        "id": student.id, "name": student.name, "email": student.email,
        "enrollments": [
            {"id": e.id, "curriculum_id": e.curriculum_id, "job_title": e.job_title,
             "job_readiness_score": e.job_readiness_score, "current_module": e.current_module_index,
             "enrolled_at": e.enrolled_at, "last_active_at": e.last_active_at}
            for e in (enrollments.results if enrollments else [])
        ]
    })


# ── Curricula ─────────────────────────────────────────────────────

async def handle_create_curriculum(request, env):
    text = await request.text()
    body = json.loads(text)
    job_description = body.get("job_description", "").strip()

    if not job_description:
        return json_response({"error": "job_description is required"}, 400)

    curriculum = await agents.generate_curriculum(env, job_description)
    job_title = curriculum.get("job_title", "Unknown Role")
    modules = curriculum.get("modules", [])
    required_skills = curriculum.get("required_skills", [])

    result = await env.DB.prepare("""
        INSERT INTO curricula (job_title, job_description, modules_json, required_skills_json)
        VALUES (?, ?, ?, ?) RETURNING id, job_title
    """).bind(job_title, job_description, json.dumps(modules), json.dumps(required_skills)).first()

    return json_response({
        "id": result.id, "job_title": result.job_title,
        "modules": modules, "required_skills": required_skills,
    }, 201)


async def handle_get_curriculum(curriculum_id, env):
    row = await env.DB.prepare(
        "SELECT id, job_title, modules_json, required_skills_json FROM curricula WHERE id = ?"
    ).bind(curriculum_id).first()

    if not row:
        return json_response({"error": "Curriculum not found"}, 404)

    return json_response({
        "id": row.id, "job_title": row.job_title,
        "modules": json.loads(row.modules_json),
        "required_skills": json.loads(row.required_skills_json),
    })


# ── Enrollment ────────────────────────────────────────────────────

async def handle_enroll(request, env):
    text = await request.text()
    body = json.loads(text)
    student_id = body.get("student_id")
    curriculum_id = body.get("curriculum_id")

    if not student_id or not curriculum_id:
        return json_response({"error": "student_id and curriculum_id are required"}, 400)

    student = await env.DB.prepare("SELECT id FROM students WHERE id = ?").bind(student_id).first()
    curriculum_row = await env.DB.prepare(
        "SELECT id, job_title, modules_json, required_skills_json FROM curricula WHERE id = ?"
    ).bind(curriculum_id).first()

    if not student or not curriculum_row:
        return json_response({"error": "Student or curriculum not found"}, 404)

    result = await env.DB.prepare(
        "INSERT INTO enrollments (student_id, curriculum_id) VALUES (?, ?) RETURNING id"
    ).bind(student_id, curriculum_id).first()

    curriculum_dict = {
        "job_title": curriculum_row.job_title,
        "required_skills": json.loads(curriculum_row.required_skills_json or "[]"),
        "modules": json.loads(curriculum_row.modules_json or "[]"),
    }
    diagnostic = await agents.generate_diagnostic(env, curriculum_dict)
    questions = diagnostic.get("questions", [])

    return json_response({
        "enrollment_id": result.id,
        "message": "Welcome! Let's assess your current knowledge before we begin.",
        "diagnostic_questions": questions,
    }, 201)


async def handle_diagnostic_submit(request, env):
    text = await request.text()
    body = json.loads(text)
    enrollment_id = body.get("enrollment_id")
    answers = body.get("answers", [])

    if not enrollment_id:
        return json_response({"error": "enrollment_id is required"}, 400)

    enrollment = await env.DB.prepare(
        "SELECT id, mastery_scores_json FROM enrollments WHERE id = ?"
    ).bind(enrollment_id).first()

    if not enrollment:
        return json_response({"error": "Enrollment not found"}, 404)

    curriculum_row = await env.DB.prepare("""
        SELECT c.job_title, c.modules_json, c.required_skills_json
        FROM curricula c JOIN enrollments e ON e.curriculum_id = c.id WHERE e.id = ?
    """).bind(enrollment_id).first()

    curriculum_dict = {
        "job_title": curriculum_row.job_title,
        "required_skills": json.loads(curriculum_row.required_skills_json or "[]"),
        "modules": json.loads(curriculum_row.modules_json or "[]"),
    }

    # Generate questions to evaluate against (regenerate same set)
    diagnostic = await agents.generate_diagnostic(env, curriculum_dict)
    questions = diagnostic.get("questions", [])
    assessment = await agents.evaluate_diagnostic(env, questions, answers)
    start_module = agents.determine_start_module(assessment, curriculum_dict)

    # Build mastery scores from assessment results
    mastery_scores = {}
    for r in assessment.get("results", []):
        skill = r.get("skill_tested", "")
        if skill:
            mastery_scores[skill] = r.get("score", 0)

    required_skills = curriculum_dict["required_skills"]
    job_readiness = round(
        sum(mastery_scores.get(s, 0) for s in required_skills) / len(required_skills)
        if required_skills else 0.0, 1
    )

    await env.DB.prepare("""
        UPDATE enrollments SET mastery_scores_json = ?, job_readiness_score = ?, current_module_index = ?
        WHERE id = ?
    """).bind(json.dumps(mastery_scores), job_readiness, start_module, enrollment_id).run()

    modules = curriculum_dict["modules"]
    starting_topic = modules[start_module]["topic"] if start_module < len(modules) else "N/A"

    return json_response({
        "assessment": assessment.get("overall_assessment", {}).get("summary", "Diagnostic complete."),
        "starting_module": start_module,
        "starting_topic": starting_topic,
        "job_readiness_score": job_readiness,
    })


# ── Helpers ───────────────────────────────────────────────────────

def update_mastery(mastery_scores, skill, result):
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


# ── Sessions ──────────────────────────────────────────────────────

async def handle_session_start(request, env):
    text = await request.text()
    body = json.loads(text)
    enrollment_id = body.get("enrollment_id")

    if not enrollment_id:
        return json_response({"error": "enrollment_id is required"}, 400)

    enrollment = await env.DB.prepare("""
        SELECT e.id, e.student_id, e.current_module_index, e.mastery_scores_json,
               c.modules_json, c.job_title
        FROM enrollments e JOIN curricula c ON c.id = e.curriculum_id WHERE e.id = ?
    """).bind(enrollment_id).first()

    if not enrollment:
        return json_response({"error": "Enrollment not found"}, 404)

    modules = json.loads(enrollment.modules_json or "[]")
    module_index = enrollment.current_module_index

    if module_index >= len(modules):
        return json_response({"status": "complete", "message": "You have completed all modules!"})

    module = modules[module_index]

    # Resume open session if one exists with content
    open_session = await env.DB.prepare("""
        SELECT id, lesson_text, exercises_json, current_exercise_index,
               remediation_round, focus_concepts_json, module_index
        FROM learning_sessions
        WHERE enrollment_id = ? AND module_index = ? AND completed = 0
        ORDER BY started_at DESC LIMIT 1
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

    # Generate fresh content via LLM
    mastery = json.loads(enrollment.mastery_scores_json or "{}")
    mastery_score = mastery.get(module.get("topic", ""), 0)

    exercises_data = await agents.generate_exercises(
        env, module=module, job_title=enrollment.job_title,
        mastery_score=mastery_score, num_exercises=3
    )
    exercises_list = exercises_data.get("exercises", [])

    lesson = await agents.generate_deep_lesson(
        env, module=module, exercises=exercises_list,
        job_title=enrollment.job_title, mastery_score=mastery_score
    )

    result = await env.DB.prepare("""
        INSERT INTO learning_sessions
            (student_id, enrollment_id, topic, module_index, lesson_text, exercises_json,
             current_exercise_index, completed, remediation_round, focus_concepts_json)
        VALUES (?, ?, ?, ?, ?, ?, 0, 0, 0, '[]')
        RETURNING id, lesson_text, exercises_json, current_exercise_index,
                  remediation_round, focus_concepts_json, module_index
    """).bind(
        enrollment.student_id, enrollment_id, module.get("topic", ""),
        module_index, lesson, json.dumps(exercises_list)
    ).first()

    return json_response({
        "session_id": result.id, "module": module, "module_index": module_index,
        "lesson": result.lesson_text, "exercises": json.loads(result.exercises_json),
        "current_exercise_index": 0, "remediation_round": 0,
        "focus_concepts": [], "chat_messages": [], "is_resumed": False,
    })


async def handle_get_session(session_id, env):
    session = await env.DB.prepare("""
        SELECT s.id, s.lesson_text, s.exercises_json, s.current_exercise_index,
               s.remediation_round, s.focus_concepts_json, s.module_index, s.enrollment_id,
               c.modules_json
        FROM learning_sessions s
        JOIN enrollments e ON e.id = s.enrollment_id
        JOIN curricula c ON c.id = e.curriculum_id WHERE s.id = ?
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
        "SELECT id, mastery_scores_json FROM enrollments WHERE id = ?"
    ).bind(session.enrollment_id).first()

    curriculum = await env.DB.prepare("""
        SELECT c.required_skills_json, c.job_title FROM curricula c
        JOIN enrollments e ON e.curriculum_id = c.id WHERE e.id = ?
    """).bind(session.enrollment_id).first()

    exercise = {
        "id": body.get("exercise_id", ""),
        "question": body.get("question", ""),
        "sample_answer": body.get("sample_answer", ""),
        "skill_tested": skill_tested,
    }

    evaluation = await agents.evaluate_answer(env, exercise, student_answer, curriculum.job_title)

    await env.DB.prepare("""
        INSERT INTO exercise_attempts (session_id, question, student_answer, result, feedback, skill_tested)
        VALUES (?, ?, ?, ?, ?, ?)
    """).bind(session_id, body.get("question", ""), student_answer,
              evaluation.get("result", "incorrect"), evaluation.get("feedback", ""), skill_tested).run()

    mastery_scores = json.loads(enrollment.mastery_scores_json or "{}")
    update_mastery(mastery_scores, skill_tested, evaluation.get("result", "incorrect"))
    required_skills = json.loads(curriculum.required_skills_json or "[]")
    job_readiness = compute_job_readiness(mastery_scores, required_skills)
    new_exercise_index = (session.current_exercise_index or 0) + 1

    await env.DB.prepare(
        "UPDATE enrollments SET mastery_scores_json = ?, job_readiness_score = ? WHERE id = ?"
    ).bind(json.dumps(mastery_scores), job_readiness, session.enrollment_id).run()

    await env.DB.prepare(
        "UPDATE learning_sessions SET current_exercise_index = ? WHERE id = ?"
    ).bind(new_exercise_index, session_id).run()

    return json_response({
        "result": evaluation.get("result", "incorrect"),
        "score": evaluation.get("score", 0),
        "feedback": evaluation.get("feedback", ""),
        "what_was_good": evaluation.get("what_was_good", ""),
        "what_to_improve": evaluation.get("what_to_improve", ""),
        "follow_up_tip": evaluation.get("follow_up_tip", ""),
        "missed_concept": evaluation.get("missed_concept", ""),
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

    attempts = await env.DB.prepare(
        "SELECT result FROM exercise_attempts WHERE session_id = ?"
    ).bind(session_id).all()
    results = [a.result for a in (attempts.results if attempts else []) if a.result]

    advance, reason = agents.should_advance(mastery, results, session.remediation_round or 0)

    await env.DB.prepare("UPDATE learning_sessions SET completed = 1 WHERE id = ?").bind(session_id).run()

    next_module = None
    remediation_session_id = None

    if advance:
        new_index = enrollment.current_module_index + 1
        await env.DB.prepare(
            "UPDATE enrollments SET current_module_index = ? WHERE id = ?"
        ).bind(new_index, session.enrollment_id).run()
        if new_index < len(modules):
            next_module = modules[new_index].get("topic")
    else:
        # Create remediation session
        focus_concepts = [r for r in results if r != "correct"][:5]
        new_round = (session.remediation_round or 0) + 1
        rem_exercises = await agents.generate_exercises(
            env, module=module, job_title=module.get("topic", "candidate"),
            mastery_score=mastery, num_exercises=3, focus_concepts=focus_concepts
        )
        rem_exercises_list = rem_exercises.get("exercises", [])
        rem_lesson = await agents.generate_deep_lesson(
            env, module=module, exercises=rem_exercises_list,
            job_title=module.get("topic", "candidate"), mastery_score=mastery,
            remediation=True, focus_concepts=focus_concepts, round_number=new_round
        )
        rem_result = await env.DB.prepare("""
            INSERT INTO learning_sessions
                (student_id, enrollment_id, topic, module_index, lesson_text, exercises_json,
                 current_exercise_index, completed, remediation_round, focus_concepts_json)
            VALUES (?, ?, ?, ?, ?, ?, 0, 0, ?, ?)
            RETURNING id
        """).bind(
            enrollment.id, session.enrollment_id, module.get("topic", ""),
            session.module_index, rem_lesson, json.dumps(rem_exercises_list),
            new_round, json.dumps(focus_concepts)
        ).first()
        remediation_session_id = rem_result.id

    return json_response({
        "advance": advance, "reason": reason, "mastery_score": mastery,
        "job_readiness_score": enrollment.job_readiness_score,
        "next_module": next_module,
        "course_complete": (enrollment.current_module_index + (1 if advance else 0)) >= len(modules),
        "remediation_session_id": remediation_session_id,
    })


# ── Chat ──────────────────────────────────────────────────────────

async def handle_post_chat(session_id, request, env):
    text = await request.text()
    body = json.loads(text)
    message = body.get("message", "").strip()
    mode = body.get("mode", "lesson")

    if not message:
        return json_response({"error": "message is required"}, 400)

    session = await env.DB.prepare("""
        SELECT id, lesson_text, exercises_json, current_exercise_index,
               module_index, enrollment_id FROM learning_sessions WHERE id = ?
    """).bind(session_id).first()

    if not session:
        return json_response({"error": "Session not found"}, 404)

    curriculum_row = await env.DB.prepare("""
        SELECT c.modules_json, c.job_title FROM curricula c
        JOIN enrollments e ON e.curriculum_id = c.id WHERE e.id = ?
    """).bind(session.enrollment_id).first()

    modules = json.loads(curriculum_row.modules_json or "[]")
    module = modules[session.module_index] if session.module_index < len(modules) else {}

    history_rows = await env.DB.prepare("""
        SELECT role, content FROM chat_messages
        WHERE session_id = ? AND mode = ? ORDER BY created_at ASC
    """).bind(session_id, mode).all()
    history = [{"role": m.role, "content": m.content} for m in (history_rows.results if history_rows else [])]

    current_exercise = None
    if mode == "practice":
        exercises = json.loads(session.exercises_json or "[]")
        idx = session.current_exercise_index or 0
        if 0 <= idx < len(exercises):
            current_exercise = exercises[idx]

    await env.DB.prepare(
        "INSERT INTO chat_messages (session_id, role, content, mode) VALUES (?, 'user', ?, ?)"
    ).bind(session_id, message, mode).run()

    reply = await agents.chat_with_student(
        env, student_message=message, history=history,
        lesson_text=session.lesson_text or "", module=module,
        job_title=curriculum_row.job_title, mode=mode,
        current_exercise=current_exercise,
    )

    result = await env.DB.prepare("""
        INSERT INTO chat_messages (session_id, role, content, mode)
        VALUES (?, 'assistant', ?, ?) RETURNING id, role, content, mode, created_at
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


# ── Progress ──────────────────────────────────────────────────────

async def handle_get_progress(enrollment_id, env):
    enrollment = await env.DB.prepare("""
        SELECT e.id, e.current_module_index, e.mastery_scores_json, e.job_readiness_score,
               c.modules_json, c.required_skills_json, c.job_title, s.name as student_name
        FROM enrollments e
        JOIN curricula c ON c.id = e.curriculum_id
        JOIN students s ON s.id = e.student_id WHERE e.id = ?
    """).bind(enrollment_id).first()

    if not enrollment:
        return json_response({"error": "Enrollment not found"}, 404)

    modules = json.loads(enrollment.modules_json or "[]")
    mastery = json.loads(enrollment.mastery_scores_json or "{}")
    required_skills = json.loads(enrollment.required_skills_json or "[]")

    return json_response({
        "student": enrollment.student_name,
        "job_title": enrollment.job_title,
        "job_readiness_score": enrollment.job_readiness_score,
        "modules": [
            {
                "index": i, "topic": m.get("topic", ""),
                "status": ("complete" if i < enrollment.current_module_index else
                           "current" if i == enrollment.current_module_index else "locked"),
                "mastery": mastery.get(m.get("topic", ""), 0),
                "difficulty": m.get("difficulty"),
            }
            for i, m in enumerate(modules)
        ],
        "mastery_by_skill": mastery,
        "required_skills": required_skills,
    })
