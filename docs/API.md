# API guide

Run the app first. [Swagger UI](http://127.0.0.1:8000/docs), [OpenAPI JSON](http://127.0.0.1:8000/openapi.json) and [the bundled schema](openapi.json) describe the routes. The default FastAPI Swagger page needs its external JavaScript and CSS. Use the bundled schema offline.

Authenticate once and keep the **rf** cookie. All POST, PUT, PATCH and DELETE requests from the client require the header **X-ReelForge** with value **1**. Use same-origin requests. The provider webhook uses its own signature. API clients can use a cookie-preserving HTTP session. When trying writes in Swagger, include X-ReelForge in your client or use the example below. Responses usually contain a detail field for errors. A validation error supplies a list of fields. A 409 means an upload offset or edit revision changed.

## Minimal local client

Run against a local instance only. This creates a new test workspace, uploads an included file in chunks and renders its first highlight. Project state also streams from GET /api/events. Keep IDs and media links private.

```python
from pathlib import Path
import httpx, time

base = "http://127.0.0.1:8000"
client = httpx.Client(base_url=base+"/api/", headers={"X-ReelForge": "1"}, timeout=120)
def post(path, data=None):
    return client.post(path, json=data or {}).raise_for_status().json()

def wait(job_id):
    while True:
        state = client.get("state").raise_for_status().json()
        job = next(item for item in state["jobs"] if item["id"] == job_id)
        print(job["stage"], job["progress"])
        if job["state"] == "done":
            return job
        if job["state"] in ("failed", "cancelled"):
            raise RuntimeError(job["error"] or job["state"])
        time.sleep(2)

post("local")
path = Path("backend/samples/0.mp4")
record = post("uploads", {"filename": path.name, "size": path.stat().st_size,
          "fingerprint": "example-001", "duration": 15, "ratio": "9:16", "lang": "en"})
pid = record["pid"]
offset = record["offset"]
with path.open("rb") as file:
    file.seek(offset)
    while chunk := file.read(4 * 1024**2):
        result = client.put(f"uploads/{pid}?offset={offset}", content=chunk)
        offset = result.raise_for_status().json()["offset"]
wait(post(f"uploads/{pid}/complete")["job"])
project = client.get(f"projects/{pid}").raise_for_status().json()
cid = project["clips"][0]["id"]
job = wait(post("render", {"ids": [cid], "resolution": 1080, "fps": 30})[0])
with client.stream("GET", base+job["url"]) as response:
    response.raise_for_status()
    with open("example-reel.mp4", "wb") as output:
        for chunk in response.iter_bytes():
            output.write(chunk)
```

## Route index

All routes in the table use the /api prefix.

| Method and resource | Contract |
| --- | --- |
| GET /config, /state, /events | Public capabilities, authenticated workspace, job updates. State accepts offset and limit for projects. |
| POST /local, /auth/{action}, /confirm/{kind}, /logout | Local guest, register/login/forgot/resend, verify/reset token, remove session |
| GET /google, /google/callback | Start OAuth and handle a state-checked response |
| PATCH or DELETE /me | Update profile/preferences or delete own account |
| POST /uploads, PUT /uploads/{pid}, POST /uploads/{pid}/complete | File declaration, ordered bytes with offset query and content length, then queue work. Each PUT is at most 8 MiB. |
| POST /samples/{n}, /import | Process sample 0–3 or import a direct HTTPS file. Import expects a JSON object with url and x containing the options. |
| GET, PATCH, DELETE /projects/{pid} | Metadata, source and preview URLs, reel list, rename or cascade deletion |
| POST /projects/{pid}/generate | Reanalyze with new options, retaining previous reels |
| GET, PUT, DELETE /clips/{cid} | Fetch transcript, waveform and timeline. PUT the complete edit object with revision. Save the returned revision before the next edit. |
| POST /clips/{cid}/preview, /copy, /translate | Render the saved proof, request platform copy with platform and variant query parameters, or translate saved cues using a target language code |
| GET /clips/{cid}/captions/{fmt} | Timings mapped to the edited sequence. Use srt or vtt. |
| POST /render, /jobs/{j}/{action} | Submit one to thirty saved clip IDs, cancel or retry a job |
| GET /file/{pid}/{f}, /archive | Use server-returned signed URLs with owner cookie. Append &download=true to save. Archive accepts optional pid. |
| POST /assets/{kind}, DELETE /assets/{id} | Multipart file under field file, kind image, video, music or font. Delete by ID. |
| POST /kits, DELETE /kits/{id} | Create, update with query i, or delete kit |
| POST /billing/plan/{plan}, /billing/webhook | Local ledger or hosted subscription. HMAC-verified provider events. |
| POST /support, /notices | Open ticket or mark current notifications read |
| GET /admin, POST /admin/{action} | Admin-only inspection, suspend, plan, stop, pause, cleanup or reply |

Time values in a timeline are in seconds. Parts and cues reference original media times. Crop keys and text overlay bounds reference edited output times. Empty source means the uploaded video. Inserts use a media asset ID. Never send server file paths.
