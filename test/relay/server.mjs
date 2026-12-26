// Runs the real Worker in the local Workers runtime for relay.test.ts. It is a separate Node
// process because Wrangler's test harness does not work under Bun. Each message is { id, call, args }.
import { createTestHarness } from 'wrangler';

const { workers, className } = JSON.parse(process.argv[2]);
const server = createTestHarness({ workers });

const calls = {
  listen: async () => (await server.listen()).url.href,
  reset: () => server.reset(),
  update: (vars) => server.update({ workers: workers.map((worker) => ({ ...worker, vars })) }),
  async evict() {
    const worker = server.getWorker();
    const [id] = await worker.listDurableObjectIds(className);
    await worker.evictDurableObject(className, { id, webSockets: 'hibernate' });
  },
  close: () => server.close(),
};

process.on('message', async ({ id, call, args }) => {
  try {
    process.send({ id, result: (await calls[call](...args)) ?? null });
  } catch (error) {
    process.send({ id, error: error.stack }); // The test that made the call throws it.
  }
});
// Do not outlive a test run that crashed.
process.on('disconnect', () => process.exit());
