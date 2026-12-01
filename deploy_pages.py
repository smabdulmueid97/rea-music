"""Deploy web/ to Cloudflare Pages Direct Upload. JWT in /tmp/pages-jwt.txt (30 min)."""
import json, base64, os, urllib.request
from blake3 import blake3
jwt = open('/tmp/pages-jwt.txt').read().strip()
web = os.path.expanduser('~/workspace/reverse-engineer-music/web')
files = [('index.html','text/html'), ('style.css','text/css'), ('app.js','text/javascript'),
         ('ads-config.js','text/javascript'), ('ads.js','text/javascript'),
         ('privacy.html','text/html'), ('about.html','text/html'),
         ('contact.html','text/html'), ('ads.txt','text/plain')]
manifest, payload = {}, []
for fn, ct in files:
    data = open(os.path.join(web, fn),'rb').read()
    b64 = base64.b64encode(data).decode()
    ext = fn.rsplit('.',1)[-1]
    key = blake3((b64+ext).encode()).hexdigest()[:32]
    manifest['/'+fn] = key
    payload.append({"key": key, "value": b64, "metadata": {"contentType": ct}, "base64": True})
    print(fn, key)
def post(url, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method='POST',
        headers={'Authorization': f'Bearer {jwt}', 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req) as r:
        print(url, r.status, r.read().decode()[:1000])
post('https://api.cloudflare.com/client/v4/pages/assets/upload', payload)
post('https://api.cloudflare.com/client/v4/pages/assets/upsert-hashes', {"hashes": list(manifest.values())})
json.dump(manifest, open('/tmp/pages-manifest.json','w'), indent=2)
print('manifest', manifest)
