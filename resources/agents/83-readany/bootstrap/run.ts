// Transport only: all reasoning, routing, prompts and tools remain upstream.
import { readFile } from "node:fs/promises";
import { dirname } from "node:path";
console.log = (...values) => console.error(...values);
let request = "";
for await (const chunk of process.stdin) request += chunk.toString();
const input = JSON.parse(request);
const core = "/opt/agent/agent/packages/core/src";
const { setPlatformService } = await import(`${core}/services/platform.ts`);
const { createNodePlatformService } = await import("/opt/agent/agent/packages/cli/src/platform/node-platform.ts");
setPlatformService(createNodePlatformService(process.env));
const { initDatabase, closeDB, closeLocalDB, getBook } = await import(`${core}/db/database.ts`);
const fixturePath = process.env.ABB_READANY_FIXTURE_RUNTIME || "/workspace/case/abb-fixture/runtime.json";
let fixture: any = {};
try {
  fixture = JSON.parse(await readFile(fixturePath, "utf8"));
} catch (error: any) {
  if (error?.code !== "ENOENT") throw error;
}
if (fixture.database) process.env.READANY_HOME = dirname(fixture.database);
await initDatabase();
try {
  const book = fixture.book_id ? await getBook(fixture.book_id) : null;
  if (fixture.book_id && !book) throw new Error(`Fixture book not found: ${fixture.book_id}`);

  // The CLI does not register the desktop fallback-content adapter. Fixture
  // chapters are supplied as data while resolution/search/citation stay native.
  if (fixture.content_file) {
    const { setFallbackContentProvider } = await import(`${core}/ai/fallback-content-service.ts`);
    const content = JSON.parse(await readFile(fixture.content_file, "utf8"));
    setFallbackContentProvider({ getChapters: async () => content.chapters });
  }
  if (fixture.embedding) {
    const { configureSearch } = await import(`${core}/rag/search.ts`);
    const { EmbeddingService } = await import(`${core}/rag/embedding-service.ts`);
    const { normalizeEmbeddingEndpoint } = await import(`${core}/rag/embedding-provenance.ts`);
    const config = fixture.embedding;
    configureSearch(
      new EmbeddingService({
        model: { id: config.model_id, name: config.model_id, dimensions: config.dimensions, maxTokens: 8192, provider: "openai" },
        apiKey: config.api_key,
        baseUrl: config.base_url,
      }),
      { kind: "remote", modelId: config.model_id, endpoint: normalizeEmbeddingEndpoint(config.base_url), dimensions: config.dimensions },
    );
  }
  const { streamReadingAgent } = await import(`${core}/ai/agents/reading-agent.ts`);
  const { getAvailableTools } = await import(`${core}/ai/tools/index.ts`);
  const { getBuiltinSkills } = await import(`${core}/ai/skills/builtin-skills.ts`);
  const { useSettingsStore } = await import(`${core}/stores/settings-store.ts`);
  const endpoint = {id: "abb", name: "ABB runtime", provider: "custom",
    apiKey: process.env.ABB_AGENT_MODEL_API_KEY,
    baseUrl: process.env.ABB_AGENT_MODEL_BASE_URL,
    models: [process.env.ABB_AGENT_MODEL], modelsFetched: false};
  const aiConfig = {...useSettingsStore.getState().aiConfig,
    endpoints: [endpoint], activeEndpointId: "abb", activeModel: process.env.ABB_AGENT_MODEL};
  for await (const event of streamReadingAgent({aiConfig, book,
      semanticContext: null, enabledSkills: getBuiltinSkills().filter(s => s.enabled),
      isVectorized: Boolean(fixture.is_vectorized), spoilerFree: Boolean(fixture.spoiler_free),
      getAvailableTools}, input.text, input.history)) {
    process.stdout.write(JSON.stringify(event)+"\n");
  }
} finally {
  await closeDB();
  await closeLocalDB();
}
