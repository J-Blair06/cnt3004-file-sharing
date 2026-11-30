# predict.py
import json
import os
import re
import urllib.error
import urllib.request


def build_prompt(direction, filename, size_bytes, host, active_clients=1, recent_rate_mbs=None):
    size_mib = size_bytes / (1024 * 1024)
    baseline_note = (
        f"Recent measured throughput on this link: {recent_rate_mbs:.2f} MiB/s."
        if recent_rate_mbs and recent_rate_mbs > 0
        else "Typical observed GCP e2-micro (us-east1-c) throughput is ~8.5 MiB/s upload and ~11.5 MiB/s download for a single client, scaling down under concurrent client contention."
    )
    return (
        "You are estimating network file transfer time over a raw TCP socket (64 KB chunks) "
        f"to a Google Compute Engine e2-micro server ({host}:5001).\n"
        f"- Direction: {direction}\n"
        f"- File: {filename}\n"
        f"- Size: {size_bytes} bytes ({size_mib:.3f} MiB)\n"
        f"- Concurrent active clients: {active_clients}\n"
        f"- Context: {baseline_note}\n\n"
        "Respond with ONLY valid JSON in this exact format:\n"
        '{"predicted_seconds": <float>, "predicted_rate_mbs": <float>, "reasoning": "<one short sentence>"}'
    )


def call_llm(prompt):
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    openai_key = os.environ.get("OPENAI_API_KEY", "").strip()

    if gemini_key:
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"gemini-2.5-flash:generateContent?key={gemini_key}"
        )
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2},
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["candidates"][0]["content"]["parts"][0]["text"]

    if openai_key:
        url = "https://api.openai.com/v1/chat/completions"
        payload = {
            "model": "gpt-4o-mini",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.2,
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {openai_key}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"]

    raise RuntimeError(
        "No LLM API key found. Set GEMINI_API_KEY or OPENAI_API_KEY in your environment."
    )


def parse_prediction(raw_text):
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.DOTALL).strip()

    try:
        parsed = json.loads(cleaned)
        return {
            "predicted_seconds": float(parsed["predicted_seconds"]),
            "predicted_rate_mbs": float(parsed["predicted_rate_mbs"]),
            "reasoning": str(parsed.get("reasoning", "")).strip(),
        }
    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
        match = re.search(r"(\d+(?:\.\d+)?)", cleaned)
        if not match:
            raise ValueError(f"Could not parse numeric prediction from LLM response: {raw_text}")
        return {
            "predicted_seconds": float(match.group(1)),
            "predicted_rate_mbs": 0.0,
            "reasoning": cleaned,
        }


def get_prediction(direction, filename, size_bytes, host, active_clients=1, recent_rate_mbs=None):
    prompt = build_prompt(
        direction=direction,
        filename=filename,
        size_bytes=size_bytes,
        host=host,
        active_clients=active_clients,
        recent_rate_mbs=recent_rate_mbs,
    )
    raw_reply = call_llm(prompt)
    return parse_prediction(raw_reply)


if __name__ == "__main__":
    # Standalone smoke test with synthetic parameters
    sample = get_prediction("upload", "test_25mb.bin", 25 * 1024 * 1024, "35.229.94.216", 1)
    print("Standalone prediction result:", sample)