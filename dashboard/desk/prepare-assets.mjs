import { createHash } from 'node:crypto'
import { mkdir, readFile, writeFile } from 'node:fs/promises'

const photos = {
  '1564501049412-61c2a3083791': '07675b2839beef0aae2c83dc155c649e567c27868ef591d3a3585c65d6e891b3',
  '1566073771259-6a8506099945': '19c09c75671655e187c7e51fef739cb00812f1cc2f4d6fa3d7baabcb66e0cc95',
}
await mkdir('public', { recursive: true })
await Promise.all(
  Object.entries(photos).map(async ([id, hash]) => {
    const file = 'public/' + id + '.jpg'
    const verified = (data) => createHash('sha256').update(data).digest('hex') === hash
    try {
      if (verified(await readFile(file))) return
      throw new Error('Unexpected local image: ' + file)
    } catch (error) {
      if (error.code !== 'ENOENT') throw error
    }
    try {
      const response = await fetch('https://images.unsplash.com/photo-' + id + '?w=1350&q=85', {
        signal: AbortSignal.timeout(10000),
      })
      const bytes = Buffer.from(await response.arrayBuffer())
      if (!response.ok || !verified(bytes)) throw new Error('Unverified image')
      await writeFile(file, bytes)
    } catch {
      console.warn('Optional hotel photo unavailable. Using the built-in background.')
    }
  }),
)
