# Search installer

Installs the hybrid product search for online shops: keyword and vector search, an admin panel and an API for the shop.

## Requirements

| Item | Value |
|---|---|
| OS | Linux, `amd64` |
| Software | Docker with Compose v2, git |
| Memory | 4 GB RAM |
| Disk | 5 GB free |

Measured with 90,000 products: 1.3 GB RAM at rest, up to 2.3 GB more while vectors are computed during an import; 2.4 GB of images and 1.3 GB of search index data.

## Install

```bash
git clone https://github.com/emacom/search-installer.git
cd search-installer
./install.sh
```

`install.sh` creates `.env` with generated passwords, starts the stack and prints the panel address, login and password.

## Domain and HTTPS

Set the domain in `.env` before the first run, or later and run `./install.sh` again:

```bash
DOMAIN=search.example.com
HTTP_BIND=80
HTTPS_BIND=443
```

| Requirement | Value |
|---|---|
| DNS | `A` record of `DOMAIN` points to this server |
| Ports | 80 and 443 free and open in the firewall |
| Certificate | Issued and renewed automatically (Let's Encrypt) |

| Address | Content |
|---|---|
| `https://DOMAIN/panel` | Admin panel |
| `https://DOMAIN/api/search` | Search API for the shop |
| `https://DOMAIN/api/import/...` | Import API for the shop (paid license) |

## Behind your own nginx

Leave `DOMAIN` empty. The stack listens on `127.0.0.1:8081` (`HTTP_BIND`). Add to the server block of your site:

```nginx
location ~ ^/(panel|api)(/|$) {
    proxy_pass http://127.0.0.1:8081;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    client_max_body_size 210m;
    proxy_read_timeout 300s;
}
```

## Update

```bash
git pull
./install.sh
```

`install.sh` installs the highest release tag of the current checkout. With a paid license it stops at the last release covered by `updates_until` and prints the command for that release.

| Command | Effect |
|---|---|
| `./install.sh` | Latest release |
| `./install.sh v0.1.3` | Given release |

## Backup

```bash
./install.sh backup
./install.sh restore backups/search-20261208-142601.tar.gz
```

| Item | Value |
|---|---|
| Archive | `backups/search-<date>-<time>.tar.gz`, readable by the owner only |
| Content | `.env`, license file, PostgreSQL dump (shops, keys, jobs, search log, synonyms, rules), Meilisearch dump (products with vectors) |
| Restore | Replaces all data and `.env`, then installs the stack; works on a new server with a fresh clone |
| Measured | 90,000 products: 108 s backup, 311 MB archive, 107 s Meilisearch import on restore |

Copy archives to another machine. `install.sh` does not delete old archives.

## License

Without a license file the free edition runs: 1 shop, 1,000 products. A paid license unlocks all features without reinstalling:

```bash
cp license.json license/license.json
./install.sh
```

The panel start page shows the edition, the owner and the update period.

## Files

| Path | Content |
|---|---|
| `.env` | Passwords, keys, version, domain; keep it private |
| `license/license.json` | License file |
| `docker-compose.yml` | Services and volumes |
