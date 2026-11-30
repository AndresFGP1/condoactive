"""Punto de entrada: python run.py  →  http://localhost:5000"""
import os

from backend import create_app

app = create_app()

if __name__ == "__main__":
    puerto = int(os.environ.get("PORT", 5000))
    print(f"\n  CondoActive en http://localhost:{puerto}  (API en /api)\n")
    app.run(host="127.0.0.1", port=puerto, debug=os.environ.get("FLASK_DEBUG") == "1")
