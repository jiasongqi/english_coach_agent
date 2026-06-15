import type { WsClientMessage, WsServerMessage, ChoiceOption, MistakeTag } from '@/types';
import { mockSceneDetails } from './data/scenes';

type MessageCallback = (data: string) => void;

export class MockWebSocket {
  onmessage: MessageCallback | null = null;
  onclose: (() => void) | null = null;

  private sceneId: string = 'fast_food_order';
  private currentStepIndex: number = 0;
  private turnCount: number = 0;
  private consecutiveFail: number = 0;
  private dialogueIndex: number = 0;

  handleClientMessage(raw: string): void {
    const msg = JSON.parse(raw) as WsClientMessage;

    switch (msg.type) {
      case 'start': {
        this.sceneId = msg.sceneId;
        this.currentStepIndex = 0;
        this.turnCount = 0;
        this.consecutiveFail = 0;
        this.dialogueIndex = 0;

        const scene = mockSceneDetails[this.sceneId];
        if (!scene) {
          this.send({ type: 'error', code: 'NOT_FOUND', message: 'Scene not found' });
          return;
        }

        // Send session_started first
        this.send({
          type: 'session_started',
          sessionId: `mock-session-${Date.now()}`,
          mode: scene.mode,
        });

        // Send initial coach greeting
        this.dialogueIndex = 0;
        const greeting = scene.dialogueScript[0].text || 'Hello! Let\'s practice!';
        const choices = this.generateChoices(1);
        this.delay(() => {
          this.send({
            type: 'coach_reply',
            text: greeting,
            choices,
            metadata: {
              currentStep: scene.progression[0].id,
              sceneComplete: false,
              improvementPoint: null,
              consecutiveFail: 0,
            },
          });
        });
        break;
      }

      case 'user_choice': {
        this.turnCount++;
        const isCorrect = msg.choice === 'A';
        this.processAnswer(isCorrect, msg.text);
        break;
      }

      case 'user_input': {
        this.turnCount++;
        const scene = mockSceneDetails[this.sceneId];
        if (!scene) return;
        const step = scene.progression[this.currentStepIndex];
        if (!step) return;
        const lowerText = msg.text.toLowerCase();
        const hasRequiredWords = step.requiredWords.length === 0 ||
          step.requiredWords.some(w => lowerText.includes(w.toLowerCase()));
        const hasPattern = step.requiredPatterns.length === 0 ||
          step.requiredPatterns.some(p => {
            const simplified = p.replace('...', '').toLowerCase().trim();
            return lowerText.includes(simplified);
          });
        this.processAnswer(hasRequiredWords && hasPattern, msg.text);
        break;
      }

      case 'end':
        this.send({ type: 'session_ended', reason: 'user_ended' });
        break;
    }
  }

  close(): void {
    this.onclose?.();
  }

  private processAnswer(isCorrect: boolean, userText: string): void {
    const scene = mockSceneDetails[this.sceneId];
    if (!scene) return;

    if (isCorrect) {
      this.consecutiveFail = 0;

      // Send evaluation
      this.send({
        type: 'evaluation',
        pass: true,
        mistakes: [],
        grammarScore: 0.85 + Math.random() * 0.1,
        vocabScore: 0.8 + Math.random() * 0.15,
        fluencyScore: 0.75 + Math.random() * 0.15,
        masteryUpdates: {
          patterns: { "I'd like": 0.1 },
          vocabulary: { [userText.split(' ').slice(-1)[0]]: 0.05 },
        },
      });

      this.currentStepIndex++;

      // Check if scene is complete
      if (this.currentStepIndex >= scene.progression.length) {
        this.delay(() => {
          this.send({
            type: 'coach_reply',
            text: "Great job! \u2728\n\n\ud83c\udf89 Scene complete! You did amazing! Tap back to choose another scene.",
            choices: null,
            metadata: {
              currentStep: scene.progression[scene.progression.length - 1].id,
              sceneComplete: true,
              improvementPoint: null,
              consecutiveFail: 0,
            },
          });
        });
        return;
      }

      // Advance to next dialogue turn
      this.dialogueIndex += 2; // skip user turn, go to next coach turn
      const nextCoachLine = scene.dialogueScript[this.dialogueIndex]?.text || 'Good! What else?';
      const nextChoices = this.generateChoices(this.dialogueIndex + 1);

      this.delay(() => {
        this.send({
          type: 'coach_reply',
          text: `Nice! ${nextCoachLine}`,
          choices: nextChoices,
          metadata: {
            currentStep: scene.progression[this.currentStepIndex].id,
            sceneComplete: false,
            improvementPoint: "Try to use the pattern: " + (scene.progression[this.currentStepIndex].requiredPatterns[0] || "I'd like ..."),
            consecutiveFail: 0,
          },
        });
      });
    } else {
      this.consecutiveFail++;
      const mistakes = (this.consecutiveFail === 1
        ? ['wrong_word']
        : ['wrong_word', 'incomplete']) as MistakeTag[];

      // Send evaluation
      this.send({
        type: 'evaluation',
        pass: false,
        mistakes,
        grammarScore: 0.3 + Math.random() * 0.2,
        vocabScore: 0.35 + Math.random() * 0.2,
        fluencyScore: 0.4 + Math.random() * 0.2,
        masteryUpdates: { patterns: {}, vocabulary: {} },
      });

      // Generate retry message
      const retryTexts = [
        "Nice try! Let's try again. " + (this.consecutiveFail >= 2 ? "Here's a hint: " : ""),
        "Almost! Give it another go. ",
        "Not quite, but you're close! Try again. ",
      ];
      const retryText = retryTexts[Math.min(this.consecutiveFail - 1, retryTexts.length - 1)];
      const hintSuffix = this.consecutiveFail >= 2
        ? `You can use "${scene.progression[this.currentStepIndex].requiredPatterns[0] || "I'd like"}" + a food/drink word.`
        : '';

      const retryChoices = this.generateChoices(this.dialogueIndex + 1);

      this.delay(() => {
        this.send({
          type: 'coach_reply',
          text: retryText + hintSuffix,
          choices: retryChoices,
          metadata: {
            currentStep: scene.progression[this.currentStepIndex].id,
            sceneComplete: false,
            improvementPoint: `Use the pattern: ${scene.progression[this.currentStepIndex].requiredPatterns[0] || "I'd like ..."}`,
            consecutiveFail: this.consecutiveFail,
          },
        });
      });
    }
  }

  private generateChoices(nextUserIndex: number): ChoiceOption[] {
    const scene = mockSceneDetails[this.sceneId];
    if (!scene) return [];

    const step = scene.progression[this.currentStepIndex];
    if (!step) return [];

    const expected = scene.dialogueScript[nextUserIndex]?.expected || "I'd like a pizza, please.";

    // A: correct answer
    const correctText = expected;

    // B: pattern error (missing 'd or auxiliary)
    const patternError = expected
      .replace("I'd like", "I like")
      .replace("I am", "I");

    // C: vocabulary error (wrong noun)
    const wrongWords: Record<string, string> = {
      pizza: 'rice',
      juice: 'water',
      burger: 'noodle',
      apple: 'banana',
      milk: 'coffee',
      price: 'money',
    };
    let vocabError = expected;
    for (const [correct, wrong] of Object.entries(wrongWords)) {
      if (expected.toLowerCase().includes(correct)) {
        vocabError = expected.replace(new RegExp(correct, 'i'), wrong);
        break;
      }
    }

    return [
      { label: 'A', text: correctText },
      { label: 'B', text: patternError },
      { label: 'C', text: vocabError },
    ];
  }

  private send(msg: WsServerMessage): void {
    this.onmessage?.(JSON.stringify(msg));
  }

  private delay(fn: () => void): void {
    const ms = 800 + Math.random() * 700;
    setTimeout(fn, ms);
  }
}
