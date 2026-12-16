# SMART TEACHER HUB project guidance

- Keep all user-facing product copy in clear Mongolian Cyrillic.
- Keep authorization checks in `server.py`; never rely on hidden UI controls for access control.
- Use SQLite through the shared `connect()` context manager so each connection is closed.
- Keep the default AI path in clearly labeled demo mode; do not claim external model generation.
- Do not add student-identifying demo data or expose secrets in browser code.
- Run `python -m unittest discover -s tests -v` after workflow or permission changes.
