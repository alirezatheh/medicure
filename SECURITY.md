# Security Policy

---

## Reporting a Vulnerability
If you discover a security vulnerability in `medicure`, please report it privately via the **Security** tab on `alirezatheh/medicure` or by emailing `alirezatheh@gmail.com`.

---

## Security Practices
- `medicure` passes all `mkvmerge` arguments as explicit argument vectors via `subprocess.run(..., shell=False)` and never interpolates paths, titles, or flags into shell commands.
- TMDB API keys are stored locally in the user's configuration directory and sent over HTTPS via `httpx`.
