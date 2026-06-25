import type { WsClientMessage, WsServerMessage, ChoiceOption, MistakeTag } from '@/types';
import { mockSceneDetails } from './data/scenes';
import { getEncouragement, generateScore } from './data/xp';

type MessageCallback = (data: string) => void;

export class MockWebSocket {
  onmessage: MessageCallback | null = null;
  onclose: (() => void) | null = null;

  private sceneId: string = 'fast_food_order';
  private currentStepIndex: number = 0;
  private turnCount: number = 0;
  private consecutiveFail: number = 0;
  private dialogueIndex: number = 0;
  private totalXp: number = 350;
  private level: number = 3;
  private achievementCheckCount: number = 0;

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

      case 'scene_random': {
        const ids = Object.keys(mockSceneDetails);
        const randomId = ids[Math.floor(Math.random() * ids.length)];
        const scene = mockSceneDetails[randomId];
        this.send({
          type: 'scene_matched',
          sceneId: randomId,
          sceneName: scene.name,
          mode: 'random',
          theme: {
            backgroundGradient: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
            accentColor: '#7C5CFC',
            textColor: '#FFFFFF',
            particleColor: '#A78BFA',
            immersionDescription: scene.goal,
            emoji: '🎰',
          },
        });
        break;
      }

      case 'scene_custom':
        this.send({
          type: 'scene_matched',
          sceneId: `custom_${Date.now()}`,
          sceneName: msg.description.slice(0, 30),
          mode: 'custom',
          theme: {
            backgroundGradient: 'linear-gradient(135deg, #f093fb 0%, #f5576c 100%)',
            accentColor: '#F5576C',
            textColor: '#FFFFFF',
            particleColor: '#F093FB',
            immersionDescription: msg.description,
            emoji: '🎨',
          },
        });
        break;

      case 'get_xp':
        this.send({
          type: 'xp_data',
          totalXp: this.totalXp,
          level: this.level,
          levelTitle: `Lv.${this.level}`,
          progressPct: 50,
          todayXp: 85,
          xpToNextLevel: 250,
        });
        break;

      case 'get_achievements':
        this.send({
          type: 'achievements_data',
          unlocked: 3,
          total: 8,
          achievements: [
            { id: 'first_conversation', nameCn: '初次开口', nameEn: 'First Words', descCn: '完成第一次对话', icon: '🎯', unlocked: true, unlockedAt: '2026-06-23T10:30:00' },
            { id: 'three_day_streak', nameCn: '三日坚持', nameEn: '3-Day Streak', descCn: '连续学习3天', icon: '🔥', unlocked: true, unlockedAt: '2026-06-25T09:00:00' },
          ],
        });
        break;

      case 'get_mistakes':
        this.send({
          type: 'mistakes_data',
          totalMistakes: 7,
          totalCorrected: 3,
          scenes: [{ sceneId: 'fast_food_order', sceneName: 'Fast Food Ordering', total: 2, corrected: 1 }],
          entries: [],
        });
        break;

      case 'get_scenes':
        // Already handled by sceneHandlers via HTTP
        break;

      case 'add_to_notebook':
        this.send({
          type: 'notebook_added',
          entryId: `nb_${Date.now()}`,
          sentence: msg.sentence,
          keyWords: msg.keyWords,
          sceneId: msg.sceneId,
          sceneName: 'Fast Food Ordering',
        });
        break;

      case 'mark_word_mastered':
        // Simulate mastery update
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

      const { score, grammar, vocab, fluency } = generateScore();
      const encouragement = getEncouragement(score);
      const xpGained = 10;
      this.totalXp += xpGained;
      const newLevel = Math.floor(Math.sqrt(this.totalXp / 100)) + 1;
      const levelUp = newLevel > this.level;
      if (levelUp) this.level = newLevel;

      // Send evaluation
      this.send({
        type: 'evaluation',
        pass: true,
        mistakes: [],
        grammarScore: grammar,
        vocabScore: vocab,
        fluencyScore: fluency,
        masteryUpdates: {
          patterns: { "I'd like": 0.1 },
          vocabulary: { [userText.split(' ').slice(-1)[0]]: 0.05 },
        },
      });

      // Send turn score
      this.delay(() => {
        this.send({
          type: 'turn_score',
          score,
          encouragementCn: encouragement.cn,
          encouragementEn: encouragement.en,
          grammarScore: grammar,
          vocabScore: vocab,
          fluencyScore: fluency,
        });

        // Send XP granted
        this.delay(() => {
          this.send({
            type: 'xp_granted',
            xp: xpGained,
            newTotal: this.totalXp,
            levelUp,
            newLevel: levelUp ? this.level : null,
            score,
            encouragementCn: encouragement.cn,
            encouragementEn: encouragement.en,
            grammarScore: grammar,
            vocabScore: vocab,
            fluencyScore: fluency,
          });

          // Check achievement unlock
          this.achievementCheckCount++;
          if (this.achievementCheckCount === 5) {
            this.delay(() => {
              this.send({
                type: 'achievement_unlocked',
                achievements: [{
                  id: 'five_turns',
                  nameCn: '五轮连胜',
                  nameEn: 'Five in a Row',
                  icon: '🔥',
                }],
              });
            });
          }
        });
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

          // Scene complete XP bonus
          this.delay(() => {
            this.totalXp += 50;
            this.send({
              type: 'xp_granted',
              xp: 50,
              newTotal: this.totalXp,
              levelUp: false,
              newLevel: null,
              score: 100,
              encouragementCn: '场景通关！太棒了 🏆',
              encouragementEn: 'Scene cleared! Amazing! 🏆',
              grammarScore: 1.0,
              vocabScore: 1.0,
              fluencyScore: 1.0,
            });
          });
        });
        return;
      }

      // Advance to next dialogue turn
      this.dialogueIndex += 2;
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

      const { score, grammar, vocab, fluency } = generateScore();
      const lowScore = Math.max(60, score - 15);
      const encouragement = getEncouragement(lowScore);

      // Send evaluation
      this.send({
        type: 'evaluation',
        pass: false,
        mistakes,
        grammarScore: grammar * 0.7,
        vocabScore: vocab * 0.7,
        fluencyScore: fluency * 0.7,
        masteryUpdates: { patterns: {}, vocabulary: {} },
      });

      // Send turn score (still encouraged, min 60)
      this.delay(() => {
        this.send({
          type: 'turn_score',
          score: lowScore,
          encouragementCn: encouragement.cn,
          encouragementEn: encouragement.en,
          grammarScore: Math.round(grammar * 0.7 * 100) / 100,
          vocabScore: Math.round(vocab * 0.7 * 100) / 100,
          fluencyScore: Math.round(fluency * 0.7 * 100) / 100,
        });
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
