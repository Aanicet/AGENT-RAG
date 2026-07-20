# TLS certificates

Place your certificate chain and private key here for HTTPS:

- `fullchain.pem`
- `privkey.pem`

Then uncomment the HTTPS `server` block in `nginx/nginx.conf`.

For Let's Encrypt via certbot:

```sh
certbot certonly --standalone -d your-domain.example.com
cp /etc/letsencrypt/live/your-domain.example.com/fullchain.pem ./fullchain.pem
cp /etc/letsencrypt/live/your-domain.example.com/privkey.pem ./privkey.pem
```
