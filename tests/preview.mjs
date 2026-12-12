import { preview } from 'vite'
import { readFile } from 'node:fs/promises'

// Keep the preview in the test process so closing it also releases the port on Windows.
export default async function startPreview() {
  const config = JSON.parse(await readFile(new URL('../vercel.json', import.meta.url), 'utf8'))
  const headers = Object.fromEntries(config.headers[0].headers.map(({key, value}) => [key, value]))
  const server = await preview({
    preview: { host: '127.0.0.1', port: 4175, strictPort: true, headers },
  })
  return () => server.close()
}
