// @vitest-environment node
// BUG-17: `npm run dev` quit with "Port 5173 is already in use" when another app held 5173 (on Vivek's
// machine a Docker container), so the UI could not start at all. The dev server must move to a free port.
import net from 'node:net'
import { fileURLToPath } from 'node:url'
import { createServer } from 'vite'

const configFile = fileURLToPath(new URL('../vite.config.js', import.meta.url))

function holdPort() {
  return new Promise((resolve) => {
    const blocker = net.createServer().listen(0, 'localhost', () => resolve(blocker))
  })
}

describe('dev server port (BUG-17)', () => {
  it('a busy preferred port does not stop `npm run dev`: Vite moves to another free port', async () => {
    const blocker = await holdPort()
    const busy = blocker.address().port
    // The project's config, with only the preferred port pointed at the busy one.
    const server = await createServer({ configFile, logLevel: 'silent', server: { port: busy } })
    try {
      await server.listen()
      const used = server.httpServer.address().port
      expect(used).not.toBe(busy)
    } finally {
      await server.close()
      blocker.close()
    }
  })
})
