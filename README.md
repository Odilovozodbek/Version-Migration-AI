# Version Migration AI

Universal web workspace for analyzing software projects before upgrading them to newer platform versions.

## MVP status
This first MVP safely inspects ZIP archives and detects project ecosystems and version clues. It creates a migration assessment; it does **not** yet rewrite project files or claim a successful migration. Platform-specific migration adapters will be added incrementally, beginning with Unity.

## Supported detection
- Unity (Editor version, package manifest)
- Unreal Engine (.uproject)
- Android / Gradle
- Python
- .NET

## Run locally
```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```
Open http://127.0.0.1:8000

## Safety
- ZIP only, upload size limited to 100 MB.
- Archive paths are checked against traversal.
- Extracted size and file count are bounded.
- Uploaded project code and build scripts are never executed.
- Original uploaded archive is retained separately from the analysis workspace.

## Roadmap
1. Platform-specific migration plans and compatibility rules.
2. Unity migration adapter with dry-run diffs and backup/rollback.
3. Optional AI-assisted explanation and patch proposals.
4. Sandboxed build/test runners and downloadable migrated copies.

Never upload secrets, signing keys, credentials, or private production data.
