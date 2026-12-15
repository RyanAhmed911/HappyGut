// Serves a fresh PGlite with every migration applied over the Postgres wire protocol, so the Python backend's
// Postgres store can be tested against real Postgres semantics without Docker or a server install.
//   node serve.mjs [port]      prints "ready <port>" once it accepts connections; Ctrl+C stops it
import { PGLiteSocketServer } from '@electric-sql/pglite-socket'
import { freshDb } from './db.mjs'

const port = Number(process.argv[2] ?? 54329)
const db = await freshDb()
const server = new PGLiteSocketServer({ db, port, host: '127.0.0.1', maxConnections: 20 })  // the backend keeps a small pool
await server.start()
console.log(`ready ${port}`)

const stop = async () => {
  await server.stop()
  await db.close()
  process.exit(0)
}
process.on('SIGINT', stop)
process.on('SIGTERM', stop)
