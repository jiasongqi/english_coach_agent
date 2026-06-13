from agents.coach_agent import CoachAgent
from agents.evaluator_agent import EvaluatorAgent
from agents.memory_agent import MemoryAgent
from orchestrator import Orchestrator


def main():
    coach = CoachAgent("Coach")
    evaluator = EvaluatorAgent("Evaluator")
    memory = MemoryAgent("Memory")

    orchestrator = Orchestrator(coach, evaluator, memory)

    init_reply = orchestrator.load_scene("restaurant_l1")
    print(f"Tina: {init_reply}\n")

    while True:
        user_input = input("You: ").strip()
        if user_input.lower() in ["quit", "exit"]:
            print("Goodbye! Keep practicing.")
            break
        elif user_input.startswith("/scene"):
            parts = user_input.split()
            if len(parts) > 1:
                print(f"Tina: {orchestrator.load_scene(parts[1])}\n")
            continue
        reply = orchestrator.run(user_input)
        print(f"Tina: {reply}\n")


if __name__ == "__main__":
    main()
