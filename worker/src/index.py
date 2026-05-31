from js import Response
import json


def json_response(data, status=200):
    return Response.new(
        json.dumps(data),
        {"status": status, "headers": {"Content-Type": "application/json"}}
    )


async def on_fetch(request, env):
    url = request.url
    method = request.method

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
    modules = []
    required_skills = []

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