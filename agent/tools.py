"""Tool definitions for the coding agent using E2B sandbox."""
from langchain.tools import tool
from e2b_code_interpreter import Sandbox
import os
import base64
from typing import Optional, Dict
from dotenv import load_dotenv

load_dotenv()

# Global sandbox instances cache
_sandboxes: Dict[str, Sandbox] = {}


def get_sandbox(session_id: str):
    """
    Initialize or retrieve an E2B Sandbox instance for a session.
    
    Args:
        session_id: Unique session identifier
        
    Returns:
        Sandbox: E2B Sandbox instance
    """
    if session_id not in _sandboxes:
        api_key = os.getenv("E2B_API_KEY")
        if not api_key:
            raise ValueError("E2B_API_KEY not found in environment variables")
        
        # Create new sandbox instance with explicit API key
        sandbox = Sandbox.create(api_key=api_key)
        _sandboxes[session_id] = sandbox
        print(f"✅ Created new E2B sandbox for session: {session_id}")
        print(f"   Sandbox ID: {sandbox.sandbox_id}")
        
        # Save sandbox ID to database
        try:
            from database import SessionLocal
            from models import ActiveSession
            db = SessionLocal()
            db_session = db.query(ActiveSession).filter(ActiveSession.id == session_id).first()
            if db_session:
                db_session.e2b_sandbox_id = sandbox.sandbox_id
                db.commit()
                print(f"   💾 Saved sandbox ID to database!")
                
                # --- AUTO CLONE REPO ---
                if db_session.repo_url and db_session.user_id:
                    try:
                        from models import User
                        from encryption import decrypt_token
                        
                        user = db.query(User).filter(User.id == db_session.user_id).first()
                        if user and user.github_pat:
                            pat = decrypt_token(user.github_pat)
                            repo_url = db_session.repo_url
                            
                            # Authenticated Clone URL
                            auth_clone_url = repo_url.replace("https://github.com/", f"https://{pat}@github.com/")
                            if not auth_clone_url.endswith(".git"):
                                auth_clone_url += ".git"
                            
                            print(f"   📦 Auto-cloning {repo_url}...")
                            
                            # Configure Git
                            sandbox.commands.run('git config --global user.email "bot@continuity.chat"')
                            sandbox.commands.run('git config --global user.name "Continuity Bot"')
                            
                            # Clone to /home/user/repo
                            clone_cmd = f"git clone {auth_clone_url} /home/user/repo"
                            res = sandbox.commands.run(clone_cmd)
                            
                            if res.exit_code == 0:
                                print(f"   ✅ Repository cloned to /home/user/repo")
                                # Create a .env file if needed or other setup?
                            else:
                                print(f"   ❌ Clone failed: {res.stderr}")
                    except Exception as e:
                        print(f"   ❌ Auto-clone error: {e}")
                # -----------------------
                
            else:
                print(f"   ⚠️ Session {session_id} not found in database")
            db.close()
        except Exception as e:
            print(f"   ⚠️ Could not save to database: {e}")
    
    return _sandboxes[session_id]


def close_sandbox(session_id: str):
    """
    Close and remove a sandbox instance.
    
    Args:
        session_id: Session identifier
    """
    if session_id in _sandboxes:
        _sandboxes[session_id].kill()
        del _sandboxes[session_id]
        print(f"🔒 Closed sandbox for session: {session_id}")


@tool
def read_file(path: str, session_id: str = "default"):
    """
    Read content from a file in the sandbox.
    
    Args:
        path: Path to the file to read
        session_id: Session identifier
        
    Returns:
        str: File content or error message
    """
    try:
        sandbox = get_sandbox(session_id)
        
        # Resolve path: default to /home/user/repo for relative paths
        if not path.startswith('/'):
            path = f"/home/user/repo/{path}"
            
        # Use run_code to read file
        result = sandbox.run_code(f"with open('{path}', 'r') as f: print(f.read())")
        if result.error:
            # Try plain /home/user/ path as fallback?
            if path.startswith("/home/user/repo/"):
                fallback = path.replace("/home/user/repo/", "/home/user/")
                res2 = sandbox.run_code(f"with open('{fallback}', 'r') as f: print(f.read())")
                if not res2.error:
                    return (res2.text or "").strip()
            return f"Error reading file {path}: {result.error.value}"
        return (result.text or "").strip()
    except Exception as e:
        return f"Error reading file {path}: {str(e)}"


@tool
def write_file(path: str, content: str, session_id: str = "default"):
    """
    Write content to a file in the sandbox.
    
    Args:
        path: Path to the file to write
        content: Content to write
        session_id: Session identifier
        
    Returns:
        str: Success message or error
    """
    try:
        sandbox = get_sandbox(session_id)
        
        # Resolve path: default to /home/user/repo for relative paths
        if not path.startswith('/'):
            # Ensure folder exists
            run_result = sandbox.commands.run(f"mkdir -p /home/user/repo/{os.path.dirname(path)}") if '/' in path else None
            path = f"/home/user/repo/{path}"
            
        # Escape content for Python string
        escaped_content = content.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n")
        # Use run_code to write file
        result = sandbox.run_code(f"with open('{path}', 'w') as f: f.write('{escaped_content}'); print('Success')")
        if result.error:
            return f"Error writing file {path}: {result.error.value}"
        return f"✅ Successfully wrote to {path}"
    except Exception as e:
        return f"Error writing file {path}: {str(e)}"


@tool
def run_terminal(command: str, session_id: str = "default"):
    """
    Execute a shell command in the sandbox and return output.
    
    Args:
        command: Shell command to execute
        session_id: Session identifier
        
    Returns:
        str: Combined stdout and stderr output
    """
    try:
        sandbox = get_sandbox(session_id)
        
        # Determine working directory context
        # If auto-cloned, prefer /home/user/repo unless absolute paths involved
        # Simplest: wrap in cd /home/user/repo (if it exists)
        
        cmd_wrapper = f"if [ -d '/home/user/repo' ]; then cd /home/user/repo; fi; {command}"
        
        result = sandbox.commands.run(cmd_wrapper)
        
        output = []
        if result.stdout:
            output.append(f"STDOUT:\n{result.stdout}")
        if result.stderr:
            output.append(f"STDERR:\n{result.stderr}")
        
        if not output:
            return f"✅ Command '{command}' executed successfully (no output)"
        
        return "\n".join(output)
    except Exception as e:
        return f"Error executing command '{command}': {str(e)}"


@tool
def list_files(path: str = ".", session_id: str = "default"):
    """
    List files and directories in the sandbox.
    
    Args:
        path: Directory path to list (default: current directory)
        session_id: Session identifier
        
    Returns:
        str: Directory listing or error message
    """
    try:
        sandbox = get_sandbox(session_id)
        
        # Resolve path: default to /home/user/repo for relative paths
        if path == "." or not path.startswith('/'):
            path = f"/home/user/repo/{path}" if path != "." else "/home/user/repo"
            
        # Use commands.run for ls
        result = sandbox.commands.run(f"ls -la {path}")
        
        if result.exit_code != 0:
            # Fallback to plain ls if /home/user/repo not found?
            if "/home/user/repo" in path:
                fallback = path.replace("/home/user/repo", "/home/user")
                res2 = sandbox.commands.run(f"ls -la {fallback}")
                if res2.exit_code == 0:
                    return f"Files in {fallback} (repo not found):\n{res2.stdout}"
            
            return f"Error listing files in {path}: {result.stderr}"
        
        return f"Files in {path}:\n{result.stdout}"
    except Exception as e:
        return f"Error listing files in {path}: {str(e)}"


@tool
def capture_screenshot(url: str = "http://localhost:3000", session_id: str = "default"):
    """
    Capture a screenshot of a web page using Playwright.
    
    Args:
        url: URL to capture screenshot of
        session_id: Session identifier
        
    Returns:
        dict: Dictionary with 'image_data' and 'caption'
    """
    try:
        sandbox = get_sandbox(session_id)
        
        # Install playwright if needed
        sandbox.commands.run("npm install -g playwright")
        sandbox.commands.run("playwright install chromium")
        
        # Write screenshot script
        script = f"""
const {{ chromium }} = require('playwright');
(async () => {{
  const browser = await chromium.launch();
  const page = await browser.newPage();
  await page.goto('{url}');
  await page.screenshot({{ path: 'preview.png' }});
  await browser.close();
}})();
"""
        result = sandbox.run_code(f"with open('/tmp/screenshot.js', 'w') as f: f.write('''{script}''')")
        
        # Execute script
        result = sandbox.commands.run("node /tmp/screenshot.js")
        
        if result.exit_code != 0:
            return {
                "image_data": None,
                "caption": f"Screenshot failed: {result.stderr}",
                "error": True
            }
        
        # Read screenshot file
        result = sandbox.run_code("import base64; with open('preview.png', 'rb') as f: print(base64.b64encode(f.read()).decode())")
        
        if result.error:
            return {
                "image_data": None,
                "caption": f"Error reading screenshot: {result.error.value}",
                "error": True
            }
        
        return {
            "image_data": result.text.strip(),
            "caption": f"Screenshot captured from {url}",
            "error": False
        }
        
    except Exception as e:
        return {
            "image_data": None,
            "caption": f"Error capturing screenshot: {str(e)}",
            "error": True
        }


@tool
def create_pr(title: str, body: str, session_id: str = "default") -> str:
    """
    Commit changes, push to a new branch, and create a Pull Request.
    
    Args:
        title: PR title
        body: PR description
        session_id: Session identifier
        
    Returns:
        str: Success message with PR URL or error
    """
    try:
        sandbox = get_sandbox(session_id)
        
        # 1. Retrieve session info
        from database import SessionLocal
        from models import ActiveSession, User
        from encryption import decrypt_token
        import httpx
        import time
        import secrets
        
        db = SessionLocal()
        session = db.query(ActiveSession).filter(ActiveSession.id == session_id).first()
        
        if not session:
            db.close()
            return f"Error: Session {session_id} not found"
            
        repo_url = session.repo_url
        if not repo_url:
            db.close()
            return "Error: No repository URL linked to this session. Please use /repos to select one."
            
        user_id = session.user_id
        
        # Get User's PAT
        user = db.query(User).filter(User.id == user_id).first()
        if not user or not user.github_pat:
            db.close()
            return "Error: User or GitHub PAT not found"
            
        # Decrypt PAT
        try:
            github_pat = decrypt_token(user.github_pat)
        except Exception as e:
            db.close()
            return f"Error decrypting PAT: {str(e)}"
            
        db.close()
        
        # Parse owner/repo from URL
        # URL format: https://github.com/owner/repo or https://github.com/owner/repo.git
        clean_url = repo_url.rstrip(".git")
        parts = clean_url.split("github.com/")
        if len(parts) != 2:
            return f"Invalid repo URL format: {repo_url}"
        
        owner_repo = parts[1]
        owner, repo_name = owner_repo.split("/")
        
        # 2. Configure Git
        setup_cmds = [
            'git config --global user.email "bot@continuity.chat"',
            'git config --global user.name "Continuity Bot"'
        ]
        for cmd in setup_cmds:
            sandbox.commands.run(cmd)
        
        # 3. Determine Git Context
        work_dir = "."
        
        # Check if /home/user/repo exists and is a git repo (preferred)
        check_home_repo = sandbox.commands.run("test -d /home/user/repo/.git && echo yes")
        
        if "yes" in check_home_repo.stdout:
            work_dir = "/home/user/repo"
        else:
            # Check if current directory is a git repo
            check_git = sandbox.commands.run("git rev-parse --git-dir 2>/dev/null")
            if check_git.exit_code != 0:
                # Not a git repo - need to clone and copy files
                print("📦 Cloning repository first...", flush=True)
                
                # Get list of files in /home before cloning
                files_result = sandbox.commands.run("find /home -type f -name '*' 2>/dev/null | head -20")
                user_files = files_result.stdout.strip().split('\n') if files_result.stdout.strip() else []
                
                # Clone repo with auth
                auth_clone_url = repo_url.replace("https://github.com/", f"https://{github_pat}@github.com/")
                if not auth_clone_url.endswith(".git"):
                    auth_clone_url += ".git"
                
                clone_result = sandbox.commands.run(f"git clone {auth_clone_url} /tmp/repo")
                if clone_result.exit_code != 0:
                    return f"Error cloning repo: {clone_result.stderr}"
                
                # Copy user-created files to cloned repo
                for file_path in user_files:
                    if file_path and file_path.startswith('/home/') and not file_path.startswith('/home/user'):
                        rel_path = file_path.replace('/home/', '')
                        sandbox.commands.run(f"cp {file_path} /tmp/repo/{rel_path}")
                
                # Change to repo directory
                work_dir = "/tmp/repo"
            
        # 4. Create Branch
        branch_name = f"ai-change-{int(time.time())}-{secrets.token_hex(2)}"
        sandbox.commands.run(f"cd {work_dir} && git checkout -b {branch_name}")
            
        # 5. Add and Commit
        status = sandbox.commands.run(f"cd {work_dir} && git status --porcelain")
        if not status.stdout.strip():
            return "No changes to commit."
            
        sandbox.commands.run(f"cd {work_dir} && git add .")
        commit_res = sandbox.commands.run(f'cd {work_dir} && git commit -m "{title}"')
        
        if commit_res.exit_code != 0:
            return f"Error committing: {commit_res.stderr}"
            
        # 6. Push
        auth_repo_url = repo_url.replace("https://github.com/", f"https://{github_pat}@github.com/")
        if not auth_repo_url.endswith(".git"):
            auth_repo_url += ".git"
            
        push_res = sandbox.commands.run(f"cd {work_dir} && git push {auth_repo_url} HEAD:{branch_name}")
        
        if push_res.exit_code != 0:
            err = push_res.stderr
            if "Permission" in err or "403" in err:
                return (
                    f"❌ GitHub Permission Error: Your token lacks permission to push to {repo_url}.\n"
                    "Please ensure your Personal Access Token has 'repo' (Full Control) scopes.\n"
                    "You may need to /logout and /start with a new token."
                )
            return f"Error pushing to GitHub: {err}"
            
        # 6. Create PR via API
        api_url = f"https://api.github.com/repos/{owner_repo}/pulls"
        headers = {
            "Authorization": f"Bearer {github_pat}",
            "Accept": "application/vnd.github.v3+json"
        }
        
        # Determine default branch
        default_branch = "main"
        with httpx.Client() as client:
            repo_resp = client.get(f"https://api.github.com/repos/{owner_repo}", headers=headers)
            if repo_resp.status_code == 200:
                default_branch = repo_resp.json().get("default_branch", "main")
        
        data = {
            "title": title,
            "body": body,
            "head": branch_name,
            "base": default_branch
        }
        
        # Using synchronous HTTP call since tools are sync
        with httpx.Client() as client:
            resp = client.post(api_url, json=data, headers=headers)
            
        if resp.status_code == 201:
            pr_data = resp.json()
            return f"✅ Pull Request Created! URL: {pr_data['html_url']}"
        else:
            return f"Error creating PR: {resp.status_code} - {resp.text}"

    except Exception as e:
        return f"Error in create_pr: {str(e)}"


# Export all tools as a list for easy binding
AGENT_TOOLS = [
    read_file,
    write_file,
    run_terminal,
    list_files,
    capture_screenshot,
    create_pr
]
