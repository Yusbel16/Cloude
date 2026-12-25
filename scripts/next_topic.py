#!/usr/bin/env python3
"""Pick the next topic to produce and print a production brief as JSON.

Selection rules:
  1. Skip topics already in pipeline/state.json "posted" or "in_progress".
  2. Rotate pillars so two consecutive posts never share a pillar when avoidable.
  3. Within the eligible set keep calendar order.
  4. Skip topics whose caption is already on the Instagram account, even if state.json missed them.
  5. Stop with an error when every topic has been posted; never start repeating.
Usage:  python3 scripts/next_topic.py --live-captions /tmp/live.json  # JSON list of captions on the account
        python3 scripts/next_topic.py --id web-01                     # force a topic (manual use only)
"""
import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
TOPICS = ROOT / "content" / "topics.json"
STATE = ROOT / "pipeline" / "state.json"
DNA = ROOT / "brand" / "channel-dna.json"


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def first_line(caption):
    """First non-empty line of a caption, normalized, used to recognize an already published topic."""
    for line in (caption or "").splitlines():
        if line.strip():
            return " ".join(line.split()).casefold()
    return ""


def pick(topics, state, forced_id=None, live_captions=()):
    used = {p["topic_id"] for p in state.get("posted", [])}
    used |= {p["topic_id"] for p in state.get("in_progress", [])}
    live = {first_line(c) for c in live_captions}
    eligible = [t for t in topics if t["id"] not in used and first_line(t["caption"]) not in live]
    if forced_id:
        match = [t for t in topics if t["id"] == forced_id]
        if not match:
            sys.exit(f"unknown topic id {forced_id}")
        return match[0]
    if not eligible:
        sys.exit("every topic has already been posted: add new topics to content/topics.json, do not repeat one")
    last_pillar = state["posted"][-1]["pillar"] if state.get("posted") else None
    for t in eligible:
        if t["pillar"] != last_pillar:
            return t
    return eligible[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", dest="forced_id")
    ap.add_argument("--live-captions", help="JSON file: list of the captions currently on the Instagram account")
    args = ap.parse_args()
    if not args.forced_id and not args.live_captions:
        sys.exit("--live-captions is required: read the account's captions first (RUNBOOK step 1), so a topic is never repeated")
    live = load(args.live_captions) if args.live_captions else []
    if not args.forced_id and (not isinstance(live, list) or not live or not all(isinstance(c, str) for c in live)):
        sys.exit("--live-captions must be a non-empty JSON list of caption strings; stop and report")
    topics = load(TOPICS)["topics"]
    state = load(STATE)
    dna = load(DNA)
    topic = pick(topics, state, args.forced_id, live)
    brief = {
        "topic_id": topic["id"],
        "pillar": topic["pillar"],
        "title": topic["title"],
        "script_blocks": topic["script"],
        "narration_text": "\n".join(topic["script"]),
        "word_count": sum(len(l.split()) for l in topic["script"]),
        "caption": topic["caption"] + "\n\n" + " ".join(load(ROOT / "content" / "hashtags.json")["default"]),
        "video": dna["video"],
        "instagram": dna["instagram"],
    }
    print(json.dumps(brief, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
