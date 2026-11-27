/**
 * Isolated Pi SDK worker for OVITO Studio.
 *
 * Deliberately does NOT use Red Maple's full runtime: that runtime always loads
 * platform memory/plan/evolution extensions.  Here only the bare Pi coding-agent
 * SDK is used, with extension discovery disabled and an explicit custom-tool
 * allowlist.  The API key arrives as OVITO_AGENT_API_KEY, injected by twin.
 */
import readline from 'node:readline';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
const pendingHost = new Map();
let hostSeq = 0;
let activePrompt = false;
let testing = false;
let turnDeltas = 0;
let turnCancelled = false;

let runtime = null;      // { session, modelRuntime, loader, settingsManager, model, agentDir, cwd, config }
let initConfig = null;
let initialized = false;
let sessionPath = '';

// A normal-sized red square: tiny 1x1 probes are ignored by some vision models.
const TEST_IMAGE = 'iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAIAAAD8GO2jAAAAKklEQVR42mO4IydHU8QwasGoBaMWjFowasGoBaMWjFowasGoBaMWDBULAJI2YD30P/0LAAAAAElFTkSuQmCC';

function emit(type, fields = {}) {
  process.stdout.write(JSON.stringify({ type, ...fields }) + '\n');
}

function safeString(value, max = 32000) {
  if (typeof value !== 'string') return '';
  return value.length <= max ? value : value.slice(0, max) + '\n… [truncated]';
}

function settleHost(requestId, result, error) {
  const entry = pendingHost.get(requestId);
  if (!entry) return;
  pendingHost.delete(requestId);
  if (error) entry.reject(new Error(safeString(error, 2000)));
  else entry.resolve(result);
}

async function askHost(name, args) {
  const requestId = `host-${++hostSeq}`;
  emit('tool_request', { requestId, name, arguments: args || {} });
  return await new Promise((resolve, reject) => pendingHost.set(requestId, { resolve, reject }));
}

function toolError(error) {
  return {
    content: [{ type: 'text', text: `OVITO tool error: ${safeString(error?.message || String(error), 2000)}` }],
    details: {}, isError: true,
  };
}

/** Pi records provider failures on the assistant message instead of throwing. */
function assistantFailure(session) {
  const messages = session.messages || [];
  for (let i = messages.length - 1; i >= 0; i -= 1) {
    const message = messages[i];
    if (message.role !== 'assistant') continue;
    if (message.stopReason === 'error') return message.errorMessage || 'The provider returned an error';
    return '';
  }
  return '';
}

function assistantText(session) {
  const messages = session.messages || [];
  for (let i = messages.length - 1; i >= 0; i -= 1) {
    const message = messages[i];
    if (message.role !== 'assistant') continue;
    if (typeof message.content === 'string') return message.content;
    return (message.content || []).filter(part => part.type === 'text').map(part => part.text || '').join('');
  }
  return '';
}

function makeTool(name, label, description, properties) {
  const { Type } = runtime.typebox;
  return {
    name, label, description, promptSnippet: description,
    parameters: Type.Object(properties),
    executionMode: 'sequential',
    async execute(_id, params) {
      try {
        const result = await askHost(name, params);
        return {
          content: [{ type: 'text', text: safeString(JSON.stringify(result), 30000) }],
          details: result, structuredContent: result,
        };
      } catch (error) {
        return toolError(error);
      }
    },
  };
}

function buildTools() {
  const { Type } = runtime.typebox;
  const maybePipeline = Type.Optional(Type.Integer());
  return [
    makeTool('get_scene_summary', 'Scene summary',
      'Read-only summary of loaded pipelines, active Display selection, current frame and viewports.', {}),
    makeTool('get_particle_summary', 'Particle summary',
      'Read-only computed particle property statistics, global attributes and simulation cell for one pipeline and frame.', {
        pipeline_index: maybePipeline, frame: Type.Optional(Type.Integer()),
      }),
    makeTool('get_property_counts', 'Property counts',
      'Read-only counts of an integer particle property such as Particle Type or Structure Type, with type names.', {
        pipeline_index: maybePipeline, frame: Type.Optional(Type.Integer()),
        property: Type.String(), max_unique: Type.Optional(Type.Integer()),
      }),
    makeTool('get_tables', 'Computed tables',
      'Read-only computed tables (RDF, distributions, time series): ranges, first peak and bounded samples. Omit name to list tables.', {
        pipeline_index: maybePipeline, frame: Type.Optional(Type.Integer()), name: Type.Optional(Type.String()),
      }),
    makeTool('list_modifiers', 'Modifier stack',
      'Read-only modifier stack with editable parameter names, kinds, current values and enum choices.', {
        pipeline_index: maybePipeline,
      }),
    makeTool('list_modifiers_catalog', 'Modifier catalog',
      'List safe OVITO modifiers with category and description. Python script modifiers are excluded.', {}),
    makeTool('add_modifier', 'Add modifier',
      'Ask the user, then append an allowlisted OVITO modifier to the current pipeline.', {
        modifier_class: Type.String(),
      }),
    makeTool('set_modifier_parameter', 'Edit modifier parameter',
      'Ask the user, then change one editable parameter of a modifier in the stack.', {
        pipeline_index: maybePipeline, modifier_index: Type.Integer(),
        parameter: Type.String(), value: Type.Any(),
      }),
    makeTool('toggle_modifier', 'Toggle modifier',
      'Ask the user, then enable or disable one modifier.', {
        pipeline_index: maybePipeline, modifier_index: Type.Integer(), enabled: Type.Boolean(),
      }),
    makeTool('move_modifier', 'Move modifier',
      'Ask the user, then move one modifier up or down in the stack.', {
        pipeline_index: maybePipeline, modifier_index: Type.Integer(),
        direction: Type.Union([Type.Literal('up'), Type.Literal('down')]),
      }),
    makeTool('set_frame', 'Set frame',
      'Ask the user, then change the current animation frame.', { frame: Type.Integer() }),
    makeTool('set_view', 'Set view',
      'Ask the user, then change the active viewport camera preset.', {
        view: Type.Union(['Top', 'Front', 'Left', 'Right', 'Back', 'Bottom', 'Perspective', 'Ortho']
          .map(value => Type.Literal(value))),
      }),
    makeTool('fit_view', 'Fit view',
      'Ask the user, then fit the current data into the active viewport.', {}),
  ];
}

async function createSessionFor({ sdk, settingsManager, loader, cwd, agentDir, sessionManager, tools, allowed }) {
  const created = await sdk.createAgentSession({
    cwd, agentDir,
    modelRuntime: runtime.modelRuntime,
    model: runtime.model,
    thinkingLevel: 'off',
    sessionManager,
    settingsManager,
    resourceLoader: loader,
    ...(tools ? { customTools: tools, tools: allowed } : { noTools: 'all' }),
  });
  return created.session;
}

async function buildRuntime(config) {
  const packageRoot = path.resolve(config.redmaplePath);
  const sdkUrl = pathToFileURL(path.join(
    packageRoot, 'node_modules', '@earendil-works', 'pi-coding-agent', 'dist', 'index.js')).href;
  const typeboxUrl = pathToFileURL(path.join(packageRoot, 'node_modules', 'typebox', 'build', 'index.mjs')).href;
  const sdk = await import(sdkUrl);
  const typebox = await import(typeboxUrl);

  const modelId = safeString(config.modelId, 120).trim();
  const baseUrl = safeString(config.baseUrl, 1000).trim();
  if (!modelId || !baseUrl) throw new Error('Model ID and API Base URL are required');
  const url = new URL(baseUrl);
  if (!['https:', 'http:'].includes(url.protocol) || url.username || url.password) {
    throw new Error('Base URL must be HTTP(S) without embedded credentials');
  }
  const contextWindow = Number.isInteger(config.contextWindow) ? config.contextWindow : 32768;
  const maxTokens = Number.isInteger(config.maxTokens) ? config.maxTokens : 4096;
  if (contextWindow < 1024 || maxTokens < 1 || maxTokens >= contextWindow) {
    throw new Error('Token limits are invalid (max output must be smaller than the context window)');
  }
  if (!process.env.OVITO_AGENT_API_KEY) {
    throw new Error('Credential missing: unlock KeePass and check the configured twin entry');
  }

  const modelRuntime = await sdk.ModelRuntime.create({ modelsPath: null, allowModelNetwork: false, refreshOnCreate: false });
  modelRuntime.registerProvider('ovito-agent', {
    name: 'OVITO Studio API', baseUrl, api: 'openai-completions', authHeader: true,
    models: [{
      id: modelId, name: modelId, api: 'openai-completions',
      input: config.supportsImages ? ['text', 'image'] : ['text'],
      reasoning: false, contextWindow, maxTokens,
      // The verified DeepSeek relay enables reasoning by default; other models reject "none".
      // Temperature 0 keeps tool selection deterministic on the flash model.
      ...(/^deepseek/i.test(modelId)
        ? { samplingParams: { reasoning_effort: 'none', temperature: 0 } }
        : {}),
      cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 },
    }],
  });
  await modelRuntime.setRuntimeApiKey('ovito-agent', process.env.OVITO_AGENT_API_KEY);
  const model = modelRuntime.getModel('ovito-agent', modelId);
  if (!model) throw new Error('Configured model could not be registered');

  const agentDir = path.join(config.dataDir, 'pi-agent');
  const settingsManager = sdk.SettingsManager.inMemory({ blockImages: false, defaultTools: [] });
  const loader = new sdk.DefaultResourceLoader({
    cwd: config.cwd,
    agentDir,
    settingsManager,
    noExtensions: true,
    noSkills: true,
    noPromptTemplates: true,
    noThemes: true,
    noContextFiles: true,
    systemPromptOverride: () => safeString(config.systemPrompt, 8000),
  });
  await loader.reload();

  runtime = { sdk, typebox, modelRuntime, loader, settingsManager, model, agentDir, cwd: config.cwd, config };
  const tools = buildTools();
  const names = tools.map(tool => tool.name);
  const sessionDir = path.join(config.dataDir, 'sessions');
  const manager = config.sessionPath
    ? sdk.SessionManager.open(config.sessionPath, sessionDir, config.cwd)
    : sdk.SessionManager.create(config.cwd, sessionDir);
  const session = await createSessionFor({
    sdk, settingsManager, loader, cwd: config.cwd, agentDir, sessionManager: manager,
    tools, allowed: names,
  });
  runtime.session = session;
  session.subscribe(event => {
    if (event.type === 'message_update' && event.assistantMessageEvent?.type === 'text_delta') {
      turnDeltas += 1;
      emit('text_delta', { delta: event.assistantMessageEvent.delta || '' });
    } else if (event.type === 'tool_execution_start') {
      emit('tool_start', { name: event.toolName, arguments: event.args || {} });
    } else if (event.type === 'tool_execution_end') {
      emit('tool_end', { name: event.toolName, error: !!event.isError });
    } else if (event.type === 'agent_settled') {
      emit('turn_settled', { aborted: !!event.aborted });
    }
  });
  runtime.manager = manager;
  runtime.tools = tools;
  return session;
}

/** One real API round-trip in a throwaway session; never touches the chat transcript. */
async function runConnectionTest({ withImage }) {
  const { sdk, loader, settingsManager, agentDir, cwd } = runtime;
  const test = await createSessionFor({
    sdk, settingsManager, loader, cwd, agentDir,
    sessionManager: sdk.SessionManager.inMemory(cwd),
  });
  testing = true;
  try {
    const images = withImage ? [{ type: 'image', data: TEST_IMAGE, mimeType: 'image/png' }] : undefined;
    await test.prompt(
      withImage ? 'What color is this image? Answer with one word.' : 'Reply with exactly: connection ok',
      { images, expandPromptTemplates: false });
    const failure = assistantFailure(test);
    if (failure) {
      emit('connection_test_done', { ok: false, image: !!withImage, message: safeString(failure, 1500) });
    } else {
      emit('connection_test_done', {
        ok: true, image: !!withImage, reply: safeString(assistantText(test), 500),
      });
    }
  } catch (error) {
    emit('connection_test_done', {
      ok: false, image: !!withImage, message: safeString(error?.message || String(error), 1500),
    });
  } finally {
    testing = false;
    try { test.dispose(); } catch {}
  }
}

async function handle(message) {
  const type = message?.type;
  if (type === 'init') {
    if (initialized) return emit('error', { message: 'Runtime is already initialized' });
    initConfig = message.config || {};
    try {
      const session = await buildRuntime(initConfig);
      initialized = true;
      sessionPath = session.sessionFile || '';
      emit('ready', { sessionPath, sessionId: session.sessionId, model: initConfig.modelId || '' });
    } catch (error) {
      console.error(error?.stack || String(error));
      emit('error', { message: `Agent initialization failed: ${safeString(error?.message || String(error), 2500)}` });
    }
    return;
  }
  if (type === 'close') {
    try { runtime?.session?.dispose(); } catch {}
    try { await runtime?.modelRuntime?.removeRuntimeApiKey('ovito-agent'); } catch {}
    emit('closed', {});
    process.exit(0);
  }
  if (!initialized || !runtime?.session) return emit('error', { message: 'Agent is not initialized' });

  if (type === 'prompt') {
    if (activePrompt || testing || runtime.session.isStreaming) {
      return emit('error', { message: 'Agent is already responding' });
    }
    const text = safeString(message.text, 16000).trim();
    const images = Array.isArray(message.images)
      ? message.images.slice(0, 4).map(image => ({
        type: 'image', data: safeString(image?.data, 24_000_000), mimeType: safeString(image?.mimeType, 80),
      }))
      : [];
    if (!text && !images.length) return emit('error', { message: 'Enter text or attach an image' });
    if (images.length && !initConfig.supportsImages) {
      return emit('error', { message: 'This model configuration has image input disabled (Settings → supports images)' });
    }
    activePrompt = true;
    turnDeltas = 0;
    turnCancelled = false;
    emit('turn_start', {});
    try {
      await runtime.session.prompt(text || 'Please analyze the attached image.',
        { images, expandPromptTemplates: false });
      const failure = assistantFailure(runtime.session);
      if (!turnCancelled && failure) {
        emit('error', { message: safeString(failure, 2500) });
      } else if (!turnCancelled && turnDeltas === 0) {
        // Non-streaming providers may return the whole answer in one block.
        const whole = assistantText(runtime.session);
        if (whole) emit('text_delta', { delta: whole });
      }
    } catch (error) {
      if (!turnCancelled) emit('error', { message: safeString(error?.message || String(error), 3000) });
    } finally {
      activePrompt = false;
      sessionPath = runtime.session.sessionFile || sessionPath;
      emit('turn_end', { sessionPath, cancelled: turnCancelled });
      turnCancelled = false;
    }
    return;
  }
  if (type === 'host_result') {
    settleHost(safeString(message.requestId, 200), message.result, message.error);
    return;
  }
  if (type === 'cancel') {
    turnCancelled = true;
    try { await runtime.session.abort(); } catch {}
    for (const [id, entry] of pendingHost) {
      pendingHost.delete(id);
      entry.reject(new Error('Agent turn cancelled'));
    }
    emit('cancelled', {});
    return;
  }
  if (type === 'test_connection') {
    if (activePrompt || testing) return emit('error', { message: 'Finish the current turn before testing' });
    runConnectionTest({ withImage: !!message.image }).catch(error => {
      emit('connection_test_done', {
        ok: false, image: !!message.image, message: safeString(error?.message || String(error), 1500),
      });
    });
    return;
  }
}

rl.on('line', line => {
  if (line.length > 24_000_000) return emit('error', { message: 'Request exceeds protocol limit' });
  let message;
  try { message = JSON.parse(line); }
  catch { return emit('error', { message: 'Invalid NDJSON input' }); }
  void handle(message);
});

rl.on('close', async () => {
  try { runtime?.session?.dispose(); } catch {}
  try { await runtime?.modelRuntime?.removeRuntimeApiKey('ovito-agent'); } catch {}
  process.exit(0);
});
