import yaml
from enum import Enum

from adaptive.engine import AdaptiveEngine
from tools.translation_detector import TranslationDetector


class State(Enum):
    LOAD_SCENE = "load_scene"
    IDLE = "idle"


class Orchestrator:
    def __init__(self, coach, evaluator, memory):
        self.coach = coach
        self.evaluator = evaluator
        self.memory = memory
        self.context = {}
        self.current_state = State.LOAD_SCENE
        self.dialogue_history = []
        self.adaptive_engine = AdaptiveEngine()
        self.translation_detector = TranslationDetector()

    def load_scene(self, scene_id: str):
        path = f"scenes/{scene_id}.yaml"
        with open(path, 'r', encoding='utf-8') as f:
            scene_data = yaml.safe_load(f)
        self.context.update({
            "scene_id": scene_data["scene_id"],
            "name": scene_data["name"],
            "level": scene_data["level"],
            "goal": scene_data["goal"],
            "required_patterns": scene_data["required_patterns"],
            "required_words": scene_data["required_words"],
            "progression": scene_data.get("progression", []),
            "success_condition": scene_data.get("success_condition", {}),
            "mode": scene_data.get("mode", "choice"),
            "current_step": scene_data.get("progression", [{}])[0].get("id", ""),
            "scene_complete": False,
            "improvement_point": "No previous feedback.",
            "consecutive_fail": 0
        })
        self.dialogue_history = []
        self.current_state = State.IDLE
        return "Hello! Can I help you? 🍔\nA. I'd like a pizza, please.\nB. I want pizza.\nC. I'd like a hamburger."

    def run(self, user_input: str) -> str:
        if self.current_state == State.LOAD_SCENE:
            return self.load_scene("restaurant_l1")

        if not user_input.strip():
            return "Please say something or choose A/B/C."

        self.dialogue_history.append(f"User: {user_input}")
        history_str = "\n".join(self.dialogue_history[-6:])

        state = {
            **self.context,
            "dialogue_history": history_str
        }

        # TranslationDetector — detect translationese before evaluation
        translation_result = self.translation_detector.detect(user_input)
        if translation_result["has_translation_tone"]:
            pattern = translation_result["pattern"]
            self.adaptive_engine.translationese_errors[pattern] = (
                self.adaptive_engine.translationese_errors.get(pattern, 0) + 1
            )

        # Evaluator
        eval_result = self.evaluator.reply(user_input, state=state)

        self.context["current_step"] = eval_result.current_step
        self.context["improvement_point"] = eval_result.improvement_point
        self.context["scene_complete"] = eval_result.scene_complete
        if eval_result.pass_:
            self.context["consecutive_fail"] = 0
        else:
            self.context["consecutive_fail"] += 1

        # Build mastery_state from memory.mastery (flatten nested dict)
        mastery_state = {
            f"{cat}:{key}": score
            for cat, items in self.memory.mastery.items()
            for key, score in items.items()
        }

        # Adaptive Engine — adapt after evaluator, before coach
        adaptive_decision = self.adaptive_engine.adapt(eval_result, mastery_state)

        # Memory
        self.memory.reply(user_input, eval_result=eval_result, state=state)

        # Persist adaptive state
        self.adaptive_engine.save_state(self.memory)

        if self.context["scene_complete"]:
            self.current_state = State.LOAD_SCENE
            return f"Great job! ✨\n\n🎉 场景完成！输入 /scene [场景名] 继续练习。"

        # Coach — build coach_state with adaptive decision data
        coach_state = {
            **self.context,
            "dialogue_history": history_str,
            "pending_reviews": adaptive_decision.pending_reviews,
            "recommendations": adaptive_decision.recommendations,
        }
        if adaptive_decision.pending_reviews:
            coach_state["priority"] = "review"

        return self.coach.reply(user_input, state=coach_state)
