"""Validate the static public site and its local dependencies without network access."""

from __future__ import annotations

import argparse
import html
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
PORTAL = ROOT / "portal"
DIAGRAMS = ("architecture", "agentic", "quality", "fleet", "benchmark", "industrial")
SECTIONS = {
    "accueil",
    "architecture",
    "ia",
    "qualite",
    "deploiement",
    "couverture",
    "industrialisation",
    "demonstration",
}
ALLOWED = {"index.html", "evidence.json", ".nojekyll", "assets/style.css", "assets/app.js"} | {
    f"diagrams/{name}.{ext}" for name in DIAGRAMS for ext in ("mmd", "svg")
}


class SiteParser(HTMLParser):
    """Record identifiers and static asset references for contract checks."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: list[str] = []
        self.links: list[str] = []
        self.repo_paths: list[str] = []
        self.images: list[str] = []
        self.statuses: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if attributes.get("id"):
            self.ids.append(str(attributes["id"]))
        for key in ("href", "src"):
            if attributes.get(key):
                self.links.append(str(attributes[key]))
        if tag == "img":
            if not attributes.get("alt"):
                raise ValueError("Image without alt text")
            self.images.append(urlsplit(str(attributes.get("src"))).path)
        if attributes.get("data-repo-path"):
            self.repo_paths.append(str(attributes["data-repo-path"]))
        if tag == "tr" and attributes.get("data-status"):
            self.statuses.append(str(attributes["data-status"]))


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def validate_static() -> None:
    """Reject unexpected published files, broken links and inconsistent evidence."""
    paths = list(PORTAL.rglob("*"))
    require(not any(path.is_symlink() for path in paths), "Symlinks prohibited in portal")
    actual = {path.relative_to(PORTAL).as_posix() for path in paths if path.is_file()}
    require(actual == ALLOWED, f"Unexpected or missing portal assets: {actual ^ ALLOWED}")
    markup = (PORTAL / "index.html").read_text(encoding="utf-8")
    parser = SiteParser()
    parser.feed(markup)
    require(len(parser.ids) == len(set(parser.ids)), "Duplicate HTML identifiers")
    require(SECTIONS <= set(parser.ids), "Missing portal sections")
    require(set(parser.statuses) == {"done", "partial", "future"}, "Missing coverage categories")
    for link in parser.links:
        target = urlsplit(link)
        require(not target.scheme and not target.netloc, f"Nonlocal resource: {link}")
        if target.path:
            path = PORTAL / target.path
            require(path.resolve().is_relative_to(PORTAL), f"Resource escapes portal: {link}")
            require(path.is_file(), f"Missing asset: {link}")
        if target.fragment:
            require(target.fragment in parser.ids, f"Broken anchor: {link}")
    for path in parser.repo_paths:
        target_path = ROOT / path
        require(target_path.resolve().is_relative_to(ROOT), f"Invalid source path: {path}")
        require(target_path.exists(), f"Missing repository source: {path}")
    require(set(parser.images) == {f"diagrams/{name}.svg" for name in DIAGRAMS}, "Missing diagrams")
    for name in DIAGRAMS:
        source = (PORTAL / "diagrams" / f"{name}.mmd").read_text(encoding="utf-8")
        require(html.escape(source) in markup, f"Mermaid source mismatch: {name}")
        svg = ET.parse(PORTAL / "diagrams" / f"{name}.svg").getroot()
        require(svg.tag.endswith("}svg") and bool(svg.get("viewBox")), f"Invalid SVG: {name}")
        for element in svg.iter():
            tag = element.tag.rsplit("}", 1)[-1]
            require(tag not in {"script", "foreignObject", "iframe"}, f"Active SVG content: {name}")
            for key, value in element.attrib.items():
                require(not key.rsplit("}", 1)[-1].lower().startswith("on"), "SVG event handler")
                if key.rsplit("}", 1)[-1] == "href":
                    require(value.startswith("#"), "External SVG reference")
    evidence = json.loads((PORTAL / "evidence.json").read_text(encoding="utf-8"))
    require(evidence["unit_tests"] >= 118, "Missing R04 baseline")
    require(evidence["checks_passed"] == evidence["checks_total"] == 22, "Incomplete R04 evidence")
    require(evidence["e2e_passed"] == 2, "Incomplete E2E evidence")
    require(
        evidence["benchmark"]["after"] == evidence["benchmark"]["total"] == 5, "Benchmark evidence"
    )
    require(evidence["benchmark"]["remote_langsmith"] == "not_run", "Invalid cloud claim")
    require(set(evidence["scenarios"]) == {"mqtt", "opcua"}, "Missing scenarios")
    for scenario in evidence["scenarios"].values():
        require(scenario["actions_enabled"] is False, "OT action not disabled")
        require(scenario["machines"] == scenario["fleet_nodes"] == 3, "Invalid fleet evidence")
    for value in ("118", "22/22", "2/2", "5/5", "66 %", evidence["date"]):
        require(value in markup, f"Missing evidence in presentation: {value}")
    # No private documents, credentials, or live industrial data may be included in the public site.
    for path in sorted(actual):
        if path.endswith((".html", ".json", ".mmd", ".js", ".css")):
            text = (PORTAL / path).read_text(encoding="utf-8").casefold()
            require(
                not any(
                    item in text
                    for item in (
                        "docs/private",
                        "/home/fred",
                        "entretien",
                        "langsmith_api_key",
                        "doc_fred",
                    )
                ),
                f"Private content detected: {path}",
            )
    print(
        f"[OK] {len(actual)} assets publics ; {len(DIAGRAMS)} Mermaid/SVG ; ancres et preuves cohérentes",
        flush=True,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--static-only", action="store_true")
    args = parser.parse_args()
    if args.static_only:
        validate_static()
        return 0
    report = ROOT / "reports/R05"
    report.mkdir(parents=True, exist_ok=True)
    checks: dict[str, int] = {}
    commands = {
        "static": [sys.executable, __file__, "--static-only"],
        "ruff": [
            sys.executable,
            "-m",
            "ruff",
            "check",
            "src",
            "tests",
            "scripts/validate_portal.py",
        ],
        "format": [
            sys.executable,
            "-m",
            "ruff",
            "format",
            "--check",
            "src",
            "tests",
            "scripts/validate_portal.py",
        ],
        "pytest": [sys.executable, "-m", "pytest", "-q", "--junitxml=reports/R05/junit.xml"],
    }
    import os

    env = {**os.environ, "LANGSMITH_TRACING": "false", "LANGCHAIN_TRACING_V2": "false"}
    try:
        for name, command in commands.items():
            print(f"[TEST] {name}", flush=True)
            result = subprocess.run(
                command, cwd=ROOT, env=env, capture_output=True, text=True, timeout=300
            )
            checks[name] = result.returncode
            (report / f"{name}.log").write_text(result.stdout + result.stderr, encoding="utf-8")
            print(f"[{result.returncode}] {name}", flush=True)
            if result.returncode:
                print((result.stdout + result.stderr)[-5000:], flush=True)
        suites = ET.parse(report / "junit.xml").getroot()
        suites = [suites] if suites.tag == "testsuite" else list(suites.findall("testsuite"))
        passed = sum(
            int(s.get("tests", "0"))
            - int(s.get("failures", "0"))
            - int(s.get("errors", "0"))
            - int(s.get("skipped", "0"))
            for s in suites
        )
        checks["baseline-count"] = int(passed < 124)
    except (OSError, ValueError, ET.ParseError, subprocess.TimeoutExpired) as exc:
        print(f"[ERREUR] {exc}", flush=True)
        checks["execution"] = 1
        passed = 0
    summary = {
        "checks": checks,
        "tests_passed": passed,
        "minimum": 124,
        "browser_manual_review": "not_run",
        "docker_retested": False,
        "github_pages_deployed": False,
    }
    (report / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"[INFO] Rapports : {report}", flush=True)
    return int(any(checks.values()))


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, ET.ParseError) as exc:
        print(f"[ERREUR] {exc}", file=sys.stderr)
        raise SystemExit(1)
