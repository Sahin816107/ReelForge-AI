"""Create a local configuration, keeping existing settings and secrets intact."""

from pathlib import Path
import secrets, re, os

root = Path(__file__).resolve().parents[1]
file = root / ".env"
data = (file if file.is_file() else root / ".env.example").read_text(encoding="utf-8")
for key in ["SECRET_KEY", "POSTGRES_PASSWORD"]:
    if not re.search(r"^" + key + "=.+$", data, re.M):
        data = (
            re.sub(
                r"^" + key + "=$", key + "=" + secrets.token_hex(32), data, flags=re.M
            )
            if key + "=" in data
            else data + "\n" + key + "=" + secrets.token_hex(32) + "\n"
        )
file.write_text(data, encoding="utf-8")
if os.name != "nt":
    file.chmod(0o600)
print("Configuration ready. Do not share .env or storage.")
