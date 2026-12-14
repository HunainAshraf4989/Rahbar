import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { test } from 'node:test';
import { transformWithEsbuild } from 'vite';

// Exercise the real player without a microphone, network, or paid providers.
async function moduleUrl(path) {
  const source = await readFile(new URL(path, import.meta.url), 'utf8');
  const { code } = await transformWithEsbuild(source, path, { loader: 'ts' });
  return 'data:text/javascript;base64,' + Buffer.from(code).toString('base64');
}
const audioUrl = await moduleUrl('../src/audio.ts');
const source = (await readFile(new URL('../src/relay.ts', import.meta.url), 'utf8'))
  .replace("'./audio'", JSON.stringify(audioUrl));
const { code } = await transformWithEsbuild(source, 'relay.ts', { loader: 'ts' });
const { RelayPlayer } = await import('data:text/javascript;base64,' + Buffer.from(code).toString('base64'));

globalThis.Audio = class {
  pause() {}
  removeAttribute() {}
  load() {}
  play() { return Promise.resolve(); }
};
globalThis.WebSocket = { OPEN: 1 };

function setup(t) {
  const sent = [];
  const player = new RelayPlayer(() => {});
  player.socket = { readyState: 1, send: raw => sent.push(JSON.parse(raw)), close() {} };
  player.epoch = 'epoch';
  player.generation = 1;
  player.state = { phase: 'ready', microphone: 'on', messages: [], session: { session_id: 'session' } };
  t.after(() => player.close());
  return { player, sent };
}

for (const moment of ['initial play', 'between segments']) {
  test(`speech during ${moment} cancels pending playback and submits the question`, t => {
    const { player, sent } = setup(t);
    player.play();
    if (moment === 'between segments') {
      player.turn = 'old-turn';
      player.playStream({ id: 'old-stream', sentence: { sentence_id: 'sentence', canonical_text: 'Lesson' },
        chunks: [new Uint8Array(2)], bytes: 2 }, 'old-turn');
      player.media.onplaying();
      player.media.onended();
    }
    assert.equal(player.state.phase, 'loading');
    player.startQuestion();
    assert.equal(player.state.phase, 'listening');
    assert.equal(sent.at(-1).type, 'speech.start');
    const questionTurn = sent.at(-1).turn_id;
    // A queued narration turn must not replace the pending question.
    player.receive({ protocol: 'rahbar.v1', session_id: 'session', connection_epoch: 'epoch',
      sequence: 1, generation: 2, event_id: 'late-start', type: 'turn.started', turn_id: 'late-lesson', payload: {} });
    assert.equal(player.pendingTurn, questionTurn);
    assert.equal(player.state.phase, 'listening');
    player.receive({ protocol: 'rahbar.v1', session_id: 'session', connection_epoch: 'epoch',
      sequence: 2, generation: 3, event_id: 'question-start', type: 'turn.started', turn_id: questionTurn, payload: {} });
    player.submitQuestion(new Float32Array(1600));
    assert.equal(player.state.phase, 'thinking');
    assert.deepEqual(sent.slice(-2).map(event => event.type), ['audio.input', 'speech.end']);
    assert.ok(sent.slice(-2).every(event => event.turn_id === questionTurn && event.generation === 3));
  });
}

test('speech while a pause acknowledgment is pending does not cancel the pause', t => {
  const { player, sent } = setup(t);
  player.play();
  player.pause();
  const count = sent.length;
  player.startQuestion();
  assert.equal(player.state.phase, 'loading');
  assert.equal(sent.length, count);
  assert.equal(sent.at(-1).payload.action, 'pause');
});

test('explicit mic request survives a late pause acknowledgment', t => {
  const { player, sent } = setup(t);
  player.play();
  player.pause();
  player.startQuestion(true);
  assert.equal(sent.at(-1).type, 'speech.start');
  player.receive({ protocol: 'rahbar.v1', session_id: 'session', connection_epoch: 'epoch',
    sequence: 1, generation: 2, event_id: 'paused', type: 'session.state',
    payload: { cursor: { restart_sentence_id: 'sentence' } } });
  assert.equal(player.state.phase, 'listening');
  player.submitQuestion(new Float32Array(1600));
  assert.equal(sent.at(-1).type, 'speech.end');
  assert.equal(player.state.phase, 'thinking');
});

test('manual send uses the current recording once without waiting for silence', t => {
  const { player, sent } = setup(t);
  player.captured = new Float32Array(480000);
  player.samples = 1600;
  player.startQuestion(true);
  assert.equal(player.state.canSendVoice, true);
  player.sendVoice();
  player.sendVoice();
  assert.deepEqual(sent.map(event => event.type), ['speech.start', 'audio.input', 'speech.end']);
  assert.equal(player.state.phase, 'thinking');
  assert.equal(player.state.microphone, 'off');
  assert.equal(player.captured, undefined);
});

for (const outcome of ['answered', 'social', 'clarification']) {
  test(`${outcome} playback confirms the reply without automatically continuing narration`, t => {
    const { player, sent } = setup(t);
    player.state.microphone = 'off';
    player.turn = player.questionTurn = 'question';
    player.playStream({ id: 'reply-stream', sentence: { sentence_id: 'reply', canonical_text: 'Tutor reply' },
      chunks: [new Uint8Array(2)], bytes: 2 }, 'question');
    player.media.onplaying();
    player.receive({ protocol: 'rahbar.v1', session_id: 'session', connection_epoch: 'epoch',
      sequence: 1, generation: 1, event_id: 'completed', type: 'turn.completed',
      turn_id: 'question', payload: { outcome } });
    player.media.onended();
    assert.equal(sent.at(-1).type, 'playback.ended');
    assert.equal(sent.at(-1).payload.continue_lesson, false);
    assert.equal(sent.filter(event => event.type === 'lesson.control').length, 0);
    assert.equal(player.state.waitingToContinue, outcome !== 'clarification');
    player.receive({ protocol: 'rahbar.v1', session_id: 'session', connection_epoch: 'epoch',
      sequence: 2, generation: 1, event_id: 'snapshot', type: 'session.state', turn_id: null,
      payload: { session_id: 'session', cursor: { restart_sentence_id: 'lesson' },
        awaiting_clarification: outcome === 'clarification' } });
    assert.equal(player.state.phase, 'ready');
    assert.equal(player.state.awaitingClarification, outcome === 'clarification');
    const before = sent.length;
    player.play();
    assert.equal(sent.length, before + (outcome === 'clarification' ? 0 : 1));
    if (outcome === 'clarification') assert.equal(player.askText('The coil'), true);
  });
}

test('a replaced socket cannot deliver a stale outcome or playback into the current turn', t => {
  const { player } = setup(t);
  player.turn = player.questionTurn = 'current';
  player.receive({ protocol: 'rahbar.v1', session_id: 'session', connection_epoch: 'old-epoch',
    sequence: 50, generation: 50, event_id: 'old', type: 'turn.completed',
    turn_id: 'current', payload: { outcome: 'clarification' } });
  assert.equal(player.state.awaitingClarification, undefined);
});
