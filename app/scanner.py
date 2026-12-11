from pathlib import Path
import json
import re

SKIP_DIRS = {".git", "Library", "Temp", "obj", "bin", "node_modules", ".venv", "venv"}
MAX_FILES = 12000
MAX_TEXT_BYTES = 1_500_000

def _text(path: Path) -> str:
    try:
        if path.stat().st_size > MAX_TEXT_BYTES:
            return ""
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""

def analyze_project(root: Path) -> dict:
    found = []
    for path in root.rglob("*"):
        if any(part in SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        if path.is_file():
            found.append(path)
            if len(found) >= MAX_FILES:
                break

    rel = [p.relative_to(root).as_posix() for p in found]
    lower = [p.lower() for p in rel]
    platforms, versions, recommendations = [], [], []

    # Unity
    unity_version = next((p for p in found if p.as_posix().endswith("ProjectSettings/ProjectVersion.txt")), None)
    unity_manifest = next((p for p in found if p.as_posix().endswith("Packages/manifest.json")), None)
    if unity_version or unity_manifest:
        platforms.append("Unity")
        if unity_version:
            match = re.search(r"m_EditorVersion:\s*(\S+)", _text(unity_version))
            if match:
                versions.append({"platform": "Unity Editor", "version": match.group(1), "file": unity_version.relative_to(root).as_posix()})
        if unity_manifest:
            try:
                manifest = json.loads(_text(unity_manifest))
                versions.append({"platform": "Unity packages", "version": f"{len(manifest.get('dependencies', {}))} dependencies listed", "file": unity_manifest.relative_to(root).as_posix()})
            except json.JSONDecodeError:
                recommendations.append("Packages/manifest.json JSON formatini tekshiring.")
        recommendations += [
            "ProjectSettings/ProjectVersion.txt orqali Editor versiyasini tasdiqlang.",
            "Packages/manifest.json va packages-lock.json paketlarini maqsadli Editor bilan solishtiring.",
            "Render Pipeline, Input System, shaderlar, serialization va deprecated API'larni tekshiring.",
            "Migratsiyani original loyiha nusxasida bajaring; sahnalar va prefablarni alohida tekshiring."
        ]

    # Unreal
    uproject = next((p for p in found if p.suffix.lower() == ".uproject"), None)
    if uproject:
        platforms.append("Unreal Engine")
        try:
            data = json.loads(_text(uproject))
            assoc = data.get("EngineAssociation")
            if assoc:
                versions.append({"platform": "Unreal Engine", "version": str(assoc), "file": uproject.relative_to(root).as_posix()})
        except json.JSONDecodeError:
            recommendations.append(".uproject JSON faylini tekshiring.")
        recommendations += ["EngineAssociation va plugin versiyalarini tekshiring.", "C++ modullar, Blueprint va assetlarni yangi Editor nusxasida sinang."]

    # Android / Gradle
    if any(p.endswith(("gradle-wrapper.properties", "build.gradle", "build.gradle.kts")) for p in lower):
        platforms.append("Android / Gradle")
        wrapper = next((p for p in found if p.name == "gradle-wrapper.properties"), None)
        if wrapper:
            match = re.search(r"gradle-([0-9][^/\s]+)-", _text(wrapper))
            if match:
                versions.append({"platform": "Gradle", "version": match.group(1), "file": wrapper.relative_to(root).as_posix()})
        recommendations += ["Gradle Wrapper, Android Gradle Plugin va JDK versiyalarini birgalikda tekshiring.", "compileSdk, targetSdk, manifest va dependency mosligini tekshiring."]

    # Python
    pyproject = next((p for p in found if p.name == "pyproject.toml"), None)
    if pyproject or any(Path(p).name.lower() in {"requirements.txt", "setup.py", "pyproject.toml"} for p in rel):
        platforms.append("Python")
        if pyproject:
            match = re.search(r'requires-python\s*=\s*["\']([^"\']+)', _text(pyproject))
            if match:
                versions.append({"platform": "Python", "version": match.group(1), "file": pyproject.relative_to(root).as_posix()})
        recommendations += ["Python runtime va dependency versiyalarini aniqlang.", "Eskirgan API'lar va paket mosligini test muhitida tekshiring."]

    # .NET
    project_file = next((p for p in found if p.suffix.lower() in {".csproj", ".fsproj"}), None)
    if project_file:
        platforms.append(".NET")
        match = re.search(r"<TargetFrameworks?>(.*?)</TargetFrameworks?>", _text(project_file), re.I)
        if match:
            versions.append({"platform": ".NET", "version": match.group(1).strip(), "file": project_file.relative_to(root).as_posix()})
        recommendations += ["TargetFramework va NuGet paketlarining qo‘llab-quvvatlanishini tekshiring.", "Breaking changes, deprecated API va testlarni yangi SDK bilan tekshiring."]

    if not platforms:
        platforms = ["Aniqlanmadi"]
        recommendations = ["Tanish loyiha belgisi topilmadi. Platformani qo‘lda tanlash uchun loyiha tuzilmasini ko‘rib chiqing."]

    return {
        "project_types": list(dict.fromkeys(platforms)),
        "detected_versions": versions,
        "file_count": len(found),
        "file_scan_limit_reached": len(found) >= MAX_FILES,
        "recommendations": list(dict.fromkeys(recommendations)),
        "warnings": [
            "Bu statik tahlil; to‘liq migratsiya yoki build muvaffaqiyatini kafolatlamaydi.",
            "Yuklangan kod, pluginlar va build skriptlari ishga tushirilmadi.",
            "Maqsadli versiyaga mos avtomatik patch hozircha qo‘llanmaydi."
        ]
    }
