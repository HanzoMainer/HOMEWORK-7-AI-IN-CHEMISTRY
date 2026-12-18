import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
LOG_ROOT = ROOT / "logs"

try:
    import tiktoken

    try:
        ENCODING = tiktoken.encoding_for_model("gpt-4o")
        TOKEN_METHOD = "tiktoken (cl100k/o200k mapping where available; estimate for Kimi)"
    except KeyError:
        ENCODING = tiktoken.get_encoding("cl100k_base")
        TOKEN_METHOD = "tiktoken cl100k_base estimate"
except ImportError:
    ENCODING = None
    TOKEN_METHOD = "rough estimate: characters / 4 (install tiktoken for a better estimate)"


def as_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def token_count(value: Any) -> int:
    text = as_text(value)
    if ENCODING is not None:
        return len(ENCODING.encode(text))
    return round(len(text) / 4)


def analyze_request(path: Path) -> dict[str, Any]:
    saved = json.loads(path.read_text(encoding="utf-8"))
    body = saved.get("body") or {}
    messages = body.get("messages") or []
    tools = body.get("tools") or []

    system_text = "\n".join(as_text(m.get("content")) for m in messages if m.get("role") == "system")
    user_text = "\n".join(as_text(m.get("content")) for m in messages if m.get("role") == "user")
    skill_texts = [
        as_text(m.get("content"))
        for m in messages
        if "# Molecular Structure Audit" in as_text(m.get("content"))
    ]
    skill_text = "\n".join(skill_texts)
    tool_schema_text = json.dumps(tools, ensure_ascii=False, separators=(",", ":"))
    all_messages_text = json.dumps(messages, ensure_ascii=False, separators=(",", ":"))

    return {
        "file": str(path.relative_to(ROOT)),
        "request_body_chars": len(json.dumps(body, ensure_ascii=False)),
        "messages_chars": len(all_messages_text),
        "system_prompt_chars": len(system_text),
        "user_prompt_chars": len(user_text),
        "tool_schema_chars": len(tool_schema_text),
        "skill_chars": len(skill_text),
        "request_body_tokens_est": token_count(body),
        "messages_tokens_est": token_count(messages),
        "tool_schema_tokens_est": token_count(tools),
        "skill_tokens_est": token_count(skill_text),
        "has_skill_text": bool(skill_text),
        "tool_count": len(tools),
        "message_count": len(messages),
    }


def main():
    files = sorted(LOG_ROOT.glob("*/*.json"))
    if not files:
        print("No request logs found. Run python run_experiment.py first.")
        return

    rows = [analyze_request(path) for path in files]
    output = ROOT / "request_length_report.json"
    output.write_text(json.dumps({"token_method": TOKEN_METHOD, "requests": rows}, ensure_ascii=False, indent=2), encoding="utf-8")

    print("Token method:", TOKEN_METHOD)
    print("These token counts are local estimates; provider-reported prompt_tokens in experiment_results.json are preferred when available.\n")
    for row in rows:
        print(row["file"])
        print(
            f"  body={row['request_body_chars']} chars / ~{row['request_body_tokens_est']} tokens; "
            f"tools={row['tool_schema_chars']} chars / ~{row['tool_schema_tokens_est']} tokens; "
            f"skill={row['skill_chars']} chars / ~{row['skill_tokens_est']} tokens; "
            f"skill_in_request={row['has_skill_text']}"
        )
    print("\nSaved:", output)


if __name__ == "__main__":
    main()
