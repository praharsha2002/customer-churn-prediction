"""Write requirements-app.txt: only the libraries the app needs, pinned to the versions installed here.

Run from the project folder (in the churn environment):  python scripts/write_app_requirements.py
Docker and GitHub Actions install from this file. The exact scikit-learn version matters:
the saved model (churn_model.joblib) must be loaded by the same version that trained it.
"""
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

PACKAGES = ["fastapi", "uvicorn", "pydantic", "pandas", "numpy", "scikit-learn", "joblib",
            "shap", "anthropic", "python-dotenv", "httpx", "pytest"]

lines = []
for name in PACKAGES:
    try:
        lines.append(f"{name}=={version(name)}")
    except PackageNotFoundError:
        raise SystemExit(f"{name} is not installed. Run: pip install {name}")

target = Path(__file__).resolve().parents[1] / "requirements-app.txt"
target.write_text("\n".join(lines) + "\n")
print(f"Wrote {len(lines)} pinned packages to {target.name}:")
print("\n".join(lines))
