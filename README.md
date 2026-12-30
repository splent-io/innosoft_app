# innosoft_app

The website of the InnoSoft Days, with its editions, events, team and partners. Derived from the `cms_spl` product line.

If you join the team that runs it, start with [RELEVO.md](RELEVO.md), in Spanish.

## Try it on your computer

You need Docker, Git and Make. On Windows, run everything inside WSL.

### 1. Prepare the workspace

The last command opens the SPLENT terminal. If you
already have a workspace, only clone the product in it.

```bash
touch ~/.gitconfig
mkdir splent_workspace && cd splent_workspace
git clone https://git.splent.io/splent-io/splent_framework.git
git clone https://git.splent.io/splent-io/splent_cli.git
git clone https://git.splent.io/splent-io/innosoft_app.git
cd splent_cli && make setup
```

### 2. Start the product

Run these in the SPLENT terminal. The first time takes
a few minutes. The last one prints the address to open.

```bash
splent product:select innosoft_app
splent product:derive --dev
splent product:port
```

## Put it in production

You need a Linux server with Docker and Git. The image is already built, so
SPLENT is not installed there.

### 1. Download it

```bash
git clone https://git.splent.io/splent-io/innosoft_app.git
cd innosoft_app/deploy
cp .env.example .env
```

### 2. Set it up

This gives a random value to every required password that is
still empty. If `.env` has an empty `NGINX_SERVER_NAME`, write your domain in it.

```bash
for v in $(grep -A1 "^# required" .env | grep -oE "^[A-Z_]+_(SECRET|KEY|PASSWORD|TOKEN)"); do
  sed -i "s|^$v=$|$v=$(openssl rand -hex 32)|" .env
done
```

### 3. Start it

In a minute it answers on the server at
`http://localhost:5800`.

```bash
docker compose up -d
```

### 4. Create your account

It starts with no users. Write your own address, and
it asks for a password.

```bash
docker compose exec innosoft_app_web_deploy splent feature:auth create-user you@example.com --role admin
```

### Update it later

Run these in the same folder.

```bash
git pull
docker compose pull
docker compose up -d
```

## Everyday commands

Run them in the SPLENT terminal.

| Command | What it does |
|---------|--------------|
| `splent product:up --dev` | Start the product |
| `splent product:down --dev` | Stop it |
| `splent product:logs` | See what the app says |
| `splent feature:status` | See its features |
| `splent doctor` | Diagnose the workspace |

The rest is in the [documentation](https://docs.splent.io).
