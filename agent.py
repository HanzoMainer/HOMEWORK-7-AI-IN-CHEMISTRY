import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.tools import tool
from langchain_openai import ChatOpenAI

from chemistry import audit_molecules_json

ROOT = Path(__file__).resolve().parent
SKILLS_DIR = ROOT / "skills"
LOG_ROOT = ROOT / "logs"


def make_logger(label: str) -> tuple[httpx.Client, Path]:
    log_dir = LOG_ROOT / f"{label}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    log_dir.mkdir(parents=True, exist_ok=True)
    counter = {"n": 0}

    def log_request(request: httpx.Request) -> None:
        if request.method != "POST" or not request.url.path.endswith("/chat/completions"):
            return
        counter["n"] += 1
        raw = request.content.decode("utf-8", errors="replace") if request.content else ""
        try:
            body: Any = json.loads(raw) if raw else None
        except json.JSONDecodeError:
            body = raw
        out = log_dir / f"{counter['n']:02d}_chat_completions.json"
        out.write_text(json.dumps({"method": request.method, "url": str(request.url), "body": body}, ensure_ascii=False, indent=2), encoding="utf-8")

    client = httpx.Client(event_hooks={"request": [log_request]}, timeout=120.0)
    return client, log_dir


def create_audit_tool():
    @tool
    def audit_molecules(smiles_list: list[str]) -> str:
        """Validate a list of SMILES with RDKit, calculate descriptors and find duplicates by InChIKey."""
        return audit_molecules_json(smiles_list)
    return audit_molecules


def create_skill_tools():
    @tool
    def list_skills() -> str:
        """List available skills by name and description."""
        lines = []
        for path in sorted(SKILLS_DIR.glob("*/SKILL.md")):
            content = path.read_text(encoding="utf-8")
            description = ""
            for line in content.splitlines():
                if line.startswith("description:"):
                    description = line.split(":", 1)[1].strip()
                    break
            lines.append(f"- {path.parent.name}: {description}")
        return "\n".join(lines) or "No skills available"

    @tool
    def load_skill(name: str) -> str:
        """Load the full SKILL.md text for a skill by folder name."""
        path = SKILLS_DIR / name / "SKILL.md"
        if not path.is_file() or path.parent.parent != SKILLS_DIR:
            return f"Skill not found: {name}"
        return path.read_text(encoding="utf-8")

    return [list_skills, load_skill]


def build_agent(use_skill: bool, log_label: str):
    load_dotenv(ROOT / ".env")
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is missing. Copy .env.example to .env and add your key.")

    base_url = os.getenv("OPENAI_API_BASE", "https://api.proxyapi.ru/v1")
    model_name = os.getenv("MODEL_NAME", "moonshotai/kimi-k2.5")
    http_client, log_dir = make_logger(log_label)

    llm = ChatOpenAI(
        model=model_name,
        api_key=api_key,
        base_url=base_url,
        temperature=0,
        http_client=http_client,
    )

    audit_tool = create_audit_tool()
    if use_skill:
        tools = create_skill_tools() + [audit_tool]
        system_prompt = (
            "You are a cautious molecular structure audit agent. "
            "Before auditing, call list_skills and load the molecular-audit skill. "
            "Follow its procedure, then call audit_molecules with the complete input list. "
            "Use RDKit tool output as the source of truth. Do not invent chemical facts. "
            "Return a concise report and clearly state that this is not a safety or toxicity assessment."
        )
    else:
        tools = [audit_tool]
        system_prompt = (
            "You are a cautious molecular structure audit agent. "
            "Use the audit_molecules tool for the complete input list. "
            "Use RDKit tool output as the source of truth and do not invent chemical facts. "
            "Return a concise report with counts and duplicate groups. "
            "State that this is not a safety or toxicity assessment."
        )

    return create_agent(llm, tools=tools, system_prompt=system_prompt), log_dir


def run_agent(smiles_list: list[str], use_skill: bool, label: str) -> dict[str, Any]:
    agent, log_dir = build_agent(use_skill=use_skill, log_label=label)
    result = agent.invoke({"messages": [{"role": "user", "content": "Audit these SMILES strings:\n" + "\n".join(smiles_list)}]})

    tool_result = None
    tool_calls = []
    skill_loaded = False
    prompt_tokens = 0
    completion_tokens = 0
    usage_available = False
    final_text = ""

    for message in result.get("messages", []):
        message_type = getattr(message, "type", "")
        name = getattr(message, "name", "")
        if message_type == "tool":
            if name == "audit_molecules":
                tool_result = message.content
            if name in ("list_skills", "load_skill", "audit_molecules"):
                tool_calls.append(name)
            if name == "load_skill" and "# Molecular Structure Audit" in str(message.content):
                skill_loaded = True
        if message_type == "ai" and getattr(message, "content", None):
            final_text = str(message.content)
            usage = getattr(message, "usage_metadata", None) or {}
            if usage:
                usage_available = True
                prompt_tokens += int(usage.get("input_tokens", 0))
                completion_tokens += int(usage.get("output_tokens", 0))

    parsed_tool_result = None
    if tool_result:
        try:
            parsed_tool_result = json.loads(tool_result)
        except (json.JSONDecodeError, TypeError):
            parsed_tool_result = None

    return {
        "label": label,
        "use_skill": use_skill,
        "skill_loaded": skill_loaded,
        "tool_calls": tool_calls,
        "tool_result": parsed_tool_result,
        "final_text": final_text,
        "prompt_tokens_reported": prompt_tokens if usage_available else None,
        "completion_tokens_reported": completion_tokens if usage_available else None,
        "usage_available": usage_available,
        "log_dir": str(log_dir),
    }
