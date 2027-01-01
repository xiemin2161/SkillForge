"""Read-only, redacted diagnostics. No network unless an explicit probe is requested."""
import argparse
import json
import os
from pathlib import Path
import re
import socket
import stat
import subprocess
import sys

PAIRS = (
    ("HTTP_PROXY", "http_proxy"), ("HTTPS_PROXY", "https_proxy"),
    ("NO_PROXY", "no_proxy"), ("ALL_PROXY", "all_proxy"),
)
VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+")
ENDPOINT = "codex-cloud-backend.chatgpt.com"
CODES = {
    "ETIMEDOUT", "ECONNREFUSED", "ECONNRESET", "EHOSTUNREACH",
    "ENETUNREACH", "ENOTFOUND", "EAI_AGAIN", "CERT_HAS_EXPIRED",
    "SELF_SIGNED_CERT_IN_CHAIN", "DEPTH_ZERO_SELF_SIGNED_CERT",
    "UNABLE_TO_VERIFY_LEAF_SIGNATURE", "ERR_TLS_CERT_ALTNAME_INVALID",
    "UNABLE_TO_GET_ISSUER_CERT_LOCALLY", "ERR_PROXY_TUNNEL",
    "ERR_HTTP_PROXY_CONNECT", "ERR_HTTP_PROXY_CONNECTION_FAILED",
}
KINDS = {"http_response", "upgrade", "error", "timeout"}
# Built-in modules only; fixed public reachability target. No cookies, tokens, body,
# redirects, WebSocket frames or client identifiers. Never log raw error messages.
PROBE_JS = r"""
const https = require('node:https');
const crypto = require('node:crypto');
const mode = process.argv[1];
const ms = Number(process.argv[2]) * 1000;
const start = Date.now();
let req, timer, finished = false, agent;
function finish(result, code = null, status = null, verified = null) {
  if (finished) return;
  finished = true;
  clearTimeout(timer);
  console.log(JSON.stringify({result, code, http_status:status, tls_verified:verified, ms:Date.now()-start}));
  if (req) req.destroy();
  if (agent && mode === 'proxy') agent.destroy();
}
function tlsVerified(sock) {
  return !!(sock && sock.encrypted && sock.authorized === true);
}
try {
  if (!['proxy','default'].includes(mode)) throw new Error('mode');
  agent = mode === 'proxy' ? new https.Agent({proxyEnv:process.env}) : https.globalAgent;
  timer = setTimeout(() => finish('timeout', 'ETIMEDOUT'), ms);
  req = https.request({
    hostname:'codex-cloud-backend.chatgpt.com', port:443, path:'/',
    method:'GET', agent, rejectUnauthorized:true,
    headers:{
      Connection:'Upgrade', Upgrade:'websocket',
      'Sec-WebSocket-Version':'13',
      'Sec-WebSocket-Key':crypto.randomBytes(16).toString('base64')
    }
  }, res => {
    finish('http_response', null, res.statusCode, tlsVerified(res.socket));
    res.destroy();
  });
  req.on('upgrade', (res, sock) => {
    finish('upgrade', null, res.statusCode, tlsVerified(sock));
    sock.destroy();
  });
  req.on('error', e => finish('error', typeof e.code === 'string' ? e.code : 'UNKNOWN'));
  req.end();
} catch (e) {
  finish('error', typeof e.code === 'string' ? e.code : 'UNKNOWN');
}
"""


def inventory(env):
    """Only presence/case-conflict indicators; never output proxy values."""
    indicators = {}
    for upper, lower in PAIRS:
        high, low = env.get(upper), env.get(lower)
        indicators[upper] = {
            "upper_present": bool(high), "lower_present": bool(low),
            "case_values_differ": bool(high and low and high != low),
        }
    return {
        "platform": sys.platform,
        "shell_proxy_env": indicators,
        "shell_env_proxy_enabled": env.get("NODE_USE_ENV_PROXY") == "1",
        "scope": "diagnostic_process_only_not_desktop",
    }


def agent_supported(version):
    if not isinstance(version, str) or not VERSION.fullmatch(version):
        return False
    major, minor, _patch = map(int, version.split("."))
    return major >= 25 or (major == 24 and minor >= 5) or (major == 22 and minor >= 21)


def isolated_env(current, proxy_port=None):
    # Do not pass inherited account credentials, preload flags, TLS overrides or
    # ambient proxy URLs. Only known OS essentials, and synthetic probe-local values.
    env = {k: current[k] for k in ("SystemRoot", "SYSTEMROOT", "WINDIR") if current.get(k)}
    if proxy_port is not None:
        proxy = f"http://127.0.0.1:{proxy_port}"
        loopback = "localhost,127.0.0.1,::1,[::1]"
        env.update(NODE_USE_ENV_PROXY="1", HTTP_PROXY=proxy, HTTPS_PROXY=proxy,
                   http_proxy=proxy, https_proxy=proxy,
                   NO_PROXY=loopback, no_proxy=loopback)
    return env


def node_file_allowed(node):
    """Structural check only; caller must independently verify official origin/signature."""
    try:
        path = Path(node)
        return (path.is_absolute() and path.name.lower() in {"node", "node.exe"}
                and path.resolve(strict=True) == path and not path.is_symlink()
                and stat.S_ISREG(path.lstat().st_mode) and os.access(path, os.X_OK))
    except (OSError, RuntimeError, TypeError, ValueError):
        return False


def get_version(node):
    if not node_file_allowed(node):
        return None
    try:
        completed = subprocess.run(
            [str(node), "-p", "process.versions.node"], env=isolated_env(os.environ),
            capture_output=True, text=True, timeout=5, check=False,
        )
        value = completed.stdout.strip()
        return value if completed.returncode == 0 and VERSION.fullmatch(value) else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def listener(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            return True
    except OSError:
        return False


def probe(node, mode, timeout, proxy_port=None):
    if mode not in ("proxy", "default") or not 2 <= timeout <= 15:
        raise ValueError("invalid probe mode or timeout")
    if mode == "proxy" and (type(proxy_port) is not int or not 1 <= proxy_port <= 65535):
        raise ValueError("explicit loopback proxy port required")
    if mode == "default" and proxy_port is not None:
        raise ValueError("default probe must not use the explicit proxy")
    if not node_file_allowed(node):
        return {"result": "node_path_invalid"}
    try:
        completed = subprocess.run(
            [str(node), "-e", PROBE_JS, mode, str(timeout)],
            env=isolated_env(os.environ, proxy_port), capture_output=True,
            text=True, timeout=timeout + 3, check=False,
        )
        if completed.returncode != 0:
            return {"result": "probe_failed"}
        raw = json.loads(completed.stdout)
        if (not isinstance(raw, dict) or set(raw) != {"result", "code", "http_status", "tls_verified", "ms"}
                or not isinstance(raw["result"], str) or raw["result"] not in KINDS):
            return {"result": "invalid_probe_result"}
        kind, status, verified, elapsed, code = (raw[k] for k in ("result", "http_status", "tls_verified", "ms", "code"))
        # Treat receipt fields as a closed discriminated union; never accept contradictory
        # success/status/error combinations or unexpected raw output fields.
        if kind in ("upgrade", "http_response"):
            expected_status = (status == 101) if kind == "upgrade" else (type(status) is int and 200 <= status <= 599)
            if (type(status) is not int or not expected_status or type(verified) is not bool
                    or code is not None):
                return {"result": "invalid_probe_result"}
        else:
            if (status is not None or verified is not None or not isinstance(code, str) or not code.strip()
                    or (kind == "timeout" and code != "ETIMEDOUT")):
                return {"result": "invalid_probe_result"}
        if type(elapsed) is not int or elapsed < 0 or elapsed > (timeout + 3) * 1000:
            return {"result": "invalid_probe_result"}
        code = code if code in CODES else "other" if code is not None else None
        return {"result": kind, "http_status": status, "tls_verified": verified,
                "ms": elapsed, "code": code}
    except subprocess.TimeoutExpired:
        return {"result": "timeout", "code": "subprocess_deadline"}
    except (OSError, ValueError, TypeError):
        return {"result": "probe_failed"}


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--node", type=Path, help="canonical non-symlink executable node/node.exe from verified official package")
    parser.add_argument("--verified-node", action="store_true", help="attest independent verification of actual official origin/signature; helper does not verify signatures")
    parser.add_argument("--probe", action="store_true", help="explicitly authorized no-credential network probe")
    parser.add_argument("--proxy-port", type=int, help="actual approved HTTP proxy loopback port")
    parser.add_argument("--compare-default", action="store_true", help="also test direct default agent; only when policy allows")
    parser.add_argument("--timeout", type=int, default=8)
    args = parser.parse_args(argv)
    if args.node is not None and (not args.verified_node or not node_file_allowed(args.node)):
        parser.error("explicitly independently verified official executable Node, canonical path, required")
    if args.node is None and args.verified_node:
        parser.error("verification flag requires actual Node path")
    if not 2 <= args.timeout <= 15:
        parser.error("timeout must be between 2 and 15 seconds")
    if args.probe:
        if args.node is None or args.proxy_port is None or not 1 <= args.proxy_port <= 65535:
            parser.error("probe requires verified Node and explicitly approved loopback HTTP proxy port")
    elif args.proxy_port is not None or args.compare_default:
        parser.error("network probe requires explicit --probe")
    return args


def diagnose(args):
    result = {
        "schema": 1, **inventory(os.environ),
        "node_version": None, "explicit_agent_version_supported": None,
        "network_probe_requested": args.probe,
        "network_probes": {},
        "authenticated_application_recovery": "not_tested",
    }
    if args.node is not None:
        # Recheck path before invocation. Verification is an explicit human/host
        # attestation, not a claim that this helper validates a package signature.
        if not args.verified_node or not node_file_allowed(args.node):
            result["explicit_agent_version_supported"] = False
            result["node_validation"] = "rejected"
        else:
            version = get_version(args.node)
            result["node_version"] = version
            result["explicit_agent_version_supported"] = agent_supported(version)
            result["node_validation"] = "path_checked_origin_attested_not_auto_verified"
    if args.probe:
        if not result["explicit_agent_version_supported"]:
            result["network_probes"]["proxy"] = {"result": "node_version_not_verified_supported"}
        elif not listener(args.proxy_port):
            result["network_probes"]["proxy"] = {"result": "loopback_listener_unreachable"}
        else:
            result["network_probes"]["proxy"] = probe(args.node, "proxy", args.timeout, args.proxy_port)
            if args.compare_default:
                result["network_probes"]["default"] = probe(args.node, "default", args.timeout)
    return result


def main(argv=None):
    args = parse_args(argv)
    print(json.dumps(diagnose(args), ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
