#!/usr/bin/env python3
"""Create a new project from efmooney/hello-world-platform and deploy it.

    python3 new_project.py --setup     # once: check GitHub and Cloudflare, create nothing
    python3 new_project.py my-app
    python3 new_project.py my-app --admin you@example.com --public

Needs: git, the GitHub CLI (`gh auth login`), Python 3.8+.
First run asks for your Cloudflare account ID and a "bootstrap" API token
(dashboard > My Profile > API Tokens > Create Token > "Create Additional Tokens").
"""
import argparse, getpass, json, os, re, secrets, shutil, subprocess, sys, tempfile, time
import urllib.error, urllib.request
from pathlib import Path

TEMPLATE = "efmooney/hello-world-platform"
API = "https://api.cloudflare.com/client/v4"
CONFIG = Path.home() / ".config" / "new-cf-project" / "config.json"
PERMISSIONS = ["Workers Scripts Write", "D1 Write"]


class Fail(Exception):
    pass


def run(*cmd, cwd=None, stdin=None, check=True):
    p = subprocess.run(cmd, cwd=cwd, input=stdin, capture_output=True, text=True)
    if check and p.returncode:
        raise Fail(f"`{' '.join(cmd[:4])} ...` failed:\n{(p.stderr or p.stdout).strip()}")
    return p


def cf(token, method, path, body=None):
    req = urllib.request.Request(
        API + path,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "new-cf-project"},
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)["result"]
    except urllib.error.HTTPError as e:
        raise Fail(f"Cloudflare {method} {path} -> {e.code}: {e.read().decode(errors='replace')[:400]}")
    except urllib.error.URLError as e:
        raise Fail(f"Could not reach Cloudflare: {e.reason}")


def load_config():
    cfg = json.loads(CONFIG.read_text()) if CONFIG.exists() else {}
    account = os.environ.get("CLOUDFLARE_ACCOUNT_ID") or cfg.get("account_id")
    token = os.environ.get("CF_BOOTSTRAP_TOKEN") or cfg.get("bootstrap_token")
    if account and token:
        return account, token
    print("First-time setup (see the top of this script).")
    account = account or input("Cloudflare account ID: ").strip()
    token = token or getpass.getpass("Bootstrap API token (hidden): ").strip()
    cf(token, "GET", "/user/tokens/permission_groups")  # fail now if the token is wrong
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(CONFIG, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump({"account_id": account, "bootstrap_token": token}, f)
    print(f"Saved to {CONFIG}")
    return account, token


def create_token(bootstrap, account, name):
    groups = cf(bootstrap, "GET", "/user/tokens/permission_groups")
    ids = []
    for wanted in PERMISSIONS:
        match = [g for g in groups if g["name"] == wanted]
        if not match:
            raise Fail(f"Permission group not found: {wanted}")
        ids.append({"id": match[0]["id"]})
    result = cf(bootstrap, "POST", "/user/tokens", {
        "name": f"{name} GitHub deploy",
        "policies": [{"effect": "allow", "permission_groups": ids,
                      "resources": {f"com.cloudflare.api.account.{account}": "*"}}],
    })
    return result["id"], result["value"]


def retry_auth(fn, tries=6):
    """A brand-new token can take a few seconds to be accepted everywhere."""
    for attempt in range(tries):
        try:
            return fn()
        except Fail as e:
            if attempt == tries - 1 or not re.search(r"-> (401|403)", str(e)):
                raise
            time.sleep(3)


def sub(root, path, old, new):
    f = root / path
    text = f.read_text(encoding="utf-8")
    if old not in text:
        raise Fail(f"Template changed: {old!r} not found in {path}")
    f.write_bytes(text.replace(old, new).encode("utf-8"))


def customize(root, name, db_id, subdomain, admin):
    title = name.replace("-", " ").title()
    web_url = f"https://{name}-web.{subdomain}.workers.dev"
    for path in ["backend/wrangler.jsonc", "backend/pyproject.toml",
                 ".github/workflows/deploy.yml"]:
        f = root / path
        text = f.read_text(encoding="utf-8")
        for part in ("api", "web", "db"):
            text = text.replace(f"hello-world-{part}", f"{name}-{part}")
        f.write_bytes(text.encode("utf-8"))
    for path in ["frontend/wrangler.jsonc", "frontend/package.json", "frontend/package-lock.json"]:
        sub(root, path, "hello-world-web", f"{name}-web")
    sub(root, "frontend/index.html", "Hello World Platform", title)
    sub(root, "frontend/src/App.jsx", "Hello World Platform", title)
    sub(root, "backend/src/app/main.py", "Hello World API", f"{title} API")

    path = root / "backend/wrangler.jsonc"
    text = path.read_text(encoding="utf-8")
    for key, value in [("database_id", db_id), ("ALLOWED_ORIGIN", web_url), ("ADMIN_EMAILS", admin)]:
        text, count = re.subn(rf'("{key}"\s*:\s*)"[^"]*"',
                              lambda m: m.group(1) + json.dumps(value), text)
        if count != 1:
            raise Fail(f"Template changed: expected one {key} in backend/wrangler.jsonc")
    path.write_bytes(text.encode("utf-8"))
    (root / "README.md").write_text(
        f"# {title}\n\nCreated from [{TEMPLATE}](https://github.com/{TEMPLATE}).\n\n"
        f"- Site: {web_url}\n- API: https://{name}-api.{subdomain}.workers.dev\n\n"
        "Push to `main` to test and deploy.\n", encoding="utf-8")


def check_github():
    for tool in ("git", "gh"):
        if not shutil.which(tool):
            raise Fail(f"`{tool}` is not installed")
    run("gh", "auth", "status")
    headers = run("gh", "api", "-i", "user").stdout
    scopes = re.search(r"(?im)^x-oauth-scopes:(.*)$", headers)
    if scopes and "workflow" not in scopes.group(1):
        raise Fail("GitHub CLI can't push workflow files yet. Run: gh auth refresh -s workflow")
    for key in ("user.name", "user.email"):
        if not run("git", "config", key, check=False).stdout.strip():
            raise Fail(f'Set your git identity first: git config --global {key} "..."')
    return run("gh", "api", "user", "--jq", ".login").stdout.strip()


def setup():
    """Prove both connections work. The only thing left behind is the saved credentials."""
    owner = check_github()
    print(f"GitHub     OK (signed in as {owner})")
    token_id = bootstrap = None
    try:
        account, bootstrap = load_config()
        token_id, token = create_token(bootstrap, account, "setup-check")
        base = f"/accounts/{account}"
        subdomain = retry_auth(lambda: cf(token, "GET", f"{base}/workers/subdomain"))["subdomain"]
        retry_auth(lambda: cf(token, "GET", f"{base}/d1/database"))
        retry_auth(lambda: cf(token, "GET", f"{base}/workers/scripts"))
    except Fail:
        if CONFIG.exists():
            CONFIG.unlink()
            print("Removed the saved Cloudflare credentials so you can enter them again.", file=sys.stderr)
        raise
    finally:
        if token_id:
            try:
                cf(bootstrap, "DELETE", f"/user/tokens/{token_id}")
            except Fail as e:
                print(f"Delete the 'setup-check GitHub deploy' token by hand: {e}", file=sys.stderr)
    print(f"Cloudflare OK (projects will deploy to *.{subdomain}.workers.dev)")
    print("\nReady. When you want a project: python3 new_project.py <name>")


def preflight(name):
    owner = check_github()
    repo = f"{owner}/{name}"
    if run("gh", "repo", "view", repo, check=False).returncode == 0:
        raise Fail(f"GitHub repo {repo} already exists")
    if Path(name).exists():
        raise Fail(f"Folder ./{name} already exists")
    return repo


def main():
    ap = argparse.ArgumentParser(description="Create and deploy a new Cloudflare project")
    ap.add_argument("name", nargs="?", help="lowercase letters, digits and dashes, e.g. my-app")
    ap.add_argument("--setup", action="store_true", help="check connections without creating a project")
    ap.add_argument("--public", action="store_true", help="public repo (default: private)")
    ap.add_argument("--admin", default="", help="comma-separated admin emails")
    args = ap.parse_args()
    name = args.name
    if args.setup:
        if name:
            ap.error("--setup does not take a project name")
        return setup()
    if not name:
        ap.error("give a project name, or --setup")
    if not re.fullmatch(r"[a-z][a-z0-9-]{1,48}[a-z0-9]", name):
        raise Fail("Name must be 3-50 chars: lowercase letters, digits, dashes; start with a letter")

    repo = preflight(name)
    account, bootstrap = load_config()

    # Read-only Cloudflare checks come first, so a failure leaves nothing behind.
    token_id = db_id = token = None
    repo_made = pushed = False
    dest = Path(name).resolve()
    try:
        print("1/5 Creating a Cloudflare API token for this project")
        token_id, token = create_token(bootstrap, account, name)
        info = retry_auth(lambda: cf(token, "GET", f"/accounts/{account}/workers/subdomain"))
        subdomain = info["subdomain"]
        existing = retry_auth(lambda: cf(token, "GET", f"/accounts/{account}/d1/database?name={name}-db"))
        if any(d["name"] == f"{name}-db" for d in existing):
            raise Fail(f"D1 database {name}-db already exists")
        scripts = cf(token, "GET", f"/accounts/{account}/workers/scripts")
        clash = {s["id"] for s in scripts} & {f"{name}-api", f"{name}-web"}
        if clash:
            raise Fail(f"Worker already exists, would be overwritten: {', '.join(sorted(clash))}")

        print("2/5 Creating the D1 database")
        db_id = cf(token, "POST", f"/accounts/{account}/d1/database", {"name": f"{name}-db"})["uuid"]

        print("3/5 Copying the template")
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "t"
            run("git", "-c", "core.autocrlf=false", "clone", "--depth", "1",
                f"https://github.com/{TEMPLATE}.git", str(src))
            shutil.copytree(src, dest, ignore=shutil.ignore_patterns(".git", "scripts"))
        customize(dest, name, db_id, subdomain, args.admin)
        run("git", "init", "-q", cwd=dest)
        run("git", "symbolic-ref", "HEAD", "refs/heads/main", cwd=dest)
        run("git", "add", "-A", cwd=dest)
        run("git", "commit", "-qm", f"Create {name} from {TEMPLATE}", cwd=dest)

        print("4/5 Creating the GitHub repo, secrets and variables")
        run("gh", "repo", "create", repo, "--public" if args.public else "--private")
        repo_made = True
        for key, value in [("CLOUDFLARE_API_TOKEN", token), ("CLOUDFLARE_ACCOUNT_ID", account),
                           ("JWT_SECRET", secrets.token_urlsafe(48))]:
            run("gh", "secret", "set", key, "-R", repo, stdin=value)  # never on the command line
        api_url = f"https://{name}-api.{subdomain}.workers.dev"
        run("gh", "variable", "set", "VITE_API_URL", "-R", repo, "--body", api_url)

        print("5/5 Pushing (this starts the deployment)")
        run("git", "remote", "add", "origin", f"https://github.com/{repo}.git", cwd=dest)
        helper = ["-c", "credential.helper=", "-c", "credential.helper=!gh auth git-credential"]
        run("git", *helper, "push", "-qu", "origin", "main", cwd=dest)
        pushed = True
    except BaseException:
        if not pushed:
            print("\nFailed, cleaning up...", file=sys.stderr)
            undo = []
            if db_id:
                undo.append((f"D1 database {name}-db", f"/accounts/{account}/d1/database/{db_id}", token))
            if token_id:
                undo.append(("API token", f"/user/tokens/{token_id}", bootstrap))
            for label, path, auth in undo:
                try:
                    cf(auth, "DELETE", path)
                    print(f"  removed {label}", file=sys.stderr)
                except Fail as e:
                    print(f"  remove {label} by hand: {e}", file=sys.stderr)
            if repo_made:
                print(f"  delete the empty repo by hand: https://github.com/{repo}/settings", file=sys.stderr)
            if dest.exists() and token_id:
                shutil.rmtree(dest, ignore_errors=True)
        raise

    print("\nWaiting for GitHub Actions...")
    run_id = ""
    for _ in range(20):
        run_id = run("gh", "run", "list", "-R", repo, "-L", "1", "--json", "databaseId",
                     "--jq", ".[0].databaseId", check=False).stdout.strip()
        if run_id:
            break
        time.sleep(3)
    if not run_id:
        raise Fail(f"No workflow run appeared. Check https://github.com/{repo}/actions")
    if subprocess.run(["gh", "run", "watch", run_id, "-R", repo, "--exit-status"]).returncode:
        raise Fail(f"Deployment did not succeed. See: gh run view {run_id} -R {repo} --log-failed\n"
                   f"After fixing, push again or run: gh run rerun {run_id} -R {repo} --failed")
    print(f"\nDone.\n  Repo:   https://github.com/{repo}\n  Folder: {dest}\n"
          f"  Site:   https://{name}-web.{subdomain}.workers.dev\n  API:    {api_url}/docs")


if __name__ == "__main__":
    try:
        main()
    except Fail as e:
        sys.exit(f"Error: {e}")
    except KeyboardInterrupt:
        sys.exit("\nCancelled")
