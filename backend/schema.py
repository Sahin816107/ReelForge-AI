"""Expose middleware requirements and the streaming binary request in Swagger."""

from fastapi.openapi.utils import get_openapi


def attach_docs(app):
    def schema():
        if app.openapi_schema:
            return app.openapi_schema
        spec = get_openapi(
            title=app.title,
            version=app.version,
            routes=app.routes,
            description="Use the browser session cookie. In local mode, first POST /api/local. Keep X-ReelForge set to 1 on writes.",
        )
        for path, methods in spec["paths"].items():
            for method, operation in methods.items():
                if (
                    method in ("put", "patch", "post", "delete")
                    and path != "/api/billing/webhook"
                ):
                    operation.setdefault("parameters", []).append(
                        {
                            "name": "X-ReelForge",
                            "in": "header",
                            "required": True,
                            "schema": {"type": "string", "default": "1", "enum": ["1"]},
                        }
                    )
        spec["paths"]["/api/uploads/{pid}"]["put"]["requestBody"] = {
            "required": True,
            "content": {
                "application/octet-stream": {
                    "schema": {"type": "string", "format": "binary"}
                }
            },
        }
        app.openapi_schema = spec
        return spec

    app.openapi = schema
