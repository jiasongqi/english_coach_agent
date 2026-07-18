import type { WsClientMessage, WsServerMessage, ChoiceOption, MistakeTag } from '@/types';
import { mockSceneDetails } from './data/scenes';
import { getEncouragement, generateScore } from './data/xp';

type MessageCallback = (data: string) => void;

export class MockWebSocket {
  onmessage: MessageCallback | null = null;
  onclose: (() => void) | null = null;
  readyState: number = WebSocket.OPEN;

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
          this._send({ type: 'error', code: 'NOT_FOUND', message: 'Scene not found' });
          return;
        }

        const greeting = scene.dialogueScript[0].text || 'Hello! Let\'s practice!';
        const choices = this.generateChoices(1);
        this._send({
          type: 'session_ready',
          sessionId: `mock-session-${Date.now()}`,
          mode: scene.mode,
          goal: scene.goal,
          vocabHints: scene.requiredWords,
          patternHints: scene.requiredPatterns,
          text: greeting,
          choices,
          metadata: {
            currentStep: scene.progression[0].id,
            sceneComplete: false,
            improvementPoint: null,
            consecutiveFail: 0,
          },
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
        this._send({ type: 'session_ended', reason: 'user_ended' });
        break;

      case 'scene_random': {
        const ids = Object.keys(mockSceneDetails);
        const randomId = ids[Math.floor(Math.random() * ids.length)];
        const scene = mockSceneDetails[randomId];
        this._send({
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
        this._send({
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
        this._send({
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
        this._send({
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
        this._send({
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
        this._send({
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
    this.readyState = WebSocket.CLOSED;
    this.onclose?.();
  }

  send(data: string): void {
    this.handleClientMessage(data);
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
      this._send({
        type: 'evaluation',
        pass: true,
        mistakes: [],
        grammarScore: grammar,
        vocabScore: vocab,
        fluencyScore: fluency,
        translationTone: false,
        translationDetail: null,
        masteryUpdates: {
          patterns: { "I'd like": 0.1 },
          vocabulary: { [userText.split(' ').slice(-1)[0]]: 0.05 },
        },
      });

      // Send turn score
      this.delay(() => {
        this._send({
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
          this._send({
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
              this._send({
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
          this._send({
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
            this._send({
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
        this.sendStreamedCoachReply(
          `Nice! ${nextCoachLine}`,
          nextChoices,
          {
            currentStep: scene.progression[this.currentStepIndex].id,
            sceneComplete: false,
            improvementPoint: "Try to use the pattern: " + (scene.progression[this.currentStepIndex].requiredPatterns[0] || "I'd like ..."),
            consecutiveFail: 0,
          },
        );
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
      this._send({
        type: 'evaluation',
        pass: false,
        mistakes,
        grammarScore: grammar * 0.7,
        vocabScore: vocab * 0.7,
        fluencyScore: fluency * 0.7,
        translationTone: false,
        translationDetail: null,
        masteryUpdates: { patterns: {}, vocabulary: {} },
      });

      // Send turn score (still encouraged, min 60)
      this.delay(() => {
        this._send({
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
        this.sendStreamedCoachReply(
          retryText + hintSuffix,
          retryChoices,
          {
            currentStep: scene.progression[this.currentStepIndex].id,
            sceneComplete: false,
            improvementPoint: `Use the pattern: ${scene.progression[this.currentStepIndex].requiredPatterns[0] || "I'd like ..."}`,
            consecutiveFail: this.consecutiveFail,
          },
        );
      });
    }
  }

  private generateChoices(nextUserIndex: number): ChoiceOption[] {
    const scene = mockSceneDetails[this.sceneId];
    if (!scene) return [];

    const step = scene.progression[this.currentStepIndex];
    if (!step) return [];

    const expected = scene.dialogueScript[nextUserIndex]?.expected || "I'd like a pizza, please.";
    const wrongs = this.buildDistinctDistractors(expected);
    const choices: ChoiceOption[] = [
      { label: 'A', text: expected },
      { label: 'B', text: wrongs[0] },
      { label: 'C', text: wrongs[1] },
    ];
    // Shuffle labels A/B/C like the real backend
    for (let i = choices.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [choices[i], choices[j]] = [choices[j], choices[i]];
    }
    return choices.map((c, i) => ({ ...c, label: String.fromCharCode(65 + i) as 'A' | 'B' | 'C' }));
  }

  /** Keep distractors visually distinct (avoid "I'd like" vs "I like"). */
  private buildDistinctDistractors(expected: string): [string, string] {
    const candidates: string[] = [];
    const push = (text: string) => {
      if (!text || text === expected) return;
      if (candidates.includes(text)) return;
      candidates.push(text);
    };

    if (/i'?d like/i.test(expected)) push(expected.replace(/i'?d like/i, 'I want'));
    if (/i would like/i.test(expected)) push(expected.replace(/i would like/i, 'I want'));
    if (/^yes,/i.test(expected)) push(expected.replace(/^yes,/i, 'No,'));
    if (/thank you/i.test(expected)) push(expected.replace(/thank you/i, 'You welcome'));

    const wrongWords: Record<string, string> = {
      pizza: 'rice',
      juice: 'water',
      burger: 'noodle',
      apple: 'banana',
      milk: 'coffee',
      price: 'money',
      latte: 'tea',
      muffin: 'bagel',
    };
    for (const [correct, wrong] of Object.entries(wrongWords)) {
      if (expected.toLowerCase().includes(correct)) {
        push(expected.replace(new RegExp(correct, 'i'), wrong));
        break;
      }
    }

    push("I don't know.");
    push('Can you repeat that?');
    push('Sorry, I speak Chinese.');

    return [candidates[0] ?? "I don't know.", candidates[1] ?? 'Can you repeat that?'];
  }

  private _send(msg: WsServerMessage): void {
    this.onmessage?.(JSON.stringify(msg));
  }

  private delay(fn: () => void): void {
    const ms = 800 + Math.random() * 700;
    setTimeout(fn, ms);
  }

  /**
   * Simulates the real backend's `coach_reply_delta` * N + `coach_reply_done`
   * protocol (word-by-word) instead of a single `coach_reply`, so the
   * frontend's streaming UI can be developed/tested against the mock server
   * with the same message contract as production.
   */
  private sendStreamedCoachReply(
    text: string,
    choices: ChoiceOption[] | null,
    metadata: {
      currentStep: string;
      sceneComplete: boolean;
      improvementPoint: string | null;
      consecutiveFail: number;
    },
  ): void {
    const words = text.split(' ');
    let i = 0;
    const sendNext = (): void => {
      if (i >= words.length) {
        this._send({ type: 'coach_reply_done', choices, metadata });
        return;
      }
      const chunk = (i === 0 ? '' : ' ') + words[i];
      this._send({ type: 'coach_reply_delta', textChunk: chunk });
      i++;
      setTimeout(sendNext, 50 + Math.random() * 60);
    };
    sendNext();
  }
}
