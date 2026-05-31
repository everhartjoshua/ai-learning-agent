from js import Response
import json

async def on_fetch(request, env):
    url = request.url
    method = request.method

    if url.endswith("/") and method == "GET":
        data = {"name": "learning-agent-api", "version": "0.1.0"}
        return Response.new(
            json.dumps(data),
            {"status": 200, "headers": {"Content-Type": "application/json"}}
        )

    if "/health" in url and method == "GET":
        data = {"status": "ok", "service": "learning-agent-api"}
        return Response.new(
            json.dumps(data),
            {"status": 200, "headers": {"Content-Type": "application/json"}}
        )

    return Response.new(
        json.dumps({"error": "not found"}),
        {"status": 404, "headers": {"Content-Type": "application/json"}}
    )