import os
import yaml

from agents.coach_agent import CoachAgent
from agents.evaluator_agent import EvaluatorAgent
from agents.memory_agent import MemoryAgent
from orchestrator import Orchestrator


def list_scenes():
    """List all available scene YAML files."""
    scenes_dir = os.path.join(os.path.dirname(__file__), "scenes")
    if not os.path.isdir(scenes_dir):
        return []
    return [f.replace(".yaml", "") for f in sorted(os.listdir(scenes_dir)) if f.endswith(".yaml")]


def show_status(orchestrator, memory):
    """Print current learning status."""
    ctx = orchestrator.context
    print("\n=== Learning Status ===")
    print(f"  Scene:  {ctx.get('scene_id', '(none)')}")
    print(f"  Level:  {ctx.get('level', 'L1')}")
    print(f"  Step:   {ctx.get('current_step', '-')}")
    print(f"  Fails:  {ctx.get('consecutive_fail', 0)} consecutive")

    mastery = memory.mastery
    if mastery:
        print("\n  Mastery:")
        for category, items in mastery.items():
            for key, score in items.items():
                bar = "█" * int(score * 10) + "░" * (10 - int(score * 10))
                print(f"    {category}:{key}  [{bar}] {score:.2f}")

    mistakes = memory.mistake.get("error_type_counts", {})
    if mistakes:
        print("\n  Error Profile:")
        for tag, count in sorted(mistakes.items(), key=lambda x: -x[1]):
            print(f"    {tag}: {count}")

    total_events = 0
    events_path = os.path.join(memory.base_path, "learning_event.jsonl")
    if os.path.exists(events_path):
        with open(events_path, "r", encoding="utf-8") as f:
            total_events = sum(1 for _ in f)
    print(f"\n  Total Events: {total_events}")
    print("=======================\n")


def set_level(orchestrator, level: str):
    """Change the current level (L1-L4)."""
    level = level.upper()
    if level not in ("L1", "L2", "L3", "L4"):
        print("Invalid level. Use L1, L2, L3, or L4.")
        return
    orchestrator.context["level"] = level
    mode = "choice" if level == "L1" else "free"
    orchestrator.context["mode"] = mode
    print(f"Level set to {level} (mode: {mode})")


def main():
    coach = CoachAgent("Coach")
    evaluator = EvaluatorAgent("Evaluator")
    memory = MemoryAgent("Memory")

    orchestrator = Orchestrator(coach, evaluator, memory)

    # Show available scenes
    scenes = list_scenes()
    print(f"Available scenes: {', '.join(scenes)}")

    init_reply = orchestrator.load_scene("restaurant_l1")
    print(f"Tina: {init_reply}\n")

    while True:
        user_input = input("You: ").strip()
        if not user_input:
            continue

        if user_input.lower() in ("quit", "exit"):
            print("Goodbye! Keep practicing.")
            break

        # --- Slash commands ---
        if user_input.startswith("/"):
            parts = user_input.split(maxsplit=1)
            cmd = parts[0].lower()
            arg = parts[1].strip() if len(parts) > 1 else ""

            if cmd == "/scene":
                if arg:
                    try:
                        print(f"Tina: {orchestrator.load_scene(arg)}\n")
                    except FileNotFoundError:
                        print(f"Scene '{arg}' not found. Available: {', '.join(scenes)}")
                else:
                    print(f"Available scenes: {', '.join(scenes)}")
                continue

            elif cmd == "/scenes":
                print(f"Available scenes: {', '.join(scenes)}")
                continue

            elif cmd == "/status":
                show_status(orchestrator, memory)
                continue

            elif cmd == "/level":
                if arg:
                    set_level(orchestrator, arg)
                else:
                    print(f"Current level: {orchestrator.context.get('level', 'L1')}")
                    print("Usage: /level L1|L2|L3|L4")
                continue

            elif cmd == "/help":
                print("Commands:")
                print("  /scene [name]  - Switch or list scenes")
                print("  /scenes        - List all available scenes")
                print("  /status        - View learning progress")
                print("  /level [L1-L4] - Change difficulty level")
                print("  /help          - Show this help")
                print("  quit / exit    - Exit")
                continue

            else:
                print(f"Unknown command: {cmd}. Type /help for available commands.")
                continue

        # --- Normal conversation ---
        reply = orchestrator.run(user_input)
        print(f"Tina: {reply}\n")


if __name__ == "__main__":
    main()
