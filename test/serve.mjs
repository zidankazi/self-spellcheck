// a static file server on a free port, for the repository or for a folder
// mounted under a path, the way a host would serve the demo
import { createServer } from 'node:http'
import { createReadStream, existsSync, statSync } from 'node:fs'
import { extname, join, normalize, resolve } from 'node:path'

export const ROOT = resolve(import.meta.dirname, '..')

export function serve(root = ROOT, under = '') {
  const types = { '.html': 'text/html', '.woff2': 'font/woff2', '.png': 'image/png', '.txt': 'text/plain' }
  const server = createServer((request, response) => {
    const path = decodeURIComponent(request.url.split('?')[0])
    let file = normalize(join(root, path.slice(under.length)))
    if (file.startsWith(root) && existsSync(file) && statSync(file).isDirectory()) file = join(file, 'index.html')
    if (!path.startsWith(under) || !file.startsWith(root) || !existsSync(file)) return response.writeHead(404).end()
    response.writeHead(200, { 'content-type': types[extname(file)] ?? 'application/octet-stream' })
    createReadStream(file).pipe(response)
  })
  return new Promise((done) => server.listen(0, '127.0.0.1', () => done(server)))
}
