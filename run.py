"""Convenience script to run both backend and frontend simultaneously."""

import subprocess
import sys
import time
import signal

processes = []


def cleanup(signum=None, frame=None):
    for p in processes:
        p.terminate()
    sys.exit(0)


signal.signal(signal.SIGINT, cleanup)
signal.signal(signal.SIGTERM, cleanup)

if __name__ == "__main__":
    # Start backend
    backend = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.app:app",
         "--host", "127.0.0.1", "--port", "8000", "--reload"],
    )
    processes.append(backend)
    time.sleep(2)  # Let the backend start

    # Start frontend (disable Streamlit's auto-open browser)
    frontend = subprocess.Popen(
        [sys.executable, "-m", "streamlit", "run", "frontend/app.py",
         "--server.port", "8501",
         "--server.address", "localhost",
         "--server.headless", "true"],
    )
    processes.append(frontend)

    print("\n" + "=" * 50)
    print("  Backend API:   http://localhost:8000/docs")
    print("  Frontend UI:   http://localhost:8501")
    print("  Press Ctrl+C to stop both services")
    print("=" * 50 + "\n")

    # Wait for either process to exit
    try:
        backend.wait()
    except KeyboardInterrupt:
        cleanup()
