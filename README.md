# opencliwe

CLI client and Python library for the [OpenClaw](https://openclaw.ai) AI gateway.

Talk to your OpenClaw agent from the terminal. Also works as a library for registering slash commands that OpenClaw can invoke on your machine.

## Install

```bash
# From PyPI
pip install opencliwe

# Or with uv
uv pip install opencliwe

# From source
git clone https://github.com/clausd/opencliwe.git
cd opencliwe
uv sync
```

## Quick start

### 1. Configure

```bash
opencliwe init
```

This creates `~/.opencliwe/config.toml`:

```toml
[gateway]
host = "127.0.0.1"
port = 18789
token = "your-gateway-token"

[ssh]
host = "your-server.example.com"
user = "root"

[agent]
id = "main"
```

You can also use environment variables instead:

```bash
export OPENCLAW_TOKEN="your-gateway-token"
export OPENCLAW_SSH_HOST="your-server.example.com"
export OPENCLAW_SSH_USER="root"
```

### 2. Chat

```bash
opencliwe chat
```

This opens an SSH tunnel to your gateway, connects via WebSocket, and drops you into a chat REPL:

```
Opening SSH tunnel to root@your-server.example.com...
Connected to OpenClaw (agent: main)
Type /quit to exit.

you> hello!
claw> Hi there! How can I help you today?
you> /quit
SSH tunnel closed.
```

### 3. One-shot message

```bash
opencliwe send "What's the weather like?"
```

## Library usage

opencliwe doubles as a library. Register Python functions as slash commands that your OpenClaw agent can invoke:

```python
import opencliwe as oc

@oc.command('lookup', query=str)
def lookup(query):
    """Search local database and return results."""
    results = my_db.search(query)
    return f"Found {len(results)} results: {results}"

@oc.command('deploy', service=str, version=str)
def deploy(service, version):
    """Deploy a service version."""
    do_deploy(service, version)
    return f"Deployed {service} v{version}"

# Interactive mode (chat + commands)
oc.run()

# Or headless mode (command farm only, no terminal I/O)
oc.run(headless=True)
```

When running, opencliwe watches the agent's responses for `/commandname args` patterns and automatically dispatches them to your registered functions. Results are sent back to the agent.

### Config overrides

```python
oc.run(
    headless=True,
    token="my-token",
    ssh_host="server.example.com",
    ssh_user="root",
    agent_id="worker",
)
```

## CLI reference

| Command | Description |
|---------|-------------|
| `opencliwe init` | Interactive config setup |
| `opencliwe chat` | Interactive chat session |
| `opencliwe chat --no-tunnel` | Chat without SSH tunnel (gateway already reachable) |
| `opencliwe chat --agent worker` | Chat with a specific agent |
| `opencliwe send "message"` | Send one message, print response, exit |
| `opencliwe send "msg" --no-tunnel` | One-shot without SSH tunnel |
| `opencliwe send "msg" --agent worker` | One-shot targeting a specific agent |

## Config

### File: `~/.opencliwe/config.toml`

```toml
[gateway]
host = "127.0.0.1"     # Gateway host (default: 127.0.0.1)
port = 18789            # Gateway port (default: 18789)
token = "..."           # Gateway auth token
tls = false             # Use wss:// (default: false)

[ssh]
host = "server.com"     # SSH host for tunnel
user = "root"           # SSH user
identity = "~/.ssh/key" # SSH key (optional)
remote_port = 18789     # Remote gateway port
local_port = 18789      # Local tunnel port

[agent]
id = "main"             # Agent ID
session = "main"        # Session key
```

### Environment variables

| Variable | Maps to |
|----------|---------|
| `OPENCLAW_TOKEN` | `gateway.token` |
| `OPENCLAW_HOST` | `gateway.host` |
| `OPENCLAW_PORT` | `gateway.port` |
| `OPENCLAW_SSH_HOST` | `ssh.host` |
| `OPENCLAW_SSH_USER` | `ssh.user` |
| `OPENCLAW_SSH_IDENTITY` | `ssh.identity` |
| `OPENCLAW_AGENT_ID` | `agent.id` |
| `OPENCLAW_SESSION` | `agent.session` |

Environment variables override the config file.

## How it works

1. **SSH tunnel** (if configured): spawns `ssh -N -L 18789:127.0.0.1:18789 user@host`
2. **Device identity**: generates an Ed25519 keypair (stored in `~/.opencliwe/device.json`), signs the gateway's challenge nonce to prove identity. Deleting `device.json` will generate a fresh keypair on next connect
3. **WebSocket handshake**: connects to the gateway using the [OpenClaw gateway protocol](https://docs.openclaw.ai/cli/gateway) (challenge → signed connect → hello-ok with operator scopes)
4. **Chat**: sends messages via `chat.send` RPC, receives streamed responses via `agent` and `chat` events
5. **Commands**: watches agent responses for `/command` patterns, dispatches to registered Python functions, sends results back

## License

MIT
