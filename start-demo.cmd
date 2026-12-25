@echo off
rem Starts the local EspoCRM and the agent, then open http://localhost:17860
cd /d "%~dp0"
set SSLKEYLOGFILE=
if not defined ESPO_PASSWORD set ESPO_PASSWORD=local-dev-only
docker compose up -d
echo Open http://localhost:17860 in Chrome. Close this window to stop the agent.
.venv\Scripts\python main.py
