// The public directory is injected at flow generation. No credential is embedded.
const web = global.get('deskWeb') || '/opt/hotel-dashboard/web'
msg.headers = {
    'Cache-Control': 'no-store',
    'Content-Type': 'text/html; charset=utf-8',
    'Content-Security-Policy': "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
    'Referrer-Policy': 'no-referrer',
    'X-Content-Type-Options': 'nosniff',
}
try {
    const html = await global.get('fs').readFile(web + '/index.html', 'utf8')
    msg.payload = html.replace('__HOTEL_SITES__', directory)
} catch {
    msg.statusCode = 503
    msg.payload = 'The desk interface is unavailable. Check the local dashboard build.'
}
return msg
