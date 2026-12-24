// a static file server for the repository, on a free port
import { createServer } from 'node:http'
import { createReadStream, existsSync, statSync } from 'node:fs'
import { extname, join, normalize, resolve } from 'node:path'

export const ROOT = resolve(import.meta.dirname, '..')

export function serve() {
  const types = { '.html': 'text/html', '.woff2': 'font/woff2' }
  const server = createServer((request, response) => {
    let file = normalize(join(ROOT, decodeURIComponent(request.url.split('?')[0])))
    if (file.startsWith(ROOT) && existsSync(file) && statSync(file).isDirectory()) file = join(file, 'index.html')
    if (!file.startsWith(ROOT) || !existsSync(file)) return response.writeHead(404).end()
    response.writeHead(200, { 'content-type': types[extname(file)] ?? 'application/octet-stream' })
    createReadStream(file).pipe(response)
  })
  return new Promise((done) => server.listen(0, '127.0.0.1', () => done(server)))
}
